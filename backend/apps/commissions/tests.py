"""Tests des commissions de la plateforme — feuille de route 4.1.

Ce que ces tests garantissent (le risque métier : la plateforme ne
gagne rien sur les ventes, ou le vendeur se fait prélever trop) :

  - le niveau de vérification vendeur est bien le cumul 0-3
    (téléphone, identité, boutique — CDC §14) ;
  - la règle la plus SPÉCIFIQUE gagne : (cat, niv) > (cat, -) >
    (-, niv) > (-, -) ; désactivée = ignorée ; doublon = plus récente ;
  - la commission porte UNIQUEMENT sur les lignes produits remisées —
    les frais de livraison ne sont JAMAIS commissionnés ;
  - plafond et minimum bornent la commission de la COMMANDE entière ;
  - aucune règle → commission nulle : comportement identique à avant
    le lot (RG-06 : l'ancien historique reste vrai) ;
  - au reversement : brut − commission = net, écrit UNE fois, figé
    (RG-03), journalisé (RG-06), montant encaissé inchangé (RG-01) ;
  - la console admin liste/crée/bascule les règles et expose les
    revenus (commission = revenu plateforme, net = revenu vendeur).

Lancement : python manage.py test apps.commissions --settings=config.settings.test
"""

from decimal import Decimal

from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import SellerProfile
from apps.catalog.models import Category
from apps.commissions.models import Commission
from apps.commissions.services import (
    calculer_commission_commande,
    niveau_vendeur,
    resoudre_regle,
)
from apps.core.aides_tests import (
    creer_boutique_verifiee,
    creer_commande_payee,
    creer_compte,
    creer_produit_publie,
)
from apps.shipments.models import EvenementReversement, Reversement
from apps.shipments.services import (
    confirmer_inspection,
    expedier,
    livrer_avec_otp,
    regenerer_otp_acheteur,
)


def _regle(**kwargs):
    """Règle valide par défaut (nom requis, 0 % par défaut)."""
    params = {"nom": "Règle de test", "pourcentage": Decimal("0")}
    params.update(kwargs)
    return Commission.objects.create(**params)


class NiveauVendeurTests(TestCase):
    """Le niveau = cumul des trois vérifications (CDC §14)."""

    def setUp(self):
        self.vendeur = creer_compte("vendeur_niv", role="vendeur")

    def test_vendeur_sans_verification_niveau_zero(self):
        self.assertEqual(niveau_vendeur(self.vendeur), 0)

    def test_acheteur_et_anonyme_niveau_zero(self):
        self.assertEqual(niveau_vendeur(creer_compte("cli_niv")), 0)
        self.assertEqual(niveau_vendeur(None), 0)

    def test_niveau_cumule_trois_verifications(self):
        self.vendeur.is_phone_verified = True
        self.vendeur.save(update_fields=["is_phone_verified"])
        self.assertEqual(niveau_vendeur(self.vendeur), 1)
        profil, _ = SellerProfile.objects.get_or_create(user=self.vendeur)
        profil.is_identity_verified = True
        profil.save(update_fields=["is_identity_verified"])
        self.assertEqual(niveau_vendeur(self.vendeur), 2)
        profil.is_store_checked = True
        profil.save(update_fields=["is_store_checked"])
        self.assertEqual(niveau_vendeur(self.vendeur), 3)


class ResolutionRegleTests(TestCase):
    """Spécificité (cat, niv) > (cat, -) > (-, niv) > (-, -)."""

    def setUp(self):
        self.categorie, _ = Category.objects.get_or_create(
            name="Bétail & Élevage", defaults={"slug": "betail-elevage"}
        )

    def test_aucune_regle_retourne_none(self):
        self.assertIsNone(resoudre_regle(categorie_id=self.categorie.pk, niveau=2))

    def test_regle_globale_retournee_par_defaut(self):
        globale = _regle(pourcentage=Decimal("2"))
        retenue = resoudre_regle(categorie_id=self.categorie.pk, niveau=0)
        self.assertEqual(retenue.pk, globale.pk)

    def test_categorie_bat_le_global(self):
        _regle(pourcentage=Decimal("2"))
        cat = _regle(
            nom="Catégorie", categorie=self.categorie, pourcentage=Decimal("8")
        )
        self.assertEqual(
            resoudre_regle(categorie_id=self.categorie.pk, niveau=0).pk, cat.pk
        )

    def test_categorie_plus_niveau_bat_tout(self):
        _regle(pourcentage=Decimal("2"))
        _regle(
            nom="Catégorie seule", categorie=self.categorie, pourcentage=Decimal("8")
        )
        complete = _regle(
            nom="Catégorie + niveau",
            categorie=self.categorie,
            niveau_vendeur=2,
            pourcentage=Decimal("5"),
        )
        self.assertEqual(
            resoudre_regle(categorie_id=self.categorie.pk, niveau=2).pk, complete.pk
        )

    def test_niveau_seul_bat_le_global(self):
        _regle(pourcentage=Decimal("2"))
        niv = _regle(nom="Niveau seul", niveau_vendeur=1, pourcentage=Decimal("3"))
        self.assertEqual(
            resoudre_regle(categorie_id=self.categorie.pk, niveau=1).pk, niv.pk
        )

    def test_regle_desactivee_ignoree(self):
        active = _regle(pourcentage=Decimal("2"))
        _regle(
            nom="Ancienne spécifique",
            categorie=self.categorie,
            pourcentage=Decimal("9"),
            is_active=False,
        )
        self.assertEqual(
            resoudre_regle(categorie_id=self.categorie.pk, niveau=0).pk, active.pk
        )

    def test_doublon_la_plus_recente_gagne(self):
        _regle(
            nom="Ancienne", categorie=self.categorie, pourcentage=Decimal("9")
        )
        recente = _regle(
            nom="Récente", categorie=self.categorie, pourcentage=Decimal("7")
        )
        self.assertEqual(
            resoudre_regle(categorie_id=self.categorie.pk, niveau=0).pk, recente.pk
        )


class CalculCommissionTests(TestCase):
    """Calcul ligne par ligne, frais de livraison exclus, bornes."""

    def setUp(self):
        self.vendeur = creer_compte("vendeur_calc", role="vendeur")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(self.boutique, prix="200000.00")
        self.acheteur = creer_compte("acheteur_calc")
        # 2 × 200 000 = 400 000 (frais de livraison : 0 sans zone)
        self.commande = creer_commande_payee(self.acheteur, self.produit, quantite=2)

    def test_aucune_regle_commission_nulle(self):
        resultat = calculer_commission_commande(self.commande, self.vendeur)
        self.assertEqual(resultat["montant_brut"], Decimal("400000.00"))
        self.assertEqual(resultat["commission_montant"], Decimal("0.00"))
        self.assertEqual(resultat["montant_net"], Decimal("400000.00"))
        self.assertEqual(resultat["detail"][0]["regle_nom"], None)

    def test_pourcentage_simple(self):
        _regle(pourcentage=Decimal("8"))
        resultat = calculer_commission_commande(self.commande, self.vendeur)
        self.assertEqual(resultat["commission_montant"], Decimal("32000.00"))
        self.assertEqual(resultat["montant_net"], Decimal("368000.00"))

    def test_montant_fixe_par_ligne(self):
        _regle(pourcentage=Decimal("0"), montant_fixe=Decimal("500"))
        resultat = calculer_commission_commande(self.commande, self.vendeur)
        # UNE ligne (2 × même produit) → un seul montant fixe.
        self.assertEqual(resultat["commission_montant"], Decimal("500.00"))

    def test_lignes_de_categories_differentes(self):
        textile, _ = Category.objects.get_or_create(
            name="Textile & Mode", defaults={"slug": "textile-mode"}
        )
        produit2 = creer_produit_publie(
            self.boutique, titre="Bazin riche fin", prix="50000.00"
        )
        produit2.category = textile
        produit2.save(update_fields=["category"])
        from apps.core.aides_tests import (
            ADRESSE_TEST,
            TELEPHONE_TEST,
            ajouter_article,
        )
        from apps.orders.services import passer_commande

        # Une commande à DEUX lignes de catégories différentes (le panier
        # du setUp a déjà été vidé par passer_commande).
        ajouter_article(self.acheteur, self.produit, 1)
        ajouter_article(self.acheteur, produit2, 1)
        commande2 = passer_commande(
            self.acheteur, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST
        )
        _regle(nom="Bétail 8%", categorie=self.produit.category, pourcentage=Decimal("8"))
        _regle(nom="Textile 5%", categorie=textile, pourcentage=Decimal("5"))
        _regle(nom="Global 2%", pourcentage=Decimal("2"))
        resultat = calculer_commission_commande(commande2, self.vendeur)
        # 200 000 × 8 % = 16 000 ; 50 000 × 5 % = 2 500 → 18 500.
        self.assertEqual(resultat["commission_montant"], Decimal("18500.00"))
        self.assertEqual(len(resultat["detail"]), 2)
        self.assertEqual(resultat["detail"][0]["regle_nom"], "Bétail 8%")
        self.assertEqual(resultat["detail"][1]["regle_nom"], "Textile 5%")

    def test_niveau_vendeur_filtre(self):
        # Règle réservée au niveau 2 : un vendeur sans vérification
        # retombe sur la règle globale, JAMAIS sur celle du niveau 2.
        _regle(nom="Global 2%", pourcentage=Decimal("2"))
        _regle(
            nom="Niveau 2 — 5 %", niveau_vendeur=2, pourcentage=Decimal("5")
        )
        resultat = calculer_commission_commande(self.commande, self.vendeur)
        self.assertEqual(resultat["commission_montant"], Decimal("8000.00"))
        self.vendeur.is_phone_verified = True
        self.vendeur.save(update_fields=["is_phone_verified"])
        resultat = calculer_commission_commande(self.commande, self.vendeur)
        self.assertEqual(resultat["commission_montant"], Decimal("8000.00"))

    def test_plafond_borne_la_commande(self):
        _regle(
            nom="Chère mais plafonnée",
            pourcentage=Decimal("50"),
            plafond=Decimal("10000"),
        )
        resultat = calculer_commission_commande(self.commande, self.vendeur)
        # 400 000 × 50 % = 200 000 → plafonné à 10 000.
        self.assertEqual(resultat["commission_montant"], Decimal("10000.00"))

    def test_minimum_releve_la_commission(self):
        _regle(
            nom="Douce mais minimum",
            pourcentage=Decimal("1"),
            minimum=Decimal("15000"),
        )
        resultat = calculer_commission_commande(self.commande, self.vendeur)
        # 400 000 × 1 % = 4 000 → relevé à 15 000.
        self.assertEqual(resultat["commission_montant"], Decimal("15000.00"))
        self.assertEqual(resultat["montant_net"], Decimal("385000.00"))


class IntegrationReversementTests(TestCase):
    """La commission s'écrit au SEUL moment du reversement (RG-01/06)."""

    def setUp(self):
        self.vendeur = creer_compte("vendeur_baol", role="vendeur")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(self.boutique, prix="200000.00")
        self.acheteur = creer_compte("acheteur_thies")
        self.commande = creer_commande_payee(self.acheteur, self.produit, quantite=2)

    def _livrer_et_reverser(self):
        livraison = expedier(self.vendeur, self.commande.reference)
        code = regenerer_otp_acheteur(self.acheteur, self.commande.reference)
        livrer_avec_otp(self.vendeur, self.commande.reference, code)
        confirmer_inspection(self.acheteur, self.commande.reference)
        return livraison

    def test_sans_regle_compat_ancien_comportement(self):
        livraison = self._livrer_et_reverser()
        reversement = livraison.reversement
        self.assertEqual(reversement.montant, Decimal("400000.00"))
        self.assertEqual(reversement.montant_brut, Decimal("400000.00"))
        self.assertEqual(reversement.commission_montant, Decimal("0.00"))
        self.assertEqual(reversement.montant_net, Decimal("400000.00"))
        self.assertFalse(reversement.commission_appliquee)
        self.assertEqual(reversement.statut, Reversement.Statut.CONFIRME)

    def test_commission_ecrite_une_fois_et_journaisee(self):
        _regle(pourcentage=Decimal("8"))
        livraison = self._livrer_et_reverser()
        reversement = livraison.reversement
        self.assertEqual(reversement.montant, Decimal("400000.00"))  # RG-01 inchangé
        self.assertEqual(reversement.montant_brut, Decimal("400000.00"))
        self.assertEqual(reversement.commission_montant, Decimal("32000.00"))
        self.assertEqual(reversement.montant_net, Decimal("368000.00"))
        self.assertTrue(reversement.commission_appliquee)
        # Détail figé (RG-03) : la ligne porte la règle et son taux.
        self.assertEqual(len(reversement.commission_detail), 1)
        self.assertEqual(reversement.commission_detail[0]["regle_nom"], "Règle de test")
        self.assertEqual(reversement.commission_detail[0]["pourcentage"], "8.00")
        # Journaux (RG-06) : demande ET confirmation portent la séparation
        # plateforme / vendeur.
        demande = EvenementReversement.objects.get(
            reversement=reversement, type=EvenementReversement.Type.DEMANDE
        )
        self.assertEqual(demande.detail["commission"], "32000.00")
        self.assertEqual(demande.detail["net"], "368000.00")
        confirmation = EvenementReversement.objects.get(
            reversement=reversement, type=EvenementReversement.Type.CONFIRMATION
        )
        self.assertEqual(confirmation.detail["commission"], "32000.00")
        # Idempotence : rejouer l'inspection ne RETAUCHE pas la commission.
        confirmer_inspection(self.acheteur, self.commande.reference)
        reversement.refresh_from_db()
        self.assertEqual(reversement.commission_montant, Decimal("32000.00"))
        self.assertEqual(
            Reversement.objects.count(), 1
        )

    def test_regle_desactivee_apres_ecriture_ne_change_pas_le_passe(self):
        regle = _regle(pourcentage=Decimal("8"))
        livraison = self._livrer_et_reverser()
        reversement = livraison.reversement
        self.assertEqual(reversement.commission_montant, Decimal("32000.00"))
        # L'admin désactive la règle : les reversements DÉJÀ écrits restent
        # figés (RG-03/06) — seuls les futurs changent.
        regle.is_active = False
        regle.save(update_fields=["is_active"])
        reversement.refresh_from_db()
        self.assertEqual(reversement.commission_montant, Decimal("32000.00"))


class EndpointsAdminTests(APITestCase):
    """Console admin : règles + revenus (RG-10 : accès réservé)."""

    def setUp(self):
        self.admin = creer_compte("admin_com", role="admin")
        self.acheteur = creer_compte("acheteur_com")
        self.url = "/api/v1/admin/commissions/"

    def test_acces_reserve_aux_admins(self):
        self.client.force_authenticate(self.acheteur)
        self.assertEqual(self.client.get(self.url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.post(self.url, {"nom": "X"}, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(self.url + "revenus/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_anonyme_refuse(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_creation_liste_et_validation(self):
        self.client.force_authenticate(self.admin)
        reponse = self.client.post(
            self.url,
            {"nom": "Standard marketplace", "pourcentage": "8"},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data["pourcentage"], "8.00")
        liste = self.client.get(self.url)
        self.assertEqual(len(liste.data), 1)
        self.assertEqual(liste.data[0]["nom"], "Standard marketplace")
        # Pourcentage hors bornes → 400 (validation full_clean).
        self.assertEqual(
            self.client.post(
                self.url,
                {"nom": "Abuse", "pourcentage": "150"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        # Catégorie inconnue → 400.
        self.assertEqual(
            self.client.post(
                self.url,
                {"nom": "Fantôme", "categorie_id": 99999},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_bascule_etat_regles(self):
        self.client.force_authenticate(self.admin)
        regle = _regle(pourcentage=Decimal("8"))
        reponse = self.client.post(
            f"{self.url}{regle.pk}/etat/", {"is_active": False}, format="json"
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(reponse.data["is_active"])
        regle.refresh_from_db()
        self.assertFalse(regle.is_active)

    def test_revenus_apres_reversement_confirme(self):
        vendeur = creer_compte("vendeur_rev", role="vendeur")
        boutique = creer_boutique_verifiee(vendeur)
        produit = creer_produit_publie(boutique, prix="200000.00")
        commande = creer_commande_payee(self.acheteur, produit, quantite=2)
        _regle(pourcentage=Decimal("8"))
        livraison = expedier(vendeur, commande.reference)
        code = regenerer_otp_acheteur(self.acheteur, commande.reference)
        livrer_avec_otp(vendeur, commande.reference, code)
        confirmer_inspection(self.acheteur, commande.reference)

        self.client.force_authenticate(self.admin)
        reponse = self.client.get(self.url + "revenus/")
        self.assertEqual(reponse.status_code, 200)
        totaux = reponse.data["totaux"]
        self.assertEqual(totaux["nombre"], 1)
        self.assertEqual(totaux["gmv"], 400000.0)
        self.assertEqual(totaux["commission"], 32000.0)
        self.assertEqual(totaux["net"], 368000.0)
        self.assertEqual(len(reponse.data["par_mois"]), 1)
        self.assertEqual(reponse.data["par_mois"][0]["commission"], 32000.0)
