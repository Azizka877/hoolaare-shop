from rest_framework import serializers

from apps.catalog.serializers import ProduitListSerializer
from apps.stores.serializers import BoutiquePubliqueSerializer

from .models import Abonnement, Favori


class FavoriSerializer(serializers.ModelSerializer):
    """Favori avec le produit complet, même gabarit que le catalogue.

    Les agrégats (note_moyenne, nb_avis) arrivent si le queryset de la
    vue a annoté les produits via Prefetch — sinon les champs restent à
    leur valeur par défaut (None / 0), jamais d'erreur.
    """

    produit = ProduitListSerializer(read_only=True)

    class Meta:
        model = Favori
        fields = ("id", "produit", "created_at")


class AbonnementSerializer(serializers.ModelSerializer):
    """Boutique suivie, gabarit public (téléphone du vendeur masqué)."""

    boutique = BoutiquePubliqueSerializer(read_only=True)

    class Meta:
        model = Abonnement
        fields = ("id", "boutique", "created_at")