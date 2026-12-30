"""Tests de sécurité — validation des médias produit (SEC-003, audit 2026-12).

Objectif de non-régression : aucun fichier actif (.html, .svg, .php,
renommé ou non) ne doit plus pouvoir être stocké comme média produit,
contrairement à ce qui a été démontré en audit dynamique.
"""

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from .services import valider_fichier_media


def _png_1px() -> bytes:
    """Un vrai PNG 1×1 généré par Pillow (signature binaire valide)."""
    from io import BytesIO

    from PIL import Image

    tampon = BytesIO()
    Image.new("RGB", (1, 1), (255, 0, 0)).save(tampon, format="PNG")
    return tampon.getvalue()


class ValidationMediaTests(TestCase):
    """valider_fichier_media doit refuser tout contenu non image/vidéo."""

    def test_png_valide_accepte(self):
        fichier = SimpleUploadedFile("photo.png", _png_1px(), content_type="image/png")
        valider_fichier_media(fichier, "image")  # ne lève pas

    def test_html_refuse(self):
        fichier = SimpleUploadedFile(
            "page.html", b"<html><script>alert(1)</script></html>",
            content_type="text/html",
        )
        with self.assertRaises(ValidationError):
            valider_fichier_media(fichier, "image")

    def test_svg_refuse(self):
        fichier = SimpleUploadedFile(
            "image.svg", b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>',
            content_type="image/svg+xml",
        )
        with self.assertRaises(ValidationError):
            valider_fichier_media(fichier, "image")

    def test_php_refuse(self):
        fichier = SimpleUploadedFile(
            "shell.php", b"<?php echo 'x'; ?>", content_type="application/x-php"
        )
        with self.assertRaises(ValidationError):
            valider_fichier_media(fichier, "image")

    def test_png_renomme_depuis_exe_refuse(self):
        """Un binaire quelconque renommé .png doit être refusé (signature)."""
        fichier = SimpleUploadedFile("malware.png", b"MZ\x90\x00" + b"\x00" * 64,
                                      content_type="image/png")
        with self.assertRaises(ValidationError):
            valider_fichier_media(fichier, "image")

    def test_texte_renomme_jpg_refuse(self):
        fichier = SimpleUploadedFile("note.jpg", b"ceci n'est pas une image",
                                      content_type="image/jpeg")
        with self.assertRaises(ValidationError):
            valider_fichier_media(fichier, "image")

    def test_video_extension_hors_liste_refusee(self):
        fichier = SimpleUploadedFile("film.avi", b"\x00\x00\x01\x00\x00\x00",
                                     content_type="video/x-msvideo")
        with self.assertRaises(ValidationError):
            valider_fichier_media(fichier, "video")

    def test_fichier_trop_lourd_refuse(self):
        gros = b"\x89PNG\r\n\x1a\n" + b"\x00" * (6 * 1024 * 1024)
        fichier = SimpleUploadedFile("gros.png", gros, content_type="image/png")
        with self.assertRaises(ValidationError):
            valider_fichier_media(fichier, "image")


class SanitisationProduitTests(TestCase):
    """SEC-002 : les champs produits ne stockent plus de HTML brut."""

    def test_nettoyer_titre_et_description(self):
        from apps.core.validation import nettoyer_texte

        titre = 'T-shirt <img src=x onerror="alert(1)"> spécial'
        propre = nettoyer_texte(titre, longueur_max=200)
        self.assertNotIn("<img", propre)
        self.assertIn("T-shirt", propre)
