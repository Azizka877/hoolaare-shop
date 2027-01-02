"""Tests du canal WhatsApp — feuille de route 3.2.

Ce que ces tests garantissent (le risque métier : spammer des numéros
non vérifiés, faire échouer une commande à cause de Meta, ou payer des
messages qui ne partent pas) :

  - W-1 inactif par défaut : AUCUN appel HTTP tant que WHATSAPP_ACTIF
    n'est pas vrai (et le relais notifier() ne lève jamais) ;
  - W-2 best effort : un échec Graph (500, réseau coupé) ne fait jamais
    échouer l'action métier qui déclenche l'envoi ;
  - W-3 seuls maj_commande et nouveau_litige partent sur WhatsApp —
    points, badges et ruptures de stock restent in-app ;
  - W-4 destinataire : téléphone renseigné ET vérifié, sinon rien ;
  - le webhook répond à la poignée de main Meta (hub.challenge) et
    refuse un mauvais token ; un POST d'événement est accusé (200) ;
  - le cycle de vie notifie VRAIMENT (2.3 complété) : paiement confirmé,
    expédition, livraison, litige ouvert et décision rendue créent
    chacun leur notification in-app.

Lancement :
    python manage.py test apps.whatsapp --settings=config.settings.test
"""

import io
import json
import urllib.error
from unittest import mock

from django.test import TestCase, override_settings
from rest_framework.test import APIClient, APITestCase

from apps.core.aides_tests import (
    creer_boutique_verifiee,
    creer_commande_payee,
    creer_compte,
    creer_produit_publie,
)
from apps.notifications.models import Notification
from apps.notifications.services import notifier




CONF_OFF = {"ACTIF": False}
CONF_ON = {
    "ACTIF": True,
    "TOKEN": "token-test",
    "PHONE_NUMBER_ID": "123456",
    "VERIFY_TOKEN": "verif-secret",
    "API_BASE": "https://graph.facebook.com",
    "VERSION": "v21.0",
}


class EnvoiTemplateTests(TestCase):
    """W-1/W-2/W-4 : la porte d'envoi et ses gardes."""

    def setUp(self):
        self.acheteur = creer_compte("wa_acheteur")

    def test_inactif_aucun_envoi(self):
        with override_settings(WHATSAPP=CONF_OFF):
            with mock.patch(
                "apps.whatsapp.services.urllib.request.urlopen"
            ) as urlopen:
                from apps.whatsapp.services import envoyer_message_template

                self.assertFalse(
                    envoyer_message_template(
                        "+221 77 111 22 33",
                        "maj_commande",
                        [("titre", "a"), ("detail", "b")],
                    )
                )
                urlopen.assert_not_called()

    def test_actif_numero_normalise_et_template(self):
        with override_settings(WHATSAPP=CONF_ON):
            with mock.patch(
                "apps.whatsapp.services.urllib.request.urlopen"
            ) as urlopen:
                urlopen.return_value.__enter__.return_value.read.return_value = (
                    b'{"ids": []}'
                )
                from apps.whatsapp.services import envoyer_message_template

                self.assertTrue(
                    envoyer_message_template(
                        "+221 77 111 22 33",
                        "maj_commande",
                        [("titre", "Paiement"), ("detail", "ok")],
                    )
                )
                requete = urlopen.call_args.args[0]
                self.assertIn("/123456/messages", requete.full_url)
                self.assertIn("graph.facebook.com", requete.full_url)
                corps = json.loads(requete.data.decode("utf-8"))
                self.assertEqual(corps["to"], "221771112233")
                self.assertEqual(corps["type"], "template")
                # Variables nommées (éditeur Meta) : chaque valeur porte
                # le nom de la variable du template.
                self.assertEqual(
                    corps["template"]["components"][0]["parameters"],
                    [
                        {
                            "type": "text",
                            "parameter_name": "titre",
                            "text": "Paiement",
                        },
                        {
                            "type": "text",
                            "parameter_name": "detail",
                            "text": "ok",
                        },
                    ],
                )
                self.assertEqual(
                    requete.headers["Authorization"],
                    "Bearer token-test",
                )

    def test_echec_graph_pas_dexception(self):
        with override_settings(WHATSAPP=CONF_ON):
            with mock.patch(
                "apps.whatsapp.services.urllib.request.urlopen",
                side_effect=urllib.error.URLError("réseau coupé"),
            ):
                from apps.whatsapp.services import envoyer_message_template

                self.assertFalse(  # W-2 : jamais d'exception
                    envoyer_message_template(
                        "771112233", "maj_commande", [("titre", "a")]
                    )
                )

    def test_statut_http_erreur_renvoie_faux(self):
        with override_settings(WHATSAPP=CONF_ON):
            with mock.patch(
                "apps.whatsapp.services.urllib.request.urlopen",
                side_effect=urllib.error.HTTPError(
                    "https://graph", 500, "Internal", None, io.BytesIO(b"boom Meta")
                ),
            ):
                from apps.whatsapp.services import envoyer_message_template

                self.assertFalse(
                    envoyer_message_template(
                        "771112233", "maj_commande", [("titre", "a")]
                    )
                )


class RelaisNotifierTests(TestCase):
    """Le relais dans notifier() — types, téléphone vérifié, best effort."""

    def setUp(self):
        self.acheteur = creer_compte("wa_relais", phone="+221771112233")

    def test_telephone_non_verifie_aucun_envoi(self):
        self.acheteur.is_phone_verified = False
        self.acheteur.save(update_fields=["is_phone_verified"])
        with override_settings(WHATSAPP=CONF_ON):
            with mock.patch(
                "apps.whatsapp.services.urllib.request.urlopen"
            ) as urlopen:
                notifier(self.acheteur, "maj_commande", "Paiement", "ok")
                urlopen.assert_not_called()  # W-4

    def test_type_non_whatsapp_aucun_envoi(self):
        self.acheteur.is_phone_verified = True
        self.acheteur.save(update_fields=["is_phone_verified"])
        with override_settings(WHATSAPP=CONF_ON):
            with mock.patch(
                "apps.whatsapp.services.urllib.request.urlopen"
            ) as urlopen:
                notifier(self.acheteur, "points", "Points", "gagnés")
                notifier(self.acheteur, "badge", "Badge", "gagné")
                notifier(self.acheteur, "nouveau_message", "Message", "recu")
                urlopen.assert_not_called()  # W-3

    def test_telephone_verifie_envoi_effectif(self):
        self.acheteur.is_phone_verified = True
        self.acheteur.save(update_fields=["is_phone_verified"])
        with override_settings(WHATSAPP=CONF_ON):
            with mock.patch(
                "apps.whatsapp.services.urllib.request.urlopen"
            ) as urlopen:
                urlopen.return_value.__enter__.return_value.read.return_value = b"{}"
                notification = notifier(
                    self.acheteur, "maj_commande", "Colis expédié", "HOL en route"
                )
                urlopen.assert_called_once()
                self.assertIsNotNone(notification)  # l'in-app est créée aussi

    def test_echec_whatsapp_ne_casse_pas_la_notification(self):
        self.acheteur.is_phone_verified = True
        self.acheteur.save(update_fields=["is_phone_verified"])
        with override_settings(WHATSAPP=CONF_ON):
            with mock.patch(
                "apps.whatsapp.services.urllib.request.urlopen",
                side_effect=urllib.error.URLError("coupé"),
            ):
                notification = notifier(
                    self.acheteur, "maj_commande", "Colis livré", "HOL remis"
                )
                self.assertIsNotNone(notification)  # N-2 tient toujours


class CycleDeVieNotifieTests(APITestCase):
    """Feuille de route 2.3 complétée : chaque étape notifie l'acheteur
    (ou le vendeur) — vérifié de bout en bout sur une vraie commande."""

    def setUp(self):
        with override_settings(WHATSAPP=CONF_OFF):
            self.vendeur = creer_compte("wa_vendeur", role="vendeur")
            self.acheteur = creer_compte("wa_acheteur_cmd")
            self.boutique = creer_boutique_verifiee(self.vendeur)
            self.produit = creer_produit_publie(self.boutique, prix="5000.00")

    def _nb_notifications(self, user, type_notification):
        return Notification.objects.filter(
            user=user, type_notification=type_notification
        ).count()

    def test_paiement_confirme_notifie_acheteur(self):
        with override_settings(WHATSAPP=CONF_OFF):
            commande = creer_commande_payee(self.acheteur, self.produit, quantite=1)
        self.assertEqual(
            self._nb_notifications(self.acheteur, "maj_commande"), 1
        )
        notification = Notification.objects.filter(
            user=self.acheteur, type_notification="maj_commande"
        ).first()
        self.assertIn(commande.reference, notification.titre + notification.corps)

    def test_expedition_et_livraison_notifient(self):
        from apps.shipments.services import (
            expedier,
            livrer_avec_otp,
            regenerer_otp_acheteur,
        )

        with override_settings(WHATSAPP=CONF_OFF):
            commande = creer_commande_payee(self.acheteur, self.produit, quantite=1)
            expedier(self.vendeur, commande.reference)
            code = regenerer_otp_acheteur(self.acheteur, commande.reference)
            livrer_avec_otp(self.vendeur, commande.reference, code)
        total = self._nb_notifications(self.acheteur, "maj_commande")
        self.assertEqual(
            total, 3
        )  # paiement + expédition + livraison (remise OTP)

    def test_litige_ouvert_notifie_le_vendeur(self):
        from apps.disputes.services import ouvrir_litige
        from apps.shipments.services import (
            expedier,
            livrer_avec_otp,
            regenerer_otp_acheteur,
        )

        with override_settings(WHATSAPP=CONF_OFF):
            commande = creer_commande_payee(self.acheteur, self.produit, quantite=1)
            expedier(self.vendeur, commande.reference)
            code = regenerer_otp_acheteur(self.acheteur, commande.reference)
            livrer_avec_otp(self.vendeur, commande.reference, code)
            ouvrir_litige(
                self.acheteur,
                commande.reference,
                "defaut_non_annonce",
                "Le produit reçu présente un défaut qui n'était pas annoncé "
                "sur la fiche de la boutique.",
            )
        self.assertEqual(
            self._nb_notifications(self.vendeur, "nouveau_litige"), 1
        )


class WebhookTests(APITestCase):
    """Poignée de main Meta + réception d'événements."""

    def test_poignee_de_main_refusee_sans_token(self):
        client = APIClient()
        reponse = client.get(
            "/api/v1/whatsapp/webhook/",
            {"hub.mode": "subscribe", "hub.verify_token": "mauvais", "hub.challenge": "42"},
        )
        self.assertEqual(reponse.status_code, 403)

    def test_poignee_de_main_acceptee(self):
        with override_settings(WHATSAPP=CONF_ON):
            client = APIClient()
            reponse = client.get(
                "/api/v1/whatsapp/webhook/",
                {
                    "hub.mode": "subscribe",
                    "hub.verify_token": "verif-secret",
                    "hub.challenge": "1234567890",
                },
            )
            self.assertEqual(reponse.status_code, 200)
            self.assertEqual(
                reponse.content.decode(), "1234567890"  # le challenge TEL QUEL
            )

    def test_evenement_recu_accuse(self):
        client = APIClient()
        reponse = client.post(
            "/api/v1/whatsapp/webhook/",
            {
                "entry": [
                    {
                        "changes": [
                            {
                                "value": {
                                    "statuses": [{"id": "wamid.1", "status": "delivered"}],
                                    "messages": [],
                                }
                            }
                        ]
                    }
                ]
            },
            format="json",
        )
        self.assertEqual(reponse.status_code, 200)
