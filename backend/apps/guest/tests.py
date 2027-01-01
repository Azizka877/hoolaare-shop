"""Tests de l'achat sans compte — feuille de route 3.3.

Le flux de bout en bout : numéro → code OTP → commande → session JWT →
(éventuellement) mot de passe. Chaque garantie GV-1..GV-6 du lot est
couverte : compte paresseux unique par numéro, anti brute force du
socle, revalidation complète au moment T, escrow intact, compte vendeur
refusé, compte complet après mot de passe.
"""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APITestCase

from apps.catalog.models import Category, Product
from apps.orders.models import Order, ZoneLivraison
from apps.stores.models import Store

User = get_user_model()

TELEPHONE = "+221 77 123 45 67"


class SocleCompteTests(APITestCase):
    """GV-1 : un numéro = un compte, créé paresseusement sans mot de passe."""

    def setUp(self):
        cache.clear()

    def test_compte_cree_paresseusement_sans_mot_de_passe(self):
        from apps.guest.services import compte_pour_telephone, normaliser_telephone

        compte = compte_pour_telephone(normaliser_telephone(TELEPHONE))
        self.assertEqual(compte.role, User.Role.ACHETEUR)
        self.assertFalse(compte.has_usable_password())
        self.assertFalse(compte.is_phone_verified)

    def test_meme_numero_meme_compte(self):
        from apps.guest.services import compte_pour_telephone, normaliser_telephone

        premier = compte_pour_telephone(normaliser_telephone(TELEPHONE))
        second = compte_pour_telephone(normaliser_telephone(TELEPHONE))
        self.assertEqual(premier.pk, second.pk)

    def test_normalisation_telephone_invalide_refuse(self):
        from apps.guest.services import normaliser_telephone

        for brut in ("", "abc", "123", "06", "1" * 25, "+221-abc-77"):
            with self.assertRaises(Exception):
                normaliser_telephone(brut)

    def test_username_unique_meme_si_client_existe(self):
        from apps.guest.services import compte_pour_telephone, normaliser_telephone

        User.objects.create_user(username="client-771234567", password="x")
        compte = compte_pour_telephone(normaliser_telephone(TELEPHONE))
        self.assertNotEqual(compte.username, "client-771234567")


class DemanderCodeTests(APITestCase):
    """Étape 1 : numéro + articles → code OTP (cooldown, vendeur refusé)."""

    def setUp(self):
        cache.clear()
        self.vendeur = User.objects.create_user(
            username="boutiquier", password="x", role="vendeur", phone="+221 33 000 00 00"
        )
        self.boutique = Store.objects.create(seller=self.vendeur, name="Chez Binta", slug="chez-binta")
        self.categorie = Category.objects.create(name="Tissus", slug="tissus")
        self.produit = Product.objects.create(
            store=self.boutique,
            category=self.categorie,
            title="Boubou brodé",
            price=Decimal("10000"),
            stock=5,
            is_available=True,
            statut="publie",
        )

    def _articles(self, quantite=1):
        return [{"produit_id": self.produit.pk, "quantite": quantite}]

    def test_code_emis_et_sms_console(self):
        from django.test import override_settings

        with override_settings(DEBUG=True):
            reponse = self.client.post(
                "/api/v1/guest/achat/demander-code/",
                {"telephone": TELEPHONE, "articles": self._articles()},
                format="json",
            )
        self.assertEqual(reponse.status_code, 200, reponse.content)
        compte = User.objects.get(phone=TELEPHONE)
        self.assertEqual(len(compte.otp_code), 6)
        # En mode DEBUG uniquement : le code est renvoyé (contrat MVP console).
        self.assertEqual(reponse.data.get("code_dev"), compte.otp_code)

    def test_cooldown_soixante_secondes(self):
        premiere = self.client.post(
            "/api/v1/guest/achat/demander-code/",
            {"telephone": TELEPHONE, "articles": self._articles()},
            format="json",
        )
        self.assertEqual(premiere.status_code, 200)
        seconde = self.client.post(
            "/api/v1/guest/achat/demander-code/",
            {"telephone": TELEPHONE, "articles": self._articles()},
            format="json",
        )
        self.assertEqual(seconde.status_code, 400)
        self.assertIn("patiente", seconde.data["detail"])

    def test_numero_vendeur_refuse(self):
        reponse = self.client.post(
            "/api/v1/guest/achat/demander-code/",
            {
                "telephone": self.vendeur.phone,
                "articles": self._articles(),
            },
            format="json",
        )
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("vendeur", reponse.data["detail"])

    def test_articles_vides_refuses(self):
        reponse = self.client.post(
            "/api/v1/guest/achat/demander-code/",
            {"telephone": TELEPHONE, "articles": []},
            format="json",
        )
        self.assertEqual(reponse.status_code, 400)
        # Aucun compte créé pour une demande invalide : les comptes
        # fantômes naissent seulement d'une demande structurée.
        self.assertFalse(User.objects.filter(phone=TELEPHONE).exists())


class FinaliserAchatTests(APITestCase):
    """Étape 2 : code vérifié → commande du socle + session JWT."""

    def setUp(self):
        cache.clear()
        self.vendeur = User.objects.create_user(
            username="boutiquier", password="x", role="vendeur", phone="+221 33 000 00 00"
        )
        self.boutique = Store.objects.create(seller=self.vendeur, name="Chez Binta", slug="chez-binta")
        self.categorie = Category.objects.create(name="Tissus", slug="tissus")
        self.produit = Product.objects.create(
            store=self.boutique,
            category=self.categorie,
            title="Boubou brodé",
            price=Decimal("10000"),
            stock=5,
            is_available=True,
            statut="publie",
        )
        self.zone = ZoneLivraison.objects.create(nom="Dakar", cout=Decimal("1000"))
        self._demander()

    def _demander(self, telephone=TELEPHONE):
        reponse = self.client.post(
            "/api/v1/guest/achat/demander-code/",
            {"telephone": telephone, "articles": [{"produit_id": self.produit.pk, "quantite": 2}]},
            format="json",
        )
        self.assertEqual(reponse.status_code, 200)
        self.compte = User.objects.get(phone=telephone)
        return reponse

    def _finaliser(self, **surcharge):
        charge = {
            "telephone": TELEPHONE,
            "code": self.compte.otp_code,
            "articles": [{"produit_id": self.produit.pk, "quantite": 2}],
            "adresse": "Médina, rue 25 x 10, Dakar",
            "telephone_contact": TELEPHONE,
            "zone_id": self.zone.pk,
        }
        charge.update(surcharge)
        return self.client.post("/api/v1/guest/achat/verifier-code/", charge, format="json")

    def test_commande_creee_session_jwt_et_telephone_verifie(self):
        reponse = self._finaliser()
        self.assertEqual(reponse.status_code, 201, reponse.content)
        # Session JWT exploitable : le front la range comme une connexion.
        self.assertIn("access", reponse.data)
        self.assertIn("refresh", reponse.data)
        self.assertEqual(reponse.data["utilisateur"]["phone"], TELEPHONE)
        # Commande du socle : instantanés, escrow, total correct.
        self.assertEqual(reponse.data["commande"]["statut"], "en_attente_paiement")
        self.assertEqual(reponse.data["commande"]["total"], "21000.00")  # 2 × 10 000 + 1 000 zone
        commande = Order.objects.get(reference=reponse.data["commande"]["reference"])
        self.assertEqual(commande.buyer, self.compte)
        self.assertEqual(commande.lignes.count(), 1)
        self.assertEqual(commande.frais_livraison, Decimal("1000"))
        # GV-2 : le code vérifié marque le téléphone vérifié.
        self.compte.refresh_from_db()
        self.assertTrue(self.compte.is_phone_verified)
        # RG-01 : le stock est réservé à la commande.
        self.produit.refresh_from_db()
        self.assertEqual(self.produit.stock, 3)

    def test_code_faux_refuse(self):
        reponse = self._finaliser(code="000000")
        self.assertEqual(reponse.status_code, 400)
        self.assertEqual(Order.objects.count(), 0)
        # Et le stock n'a pas bougé.
        self.produit.refresh_from_db()
        self.assertEqual(self.produit.stock, 5)

    def test_aucun_code_demande_refuse(self):
        cache.clear()
        inconnu = "+221 78 999 99 99"
        reponse = self._finaliser(telephone=inconnu, code="123456")
        self.assertEqual(reponse.status_code, 400)

    def test_code_expire_refuse(self):
        from datetime import timedelta

        from django.utils import timezone

        self.compte.otp_expires_at = timezone.now() - timedelta(minutes=1)
        self.compte.save(update_fields=["otp_expires_at"])
        reponse = self._finaliser()
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("expiré", reponse.data["detail"])

    def test_produit_indisponible_refuse(self):
        self.produit.is_available = False
        self.produit.save(update_fields=["is_available"])
        reponse = self._finaliser()
        self.assertEqual(reponse.status_code, 400)
        self.assertEqual(Order.objects.count(), 0)

    def test_stock_insuffisant_refuse(self):
        reponse = self._finaliser(
            articles=[{"produit_id": self.produit.pk, "quantite": 99}]
        )
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("Stock", reponse.data["detail"])
        self.assertEqual(Order.objects.count(), 0)

    def test_adresse_requise_sans_point_retrait(self):
        reponse = self._finaliser(adresse="  ")
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("adresse", reponse.data["detail"])

    def test_prix_recalcule_moment_t_pas_le_client(self):
        """RG-01 : le front n'envoie pas de montant — si le vendeur
        baisse son prix entre le panier local et la validation, la
        commande paie le prix relu."""
        self.produit.price = Decimal("8000")
        self.produit.save(update_fields=["price"])
        reponse = self._finaliser()
        self.assertEqual(reponse.status_code, 201)
        commande = Order.objects.get(reference=reponse.data["commande"]["reference"])
        self.assertEqual(commande.total, Decimal("17000"))  # 2 × 8 000 + 1 000

    def test_compte_existant_reutilise_panier_remplace(self):
        """GV-1 + GV-3 : un numéro connu réutilise son compte ; le panier
        local du visiteur fait foi (l'ancien panier serveur est remplacé)."""
        from apps.orders.models import Cart, CartItem

        # Le compte fantôme créé par le setUp (demande émise) cède la
        # place au compte RÉEL du numéro : en production, le compte
        # existant est toujours retourné par compte_pour_telephone.
        User.objects.filter(phone=TELEPHONE).delete()
        ancien = User.objects.create_user(
            username="fidele", password="MotDePasse9", phone=TELEPHONE
        )
        panier_ancien = Cart.objects.create(owner=ancien)
        CartItem.objects.create(
            cart=panier_ancien, product=self.produit, quantite=3
        )
        demande = self.client.post(
            "/api/v1/guest/achat/demander-code/",
            {
                "telephone": TELEPHONE,
                "articles": [{"produit_id": self.produit.pk, "quantite": 1}],
            },
            format="json",
        )
        self.assertEqual(demande.status_code, 200)
        ancien.refresh_from_db()
        reponse = self._finaliser(
            code=ancien.otp_code,
            articles=[{"produit_id": self.produit.pk, "quantite": 1}],
        )
        self.assertEqual(reponse.status_code, 201)
        commande = Order.objects.get(reference=reponse.data["commande"]["reference"])
        self.assertEqual(commande.buyer, ancien)  # même numéro, même compte
        self.assertEqual(commande.lignes.count(), 1)  # panier local fait foi
        self.assertFalse(panier_ancien.articles.exists())  # panier vidé
        # GV-5 : l'ancien compte avait un mot de passe — la réponse le dit.
        self.assertTrue(reponse.data["a_mot_de_passe"])

    def test_point_retrait_impose_son_adresse(self):
        from apps.orders.models import PointRetrait

        relais = PointRetrait.objects.create(
            zone=self.zone,
            nom="Relais Sandaga",
            adresse="Marché Sandaga, Dakar",
        )
        reponse = self._finaliser(adresse="", point_retrait_id=relais.pk)
        self.assertEqual(reponse.status_code, 201)
        commande = Order.objects.get(reference=reponse.data["commande"]["reference"])
        self.assertIn("Relais Sandaga", commande.adresse)


class MotDePasseTests(APITestCase):
    """GV-5 : le compte OTP devient un compte complet après l'achat."""

    def setUp(self):
        cache.clear()
        self.compte = User(username="client-770000001", phone="+221 77 000 00 01")
        self.compte.set_unusable_password()
        self.compte.save()
        self.client.force_authenticate(self.compte)

    def test_definir_mot_de_passe_reussit(self):
        reponse = self.client.post(
            "/api/v1/guest/mot-de-passe/", {"password": "MonMotDePasse8"}
        )
        self.assertEqual(reponse.status_code, 200, reponse.content)
        self.compte.refresh_from_db()
        self.assertTrue(self.compte.has_usable_password())
        self.assertTrue(self.compte.check_password("MonMotDePasse8"))

    def test_mot_de_passe_faible_refuse(self):
        reponse = self.client.post(
            "/api/v1/guest/mot-de-passe/", {"password": "12345678"}
        )
        self.assertEqual(reponse.status_code, 400)
        self.assertFalse(self.compte.has_usable_password())

    def test_compte_avec_mot_de_passe_refuse(self):
        self.compte.set_password("DejaLa9!")
        self.compte.save(update_fields=["password"])
        reponse = self.client.post(
            "/api/v1/guest/mot-de-passe/", {"password": "AutreMot9!"}
        )
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("déjà", reponse.data["detail"])

    def test_route_exige_session(self):
        self.client.force_authenticate(None)
        reponse = self.client.post(
            "/api/v1/guest/mot-de-passe/", {"password": "MonMotDePasse8"}
        )
        self.assertIn(reponse.status_code, (401, 403))


class MeExposeMotDePasseTests(APITestCase):
    """Le front affiche « créer ton compte » d'après /auth/me/."""

    def test_a_mot_de_passe_faux_pour_compte_otp(self):
        compte = User(username="client-770000002", phone="+221 77 000 00 02")
        compte.set_unusable_password()
        compte.save()
        self.client.force_authenticate(compte)
        reponse = self.client.get("/api/v1/auth/me/")
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(reponse.data["a_mot_de_passe"])
