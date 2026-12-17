"""Tests du flux de paiement protégé — le séquestre (RG-02, RG-06, CDC §13).

Ce que ces tests garantissent (le risque métier n°1 : l'argent) :
  - le montant est TOUJOURS commande.total relu en base, jamais une
    entrée client (RG-01) ;
  - la commande ne devient « payée — fonds protégés » qu'après une
    confirmation serveur (simulation ou relecture serveur-à-serveur) ;
  - un paiement forgé (hash invalide) ou divergent (montant différent)
    ne paie JAMAIS la commande et laisse une trace d'audit ;
  - toutes les transitions sont idempotentes : payer deux fois, rejouer
    un IPN, re-confirmer — rien ne crée de double état (RG-06) ;
  - un échec laisse la commande en attente : l'acheteur peut retenter ;
  - la simulation est physiquement impossible hors mode sandbox.

Lancement : python manage.py test apps.payments
"""

from decimal import Decimal
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings

from apps.core.aides_tests import (
    creer_boutique_verifiee,
    creer_commande_payee,
    creer_compte,
    creer_produit_publie,
)
from apps.orders.models import Order
from apps.payments.models import EvenementPaiement, Paiement
from apps.payments.services import (
    confirmer_simulation,
    initier_paiement,
    relire_prestataire,
    traiter_ipn,
    _verifier_et_payer,
)


class EscrowBase(TestCase):
    """Commun : un produit publié, une commande en attente de paiement."""

    def setUp(self):
        self.vendeur = creer_compte("vendeur_daral", role="vendeur")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(self.boutique, prix="200000.00")
        self.acheteur = creer_compte("acheteur_aziz")

    def _commande_en_attente(self, quantite=2):
        from apps.orders.services import ajouter_article, passer_commande

        ajouter_article(self.acheteur, self.produit, quantite)
        return passer_commande(
            self.acheteur,
            adresse="Sacré-Cœur 3, Dakar",
            telephone="+221770000001",
        )


class InitiationTests(EscrowBase):
    def test_montant_toujours_le_total_backend(self):
        commande = self._commande_en_attente(quantite=2)
        paiement = initier_paiement(self.acheteur, commande_id=commande.pk)
        self.assertEqual(paiement.montant, Decimal("400000.00"))
        self.assertEqual(paiement.montant, commande.total)  # RG-01

    def test_reference_et_page_simulation(self):
        commande = self._commande_en_attente()
        paiement = initier_paiement(self.acheteur, commande_id=commande.pk)
        self.assertTrue(paiement.reference.startswith("PAY-"))
        self.assertIn("/simuler", paiement.url_facture)
        self.assertTrue(
            EvenementPaiement.objects.filter(
                paiement=paiement, type=EvenementPaiement.Type.CREATION
            ).exists()
        )

    def test_initiation_idempotente_meme_paiement_repris(self):
        commande = self._commande_en_attente()
        premier = initier_paiement(self.acheteur, commande_id=commande.pk)
        second = initier_paiement(self.acheteur, commande_id=commande.pk)
        self.assertEqual(premier.pk, second.pk)  # RG-06 : repris, pas doublé
        self.assertEqual(Paiement.objects.filter(commande=commande).count(), 1)

    def test_commande_deja_payee_refusée(self):
        commande = creer_commande_payee(self.acheteur, self.produit)
        with self.assertRaisesMessage(ValidationError, "n'attend plus de paiement"):
            initier_paiement(self.acheteur, commande_id=commande.pk)

    def test_commande_d_autrui_refusée(self):
        commande = self._commande_en_attente()
        etranger = creer_compte("etranger_fatou")
        with self.assertRaisesMessage(ValidationError, "introuvable"):
            initier_paiement(etranger, commande_id=commande.pk)

    def test_commande_inconnue_refusée(self):
        with self.assertRaises(ValidationError):
            initier_paiement(self.acheteur, commande_id=99999)


class ConfirmationSimulationTests(EscrowBase):
    def test_succes_commande_payee_fonds_proteges(self):
        commande = self._commande_en_attente()
        paiement = initier_paiement(self.acheteur, commande_id=commande.pk)

        confirmer_simulation(paiement.pk, self.acheteur, resultat="succes")

        paiement.refresh_from_db()
        commande.refresh_from_db()
        self.assertEqual(paiement.statut, Paiement.Statut.CONFIRMEE)
        self.assertEqual(paiement.statut_prestataire, "completed")
        self.assertEqual(commande.statut, Order.Statut.PAYEE)  # séquestre

    def test_idempotence_double_confirmation_sans_effet(self):
        commande = self._commande_en_attente()
        paiement = initier_paiement(self.acheteur, commande_id=commande.pk)
        confirmer_simulation(paiement.pk, self.acheteur, resultat="succes")
        confirmer_simulation(paiement.pk, self.acheteur, resultat="succes")
        paiement.refresh_from_db()
        self.assertEqual(paiement.statut, Paiement.Statut.CONFIRMEE)
        self.assertEqual(
            EvenementPaiement.objects.filter(
                paiement=paiement, type=EvenementPaiement.Type.SIMULATION
            ).count(),
            1,  # le doublon d'empreinte n'écrit pas une 2e fois (RG-06)
        )

    def test_echec_puis_nouvelle_tentative(self):
        commande = self._commande_en_attente()
        paiement = initier_paiement(self.acheteur, commande_id=commande.pk)

        confirmer_simulation(paiement.pk, self.acheteur, resultat="echec")

        paiement.refresh_from_db()
        commande.refresh_from_db()
        self.assertEqual(paiement.statut, Paiement.Statut.ECHOUÉE)
        self.assertEqual(
            commande.statut, Order.Statut.EN_ATTENTE_PAIEMENT  # rien perdu
        )
        # L'acheteur retente : un NOUVEAU paiement est créé et aboutit.
        second = initier_paiement(self.acheteur, commande_id=commande.pk)
        self.assertNotEqual(second.pk, paiement.pk)
        confirmer_simulation(second.pk, self.acheteur, resultat="succes")
        commande.refresh_from_db()
        self.assertEqual(commande.statut, Order.Statut.PAYEE)

    def test_confirmation_par_un_autre_que_l_acheteur_refusée(self):
        commande = self._commande_en_attente()
        paiement = initier_paiement(self.acheteur, commande_id=commande.pk)
        pirate = creer_compte("pirate_moussa")
        with self.assertRaisesMessage(ValidationError, "introuvable"):
            confirmer_simulation(paiement.pk, pirate, resultat="succes")
        commande.refresh_from_db()
        self.assertEqual(commande.statut, Order.Statut.EN_ATTENTE_PAIEMENT)

    def test_simulation_impossible_hors_sandbox(self):
        commande = self._commande_en_attente()
        paiement = initier_paiement(self.acheteur, commande_id=commande.pk)
        with override_settings(PAYDUNYA={"MODE": "live"}):
            with self.assertRaisesMessage(ValidationError, "sandbox"):
                confirmer_simulation(paiement.pk, self.acheteur, resultat="succes")


class VerificationServeurTests(EscrowBase):
    """RG-02 : seule la relecture serveur-à-serveur fait foi."""

    def test_montant_divergent_rejeté_et_journalisé(self):
        commande = self._commande_en_attente()
        paiement = initier_paiement(self.acheteur, commande_id=commande.pk)

        with self.assertRaisesMessage(ValidationError, "Montant divergent"):
            _verifier_et_payer(
                paiement,
                commande,
                statut_prestataire="completed",
                montant_prestataire="199999",  # 1 FCFA de moins : rejeté
            )

        commande.refresh_from_db()
        paiement.refresh_from_db()
        self.assertEqual(
            commande.statut, Order.Statut.EN_ATTENTE_PAIEMENT  # pas payée
        )
        self.assertTrue(
            EvenementPaiement.objects.filter(
                paiement=paiement, type=EvenementPaiement.Type.MONTANT_ECART
            ).exists()
        )

    def test_ipn_forgé_hash_invalide_rejeté(self):
        commande = self._commande_en_attente()
        paiement = initier_paiement(self.acheteur, commande_id=commande.pk)

        with patch("apps.payments.services.verifier_hash", return_value=False):
            _, code, _ = traiter_ipn(
                token=paiement.token_prestataire,
                hash_recu="forgerie",
                payload={"data": {"status": "completed", "total_amount": "400000"}},
            )

        self.assertEqual(code, "hash_invalide")
        commande.refresh_from_db()
        self.assertEqual(commande.statut, Order.Statut.EN_ATTENTE_PAIEMENT)
        self.assertTrue(
            EvenementPaiement.objects.filter(
                paiement=paiement, type=EvenementPaiement.Type.IPN_REJETE
            ).exists()  # l'attaque est tracée (RG-06)
        )

    def test_ipn_valide_relecture_paye_la_commande(self):
        commande = self._commande_en_attente()
        paiement = initier_paiement(self.acheteur, commande_id=commande.pk)

        with (
            patch("apps.payments.services.verifier_hash", return_value=True),
            patch(
                "apps.payments.services.confirmer_facture",
                return_value={
                    "statut": "completed",
                    "total_amount": "400000",  # le bon montant
                    "receipt_url": "https://recu.paydunya.example/HOL",
                },
            ),
        ):
            _, code, _ = traiter_ipn(
                token=paiement.token_prestataire,
                hash_recu="signature-legitime",
                payload={"data": {"status": "completed"}},
            )

        self.assertEqual(code, "traite")
        paiement.refresh_from_db()
        commande.refresh_from_db()
        self.assertEqual(paiement.statut, Paiement.Statut.CONFIRMEE)
        self.assertEqual(commande.statut, Order.Statut.PAYEE)

    def test_ipn_rejoue_idempotent_deja_traite(self):
        commande = creer_commande_payee(self.acheteur, self.produit)
        paiement = commande.paiements.get()
        # La vérification de signature passe AVANT le test d'idempotence
        # (par design : on ne traite rien d'unsigned). On simule une
        # signature légitime pour atteindre la garde « déjà traité ».
        with patch("apps.payments.services.verifier_hash", return_value=True):
            _, code, _ = traiter_ipn(
                token=paiement.token_prestataire, hash_recu="x", payload={}
            )
        self.assertEqual(code, "deja_traite")  # RG-06 : terminal, no-op

    def test_token_inconnu_trace_sans_effet(self):
        _, code, _ = traiter_ipn(token="token-fantome", hash_recu="x", payload={})
        self.assertEqual(code, "token_inconnu")

    def test_relecture_serveur_confirme_le_paiement(self):
        commande = self._commande_en_attente()
        paiement = initier_paiement(self.acheteur, commande_id=commande.pk)

        with patch(
            "apps.payments.services.confirmer_facture",
            return_value={
                "statut": "completed",
                "total_amount": "400000",
                "receipt_url": "",
            },
        ):
            # En mode simulation la relecture est un no-op voulu ; on
            # teste la relecture sur un paiement sandbox PayDunya.
            paiement.mode = Paiement.ModePrestataire.TEST
            paiement.save(update_fields=["mode"])
            relire_prestataire(paiement.pk)

        paiement.refresh_from_db()
        commande.refresh_from_db()
        self.assertEqual(paiement.statut, Paiement.Statut.CONFIRMEE)
        self.assertEqual(commande.statut, Order.Statut.PAYEE)