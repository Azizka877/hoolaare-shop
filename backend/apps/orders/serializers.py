"""Sérialiseurs de l'app orders.

Le panier renvoie pour chaque article les données LUES du produit
(titre, prix, photo principale) — le front n'invente jamais un prix ni
une image. La commande ne renvoie QUE les instantanés RG-01 de ses
lignes : ce qui a été vendu, pas ce que la fiche est devenue.
"""

from rest_framework import serializers

from apps.catalog.models import ProductMedia

from .models import Cart, CartItem, Order, OrderItem


class ArticlePanierSerializer(serializers.ModelSerializer):
    produit_id = serializers.IntegerField(source="product.id", read_only=True)
    titre = serializers.CharField(source="product.title", read_only=True)
    prix_unitaire = serializers.DecimalField(
        source="product.price",
        max_digits=12,
        decimal_places=2,
        coerce_to_string=False,
        read_only=True,
    )
    sous_total = serializers.SerializerMethodField()
    stock_disponible = serializers.IntegerField(
        source="product.stock", read_only=True
    )
    boutique = serializers.CharField(source="product.store.name", read_only=True)
    boutique_slug = serializers.CharField(source="product.store.slug", read_only=True)
    image = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = (
            "id",
            "produit_id",
            "titre",
            "prix_unitaire",
            "quantite",
            "sous_total",
            "stock_disponible",
            "boutique",
            "boutique_slug",
            "image",
        )
        read_only_fields = fields

    def get_sous_total(self, article):
        return article.product.price * article.quantite

    def get_image(self, article):
        media = (
            ProductMedia.objects.filter(
                product_id=article.product_id, media_type="image"
            )
            .order_by("position", "id")
            .first()
        )
        return media.file.url if media and media.file else None


class PanierSerializer(serializers.ModelSerializer):
    articles = ArticlePanierSerializer(many=True, read_only=True)
    total = serializers.SerializerMethodField()
    nb_articles = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = ("id", "articles", "total", "nb_articles")
        read_only_fields = fields

    def get_total(self, panier):
        total = sum(a.product.price * a.quantite for a in panier.articles.all())
        return total

    def get_nb_articles(self, panier):
        return sum(a.quantite for a in panier.articles.all())


class LigneCommandeSerializer(serializers.ModelSerializer):
    sous_total = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = (
            "id",
            "titre",
            "description",
            "prix_unitaire",
            "quantite",
            "sous_total",
        )
        read_only_fields = fields

    def get_sous_total(self, ligne):
        return ligne.prix_unitaire * ligne.quantite


class CommandeSerializer(serializers.ModelSerializer):
    lignes = LigneCommandeSerializer(many=True, read_only=True)
    statut_affiche = serializers.CharField(
        source="get_statut_display", read_only=True
    )

    class Meta:
        model = Order
        fields = (
            "id",
            "reference",
            "statut",
            "statut_affiche",
            "adresse",
            "telephone",
            "note",
            "total",
            "created_at",
            "lignes",
        )
        read_only_fields = fields


class PasserCommandeSerializer(serializers.Serializer):
    """Entrée du POST /commandes/ — le contenu vient du panier, jamais du client."""

    adresse = serializers.CharField(min_length=5, max_length=500)
    telephone = serializers.CharField(min_length=6, max_length=20)
    note = serializers.CharField(
        max_length=1000, required=False, allow_blank=True, default=""
    )
