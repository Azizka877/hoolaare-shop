# -*- coding: utf-8 -*-
"""Tests de l'API de gestion des variantes (vendeur propriétaire).

Lancement : python manage.py test apps.catalog.test_variantes
             --settings=config.settings.test
"""

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.core.aides_tests import (
    creer_boutique_verifiee,
    creer_compte,
    creer_produit_publie,
)

from .models import ProductVariante


class GestionVariantesTests(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self.vendeur = creer_compte("modou", role="vendeur")
        self.intrus = creer_compte("cheikh", role="vendeur", phone="+221770000060")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(self.boutique, titre="Bazin brodé")
        self.url = reverse("produit-variantes", args=[self.produit.pk])

    def _donnees(self, **surcharge):
        corps = {"nom": "Taille M", "stock": 5}
        corps.update(surcharge)
        return corps

    def test_vendeur_cree_une_variante(self):
        self.client.force_authenticate(self.vendeur)
        reponse = self.client.post(
            self.url,
            self._donnees(
                stock=3,
                attributs={"taille": "M"},
                prix="12000.00",
            ),
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data["nom"], "Taille M")
        self.assertEqual(reponse.data["stock"], 3)
        self.assertEqual(reponse.data["prix"], "12000.00")

    def test_intrus_refuse(self):
        self.client.force_authenticate(self.intrus)
        reponse = self.client.post(self.url, self._donnees(), format="json")
        self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(ProductVariante.objects.count(), 0)

    def test_acheteur_refuse(self):
        acheteur = creer_compte("awa", phone="+221770000061")
        self.client.force_authenticate(acheteur)
        reponse = self.client.post(self.url, self._donnees(), format="json")
        self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)

    def test_nom_duplique_refuse(self):
        ProductVariante.objects.create(product=self.produit, nom="Taille M", stock=1)
        self.client.force_authenticate(self.vendeur)
        reponse = self.client.post(self.url, self._donnees(), format="json")
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("déjà", reponse.data["detail"])

    def test_patch_modifie_stock_et_prix(self):
        variante = ProductVariante.objects.create(
            product=self.produit, nom="Taille M", stock=5
        )
        self.client.force_authenticate(self.vendeur)
        reponse = self.client.patch(
            reverse("variante-detail", args=[variante.pk]),
            {"stock": 12, "prix": "11000.00"},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        variante.refresh_from_db()
        self.assertEqual(variante.stock, 12)
        self.assertEqual(str(variante.prix), "11000.00")

    def test_delete_desactive_sans_supprimer(self):
        """R-4 : jamais de suppression dure — la trace RG-03 reste."""
        variante = ProductVariante.objects.create(
            product=self.produit, nom="Taille M", stock=5
        )
        self.client.force_authenticate(self.vendeur)
        reponse = self.client.delete(
            reverse("variante-detail", args=[variante.pk])
        )
        self.assertEqual(reponse.status_code, status.HTTP_204_NO_CONTENT)
        variante.refresh_from_db()
        self.assertFalse(variante.is_active)
        self.assertTrue(ProductVariante.objects.filter(pk=variante.pk).exists())

    def test_catalogue_ne_montre_que_les_actives(self):
        """R-3 : la désactivation retire la déclinaison du public, la
        fiche continue de vivre sans elle."""
        ProductVariante.objects.create(product=self.produit, nom="Taille M", stock=5)
        ProductVariante.objects.create(
            product=self.produit, nom="Taille XL", stock=5, is_active=False
        )
        reponse = self.client.get(
            "/api/v1/catalog/products/%s/" % self.produit.pk
        )
        self.assertEqual(reponse.status_code, 200)
        noms = [v["nom"] for v in reponse.data["variantes"]]
        self.assertEqual(noms, ["Taille M"])

    def test_produit_sans_variante_liste_vide(self):
        """Rétro-compat : la fiche sans déclinaison répond comme avant."""
        reponse = self.client.get(
            "/api/v1/catalog/products/%s/" % self.produit.pk
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.data["variantes"], [])


class SlugsUniquesTests(APITestCase):
    """SEO (feuille de route Niveau 2) : deux fiches peuvent partager un
    titre, jamais une URL — slug_produit_unique dédoublonne."""

    def setUp(self):
        from apps.core.aides_tests import creer_boutique_verifiee, creer_compte

        vendeur = creer_compte("modou", role="vendeur")
        self.boutique = creer_boutique_verifiee(vendeur)

    def test_deux_titres_identiques_deux_slugs(self):
        from apps.core.aides_tests import creer_produit_publie
        from .models import Product

        premier = creer_produit_publie(self.boutique, titre="Bazin riche")
        second = creer_produit_publie(self.boutique, titre="Bazin riche")
        self.assertEqual(premier.slug, "bazin-riche")
        self.assertEqual(second.slug, "bazin-riche-2")
        # L'unicité est aussi garantie par la base.
        from django.db import IntegrityError, transaction

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Product.objects.create(
                    store=self.boutique,
                    category=premier.category,
                    title="Encore un bazin",
                    price=premier.price,
                    slug="bazin-riche",  # collision volontaire
                )
