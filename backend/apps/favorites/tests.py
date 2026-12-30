"""Lot 40 — favoris et abonnements boutique (extension hors CDC).

Lancement : python manage.py test apps.favorites
"""

from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.core.aides_tests import (
    creer_boutique_verifiee,
    creer_compte,
    creer_produit,
    creer_produit_publie,
)
from apps.favorites.models import Abonnement, Favori
from apps.notifications.models import Notification


class FavorisTests(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self.vendeur = creer_compte("modou", role="vendeur", phone="+221770000001")
        self.acheteur = creer_compte("awa", phone="+221770000002")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(self.boutique)
        self.url = "/api/v1/favorites/products/"

    def test_bascule_ajoute_puis_retire(self):
        """F-4 : deux POST consécutifs = retour à l'état initial."""
        self.client.force_authenticate(self.acheteur)
        reponse = self.client.post(self.url, {"produit": self.produit.pk}, format="json")
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertTrue(reponse.data["favori"])
        self.assertEqual(Favori.objects.filter(utilisateur=self.acheteur).count(), 1)

        reponse = self.client.post(self.url, {"produit": self.produit.pk}, format="json")
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertFalse(reponse.data["favori"])
        self.assertEqual(Favori.objects.filter(utilisateur=self.acheteur).count(), 0)

    def test_contrainte_unique_bdd(self):
        """F-3 : même dans une course parallèle, la base refuse le doublon —
        deux cœurs pour le même produit ne peuvent jamais exister."""
        from django.db import IntegrityError, transaction

        Favori.objects.create(utilisateur=self.acheteur, produit=self.produit)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Favori.objects.create(utilisateur=self.acheteur, produit=self.produit)

    def test_vendeur_ne_mets_pas_son_produit_en_favori(self):
        """F-2 : pas d'auto-admiration."""
        self.client.force_authenticate(self.vendeur)
        reponse = self.client.post(self.url, {"produit": self.produit.pk}, format="json")
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Favori.objects.count(), 0)

    def test_brouillon_invisible_404_generique(self):
        """CDC §14 : un produit non publié ne révèle même pas son existence."""
        brouillon = creer_produit(
            self.boutique,
            category=self.produit.category,
            title="Brouillon secret",
            price=self.produit.price,
            statut="brouillon",
        )
        self.client.force_authenticate(self.acheteur)
        reponse = self.client.post(self.url, {"produit": brouillon.pk}, format="json")
        self.assertEqual(reponse.status_code, status.HTTP_404_NOT_FOUND)

    def test_visiteur_refuse(self):
        reponse = self.client.post(self.url, {"produit": self.produit.pk}, format="json")
        self.assertEqual(reponse.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_liste_personnelle_seulement(self):
        """F-1 : jamais les favoris d'un autre compte."""
        autre = creer_compte("bineta", phone="+221770000003")
        Favori.objects.create(utilisateur=autre, produit=self.produit)
        self.client.force_authenticate(self.acheteur)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data, [])

        self.client.force_authenticate(autre)
        reponse = self.client.get(self.url)
        self.assertEqual(len(reponse.data), 1)
        # Le gabarit du catalogue est complet : prix, stock, boutique…
        self.assertEqual(reponse.data[0]["produit"]["title"], self.produit.title)
        self.assertIn("price", reponse.data[0]["produit"])

    def test_resume_renvoie_les_ids(self):
        Favori.objects.create(utilisateur=self.acheteur, produit=self.produit)
        Abonnement.objects.create(utilisateur=self.acheteur, boutique=self.boutique)
        self.client.force_authenticate(self.acheteur)
        reponse = self.client.get("/api/v1/favorites/resume/")
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data["produits"], [self.produit.pk])
        self.assertEqual(reponse.data["boutiques"], [self.boutique.pk])


class AbonnementsTests(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self.vendeur = creer_compte("cheikh", role="vendeur", phone="+221770000004")
        self.acheteur = creer_compte("leila", phone="+221770000005")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(self.boutique)
        self.url = "/api/v1/favorites/stores/"

    def test_bascule_abonnement(self):
        self.client.force_authenticate(self.acheteur)
        reponse = self.client.post(self.url, {"boutique": self.boutique.pk}, format="json")
        self.assertTrue(reponse.data["abonne"])
        reponse = self.client.post(self.url, {"boutique": self.boutique.pk}, format="json")
        self.assertFalse(reponse.data["abonne"])
        self.assertEqual(Abonnement.objects.count(), 0)

    def test_vendeur_ne_sabonne_pas_a_sa_boutique(self):
        """F-2 : pas d'auto-abonnement (et donc pas d'auto-notification)."""
        self.client.force_authenticate(self.vendeur)
        reponse = self.client.post(self.url, {"boutique": self.boutique.pk}, format="json")
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_boutique_inactive_404(self):
        self.boutique.is_active = False
        self.boutique.save(update_fields=["is_active"])
        self.client.force_authenticate(self.acheteur)
        reponse = self.client.post(self.url, {"boutique": self.boutique.pk}, format="json")
        self.assertEqual(reponse.status_code, status.HTTP_404_NOT_FOUND)

    def test_publication_notifie_les_abonnes(self):
        """Le cœur du suivi : brouillon → publie prévient les abonnés."""
        Abonnement.objects.create(utilisateur=self.acheteur, boutique=self.boutique)
        produit = creer_produit(
            self.boutique,
            category=self.produit.category,
            title="Grand boubou brodé main",
            price=self.produit.price,
            statut="brouillon",
        )
        # Le vendeur publie via l'API (même chemin que le front).
        self.client.force_authenticate(self.vendeur)
        reponse = self.client.patch(
            f"/api/v1/catalog/products/{produit.pk}/",
            {"statut": "publie"},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)

        notification = Notification.objects.filter(user=self.acheteur).latest("cree_le")
        self.assertEqual(notification.type_notification, "nouveau_produit")
        self.assertEqual(notification.url, f"/produit/{produit.pk}")

        # Repasse en brouillon puis republie : chaque transition vers
        # « publie » est une nouveauté réaffichée — on vérifie juste
        # que la mécanique reste stable et sans doublon par passage.
        self.client.patch(
            f"/api/v1/catalog/products/{produit.pk}/",
            {"statut": "brouillon"},
            format="json",
        )
        self.client.patch(
            f"/api/v1/catalog/products/{produit.pk}/",
            {"statut": "publie"},
            format="json",
        )
        self.assertEqual(Notification.objects.filter(user=self.acheteur).count(), 2)