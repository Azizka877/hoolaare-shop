"""Feuille de route 2.7 — vidéos produits.

Couvre : acceptation d'une vidéo courte valide (MP4/WebM), refus d'un
faux MP4 (signature binaire), limite de taille DÉDIÉE aux vidéos
(50 Mo — l'ancien plafond unique de 5 Mo rendait le champ vidéo du
formulaire vendeur inutilisable : refus systématique après l'upload)
et liste blanche des métadonnées de lecture (durée, résolution).
"""

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from .models import Category, Product, ProductMedia
from .services import valider_fichier_media


def _mp4_bytes(taille_octets=64 * 1024) -> bytes:
    """En-tête MP4 minimal (boîte ftyp — signature attendue par le
    service) complété de bourrage pour atteindre la taille voulue."""
    return b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00isom" + b"\x00" * max(
        0, taille_octets - 16
    )


class ValidationVideoTests(TestCase):
    """valider_fichier_media côté « video » : signatures et limites."""

    def test_mp4_valide_accepte(self):
        fichier = SimpleUploadedFile("demo.mp4", _mp4_bytes(), content_type="video/mp4")
        valider_fichier_media(fichier, "video")  # ne lève pas

    def test_webm_valide_accepte(self):
        fichier = SimpleUploadedFile(
            "demo.webm", b"\x1aE\xdf\xa3" + b"\x00" * 1024, content_type="video/webm"
        )
        valider_fichier_media(fichier, "video")  # ne lève pas

    def test_faux_mp4_refuse(self):
        """Un texte quelconque renommé .mp4 est refusé (signature ftyp)."""
        fichier = SimpleUploadedFile(
            "faux.mp4", b"ceci n'est pas une video", content_type="video/mp4"
        )
        with self.assertRaises(Exception):
            valider_fichier_media(fichier, "video")

    def test_png_renomme_mp4_refuse(self):
        """Une image renommée .mp4 ne passe pas (signature incohérente)."""
        fichier = SimpleUploadedFile(
            "photo.mp4", b"\x89PNG\r\n\x1a\n" + b"\x00" * 64, content_type="video/mp4"
        )
        with self.assertRaises(Exception):
            valider_fichier_media(fichier, "video")

    def test_video_de_6_mo_acceptee(self):
        """6 Mo dépasse le plafond IMAGE (5 Mo) mais pas le plafond VIDÉO
        (50 Mo) : la limite dédiée change réellement le comportement."""
        fichier = SimpleUploadedFile(
            "grosse.mp4", _mp4_bytes(6 * 1024 * 1024), content_type="video/mp4"
        )
        valider_fichier_media(fichier, "video")  # ne lève pas

    @override_settings(CATALOG={"IMAGE_TAILLE_MAX_MO": 5, "VIDEO_TAILLE_MAX_MO": 1})
    def test_video_trop_lourde_refusee(self):
        gros = _mp4_bytes(2 * 1024 * 1024)
        fichier = SimpleUploadedFile("trop.mp4", gros, content_type="video/mp4")
        with self.assertRaises(Exception) as contexte:
            valider_fichier_media(fichier, "video")
        self.assertIn("1 Mo", str(contexte.exception))

    def test_image_de_6_mo_toujours_refusee(self):
        """Le plafond image reste à 5 Mo : la limite vidéo ne l'élargit pas."""
        gros = b"\x89PNG\r\n\x1a\n" + b"\x00" * (6 * 1024 * 1024)
        fichier = SimpleUploadedFile("gros.png", gros, content_type="image/png")
        with self.assertRaises(Exception):
            valider_fichier_media(fichier, "image")


class VideoViaApiTests(TestCase):
    """Parcours complet vendeur via l'API : vidéo acceptée = 201 avec
    métadonnées contrôlées ; métadonnées douteuses = 400 propre."""

    def setUp(self):
        from django.contrib.auth import get_user_model
        from django.urls import reverse
        from rest_framework.test import APIClient

        from apps.stores.models import Store

        User = get_user_model()
        self.client_api = APIClient()
        vendeur = User.objects.create_user(
            username="vendeur_video", password="kR7#mQv2!zT9w", role="vendeur"
        )
        categorie = Category.objects.create(name="Test vidéo", slug="test-video")
        boutique = Store.objects.create(
            seller=vendeur, name="Boutique vidéo", slug="boutique-video",
            statut="verifiee",
        )
        self.produit = Product.objects.create(
            store=boutique, category=categorie, title="Produit vidéo",
            price=10, statut="publie",
        )
        reponse = self.client_api.post(
            reverse("token-obtain"),
            {"username": "vendeur_video", "password": "kR7#mQv2!zT9w"},
            format="json",
        )
        self.client_api.credentials(
            HTTP_AUTHORIZATION="Bearer " + reponse.json()["access"]
        )
        self.url = reverse("produit-media", args=[self.produit.pk])

    def _poster_video(self, metadata=None):
        donnees = {
            "file": SimpleUploadedFile(
                "presentation.mp4", _mp4_bytes(), content_type="video/mp4"
            ),
            "media_type": "video",
            "position": 0,
        }
        if metadata is not None:
            donnees["metadata"] = metadata
        return self.client_api.post(self.url, donnees, format="multipart")

    def test_video_valide_renvoie_201_avec_metas(self):
        reponse = self._poster_video(
            metadata='{"duree_s": 12.4, "largeur": 1920, "hauteur": 1080}'
        )
        self.assertEqual(reponse.status_code, 201)
        media = ProductMedia.objects.get(pk=reponse.json()["id"])
        self.assertEqual(media.media_type, "video")
        self.assertEqual(media.metadata["duree_s"], 12.4)
        self.assertEqual(media.metadata["largeur"], 1920)
        # taille_octets vient du serveur, pas du client
        self.assertEqual(media.metadata["taille_octets"], media.file.size)

    def test_video_sans_metadata_renvoie_201(self):
        reponse = self._poster_video()
        self.assertEqual(reponse.status_code, 201)
        media = ProductMedia.objects.get(pk=reponse.json()["id"])
        self.assertEqual(
            media.metadata, {"taille_octets": media.file.size}
        )

    def test_metadata_cle_inconnue_refusee(self):
        reponse = self._poster_video(metadata='{"pirate": 1}')
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("inconnues", reponse.json()["metadata"][0])

    def test_metadata_valeur_texte_refusee(self):
        reponse = self._poster_video(metadata='{"duree_s": "longue"}')
        self.assertEqual(reponse.status_code, 400)

    def test_metadata_taille_octets_client_ecrasee(self):
        """Le client tente de poser taille_octets : clé inconnue → 400."""
        reponse = self._poster_video(metadata='{"taille_octets": 2}')
        self.assertEqual(reponse.status_code, 400)
