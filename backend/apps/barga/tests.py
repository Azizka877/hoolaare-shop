# -*- coding: utf-8 -*-
"""Tests barga (feuille de route Niveau 3.1).

Lancement : python manage.py test apps.barga
             --settings=config.settings.test

Couvre B-1 → B-5 et l'intégration COMPLÈTE à la commande : le prix
négocié remplace le prix affiché pour cet acheteur seulement, une
seule fois, revalidé sous verrou au moment T.
"""

from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.core.aides_tests import (
    ADRESSE_TEST,
    TELEPHONE_TEST,
    ajouter_article,
    creer_boutique_verifiee,
    creer_compte,
    creer_produit_publie,
    passer_commande,
)

from .models import Offre
from .services import faire_offre, repondre


class ReglesOffreTests(TestCase):
    """B-1, B-2 : création d'offres."""

    def setUp(self):
        self.acheteur = creer_compte("awa", phone="+221770000070")
        self.vendeur = creer_compte("modou", role="vendeur", phone="+221770000071")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(
            self.boutique, titre="Bazin riche", prix="10000.00"
        )

    def test_offre_inferieure_au_prix(self):
        offre = faire_offre(self.acheteur, self.produit, "8000.00")
        self.assertEqual(offre.statut, Offre.Statut.EN_ATTENTE)
        self.assertEqual(self.produit.store.seller, offre.vendeur)

    def test_offre_au_dessus_du_prix_refusee(self):
        with self.assertRaises(Exception) as capture:
            faire_offre(self.acheteur, self.produit, "12000.00")
        self.assertIn("inférieure au prix", str(capture.exception))

    def test_pas_deux_offres_en_attente(self):
        faire_offre(self.acheteur, self.produit, "8000.00")
        with self.assertRaises(Exception) as capture:
            faire_offre(self.acheteur, self.produit, "7000.00")
        self.assertIn("déjà une offre en attente", str(capture.exception))

    def test_le_vendeur_ne_negocie_pas_sa_fiche(self):
        with self.assertRaises(Exception) as capture:
            faire_offre(self.vendeur, self.produit, "8000.00")
        self.assertIn("propre boutique", str(capture.exception))

    def test_le_vendeur_est_notifie(self):
        from apps.notifications.models import Notification

        faire_offre(self.acheteur, self.produit, "8000.00")
        self.assertTrue(
            Notification.objects.filter(
                user=self.vendeur, type_notification="nouvelle_offre"
            ).exists()
        )
        # La proposition laisse une trace dans le chat produit (C-1/C-2).
        from apps.chat.models import Message

        self.assertTrue(
            Message.objects.filter(
                sender=self.acheteur, receiver=self.vendeur, produit=self.produit
            ).exists()
        )


class ReponseTests(TestCase):
    """B-5 : accepter / refuser / contre-offre."""

    def setUp(self):
        self.acheteur = creer_compte("awa", phone="+221770000080")
        self.vendeur = creer_compte("modou", role="vendeur", phone="+221770000081")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(
            self.boutique, titre="Bazin riche", prix="10000.00"
        )
        self.offre = faire_offre(self.acheteur, self.produit, "8000.00")

    def test_accepter(self):
        repondre(self.vendeur, self.offre, action="accepter")
        self.offre.refresh_from_db()
        self.assertEqual(self.offre.statut, Offre.Statut.ACCEPTEE)
        # Le verrou : 24 h à partir de l'acceptation (B-3).
        reste = self.offre.expire_le - timezone.now()
        self.assertLessEqual(timedelta(hours=23, minutes=59), reste)
        self.assertLessEqual(reste, timedelta(hours=24, minutes=1))

    def test_refuser(self):
        repondre(self.vendeur, self.offre, action="refuser")
        self.offre.refresh_from_db()
        self.assertEqual(self.offre.statut, Offre.Statut.REFUSEE)

    def test_contre_offre_garde_la_chaine(self):
        contre = repondre(
            self.vendeur, self.offre, action="contre_offre", montant="9000.00"
        )
        self.offre.refresh_from_db()
        self.assertEqual(self.offre.statut, Offre.Statut.DEPASSEE)  # B-5
        self.assertEqual(contre.reponse_a, self.offre)
        self.assertEqual(contre.provenance, Offre.Provenance.VENDEUR)
        self.assertEqual(contre.montant, Decimal("9000.00"))
        # L'acheteur répond à la contre-offre.
        acceptee = repondre(self.acheteur, contre, action="accepter")
        self.assertEqual(acceptee.statut, Offre.Statut.ACCEPTEE)
        self.assertEqual(acceptee, contre)

    def test_mauvaise_partie_refusee(self):
        intrus = creer_compte("cheikh", phone="+221770000082")
        with self.assertRaises(Exception) as capture:
            repondre(intrus, self.offre, action="accepter")
        self.assertIn("pas à toi", str(capture.exception))

    def test_acheteur_ne_repond_pas_a_sa_propre_offre(self):
        """L'acheteur ne peut ni répondre à son offre, ni la
        contre-offrir : c'est le VENDEUR qui répond — la règle
        « mauvaise partie » s'applique avant tout le reste."""
        with self.assertRaises(Exception) as capture:
            repondre(self.acheteur, self.offre, action="accepter")
        self.assertIn("pas à toi", str(capture.exception))

    def test_offre_expiree_paresseusement(self):
        Offre.objects.filter(pk=self.offre.pk).update(
            expire_le=timezone.now() - timedelta(minutes=1)
        )
        self.offre.refresh_from_db()
        with self.assertRaises(Exception) as capture:
            repondre(self.vendeur, self.offre, action="accepter")
        self.assertIn("n'attend plus", str(capture.exception))
        self.offre.refresh_from_db()
        self.assertEqual(self.offre.statut, Offre.Statut.EXPIREE)  # B-3


class CommandeNegocieeTests(TestCase):
    """B-4 : le prix négocié remplace le prix affiché, une fois."""

    def setUp(self):
        self.acheteur = creer_compte("awa", phone="+221770000090")
        self.vendeur = creer_compte("modou", role="vendeur", phone="+221770000091")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(
            self.boutique, titre="Bazin riche", prix="10000.00", stock=10
        )

    def _accepter_offre(self, montant="8000.00"):
        offre = faire_offre(self.acheteur, self.produit, montant)
        repondre(self.vendeur, offre, action="accepter")
        offre.refresh_from_db()
        return offre

    def test_le_prix_negocie_remplace_le_prix_affiche(self):
        self._accepter_offre("8000.00")
        ajouter_article(self.acheteur, self.produit, 2)
        commande = passer_commande(
            self.acheteur, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST
        )
        self.assertEqual(commande.total, Decimal("16000.00"))  # 2 × 8 000
        ligne = commande.lignes.get()
        self.assertEqual(ligne.prix_unitaire, Decimal("8000.00"))

    def test_le_prix_negocie_ne_vaut_que_pour_son_acheteur(self):
        """Un autre acheteur paie le prix normal, même après l'accord."""
        self._accepter_offre("8000.00")
        autre = creer_compte("bineta", phone="+221770000092")
        ajouter_article(autre, self.produit, 1)
        commande = passer_commande(autre, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST)
        self.assertEqual(commande.total, Decimal("10000.00"))

    def test_offre_consommee_au_premier_achat(self):
        offre = self._accepter_offre("8000.00")
        ajouter_article(self.acheteur, self.produit, 1)
        passer_commande(self.acheteur, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST)
        offre.refresh_from_db()
        self.assertEqual(offre.statut, Offre.Statut.UTILISEE)  # B-4

        # Deuxième commande : retour au prix normal.
        ajouter_article(self.acheteur, self.produit, 1)
        deuxieme = passer_commande(
            self.acheteur, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST
        )
        self.assertEqual(deuxieme.total, Decimal("10000.00"))

    def test_verrou_expire_le_prix_tombe(self):
        offre = self._accepter_offre("8000.00")
        Offre.objects.filter(pk=offre.pk).update(
            expire_le=timezone.now() - timedelta(minutes=1)
        )
        ajouter_article(self.acheteur, self.produit, 1)
        commande = passer_commande(
            self.acheteur, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST
        )
        self.assertEqual(commande.total, Decimal("10000.00"))  # B-3


class BargaApiTests(APITestCase):
    """L'API de bout en bout : offre → contre-offre → acceptation → commande."""

    def setUp(self):
        self.client = APIClient()
        self.acheteur = creer_compte("awa", phone="+221770000100")
        self.vendeur = creer_compte("modou", role="vendeur", phone="+221770000101")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(
            self.boutique, titre="Bazin riche", prix="10000.00", stock=10
        )
        self.url = "/api/v1/barga/"

    def _auth(self, utilisateur):
        self.client.force_authenticate(utilisateur)

    def test_cycle_complet(self):
        # 1. L'acheteur fait une offre.
        self._auth(self.acheteur)
        creation = self.client.post(
            self.url,
            {"produit": self.produit.pk, "montant": "7500.00"},
            format="json",
        )
        self.assertEqual(creation.status_code, status.HTTP_201_CREATED)
        offre_id = creation.data["id"]

        # 2. Le vendeur contre-offre.
        self._auth(self.vendeur)
        contre = self.client.post(
            f"{self.url}{offre_id}/repondre/",
            {"action": "contre_offre", "montant": "9000.00"},
            format="json",
        )
        self.assertEqual(contre.status_code, 200)
        contre_id = contre.data["id"]

        # 3. L'acheteur accepte la contre-offre.
        self._auth(self.acheteur)
        acceptation = self.client.post(
            f"{self.url}{contre_id}/repondre/",
            {"action": "accepter"},
            format="json",
        )
        self.assertEqual(acceptation.status_code, 200)

        # 4. La commande paie le prix négocié.
        self.client.post(
            "/api/v1/orders/panier/articles/",
            {"produit_id": self.produit.pk, "quantite": 1},
            format="json",
        )
        commande = self.client.post(
            "/api/v1/orders/commandes/",
            {"adresse": ADRESSE_TEST, "telephone": TELEPHONE_TEST},
            format="json",
        )
        self.assertEqual(commande.status_code, status.HTTP_201_CREATED)
        self.assertEqual(commande.data["total"], "9000.00")

        # 5. Le panier AVANT commande montrait déjà le prix négocié.
        #    (vérifié via la 4 : le total est la preuve)
        self.assertEqual(Offre.objects.get(pk=contre_id).statut, "utilisee")

    def test_offres_recues_cote_vendeur(self):
        self._auth(self.acheteur)
        self.client.post(
            self.url,
            {"produit": self.produit.pk, "montant": "7500.00"},
            format="json",
        )
        self._auth(self.vendeur)
        recues = self.client.get(self.url + "recues/")
        self.assertEqual(recues.status_code, 200)
        self.assertEqual(len(recues.data), 1)
        self.assertEqual(recues.data[0]["montant"], "7500.00")
        self.assertEqual(recues.data[0]["expire_dans"], 48)

    def test_mes_offres_cote_acheteur(self):
        self._auth(self.acheteur)
        self.client.post(
            self.url,
            {"produit": self.produit.pk, "montant": "7500.00"},
            format="json",
        )
        liste = self.client.get(self.url)
        self.assertEqual(liste.status_code, 200)
        self.assertEqual(liste.data[0]["produit_titre"], "Bazin riche")

    def test_visiteur_refuse(self):
        reponse = self.client.post(
            self.url, {"produit": self.produit.pk, "montant": "7500.00"}, format="json"
        )
        self.assertEqual(reponse.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_offre_sur_variante(self):
        """Une offre peut viser une DÉCLINAISON précise (R-1/R-2
        cohérents : le prix de référence est celui de la variante)."""
        from apps.catalog.models import ProductVariante

        variante = ProductVariante.objects.create(
            product=self.produit, nom="Taille XL", stock=3, prix=Decimal("15000.00")
        )
        self._auth(self.acheteur)
        creation = self.client.post(
            self.url,
            {
                "produit": self.produit.pk,
                "variante": variante.pk,
                "montant": "12000.00",
            },
            format="json",
        )
        self.assertEqual(creation.status_code, status.HTTP_201_CREATED)
        # Refusée au-dessus du prix de la VARIANTE, pas de la fiche.
        trop_cher = self.client.post(
            self.url,
            {"produit": self.produit.pk, "variante": variante.pk, "montant": "15000.00"},
            format="json",
        )
        self.assertEqual(trop_cher.status_code, 400)
        self.assertIn("inférieure au prix", trop_cher.data["detail"])
