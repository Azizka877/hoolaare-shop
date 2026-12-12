"""Lot 23 — Étape 1 : PATCH /api/v1/auth/me/ (profil modifiable).

Lancement : python manage.py test apps.accounts
"""
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

User = get_user_model()


class MonProfilTests(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="fatou",
            email="fatou@example.com",
            password="MotDePasse123!",
            phone="+221 77 000 00 00",
        )
        self.client.force_authenticate(self.user)

    def test_me_renvoie_le_profil_complet(self):
        reponse = self.client.get("/api/v1/auth/me/")
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data["username"], "fatou")
        self.assertIn("first_name", reponse.data)
        self.assertIn("last_name", reponse.data)

    def test_patch_met_a_jour_prenom_nom_email(self):
        reponse = self.client.patch(
            "/api/v1/auth/me/",
            {"first_name": "Fatou", "last_name": "Diop", "email": "fatou.diop@example.com"},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Fatou")
        self.assertEqual(self.user.last_name, "Diop")
        self.assertEqual(self.user.email, "fatou.diop@example.com")

    def test_patch_ne_change_ni_username_ni_role(self):
        reponse = self.client.patch(
            "/api/v1/auth/me/",
            {"username": "pirate", "role": "admin"},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, "fatou")
        self.assertEqual(self.user.role, "acheteur")

    def test_patch_email_invalide_rejete(self):
        reponse = self.client.patch("/api/v1/auth/me/", {"email": "pas-un-email"}, format="json")
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_patch_telephone_invalide_rejete(self):
        reponse = self.client.patch("/api/v1/auth/me/", {"phone": "abc##!"}, format="json")
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_acces_sans_token_refuse(self):
        client_anonyme = APIClient()
        self.assertEqual(
            client_anonyme.get("/api/v1/auth/me/").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            client_anonyme.patch("/api/v1/auth/me/", {}, format="json").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
