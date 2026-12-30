from decimal import Decimal

from rest_framework import serializers

from apps.core.validation import nettoyer_texte

from .models import Category, Product, ProductMedia


class CategorieSerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "slug", "parent", "icon", "is_active")
        read_only_fields = fields


class MediaSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductMedia
        fields = ("id", "file", "media_type", "position", "metadata", "created_at")
        read_only_fields = ("id", "created_at")


class ProduitListSerializer(serializers.ModelSerializer):
    boutique = serializers.CharField(source="store.name", read_only=True)
    categorie = serializers.CharField(source="category.name", read_only=True)
    medias = MediaSerializer(source="media", many=True, read_only=True)
    note_moyenne = serializers.SerializerMethodField()
    nb_avis = serializers.SerializerMethodField()

    def get_note_moyenne(self, obj):
        valeur = getattr(obj, "note_moyenne", None)
        return round(float(valeur), 1) if valeur is not None else None

    def get_nb_avis(self, obj):
        return getattr(obj, "nb_avis", 0) or 0

    class Meta:
        model = Product
        fields = (
            "id", "title", "slug", "price", "etat", "stock", "is_available",
            "statut", "boutique", "categorie", "created_at", "medias",
            "note_moyenne", "nb_avis","description", "mots_cles", "nb_vues",
        )
        
        extra_kwargs = {
            "price": {"min_value": Decimal("0.01")},
            "description": {"required": False, "allow_blank": True, "default": ""},
            "mots_cles": {"required": False, "allow_blank": True, "default": ""},
            "stock": {"min_value": 0, "default": 0},
            "is_available": {"default": True},
            "statut": {"default": "brouillon"},
            
        }
        read_only_fields = fields


class ProduitDetailSerializer(ProduitListSerializer):
    medias = MediaSerializer(source="media", many=True, read_only=True)

    class Meta(ProduitListSerializer.Meta):
        fields = ProduitListSerializer.Meta.fields + ("description",)


class ProduitWriteSerializer(serializers.ModelSerializer):
    """Entrée de création/modification. La boutique est déduite du vendeur.

    SEC-002 (audit 2026-12) : les champs libres sont nettoyés via
    nettoyer_texte() — on ne stocke jamais de HTML, quel que soit le
    client qui lira ces données un jour (e-mail, back-office, app mobile).
    """

    class Meta:
        model = Product
        fields = ("category", "title", "description", "price", "etat", "stock",
                  "is_available", "statut")
        extra_kwargs = {
            "price": {"min_value": Decimal("0.01")},
            "description": {"required": False, "allow_blank": True, "default": ""},
            "stock": {"min_value": 0, "default": 0},
            "is_available": {"default": True},
            "statut": {"default": "brouillon"},
        }

    def validate_title(self, value):
        return nettoyer_texte(value, longueur_max=200)

    def validate_description(self, value):
        return nettoyer_texte(value, longueur_max=2000)
