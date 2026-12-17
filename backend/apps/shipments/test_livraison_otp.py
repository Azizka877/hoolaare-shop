"""Tests de la livraison protégée — OTP de remise et reversement
(RG-05, RG-07, RG-08, CDC §5.1, §8).

Ce que ces tests garantissent (le risque métier : fonds libérés sans
preuve, ou colis « livré » par le seul vendeur) :
  - « livrée » est INATTEIGNABLE par la chaîne de transitions du
    vendeur : sans le code de l'acheteur, impossible (RG-07) ;
  - l'OTP n'est JAMAIS stocké en clair (hash salé par la référence) ;
  - anti brute force : compteur en base, verrou temporaire après 5
    échecs, et la trace d'attaque SURVIT au code faux (pas de rollback) ;
  - code expiré refusé ; seul l'ACHETEUR régénère, et la régénération
    invalide l'ancien code et lève le verrou ;
  - le reversement ne part qu'après l'inspection (confirmée ou fenêtre
    expirée sans litige), au montant EXACT de commande.total (RG-01) ;
  - un litige ouvert bloque le reversement (RG-05) ;
  - tout est idempotent et journalisé (RG-06).

Lancement : python manage.py test apps.shipments
"""

from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from apps.core.aides_tests import (
    creer_boutique_verifiee,
    creer_commande_payee,
    creer_compte,
    creer_produit_publie,
)
from apps.orders.models import Order
from apps.shipments.models import (
    EvenementSuivi,
    Livraison,
    Reversement,
)
from apps.shipments.services import (
    confirmer_inspection,
    expirer_fenetres,
    expedier,
    livrer_avec_otp,
    regenerer_otp_acheteur,
    transition,
)


class LivraisonBase(TestCase):
    """Commun : une commande PAYÉE et expédiée, avec un code vivant."""

    def setUp(self):
        self.vendeur = creer_compte("vendeur_daral", role="vendeur")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(self.boutique, prix="200000.00")
        self.acheteur = creer_compte("acheteur_aziz")
        self.commande = creer_commande_payee(self.acheteur, self.produit, quantite=1)
        self.livraison = expedier(self.vendeur, self.commande.reference)
        # Le code retourné ici est celui de l'acheteur (affiché une fois,
        # jamais au vendeur) : régénération explicite, comme dans l'app.
        self.code = regenerer_otp_acheteur(self.acheteur, self.commande.reference)

    def _mauvais_code(self, index):
        return f"{index:06d}"


class ExpeditionTests(LivraisonBase):
    def test_expedition_creer_et_premier_otp(self):
        self.assertEqual(
            self.livraison.statut, Livraison.Statut.PRISE_EN_CHARGE
        )
        self.assertTrue(self.livraison.reference.startswith("LIV-"))
        self.assertTrue(self.livraison.otp_hash)  # un code est émis
        # CDC §14 : le code ne vit JAMAIS en clair en base.
        self.assertNotEqual(self.livraison.otp_hash, self.code)
        self.assertEqual(len(self.livraison.otp_hash), 64)  # hex SHA-256

    def test_expedition_synchronise_la_commande(self):
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, Order.Statut.EXPEDIEE)

    def test_expedition_idempotente_pas_de_colis_double(self):
        encore = expedier(self.vendeur, self.commande.reference)
        self.assertEqual(encore.pk, self.livraison.pk)  # RG-06
        self.assertEqual(Livraison.objects.filter(commande=self.commande).count(), 1)

    def test_expedition_commande_non_payee_refusée(self):
        produit2 = creer_produit_publie(self.boutique, titre="Brebbe Ladoum", stock=5)
        from apps.orders.services import ajouter_article, passer_commande

        ajouter_article(self.acheteur, produit2, 1)
        commande = passer_commande(
            self.acheteur, adresse="Yoff, Dakar", telephone="+221770000002"
        )  # EN_ATTENTE_PAIEMENT : jamais payée
        with self.assertRaisesMessage(ValidationError, "commande payée"):
            expedier(self.vendeur, commande.reference)

    def test_expedition_par_un_autre_vendeur_refusée(self):
        concurrence = creer_compte("vendeur_concurrence", role="vendeur")
        creer_boutique_verifiee(concurrence, name="Boutique Ailleurs")
        with self.assertRaisesMessage(ValidationError, "introuvable"):
            expedier(concurrence, self.commande.reference)  # 404 : silence


class TransitionsTests(LivraisonBase):
    def test_chaine_normale_du_vendeur(self):
        livraison = transition(self.vendeur, self.commande.reference,
                               Livraison.Statut.EN_TRANSIT)
        self.assertEqual(livraison.statut, Livraison.Statut.EN_TRANSIT)
        livraison = transition(self.vendeur, self.commande.reference,
                               Livraison.Statut.ARRIVEE)
        self.assertEqual(livraison.statut, Livraison.Statut.ARRIVEE)
        livraison = transition(self.vendeur, self.commande.reference,
                               Livraison.Statut.PRESENTEE)
        self.assertEqual(livraison.statut, Livraison.Statut.PRESENTEE)

    def test_saut_d_etape_refusé(self):
        # PRISE_EN_CHARGE → ARRIVEE : impossible sans passer par le transit.
        with self.assertRaises(ValidationError):
            transition(self.vendeur, self.commande.reference,
                       Livraison.Statut.ARRIVEE)

    def test_livree_interdite_sans_otp_rg07(self):
        """Le cœur du CDC §8 : le vendeur NE peut PAS déclarer « livrée »."""
        with self.assertRaisesMessage(ValidationError, "code de remise"):
            transition(self.vendeur, self.commande.reference,
                       Livraison.Statut.LIVREE)
        self.livraison.refresh_from_db()
        self.assertNotEqual(self.livraison.statut, Livraison.Statut.LIVREE)

    def test_transition_par_un_non_vendeur_refusée(self):
        with self.assertRaisesMessage(ValidationError, "introuvable"):
            transition(self.acheteur, self.commande.reference,
                       Livraison.Statut.EN_TRANSIT)


class OtpTests(LivraisonBase):
    def test_code_correct_livre_fenetre_posee(self):
        livraison = livrer_avec_otp(
            self.vendeur, self.commande.reference, self.code
        )
        self.assertEqual(livraison.statut, Livraison.Statut.LIVREE)
        self.assertEqual(livraison.fenetre_heures, 48)
        self.assertIsNotNone(livraison.fenetre_expire_le)
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, Order.Statut.LIVREE)  # RG-08
        self.assertTrue(
            EvenementSuivi.objects.filter(
                livraison=livraison, type=EvenementSuivi.Type.OTP_VERIFIE
            ).exists()
        )

    def test_code_errone_compteur_committe_pas_de_rollback(self):
        with self.assertRaises(ValidationError):
            livrer_avec_otp(
                self.vendeur, self.commande.reference, "999999"
            )
        self.livraison.refresh_from_db()
        self.assertEqual(self.livraison.otp_tentatives, 1)  # persisté
        self.assertTrue(
            EvenementSuivi.objects.filter(
                livraison=self.livraison, type=EvenementSuivi.Type.OTP_ECUEC
            ).exists()
        )

    def test_verrou_antibrute_force_apres_cinq_echecs(self):
        for index in range(5):  # OTP_TENTATIVES_MAX = 5
            with self.assertRaises(ValidationError):
                livrer_avec_otp(
                    self.vendeur, self.commande.reference,
                    self._mauvais_code(index + 100),
                )
        self.livraison.refresh_from_db()
        self.assertIsNotNone(self.livraison.otp_verrouille_le)
        # Même le BON code est refusé tant que le verrou tient.
        with self.assertRaisesMessage(ValidationError, "bloquée"):
            livrer_avec_otp(
                self.vendeur, self.commande.reference, self.code
            )

    def test_code_expire_refusé(self):
        Livraison.objects.filter(pk=self.livraison.pk).update(
            otp_expire_le=timezone.now() - timedelta(minutes=1)
        )
        with self.assertRaisesMessage(ValidationError, "expiré"):
            livrer_avec_otp(
                self.vendeur, self.commande.reference, self.code
            )

    def test_regeneration_invalide_l_ancien_code_et_leve_le_verrou(self):
        # Le verrou est posé par 5 échecs…
        for index in range(5):
            with self.assertRaises(ValidationError):
                livrer_avec_otp(
                    self.vendeur, self.commande.reference,
                    self._mauvais_code(index + 200),
                )
        # …l'ACHETEUR régénère : nouveau code, verrou levé.
        nouveau = regenerer_otp_acheteur(self.acheteur, self.commande.reference)
        self.assertNotEqual(nouveau, self.code)
        self.livraison.refresh_from_db()
        self.assertIsNone(self.livraison.otp_verrouille_le)
        self.assertEqual(self.livraison.otp_tentatives, 0)
        # L'ancien code ne fonctionne plus ; le nouveau oui.
        with self.assertRaises(ValidationError):
            livrer_avec_otp(
                self.vendeur, self.commande.reference, self.code
            )
        livraison = livrer_avec_otp(
            self.vendeur, self.commande.reference, nouveau
        )
        self.assertEqual(livraison.statut, Livraison.Statut.LIVREE)

    def test_regeneration_par_le_vendeur_refusée(self):
        """Seul l'acheteur porte le code : le vendeur ne peut pas obtenir
        de code frais (silence 404 — la commande n'est pas la sienne)."""
        with self.assertRaisesMessage(ValidationError, "introuvable"):
            regenerer_otp_acheteur(self.vendeur, self.commande.reference)

    def test_regeneration_colis_deja_livre_refusée(self):
        livrer_avec_otp(self.vendeur, self.commande.reference, self.code)
        with self.assertRaisesMessage(ValidationError, "déjà remis"):
            regenerer_otp_acheteur(self.acheteur, self.commande.reference)

    def test_remise_depuis_un_colis_deja_livre_refusée(self):
        livrer_avec_otp(self.vendeur, self.commande.reference, self.code)
        with self.assertRaisesMessage(ValidationError, "Remise impossible"):
            livrer_avec_otp(self.vendeur, self.commande.reference, self.code)


class ReversementTests(LivraisonBase):
    def _livrer(self):
        livrer_avec_otp(self.vendeur, self.commande.reference, self.code)

    def test_inspection_acheteur_declenche_le_reversement(self):
        self._livrer()

        livraison = confirmer_inspection(self.acheteur, self.commande.reference)

        livraison.refresh_from_db()
        self.assertIsNotNone(livraison.inspection_confirmee_le)
        self.assertEqual(
            livraison.statut_reversement, Livraison.StatutReversement.CONFIRME
        )
        reversement = Reversement.objects.get(livraison=livraison)
        self.assertEqual(reversement.statut, Reversement.Statut.CONFIRME)
        self.assertEqual(
            reversement.montant, self.commande.total  # RG-01 : le total relu
        )
        self.assertTrue(reversement.reference.startswith("REV-"))
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, Order.Statut.TERMINEE)

    def test_inspection_idempotente_pas_de_double_reversement(self):
        self._livrer()
        confirmer_inspection(self.acheteur, self.commande.reference)
        confirmer_inspection(self.acheteur, self.commande.reference)
        self.assertEqual(Reversement.objects.count(), 1)  # RG-06

    def test_inspection_par_un_autre_que_l_acheteur_refusée(self):
        self._livrer()
        pirate = creer_compte("pirate_moussa")
        with self.assertRaisesMessage(ValidationError, "introuvable"):
            confirmer_inspection(pirate, self.commande.reference)

    def test_inspection_avant_livraison_refusée(self):
        with self.assertRaisesMessage(ValidationError, "pas encore livré"):
            confirmer_inspection(self.acheteur, self.commande.reference)

    def test_fenetre_expiree_sans_litige_reversement_automatique(self):
        self._livrer()
        Livraison.objects.filter(pk=self.livraison.pk).update(
            fenetre_expire_le=timezone.now() - timedelta(hours=1)
        )

        traitees = expirer_fenetres()

        self.assertIn(self.livraison.reference, traitees)
        self.livraison.refresh_from_db()
        self.assertEqual(
            self.livraison.statut_reversement,
            Livraison.StatutReversement.CONFIRME,
        )
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, Order.Statut.TERMINEE)

    def test_fenetre_expiree_avec_litige_reversement_bloque_rg05(self):
        self._livrer()
        Livraison.objects.filter(pk=self.livraison.pk).update(
            fenetre_expire_le=timezone.now() - timedelta(hours=1)
        )
        self.commande.statut = Order.Statut.EN_LITIGE  # un litige est ouvert
        self.commande.save(update_fields=["statut", "updated_at"])

        traitees = expirer_fenetres()

        self.assertIn(self.livraison.reference, traitees)
        self.livraison.refresh_from_db()
        self.assertEqual(
            self.livraison.statut_reversement,
            Livraison.StatutReversement.BLOQUE_LITIGE,
        )
        self.assertEqual(Reversement.objects.count(), 0)  # rien n'est parti
        self.commande.refresh_from_db()
        self.assertEqual(
            self.commande.statut, Order.Statut.EN_LITIGE  # gelé pour litige
        )
        self.assertTrue(
            EvenementSuivi.objects.filter(
                livraison=self.livraison,
                type=EvenementSuivi.Type.REVERSEMENT_BLOQUE,
            ).exists()
        )

    def test_fenetre_non_expiree_ne_part_pas(self):
        self._livrer()  # fenêtre de 48 h toute neuve
        traitees = expirer_fenetres()
        self.assertEqual(traitees, [])
        self.livraison.refresh_from_db()
        self.assertEqual(
            self.livraison.statut_reversement,
            Livraison.StatutReversement.AUCUN,
        )
        self.commande.refresh_from_db()
        self.assertEqual(self.commande.statut, Order.Statut.LIVREE)

    def test_experience_rejouee_sans_double_evenement(self):
        self._livrer()
        Livraison.objects.filter(pk=self.livraison.pk).update(
            fenetre_expire_le=timezone.now() - timedelta(hours=1)
        )
        expirer_fenetres()
        expirer_fenetres()  # rejeu de la tâche périodique
        self.assertEqual(
            EvenementSuivi.objects.filter(
                livraison=self.livraison,
                type=EvenementSuivi.Type.FENETRE_EXPIREE,
            ).count(),
            1,  # RG-06 : une empreinte unique, jamais de doublon
        )
        self.assertEqual(Reversement.objects.count(), 1)