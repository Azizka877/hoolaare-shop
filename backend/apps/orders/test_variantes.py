# -*- coding: utf-8 -*-
"""Tests des variantes côté panier et commande (feuille de route
Niveau 2, item 2).

Lancement : python manage.py test apps.orders.test_variantes
             --settings=config.settings.test

  R-1  le stock de la VARIANTE fait foi dès qu'il y en a une ;
  R-2  prix : celui de la variante s'il existe, sinon prix effectif
       de la fiche (promo comprise) ;
  RG-03 l'instantané de ligne fige le nom de la déclinaison ;
  retro-compat : un produit SANS variante se comporte exactement
       comme avant (les 160 tests existants le prouvent déjà).
"""

from decimal import Decimal

from django.apps import apps
from django.test import TestCase
from rest_framework.test import APIClient

from apps.core.aides_tests import (
    ADRESSE_TEST,
    TELEPHONE_TEST,
    ajouter_article,
    creer_boutique_verifiee,
    creer_compte,
    creer_produit_publie,
    passer_commande,
)

from apps.catalog.models import ProductVariante

Notification = apps.get_model("notifications", "Notification")


def _variante(produit, nom, stock=5, prix=None):
    return ProductVariante.objects.create(
        product=produit, nom=nom, stock=stock, prix=prix
    )


class PanierVarianteTests(TestCase):
    def setUp(self):
        self.acheteur = creer_compte("awa", phone="+221770000040")
        self.vendeur = creer_compte("modou", role="vendeur", phone="+221770000041")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        # Fiche avec variantes : stock fiche 10 (ne doit PLUS faire foi).
        self.produit = creer_produit_publie(
            self.boutique, titre="Bazin brodé", prix="10000.00", stock=10
        )
        self.taille_m = _variante(self.produit, "Taille M", stock=2)
        self.taille_l = _variante(self.produit, "Taille L", stock=4)

    def test_deux_variantes_deux_lignes(self):
        ajouter_article(self.acheteur, self.produit, 1, variante=self.taille_m)
        ajouter_article(self.acheteur, self.produit, 2, variante=self.taille_l)
        from apps.orders.services import obtenir_panier
        panier = obtenir_panier(self.acheteur)
        self.assertEqual(panier.articles.count(), 2)

    def test_meme_variante_cumule(self):
        ajouter_article(self.acheteur, self.produit, 1, variante=self.taille_m)
        ajouter_article(self.acheteur, self.produit, 1, variante=self.taille_m)
        from apps.orders.services import obtenir_panier
        panier = obtenir_panier(self.acheteur)
        self.assertEqual(panier.articles.count(), 1)
        self.assertEqual(panier.articles.get().quantite, 2)

    def test_stock_de_la_variante_fait_foi(self):
        """R-1 : la fiche a 10 en stock, la taille M seulement 2 —
        c'est ELLE qui limite (le stock fiche ne doit pas autoriser)."""
        with self.assertRaises(Exception) as capture:
            ajouter_article(
                self.acheteur, self.produit, 3, variante=self.taille_m
            )
        self.assertIn("Stock insuffisant", str(capture.exception))

    def test_variante_d_un_autre_produit_refusee(self):
        autre = creer_produit_publie(
            self.boutique, titre="Boubou simple", prix="5000.00"
        )
        importante = _variante(autre, "Taille M", stock=9)
        with self.assertRaises(Exception) as capture:
            ajouter_article(
                self.acheteur, self.produit, 1, variante=importante
            )
        self.assertIn("n'appartient pas", str(capture.exception))

    def test_variante_desactivee_refusee(self):
        self.taille_m.is_active = False
        self.taille_m.save(update_fields=["is_active"])
        with self.assertRaises(Exception) as capture:
            ajouter_article(
                self.acheteur, self.produit, 1, variante=self.taille_m
            )
        self.assertIn("n'est plus disponible", str(capture.exception))

    def test_panier_api_expose_la_variante(self):
        client = APIClient()
        client.force_authenticate(self.acheteur)
        reponse = client.post(
            "/api/v1/orders/panier/articles/",
            {
                "produit_id": self.produit.pk,
                "variante": self.taille_m.pk,
                "quantite": 2,
            },
            format="json",
        )
        self.assertEqual(reponse.status_code, 201)
        article = reponse.data["articles"][-1]
        self.assertEqual(article["variante_nom"], "Taille M")
        self.assertEqual(article["stock_disponible"], 2)  # R-1
        self.assertEqual(article["prix_unitaire"], Decimal("10000.00"))

    def test_variante_inconnue_404(self):
        client = APIClient()
        client.force_authenticate(self.acheteur)
        reponse = client.post(
            "/api/v1/orders/panier/articles/",
            {"produit_id": self.produit.pk, "variante": 999999},
            format="json",
        )
        self.assertEqual(reponse.status_code, 404)


class CommandeVarianteTests(TestCase):
    def setUp(self):
        self.acheteur = creer_compte("awa", phone="+221770000050")
        self.vendeur = creer_compte("modou", role="vendeur", phone="+221770000051")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(
            self.boutique, titre="Bazin brodé", prix="10000.00", stock=10
        )

    def test_ligne_fige_le_nom_de_la_variante(self):
        """RG-03 : même si la déclinaison est renommée après la
        commande, la trace reste exacte."""
        taille_m = _variante(self.produit, "Taille M", stock=5)
        ajouter_article(self.acheteur, self.produit, 2, variante=taille_m)
        commande = passer_commande(
            self.acheteur, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST
        )
        ligne = commande.lignes.get()
        self.assertEqual(ligne.variante_nom, "Taille M")
        self.assertEqual(ligne.variante_id, taille_m.pk)

        taille_m.nom = "Taille 38"
        taille_m.save(update_fields=["nom"])
        ligne.refresh_from_db()
        self.assertEqual(ligne.variante_nom, "Taille M")  # figé (RG-03)

    def test_stock_decremente_sur_la_variante_pas_la_fiche(self):
        """R-1 : la réservation tape la déclinaison — la fiche garde
        son stock (elle n'est plus la source quand il y a variantes)."""
        taille_m = _variante(self.produit, "Taille M", stock=3)
        ajouter_article(self.acheteur, self.produit, 2, variante=taille_m)
        passer_commande(self.acheteur, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST)
        taille_m.refresh_from_db()
        self.produit.refresh_from_db()
        self.assertEqual(taille_m.stock, 1)
        self.assertEqual(self.produit.stock, 10)  # inchangé

    def test_prix_specifique_de_la_variante(self):
        """R-2 : la taille XL coûte plus cher, la fiche moins."""
        _variante(self.produit, "Taille XL", stock=5, prix=Decimal("15000.00"))
        from django.urls import reverse

        client = APIClient()
        client.force_authenticate(self.acheteur)
        reponse = client.get(
            "/api/v1/catalog/products/%s/" % self.produit.pk
        )
        xl = [
            v
            for v in reponse.data["variantes"]
            if v["nom"] == "Taille XL"
        ][0]
        self.assertEqual(xl["prix"], "15000.00")

        ajouter_article(
            self.acheteur, self.produit, 1,
            variante=ProductVariante.objects.get(nom="Taille XL"),
        )
        commande = passer_commande(
            self.acheteur, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST
        )
        self.assertEqual(commande.total, Decimal("15000.00"))

    def test_rupture_variante_previent_le_vendeur(self):
        """L'alerte rupture nomme la DÉCLINAISON épuisée — le dernier
        « Taille M » parti n'épuise pas la fiche entière."""
        taille_m = _variante(self.produit, "Taille M", stock=1)
        ajouter_article(self.acheteur, self.produit, 1, variante=taille_m)
        passer_commande(self.acheteur, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST)
        notification = Notification.objects.filter(
            user=self.vendeur, type_notification="rupture_stock"
        ).latest("cree_le")
        self.assertIn("Taille M", notification.corps)

    def test_commande_mixte_variante_et_produit_simple(self):
        """Un panier qui mélange une fiche à variantes et une fiche
        sans variante : chaque ligne décrémente SA source."""
        taille_m = _variante(self.produit, "Taille M", stock=2)
        simple = creer_produit_publie(
            self.boutique, titre="Boubou simple", prix="5000.00", stock=7
        )
        ajouter_article(self.acheteur, self.produit, 2, variante=taille_m)
        ajouter_article(self.acheteur, simple, 3)
        commande = passer_commande(
            self.acheteur, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST
        )
        self.assertEqual(commande.total, Decimal("35000.00"))  # 2×10 000 + 3×5 000
        taille_m.refresh_from_db()
        simple.refresh_from_db()
        self.assertEqual(taille_m.stock, 0)
        self.assertEqual(simple.stock, 4)
