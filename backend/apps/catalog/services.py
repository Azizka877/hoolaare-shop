import os

from django.core.exceptions import ValidationError
from django.utils.text import slugify

from .models import Product, ProductMedia

# --- Sécurité (audit 2026-12, SEC-003) : validation stricte des médias ---
# Liste blanche d'extensions + signature binaire + décodage réel (Pillow).
# Interdit en particulier .html / .svg / .php, qui seraient servis inline
# depuis le bucket de médias (XSS stocké + hébergement de contenus actifs).
EXTENSIONS_IMAGE = frozenset({".jpg", ".jpeg", ".png", ".webp"})
EXTENSIONS_VIDEO = frozenset({".mp4", ".webm", ".mov"})
TAILLE_MEDIA_MAX_MO = 5


def valider_fichier_media(fichier, media_type):
    """Valide un média AVANT stockage (SEC-003) : extension listée, taille
    plafonnée, signature binaire cohérente, décodage réel des images.
    Lève ValidationError — jamais d'exception brute vers le client."""
    if fichier is None or not getattr(fichier, "name", ""):
        raise ValidationError("Aucun fichier reçu.")
    extension = os.path.splitext(fichier.name)[1].lower()
    if fichier.size > TAILLE_MEDIA_MAX_MO * 1024 * 1024:
        raise ValidationError(
            f"Fichier trop volumineux (maximum {TAILLE_MEDIA_MAX_MO} Mo)."
        )
    if fichier.size == 0:
        raise ValidationError("Fichier vide.")
    if media_type == "video":
        if extension not in EXTENSIONS_VIDEO:
            raise ValidationError(
                "Vidéo non supportée — MP4 / WebM / MOV uniquement."
            )
        fichier.seek(0)
        tete = fichier.read(16)
        fichier.seek(0)
        if extension == ".mp4" and tete[4:8] != b"ftyp":
            raise ValidationError("Le contenu du fichier n'est pas une vidéo MP4.")
        if extension == ".webm" and not tete.startswith(b"\x1aE\xdf\xa3"):
            raise ValidationError("Le contenu du fichier n'est pas une vidéo WebM.")
        return
    # media_type == "image"
    if extension not in EXTENSIONS_IMAGE:
        raise ValidationError(
            "Image non supportée — JPG / JPEG / PNG / WebP uniquement."
        )
    fichier.seek(0)
    tete = fichier.read(16)
    fichier.seek(0)
    signature_ok = tete.startswith(b"\xff\xd8\xff") or tete.startswith(
        b"\x89PNG\r\n\x1a\n"
    )
    if not signature_ok and extension == ".webp":
        signature_ok = tete[:4] == b"RIFF" and tete[8:12] == b"WEBP"
    if not signature_ok:
        raise ValidationError("Le contenu du fichier n'est pas une image valide.")
    from PIL import Image  # import local : Pillow déjà en dépendance

    try:
        with Image.open(fichier) as image:
            image.verify()
    except Exception as erreur:  # noqa: BLE001 — toute erreur = refus
        raise ValidationError(
            "Le contenu du fichier n'est pas une image valide."
        ) from erreur
    fichier.seek(0)


def slug_produit_unique(titre, produit_id=None):
    """Slug lisible et UNIQUE : bazin-riche, bazin-riche-2… (SEO).

    Feuille de route Niveau 2 : deux fiches peuvent partager un titre —
    jamais une URL.
    """
    from .models import Product

    base = slugify(titre) or "produit"
    candidat, numero = base, 2
    while (
        Product.objects.filter(slug=candidat)
        .exclude(pk=produit_id)
        .exists()
    ):
        candidat = f"{base}-{numero}"
        numero += 1
    return candidat


def creer_produit(boutique, *, category, title, price, description="", mots_cles="",
                  etat="neuf", stock=0, statut="brouillon", is_available=True):
    """Crée un produit dans la boutique du vendeur connecté.

    RG-01/03 : le prix provient uniquement du backend ; un instantané sera
    copié dans orders.OrderItem au moment de la commande.
    """
    if price is None or price <= 0:
        raise ValidationError("Le prix doit être supérieur à 0.")
    if statut not in ("brouillon", "publie", "archive"):
        statut = "brouillon"
    produit = Product(
        store=boutique,
        category=category,
        title=title,
        slug=slug_produit_unique(title),
        description=description,
        price=price,
        etat=etat if etat in ("neuf", "occasion") else "neuf",
        stock=max(0, int(stock)),
        is_available=bool(is_available),
        statut=statut,
        mots_cles=mots_cles.strip(),
    )
    produit.save()
    return produit


def ajouter_media(produit, *, file, media_type="image", position=0, metadata=None):
    """Ajoute une photo/vidéo à la fiche produit (CDC : photos obligatoires).

    SEC-003 : le fichier est VALIDÉ (extension + signature + décodage) avant
    tout stockage — un .html/.svg/.php renommé ne passe jamais.
    """
    media_type = media_type if media_type in ("image", "video") else "image"
    valider_fichier_media(file, media_type)
    return ProductMedia.objects.create(
        product=produit,
        file=file,
        media_type=media_type,
        position=max(0, int(position)),
        metadata=metadata or {},
    )


def archiver_produit(produit):
    """Soft delete : retiré de la vente mais conservé en base (CDC §8 vendeur)."""
    produit.statut = "archive"
    produit.is_available = False
    produit.save(update_fields=["statut", "is_available"])
    return produit


def prix_effectif(produit, maintenant=None):
    """Le prix à facturer AUJOURD'HUI (ventes flash).

    Source unique de vérité : le panier, la commande et les compteurs
    passent tous par ici (RG-01 — un seul endroit décide). Une promo
    sans fin_promo reste active jusqu'à ce que le vendeur la retire ;
    une promo expirée retombe sur le prix normal, toute seule.
    """
    from django.utils import timezone

    maintenant = maintenant or timezone.now()
    if produit.prix_promo and produit.prix_promo > 0 and (
        produit.fin_promo is None or produit.fin_promo > maintenant
    ):
        return produit.prix_promo
    return produit.price


def promo_active(produit, maintenant=None):
    """La vente flash de cette fiche est-elle active en ce moment ?"""
    from django.utils import timezone

    maintenant = maintenant or timezone.now()
    return bool(
        produit.prix_promo
        and produit.prix_promo > 0
        and (produit.fin_promo is None or produit.fin_promo > maintenant)
    )
