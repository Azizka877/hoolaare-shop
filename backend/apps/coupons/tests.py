# -*- coding: utf-8 -*-
"""Tests des coupons (feuille de route Niveau 2, item 1).

Lancement : python manage.py test apps.coupons
             --settings=config.settings.test

Couvre C-1 à C-5 : unicité/normalisation du code, bornes de remise,
expiration, limites globales et par utilisateur, plafond FCFA,
application DANS les lignes (total = somme des lignes), revalidation
au moment T, ventes flash (prix barré).
"""

from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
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

from .models import Coupon, UtilisationCoupon
from .services import valider_coupon


def _lignes_depuis_panier(utilisateur):
    """Les lignes candidates, comme les construit passer_commande."""
    from apps.catalog.services import prix_effectif
    from apps.orders.models import OrderItem
    from apps.orders.services import obtenir_panier

    panier = obtenir_panier(utilisateur)
    return [
        OrderItem(
            product=a.product,
            prix_unitaire=prix_effectif(a.product),
            quantite=a.quantite,
        )
        for a in panier.articles.select_related("product", "product__store")
    ]


class ReglesCouponTests(TestCase):
    """C-1 à C-4 : les règles du modèle et du service."""

    def setUp(self):
        self.vendeur = creer_compte("modou", role="vendeur")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.acheteur = creer_compte("awa", phone="+221770000010")
        self.produit = creer_produit_publie(
            self.boutique, titre="Bazin riche", prix="10000.00", stock=10
        )
        ajouter_article(self.acheteur, self.produit, 2)  # sous-total 20 000

    def _coupon(self, **surcharge):
        parametres = dict(
            boutique=self.boutique,
            code="PROMO10",
            remise_percent=10,
            expire_le=timezone.now() + timedelta(days=7),
        )
        parametres.update(surcharge)
        return Coupon.objects.create(**parametres)

    def test_code_normalise_en_majuscules(self):
        coupon = self._coupon(code="  promo 10 ")
        self.assertEqual(coupon.code, "PROMO10")  # C-1

    def test_remise_calculee(self):
        coupon = self._coupon()
        remise = valider_coupon(self.acheteur, coupon, _lignes_depuis_panier(self.acheteur))
        self.assertEqual(remise, Decimal("2000.00"))  # 10 % de 20 000

    def test_plafond_cappe_la_remise(self):
        coupon = self._coupon(remise_percent=50, plafond_fcfa=Decimal("5000"))
        remise = valider_coupon(self.acheteur, coupon, _lignes_depuis_panier(self.acheteur))
        self.assertEqual(remise, Decimal("5000.00"))  # plafonné

    def test_expire_refuse(self):
        coupon = self._coupon(expire_le=timezone.now() - timedelta(minutes=1))
        with self.assertRaises(Exception) as capture:
            valider_coupon(self.acheteur, coupon, _lignes_depuis_panier(self.acheteur))
        self.assertIn("expiré", str(capture.exception))

    def test_desactive_refuse(self):
        coupon = self._coupon(is_active=False)
        with self.assertRaises(Exception) as capture:
            valider_coupon(self.acheteur, coupon, _lignes_depuis_panier(self.acheteur))
        self.assertIn("actif", str(capture.exception))

    def test_limite_par_utilisateur(self):
        coupon = self._coupon(limite_par_utilisateur=1)
        from apps.orders.models import Order

        commande = Order.objects.create(
            buyer=self.acheteur,
            adresse=ADRESSE_TEST,
            telephone=TELEPHONE_TEST,
            total=Decimal("0"),
        )
        UtilisationCoupon.objects.create(
            coupon=coupon, utilisateur=self.acheteur, commande=commande
        )
        with self.assertRaises(Exception) as capture:
            valider_coupon(self.acheteur, coupon, _lignes_depuis_panier(self.acheteur))
        self.assertIn("déjà utilisé", str(capture.exception))

    def test_code_global_sans_boutique(self):
        coupon = self._coupon(boutique=None)
        remise = valider_coupon(
            self.acheteur, coupon, _lignes_depuis_panier(self.acheteur)
        )
        self.assertEqual(remise, Decimal("2000.00"))

    def test_code_autre_boutique_refuse(self):
        autre_vendeur = creer_compte("cheikh", role="vendeur", phone="+221770000020")
        autre_boutique = creer_boutique_verifiee(autre_vendeur, name="Chez Cheikh")
        coupon = self._coupon(boutique=autre_boutique)
        with self.assertRaises(Exception) as capture:
            valider_coupon(self.acheteur, coupon, _lignes_depuis_panier(self.acheteur))
        self.assertIn("ne s'applique qu'à la boutique", str(capture.exception))


class CouponViaCommandeTests(APITestCase):
    """L'intégration complète : POST /commandes/ avec code_coupon."""

    def setUp(self):
        self.client = APIClient()
        self.vendeur = creer_compte("modou", role="vendeur")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.acheteur = creer_compte("awa", phone="+221770000011")
        self.produit = creer_produit_publie(
            self.boutique, titre="Bazin riche", prix="10000.00", stock=10
        )
        self.coupon = Coupon.objects.create(
            boutique=self.boutique,
            code="DARAL20",
            remise_percent=20,
            expire_le=timezone.now() + timedelta(days=7),
        )
        ajouter_article(self.acheteur, self.produit, 2)  # 20 000

    def _commander(self, code=""):
        self.client.force_authenticate(self.acheteur)
        return self.client.post(
            reverse("commandes"),
            {
                "adresse": ADRESSE_TEST,
                "telephone": TELEPHONE_TEST,
                "code_coupon": code,
            },
            format="json",
        )

    def test_commande_avec_coupon_reduit_le_total(self):
        """C-5 : la remise vit dans les lignes — total = somme des
        lignes, et l'invariant est respecté à la FCFA près."""
        reponse = self._commander("daral20")  # minuscules : même code (C-1)
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data["coupon_code"], "DARAL20")
        self.assertEqual(reponse.data["remise"], "4000.00")  # 20 % de 20 000
        self.assertEqual(reponse.data["total"], "16000.00")
        # L'INVARIANT : le total est bien la somme des lignes.
        somme = sum(
            Decimal(ligne["prix_unitaire"]) * ligne["quantite"]
            for ligne in reponse.data["lignes"]
        )
        self.assertEqual(somme, Decimal("16000.00"))

    def test_lignes_reduites_pas_le_prix_catalogue(self):
        """RG-03 : l'instantané porte le prix payé (réduit), jamais le
        prix catalogue — les reversements suivent le réel."""
        reponse = self._commander("DARAL20")
        ligne = reponse.data["lignes"][0]
        self.assertEqual(ligne["prix_unitaire"], "8000.00")  # 10 000 - 20 %

    def test_utilisation_tracee_une_fois(self):
        self._commander("DARAL20")
        self.coupon.refresh_from_db()
        self.assertEqual(self.coupon.nb_utilisations, 1)
        self.assertEqual(UtilisationCoupon.objects.count(), 1)

    def test_code_inconnu_commande_refusee(self):
        reponse = self._commander("INEXISTANT")
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("n'existe pas", reponse.data["detail"])

    def test_sans_code_comportement_inchange(self):
        reponse = self._commander("")
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data["total"], "20000.00")
        self.assertIsNone(reponse.data["coupon_code"])

    def test_limite_globale_atteinte_refusee(self):
        self.coupon.limite_globale = 1
        self.coupon.save(update_fields=["limite_globale"])
        premiere = self._commander("DARAL20")
        self.assertEqual(premiere.status_code, status.HTTP_201_CREATED)
        # Nouvelle commande avec le même code : limite atteinte.
        ajouter_article(self.acheteur, self.produit, 1)
        deuxieme = self._commander("DARAL20")
        self.assertEqual(deuxieme.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("limite", deuxieme.data["detail"])


class VerifierCouponApiTests(APITestCase):
    """POST /coupons/verifier/ — l'aperçu pour l'acheteur."""

    def setUp(self):
        self.client = APIClient()
        self.vendeur = creer_compte("modou", role="vendeur")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.acheteur = creer_compte("awa", phone="+221770000012")
        self.produit = creer_produit_publie(
            self.boutique, titre="Bazin riche", prix="10000.00", stock=10
        )
        self.coupon = Coupon.objects.create(
            boutique=self.boutique,
            code="BIENVENUE",
            remise_percent=15,
            expire_le=timezone.now() + timedelta(days=30),
        )
        self.url = reverse("verifier-coupon")

    def test_apercu_de_la_remise(self):
        ajouter_article(self.acheteur, self.produit, 3)  # 30 000
        self.client.force_authenticate(self.acheteur)
        reponse = self.client.post(self.url, {"code": "bienvenue"}, format="json")
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data["remise"], "4500.00")
        self.assertEqual(reponse.data["total_apres"], "25500.00")
        self.assertEqual(reponse.data["boutique"], self.boutique.name)

    def test_code_inconnu_404_generique(self):
        self.client.force_authenticate(self.acheteur)
        reponse = self.client.post(self.url, {"code": "RIEN"}, format="json")
        self.assertEqual(reponse.status_code, status.HTTP_404_NOT_FOUND)

    def test_visiteur_refuse(self):
        reponse = self.client.post(self.url, {"code": "BIENVENUE"}, format="json")
        self.assertEqual(reponse.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_expire_message_clair(self):
        self.coupon.expire_le = timezone.now() - timedelta(hours=1)
        self.coupon.save(update_fields=["expire_le"])
        ajouter_article(self.acheteur, self.produit, 1)
        self.client.force_authenticate(self.acheteur)
        reponse = self.client.post(self.url, {"code": "BIENVENUE"}, format="json")
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("expiré", reponse.data["detail"])


class GestionCouponsApiTests(APITestCase):
    """GET/POST /coupons/ + désactivation — côté vendeur/admin."""

    def setUp(self):
        self.client = APIClient()
        self.vendeur = creer_compte("modou", role="vendeur")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.admin = creer_compte("admin", role="admin", phone="+221770000030")
        self.url = reverse("coupons")

    def test_vendeur_cree_un_coupon(self):
        self.client.force_authenticate(self.vendeur)
        reponse = self.client.post(
            self.url,
            {
                "code": "solde 30",
                "remise_percent": 30,
                "expire_le": (timezone.now() + timedelta(days=5)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data["code"], "SOLDE30")
        self.assertEqual(reponse.data["boutique_nom"], self.boutique.name)
        # Le vendeur ne choisit PAS la boutique : la sienne est imposée.
        self.assertEqual(Coupon.objects.get().boutique, self.boutique)

    def test_vendeur_liste_ses_coupons(self):
        Coupon.objects.create(
            boutique=self.boutique,
            code="ETE",
            remise_percent=10,
            expire_le=timezone.now() + timedelta(days=3),
        )
        self.client.force_authenticate(self.vendeur)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(len(reponse.data), 1)
        self.assertEqual(reponse.data[0]["code"], "ETE")

    def test_acheteur_ne_cree_pas(self):
        acheteur = creer_compte("awa", phone="+221770000031")
        self.client.force_authenticate(acheteur)
        reponse = self.client.post(
            self.url,
            {
                "code": "PIRATE",
                "remise_percent": 90,
                "expire_le": (timezone.now() + timedelta(days=5)).isoformat(),
            },
            format="json",
        )
        # Un acheteur n'a pas de boutique : refus propre.
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Coupon.objects.count(), 0)

    def test_admin_cree_un_code_global(self):
        self.client.force_authenticate(self.admin)
        reponse = self.client.post(
            self.url,
            {
                "code": "PLATEFORME15",
                "remise_percent": 15,
                "expire_le": (timezone.now() + timedelta(days=30)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(Coupon.objects.get().boutique)  # global

    def test_desactivation_par_le_proprietaire(self):
        coupon = Coupon.objects.create(
            boutique=self.boutique,
            code="VITE",
            remise_percent=5,
            expire_le=timezone.now() + timedelta(days=1),
        )
        self.client.force_authenticate(self.vendeur)
        reponse = self.client.post(
            reverse("desactiver-coupon", args=[coupon.pk])
        )
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        coupon.refresh_from_db()
        self.assertFalse(coupon.is_active)

    def test_desactivation_par_un_autre_refusee(self):
        coupon = Coupon.objects.create(
            boutique=self.boutique,
            code="PRIVE",
            remise_percent=5,
            expire_le=timezone.now() + timedelta(days=1),
        )
        intrus = creer_compte("cheikh", role="vendeur", phone="+221770000032")
        self.client.force_authenticate(intrus)
        reponse = self.client.post(
            reverse("desactiver-coupon", args=[coupon.pk])
        )
        self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)
