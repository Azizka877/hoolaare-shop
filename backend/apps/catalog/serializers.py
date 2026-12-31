from decimal import Decimal

from rest_framework import serializers

from apps.core.validation import nettoyer_texte

from .models import Category, Product, ProductMedia, ProductVariante


class VarianteSerializer(serializers.ModelSerializer):
    """Une déclinaison lisible par l'acheteur (taille, couleur…)."""

    class Meta:
        model = ProductVariante
        fields = ("id", "nom", "attributs", "prix", "stock", "is_active")
        read_only_fields = fields


class CategorieSerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "slug", "parent", "icon", "is_active")
        read_only_fields = fields


class MediaSerializer(serializers.ModelSerializer):
    """Un média de fiche produit (image ou vidéo — feuille de route 2.7).

    Le client peut fournir des métadonnées de lecture (durée, résolution
    captées par le navigateur) : liste blanche stricte, valeurs numériques
    positives. `taille_octets` reste l'affaire du backend — il la recalcule
    au moment du stockage, le client n'a pas son mot dessus.
    """

    CLEFS_META = frozenset({"duree_s", "largeur", "hauteur"})

    class Meta:
        model = ProductMedia
        fields = ("id", "file", "media_type", "position", "metadata", "created_at")
        read_only_fields = ("id", "created_at")

    def validate_metadata(self, valeur):
        if valeur in (None, ""):
            return {}
        if not isinstance(valeur, dict):
            raise serializers.ValidationError(
                "Les métadonnées doivent être un objet JSON (ex : "
                '{"duree_s": 12.4, "largeur": 1920, "hauteur": 1080}).'
            )
        inconnues = set(valeur) - self.CLEFS_META
        if inconnues:
            raise serializers.ValidationError(
                "Métadonnées inconnues : " + ", ".join(sorted(inconnues)) + "."
            )
        for cle, val in valeur.items():
            if (
                isinstance(val, bool)
                or not isinstance(val, (int, float))
                or val <= 0
            ):
                raise serializers.ValidationError(
                    f"« {cle} » doit être un nombre positif."
                )
        return valeur


class ProduitListSerializer(serializers.ModelSerializer):
    boutique = serializers.CharField(source="store.name", read_only=True)
    categorie = serializers.CharField(source="category.name", read_only=True)
    medias = MediaSerializer(source="media", many=True, read_only=True)
    note_moyenne = serializers.SerializerMethodField()
    nb_avis = serializers.SerializerMethodField()
    variantes = serializers.SerializerMethodField()

    def get_variantes(self, obj):
        """R-3 : le catalogue public ne montre que les déclinaisons
        actives — la fiche sans variante reste inchangée (liste vide)."""
        actives = [v for v in getattr(obj, "variantes_cache", []) if v.is_active]
        return VarianteSerializer(actives, many=True).data

    def get_note_moyenne(self, obj):
        valeur = getattr(obj, "note_moyenne", None)
        return round(float(valeur), 1) if valeur is not None else None

    def get_nb_avis(self, obj):
        return getattr(obj, "nb_avis", 0) or 0

    class Meta:
        model = Product
        fields = (
            "id", "title", "slug", "price", "prix_promo", "fin_promo", "etat",
            "stock", "is_available", "statut", "boutique", "categorie",
            "created_at", "medias", "note_moyenne", "nb_avis","description",
            "mots_cles", "nb_vues", "variantes",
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
        fields = ("category", "title", "description", "price", "prix_promo",
                  "fin_promo", "etat", "stock", "is_available", "statut")
        extra_kwargs = {
            "price": {"min_value": Decimal("0.01")},
            "description": {"required": False, "allow_blank": True, "default": ""},
            "stock": {"min_value": 0, "default": 0},
            "is_available": {"default": True},
            "statut": {"default": "brouillon"},
            "prix_promo": {
                "required": False,
                "allow_null": True,
                "min_value": Decimal("0.01"),
            },
            "fin_promo": {"required": False, "allow_null": True},
        }

    def validate_title(self, value):
        return nettoyer_texte(value, longueur_max=200)

    def validate_description(self, value):
        return nettoyer_texte(value, longueur_max=2000)

    def validate(self, donnees):
        """Ventes flash : la promo doit être cohérente — moins chère que
        le prix normal, et si une fin est donnée elle doit être dans le
        futur (une fin déjà passée ne peut qu'être un oubli du
        vendeur)."""
        prix = donnees.get("price", getattr(self.instance, "price", None))
        promo = donnees.get("prix_promo", None)
        if promo is None and self.instance is not None and "prix_promo" not in donnees:
            promo = self.instance.prix_promo
        if promo is not None and prix is not None and promo >= prix:
            raise serializers.ValidationError(
                "Le prix promo doit être inférieur au prix normal."
            )
        fin = donnees.get("fin_promo", None)
        if fin is None and self.instance is not None and "fin_promo" not in donnees:
            fin = self.instance.fin_promo
        if promo and fin:
            from django.utils import timezone

            if fin <= timezone.now():
                raise serializers.ValidationError(
                    "La date de fin de promo doit être dans le futur."
                )
        return donnees


class VarianteWriteSerializer(serializers.Serializer):
    """Entrée de création/modification d'une déclinaison (vendeur)."""

    nom = serializers.CharField(min_length=1, max_length=100)
    attributs = serializers.JSONField(required=False, default=dict)
    prix = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        required=False,
        allow_null=True,
        min_value=Decimal("0.01"),
    )
    stock = serializers.IntegerField(min_value=0, default=0)
    is_active = serializers.BooleanField(default=True)

    def validate_nom(self, valeur):
        return nettoyer_texte(valeur, longueur_max=100)

    def validate_attributs(self, valeur):
        if not isinstance(valeur, dict):
            raise serializers.ValidationError(
                "Les attributs doivent être un objet (ex : {\"taille\": \"M\"})."
            )
        return valeur
