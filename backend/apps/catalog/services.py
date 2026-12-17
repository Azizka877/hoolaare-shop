from django.core.exceptions import ValidationError
from django.utils.text import slugify

from .models import Product, ProductMedia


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
        slug=slugify(title),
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
    """Ajoute une photo/vidéo à la fiche produit (CDC : photos obligatoires)."""
    return ProductMedia.objects.create(
        product=produit,
        file=file,
        media_type=media_type if media_type in ("image", "video") else "image",
        position=max(0, int(position)),
        metadata=metadata or {},
    )


def archiver_produit(produit):
    """Soft delete : retiré de la vente mais conservé en base (CDC §8 vendeur)."""
    produit.statut = "archive"
    produit.is_available = False
    produit.save(update_fields=["statut", "is_available"])
    return produit
