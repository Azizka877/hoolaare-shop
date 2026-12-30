"""Tests du flux panier → commande (RG-01, RG-03, CDC §6).

Ce que ces tests garantissent (le risque métier : jamais de commande
faussée ni de stock incohérent) :
  - seul un produit publié et disponible est commandable ;
  - un vendeur ne commande jamais son propre produit ;
  - le total vient des prix relus en base, les lignes sont des
    INSTANTANÉS (RG-01) : modifier la fiche produit ne change pas une
    commande passée (RG-03) ;
  - le stock est décrémenté à la commande et la réserve est revalidée
    au moment T (pas de survente) ;
  - le panier est vidé exactement une fois la commande créée.

Lancement : python manage.py test apps.orders
"""

from decimal import Decimal

from django.apps import apps
from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.core.aides_tests import (
    ADRESSE_TEST,
    TELEPHONE_TEST,
    creer_boutique_verifiee,
    creer_compte,
    creer_produit_publie,
)
from apps.orders.models import Cart, CartItem, Order
from apps.orders.services import (
    ajouter_article,
    modifier_quantite,
    obtenir_panier,
    passer_commande,
    supprimer_article,
)


class AjoutPanierTests(TestCase):
    def setUp(self):
        self.vendeur = creer_compte("vendeur_daral", role="vendeur")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.acheteur = creer_compte("acheteur_aziz")
        self.produit = creer_produit_publie(self.boutique, stock=10)

    def test_ajout_simple_et_cumul(self):
        article = ajouter_article(self.acheteur, self.produit, 2)
        article = ajouter_article(self.acheteur, self.produit, 3)
        self.assertEqual(article.quantite, 5)  # cumulé sur la même ligne

    def test_produit_brouillon_refuse(self):
        self.produit.statut = "brouillon"
        self.produit.save(update_fields=["statut"])
        with self.assertRaisesMessage(ValidationError, "pas disponible"):
            ajouter_article(self.acheteur, self.produit)

    def test_produit_indisponible_refuse(self):
        self.produit.is_available = False
        self.produit.save(update_fields=["is_available"])
        with self.assertRaises(ValidationError):
            ajouter_article(self.acheteur, self.produit)

    def test_vendeur_ne_commande_pas_son_produit(self):
        with self.assertRaisesMessage(ValidationError, "votre propre produit"):
            ajouter_article(self.vendeur, self.produit)

    def test_quantite_supérieure_au_stock_refusée(self):
        with self.assertRaisesMessage(ValidationError, "Stock insuffisant"):
            ajouter_article(self.acheteur, self.produit, 11)

    def test_quantite_nulle_ou_negative_refusee(self):
        with self.assertRaises(ValidationError):
            ajouter_article(self.acheteur, self.produit, 0)

    def test_modifier_quantite_et_suppression(self):
        article = ajouter_article(self.acheteur, self.produit, 2)
        article = modifier_quantite(self.acheteur, article.pk, 4)
        self.assertEqual(article.quantite, 4)
        supprimer_article(self.acheteur, article.pk)
        self.assertEqual(
            CartItem.objects.filter(cart=obtenir_panier(self.acheteur)).count(), 0
        )

    def test_quantite_modifiée_au_delà_du_stock_refusée(self):
        article = ajouter_article(self.acheteur, self.produit, 2)
        with self.assertRaisesMessage(ValidationError, "Stock insuffisant"):
            modifier_quantite(self.acheteur, article.pk, 99)


class PasserCommandeTests(TestCase):
    def setUp(self):
        self.vendeur = creer_compte("vendeur_daral", role="vendeur")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.acheteur = creer_compte("acheteur_aziz")
        self.produit = creer_produit_publie(
            self.boutique, titre="Mouton Ladoum adulte", prix="200000.00", stock=10
        )

    def _commander(self, quantite=2):
        ajouter_article(self.acheteur, self.produit, quantite)
        return passer_commande(
            self.acheteur, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST
        )

    def test_commande_complete(self):
        commande = self._commander(quantite=3)
        self.assertEqual(
            commande.statut, Order.Statut.EN_ATTENTE_PAIEMENT  # RG-08 : le
            # paiement est un flux distinct, la commande naît en attente.
        )
        self.assertTrue(commande.reference.startswith("HOL-"))
        self.assertEqual(commande.total, Decimal("600000.00"))
        self.assertEqual(commande.lignes.count(), 1)

    def test_instantane_rg01_prix_et_titre_figes(self):
        commande = self._commander(quantite=1)
        ligne = commande.lignes.get()
        # Le vendeur change sa fiche APRÈS la commande…
        self.produit.title = "Mouton Ladoum premium"
        self.produit.price = Decimal("250000.00")
        self.produit.save()
        ligne.refresh_from_db()
        # …la commande conserve ce qui a été vendu (RG-03).
        self.assertEqual(ligne.titre, "Mouton Ladoum adulte")
        self.assertEqual(ligne.prix_unitaire, Decimal("200000.00"))
        self.assertEqual(commande.total, Decimal("200000.00"))

    def test_stock_decrémenté_et_indisponibilité_à_zéro(self):
        self._commander(quantite=3)
        self.produit.refresh_from_db()
        self.assertEqual(self.produit.stock, 7)
        self.assertTrue(self.produit.is_available)

        ajouter_article(self.acheteur, self.produit, 7)
        commande = passer_commande(
            self.acheteur, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST
        )
        self.produit.refresh_from_db()
        self.assertEqual(self.produit.stock, 0)
        self.assertFalse(self.produit.is_available)  # plus de réserve

    def test_rupture_previent_le_vendeur(self):
        """Fonctionnalité n°3 : le dernier exemplaire commandé déclenche
        une notification « rupture_stock » au vendeur (best effort N-2)."""
        Notification = apps.get_model("notifications", "Notification")
        self._commander(quantite=10)  # épuise les 10 exemplaires
        self.produit.refresh_from_db()
        self.assertEqual(self.produit.stock, 0)
        notification = Notification.objects.filter(
            user=self.vendeur, type_notification="rupture_stock"
        )
        self.assertEqual(notification.count(), 1)
        self.assertIn(self.produit.title, notification.get().corps)

    def test_pas_de_notification_rupture_si_stock_restant(self):
        """Une commande qui n'épuise pas le stock n'alerte personne."""
        Notification = apps.get_model("notifications", "Notification")
        self._commander(quantite=3)
        self.produit.refresh_from_db()
        self.assertEqual(self.produit.stock, 7)
        self.assertEqual(
            Notification.objects.filter(
                user=self.vendeur, type_notification="rupture_stock"
            ).count(),
            0,
        )

    def test_rupture_une_seule_notification_par_produit(self):
        """Deux commandes successives n'alertent qu'à la vraie rupture
        (la seconde ne peut pas arriver : stock 0 → survente bloquée ;
        on vérifie donc une commande partielle puis la dernière)."""
        Notification = apps.get_model("notifications", "Notification")
        self._commander(quantite=9)  # il reste 1
        self._commander(quantite=1)  # rupture
        self.assertEqual(
            Notification.objects.filter(
                user=self.vendeur, type_notification="rupture_stock"
            ).count(),
            1,
        )

    def test_panier_vide_apres_commande(self):
        self._commander(quantite=1)
        panier = obtenir_panier(self.acheteur)
        self.assertEqual(panier.articles.count(), 0)

    def test_survente_bloquée_revalidation_au_moment_T(self):
        # La ligne est posée quand le stock est de 10…
        ajouter_article(self.acheteur, self.produit, 8)
        # …puis le vendeur vend ailleurs / réduit sa réserve :
        self.produit.stock = 2
        self.produit.save(update_fields=["stock"])
        with self.assertRaisesMessage(ValidationError, "Stock insuffisant"):
            passer_commande(
                self.acheteur, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST
            )
        # Rien n'a été décrémenté : la transaction a tout annulé.
        self.produit.refresh_from_db()
        self.assertEqual(self.produit.stock, 2)
        self.assertEqual(Order.objects.count(), 0)

    def test_panier_vide_refusé(self):
        with self.assertRaisesMessage(ValidationError, "panier est vide"):
            passer_commande(
                self.acheteur, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST
            )

    def test_deux_produits_deux_lignes_total_exact(self):
        produit2 = creer_produit_publie(
            self.boutique, titre="Chèvre Boueek", prix="85000.00", stock=5
        )
        ajouter_article(self.acheteur, self.produit, 1)
        ajouter_article(self.acheteur, produit2, 2)
        commande = passer_commande(
            self.acheteur, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST
        )
        self.assertEqual(commande.lignes.count(), 2)
        self.assertEqual(commande.total, Decimal("370000.00"))

    def test_un_panier_par_compte(self):
        panier = obtenir_panier(self.acheteur)
        self.assertEqual(Cart.objects.filter(owner=self.acheteur).count(), 1)
        self.assertEqual(panier.owner, self.acheteur)

class VentesFlashTests(TestCase):
    """Prix barré (feuille de route Niveau 2) : le prix effectif est
    prix_promo pendant la promo, price sinon — partout (panier,
    commande, instantané RG-03), revalidé au moment T."""

    def setUp(self):
        self.vendeur = creer_compte("vendeur_flash", role="vendeur")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.acheteur = creer_compte("acheteur_flash")
        self.produit = creer_produit_publie(
            self.boutique, titre="Bazin riche", prix="10000.00", stock=10
        )
        from django.utils import timezone
        from datetime import timedelta

        self.produit.prix_promo = Decimal("7000.00")
        self.produit.fin_promo = timezone.now() + timedelta(days=2)
        self.produit.save(update_fields=["prix_promo", "fin_promo"])

    def test_panier_affiche_le_prix_promo(self):
        from django.test import Client
        from rest_framework.test import APIClient

        ajouter_article(self.acheteur, self.produit, 2)
        client = APIClient()
        client.force_authenticate(self.acheteur)
        reponse = client.get("/api/v1/orders/panier/")
        self.assertEqual(reponse.data["total"], 14000)  # 2 × 7 000
        article = reponse.data["articles"][0]
        self.assertEqual(article["prix_unitaire"], Decimal("7000.00"))
        self.assertEqual(article["prix_barre"], Decimal("10000.00"))

    def test_commande_figge_le_prix_promo(self):
        """RG-03 : l'instantané ligne porte le prix PAYÉ, pas le prix
        catalogue — les reversements suivront le réel."""
        ajouter_article(self.acheteur, self.produit, 2)
        commande = passer_commande(
            self.acheteur, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST
        )
        self.assertEqual(commande.total, Decimal("14000.00"))
        ligne = commande.lignes.get()
        self.assertEqual(ligne.prix_unitaire, Decimal("7000.00"))

    def test_promo_expiree_retombe_sur_le_prix_normal(self):
        from datetime import timedelta

        from django.utils import timezone

        self.produit.fin_promo = timezone.now() - timedelta(minutes=1)
        self.produit.save(update_fields=["fin_promo"])
        ajouter_article(self.acheteur, self.produit, 1)
        commande = passer_commande(
            self.acheteur, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST
        )
        self.assertEqual(commande.total, Decimal("10000.00"))

    def test_promo_et_coupon_cumulent(self):
        """Le coupon se calcule sur le sous-total PROMO (le prix payé),
        pas sur le prix catalogue."""
        from datetime import timedelta

        from django.utils import timezone

        from apps.coupons.models import Coupon

        Coupon.objects.create(
            boutique=self.boutique,
            code="FLASH10",
            remise_percent=10,
            expire_le=timezone.now() + timedelta(days=1),
        )
        ajouter_article(self.acheteur, self.produit, 2)  # 2 × 7 000
        commande = passer_commande(
            self.acheteur,
            adresse=ADRESSE_TEST,
            telephone=TELEPHONE_TEST,
            code_coupon="FLASH10",
        )
        self.assertEqual(commande.remise, Decimal("1400.00"))
        self.assertEqual(commande.total, Decimal("12600.00"))
