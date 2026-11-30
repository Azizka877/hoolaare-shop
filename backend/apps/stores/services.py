from django.core.exceptions import ValidationError
from django.utils.text import slugify

from .models import Store


def slug_boutique_unique(nom):
    """Slug lisible et unique : chez-fatou, chez-fatou-2…"""
    base = slugify(nom) or "boutique"
    candidat, numero = base, 2
    while Store.objects.filter(slug=candidat).exists():
        candidat = f"{base}-{numero}"
        numero += 1
    return candidat


def creer_boutique(vendeur, *, name, description="", phone="", location="",
                   logo=None, banner=None):
    """Un vendeur ne possède qu'UNE boutique (OneToOne, CDC §12)."""
    if hasattr(vendeur, "store"):
        raise ValidationError("Vous possédez déjà une boutique.")
    boutique = Store(
        seller=vendeur,
        name=name,
        description=description,
        phone=phone,
        location=location,
        logo=logo,
        banner=banner,
    )
    boutique.slug = slug_boutique_unique(name)
    boutique.save()
    return boutique
