# -*- coding: utf-8 -*-
"""Tests du compteur de vues (fonctionnalité n°4 — preuve sociale).

Lancement : python manage.py test apps.catalog.test_vues
             --settings=config.settings.test

  - chaque GET de fiche par un visiteur (connecté ou non) incrémente ;
  - le vendeur propriétaire qui relit SA fiche ne compte pas (sinon
    gonfler sa propre preuve sociale serait gratuit) ;
  - l'incrément est un UPDATE atomique F() — jamais de lecture-écriture.
"""

from django.urls import reverse
from rest_framework.test import APIClient, APITestCase

from apps.core.aides_tests import (
    creer_boutique_verifiee,
    creer_compte,
    creer_produit_publie,
)

from .models import Product


class CompteurVuesTests(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self.vendeur = creer_compte("modou", role="vendeur")
        self.acheteur = creer_compte("awa", phone="+221770000002")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(self.boutique)
        self.url = reverse("produit-detail", args=[self.produit.pk])

    def test_visiteur_compte(self):
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.data["nb_vues"], 1)
        self.client.get(self.url)
        self.produit.refresh_from_db()
        self.assertEqual(self.produit.nb_vues, 2)

    def test_acheteur_connecte_compte(self):
        self.client.force_authenticate(self.acheteur)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.data["nb_vues"], 1)

    def test_proprietaire_ne_compte_pas(self):
        self.client.force_authenticate(self.vendeur)
        for _ in range(3):
            reponse = self.client.get(self.url)
            self.assertEqual(reponse.status_code, 200)
        self.produit.refresh_from_db()
        self.assertEqual(self.produit.nb_vues, 0)

    def test_increment_atomique_sans_course(self):
        """Cinq appels séquentiels valent exactement +5 — l'incrément
        ne relit jamais la ligne (F() en base)."""
        for _ in range(5):
            self.client.get(self.url)
        self.produit.refresh_from_db()
        self.assertEqual(self.produit.nb_vues, 5)
        self.assertEqual(
            Product.objects.get(pk=self.produit.pk).nb_vues, 5
        )

    def test_brouillon_invisible_pas_de_vue_fantome(self):
        from apps.core.aides_tests import creer_produit

        brouillon = creer_produit(
            self.boutique,
            category=self.produit.category,
            title="Brouillon secret",
            price=self.produit.price,
            statut="brouillon",
        )
        reponse = self.client.get(
            reverse("produit-detail", args=[brouillon.pk])
        )
        self.assertEqual(reponse.status_code, 404)
        brouillon.refresh_from_db()
        self.assertEqual(brouillon.nb_vues, 0)


class ProduitsSimilairesTests(APITestCase):
    """Fonctionnalité n°6 — « autres produits de la même catégorie »."""

    def setUp(self):
        from apps.core.aides_tests import creer_produit
        from apps.catalog.models import Category

        self.client = APIClient()
        self.vendeur = creer_compte("modou", role="vendeur")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(self.boutique, titre="Bazin riche")
        self.categorie = self.produit.category
        # Deux produits de la même catégorie, un d'une autre.
        creer_produit(
            self.boutique, category=self.categorie,
            title="Bazin getzner", price=self.produit.price, statut="publie",
        )
        creer_produit(
            self.boutique, category=self.categorie,
            title="Brouillon caché", price=self.produit.price,
            statut="brouillon",
        )
        autre_categorie = Category.objects.create(
            name="Électronique", slug="electronique"
        )
        creer_produit(
            self.boutique, category=autre_categorie,
            title="Écouteurs Bluetooth", price=self.produit.price,
            statut="publie",
        )
        # Une autre boutique, même catégorie : doit passer AVANT le
        # produit hors catégorie de la même boutique.
        self.autre_vendeur = creer_compte("cheikh", role="vendeur", phone="+221770000003")
        self.autre_boutique = creer_boutique_verifiee(self.autre_vendeur, name="Chez Cheikh")
        creer_produit(
            self.autre_boutique, category=self.categorie,
            title="Bazin de Thiès", price=self.produit.price, statut="publie",
        )
        self.url = reverse("produits-similaires", args=[self.produit.pk])

    def test_meme_categorie_d_abord(self):
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        titres = [fiche["title"] for fiche in reponse.data]
        self.assertIn("Bazin de Thiès", titres)
        self.assertIn("Bazin getzner", titres)
        # Pas la fiche courante, pas les brouillons.
        self.assertNotIn("Bazin riche", titres)
        self.assertNotIn("Brouillon caché", titres)

    def test_autre_categorie_en_complement(self):
        """Avec peu de produits, la même boutique complète la liste."""
        reponse = self.client.get(self.url)
        titres = [fiche["title"] for fiche in reponse.data]
        # 2 même catégorie + 1 hors catégorie de la même boutique.
        self.assertEqual(len(titres), 3)
        self.assertIn("Écouteurs Bluetooth", titres)
        # La catégorie passe avant la boutique.
        self.assertLess(
            titres.index("Bazin de Thiès"), titres.index("Écouteurs Bluetooth")
        )

    def test_produit_inconnu_404(self):
        reponse = self.client.get(
            reverse("produits-similaires", args=[999999])
        )
        self.assertEqual(reponse.status_code, 404)

    def test_brouillon_inconnu_404(self):
        from apps.core.aides_tests import creer_produit

        brouillon = creer_produit(
            self.boutique, category=self.categorie,
            title="Brouillon caché", price=self.produit.price,
            statut="brouillon",
        )
        reponse = self.client.get(
            reverse("produits-similaires", args=[brouillon.pk])
        )
        self.assertEqual(reponse.status_code, 404)
