"""Tests de sécurité — authentification (SEC-001, SEC-004, SEC-006).

Audit 2026-12 : non-régression sur les correctifs appliqués.
"""

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.urls import reverse
from rest_framework.test import APIClient, APITestCase
from rest_framework.throttling import SimpleRateThrottle

User = get_user_model()


class OtpNeutreTests(APITestCase):
    """SEC-001 : plus d'énumération de comptes via /auth/otp/request/."""

    def setUp(self):
        self.client = APIClient()
        self.existant = User.objects.create_user(
            username="alice_audit", password="kR7#mQv2!zT9w", role="acheteur"
        )

    def test_meme_reponse_compte_existant_ou_non(self):
        url = reverse("otp-request")
        reponse_existant = self.client.post(
            url, {"identifiant": "alice_audit"}, format="json"
        )
        reponse_fantome = self.client.post(
            url, {"identifiant": "personne_tel_qu_au_audit"}, format="json"
        )
        self.assertEqual(reponse_existant.status_code, 200)
        self.assertEqual(reponse_fantome.status_code, 200)
        self.assertEqual(
            reponse_existant.json()["detail"], reponse_fantome.json()["detail"]
        )
        self.assertNotIn("code_dev", reponse_existant.json())


class VerrouillageConnexionTests(APITestCase):
    """SEC-004 : verrouillage PAR COMPTE après 5 échecs (indépendant de l'IP)."""

    def setUp(self):
        # On teste le verrouillage PAR COMPTE (cache du view), pas l'écran
        # IP « connexion » : ce module envoie ~14 requêtes /auth/token/
        # d'affilée, le throttle 8/min l'écrêterait lui-même (429 parasites
        # dès la 9e requête). Mutation EN PLACE : SimpleRateThrottle fige
        # THROTTLE_RATES à l'import, override_settings ne l'atteint pas.
        self._taux_connexion = SimpleRateThrottle.THROTTLE_RATES["connexion"]
        SimpleRateThrottle.THROTTLE_RATES["connexion"] = "1000/min"
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="bob_audit", password="kR7#mQv2!zT9w", role="acheteur"
        )
        self.url = reverse("token-obtain")

    def tearDown(self):
        SimpleRateThrottle.THROTTLE_RATES["connexion"] = self._taux_connexion
        cache.clear()

    def test_5_echecs_puis_429_puis_deblocage_apres_succes(self):
        for _ in range(5):
            reponse = self.client.post(
                self.url, {"username": "bob_audit", "password": "Faux!1"},
                format="json",
            )
            self.assertEqual(reponse.status_code, 401)
        # 6e tentative : verrouillé, même avec le BON mot de passe.
        reponse = self.client.post(
            self.url, {"username": "bob_audit", "password": "kR7#mQv2!zT9w"},
            format="json",
        )
        self.assertEqual(reponse.status_code, 429)
        # Un autre compte n'est pas affecté (verrouillage par compte).
        User.objects.create_user(
            username="carol_audit", password="kR7#mQv2!zT9w", role="acheteur"
        )
        reponse = self.client.post(
            self.url, {"username": "carol_audit", "password": "kR7#mQv2!zT9w"},
            format="json",
        )
        self.assertEqual(reponse.status_code, 200)
        # Bob reste verrouillé (aucune connexion réussie depuis le blocage).
        reponse = self.client.post(
            self.url, {"username": "bob_audit", "password": "Faux!2"}, format="json"
        )
        self.assertEqual(reponse.status_code, 429)
        # Le compteur d'échecs est remis à zéro par une connexion RÉUSSIE.
        User.objects.create_user(
            username="erik_audit", password="kR7#mQv2!zT9w", role="acheteur"
        )
        for _ in range(4):
            self.client.post(
                self.url, {"username": "erik_audit", "password": "Faux!3"},
                format="json",
            )
        reponse = self.client.post(
            self.url, {"username": "erik_audit", "password": "kR7#mQv2!zT9w"},
            format="json",
        )
        self.assertEqual(reponse.status_code, 200)  # 4 échecs < 5 : non verrouillé
        reponse = self.client.post(
            self.url, {"username": "erik_audit", "password": "Faux!4"}, format="json"
        )
        self.assertEqual(reponse.status_code, 401)  # compteur remis à zéro


class RotationRefreshTests(APITestCase):
    """SEC-006 : rotation + blacklist des refresh tokens."""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="dave_audit", password="kR7#mQv2!zT9w", role="acheteur"
        )

    def _connexion(self):
        reponse = self.client.post(
            reverse("token-obtain"),
            {"username": "dave_audit", "password": "kR7#mQv2!zT9w"},
            format="json",
        )
        return reponse.json()

    def test_rotation_revoque_l_ancien_refresh(self):
        jetons = self._connexion()
        ancien_refresh = jetons["refresh"]

        reponse = self.client.post(
            reverse("token-refresh"), {"refresh": ancien_refresh}, format="json"
        )
        self.assertEqual(reponse.status_code, 200)
        corps = reponse.json()
        self.assertIn("access", corps)
        # Rotation : un NOUVEAU refresh est émis, l'ancien devient inutilisable.
        self.assertIn("refresh", corps)
        self.assertNotEqual(corps["refresh"], ancien_refresh)

        rejeu = self.client.post(
            reverse("token-refresh"), {"refresh": ancien_refresh}, format="json"
        )
        self.assertEqual(rejeu.status_code, 401)

    def test_changement_mdp_revoque_les_sessions(self):
        jetons = self._connexion()
        refresh = jetons["refresh"]
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + jetons["access"])
        reponse = self.client.post(
            reverse("changer-mot-de-passe"),
            {"ancien": "kR7#mQv2!zT9w", "nouveau": "nQ3$vLm8!pRt5",
             "confirmation": "nQ3$vLm8!pRt5"},
            format="json",
        )
        self.assertEqual(reponse.status_code, 200)
        # L'ancien refresh est blacklisté : session révoquée.
        rejeu = self.client.post(
            reverse("token-refresh"), {"refresh": refresh}, format="json"
        )
        self.assertEqual(rejeu.status_code, 401)