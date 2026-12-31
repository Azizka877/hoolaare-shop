"""Sérialiseurs de l'app orders.

Le panier renvoie pour chaque article les données LUES du produit
(titre, prix, photo principale) — le front n'invente jamais un prix ni
une image. La commande ne renvoie QUE les instantanés RG-01 de ses
lignes : ce qui a été vendu, pas ce que la fiche est devenue.
"""

from rest_framework import serializers

from apps.catalog.models import ProductMedia
from apps.catalog.services import prix_effectif
from apps.core.validation import nettoyer_texte, normaliser_telephone

from .models import Cart, CartItem, Order, OrderItem


class ArticlePanierSerializer(serializers.ModelSerializer):
    produit_id = serializers.IntegerField(source="product.id", read_only=True)
    titre = serializers.CharField(source="product.title", read_only=True)
    prix_unitaire = serializers.SerializerMethodField()
    prix_barre = serializers.SerializerMethodField()
    sous_total = serializers.SerializerMethodField()
    variante_id = serializers.IntegerField(read_only=True, default=None)
    variante_nom = serializers.SerializerMethodField()
    stock_disponible = serializers.SerializerMethodField()
    boutique = serializers.CharField(source="product.store.name", read_only=True)
    boutique_slug = serializers.CharField(source="product.store.slug", read_only=True)
    image = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = (
            "id",
            "produit_id",
            "titre",
            "variante_id",
            "variante_nom",
            "prix_unitaire",
            "prix_barre",
            "quantite",
            "sous_total",
            "stock_disponible",
            "boutique",
            "boutique_slug",
            "image",
        )
        read_only_fields = fields

    def get_variante_nom(self, article):
        """Le nom lisible de la déclinaison ("" si produit simple)."""
        return article.variante.nom if article.variante_id else ""

    def get_prix_unitaire(self, article):
        """R-2 : prix de la déclinaison s'il en a un, sinon prix
        effectif de la fiche (promo comprise) — et le prix NÉGOCIÉ
        (barga accepté) remplace tout pour cet acheteur, comme la
        commande le facturera."""
        from apps.barga import services as barga

        offre = barga.prix_negocie(
            article.cart.owner, article.product, article.variante
        )
        if offre is not None:
            return offre.montant
        if article.variante_id and article.variante.prix:
            return article.variante.prix
        return prix_effectif(article.product)

    def get_stock_disponible(self, article):
        """R-1 : le stock qui fait foi — la déclinaison si la ligne en
        porte une, la fiche sinon."""
        return (
            article.variante.stock
            if article.variante_id
            else article.product.stock
        )

    def get_prix_barre(self, article):
        """Le prix normal, affiché barré quand la promo est active."""
        from apps.catalog.services import promo_active

        return article.product.price if promo_active(article.product) else None

    def get_sous_total(self, article):
        """Ventes flash : le panier affiche le prix effectif (promo
        active = prix barré), comme la commande le facturera."""
        return prix_effectif(article.product) * article.quantite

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
        """RG-01 : le total affiché vient du backend, prix promos
        compris (même source de vérité que passer_commande)."""
        total = sum(
            prix_effectif(a.product) * a.quantite
            for a in panier.articles.select_related("product").all()
        )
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
            "variante_nom",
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
    # Coupons : la trace lisible de la remise (déjà dans les lignes).
    coupon_code = serializers.CharField(
        source="coupon.code", read_only=True, default=None
    )
    # Transporteurs (3.5) : frais et choix figés (RG-03).
    zone_nom = serializers.CharField(read_only=True)
    frais_livraison = serializers.SerializerMethodField()
    point_retrait_nom = serializers.CharField(read_only=True)

    def get_frais_livraison(self, commande):
        return commande.frais_livraison
    # Lot 8 : le paiement EN COURS de la commande (ou None) — la page
    # /paiement/<reference> reprend une tentative existante au lieu d'en
    # créer une deuxième (idempotence RG-06 côté utilisateur).
    paiement_actif = serializers.SerializerMethodField()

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
            "coupon_code",
            "remise",
            "zone_nom",
            "frais_livraison",
            "point_retrait_nom",
            "created_at",
            "lignes",
            "paiement_actif",
        )
        read_only_fields = fields

    def get_paiement_actif(self, commande):
        paiement = (
            commande.paiements.exclude(
                statut__in=("echouee", "annulee", "confirmee")
            )
            .order_by("-created_at")
            .first()
        )
        if paiement is None:
            return None
        return {
            "id": paiement.id,
            "statut": paiement.statut,
            "canal": paiement.canal,
            "mode": paiement.mode,
            "url_facture": paiement.url_facture,
        }


class PasserCommandeSerializer(serializers.Serializer):
    """Entrée du POST /commandes/ — le contenu vient du panier, jamais du client.

    Lot 8 (CDC §14 : validation stricte) : les textes libres sont
    sanitisés (anti-XSS stocké, cf. apps/core/validation.py) et le
    téléphone est normalisé avant d'atteindre la commande.
    """

    adresse = serializers.CharField(min_length=5, max_length=500)
    telephone = serializers.CharField(min_length=6, max_length=20)
    note = serializers.CharField(
        max_length=1000, required=False, allow_blank=True, default=""
    )
    # Coupons : le code est REVALIDÉ par passer_commande (RG-01) — le
    # front ne transmet qu'une intention, jamais une remise calculée.
    code_coupon = serializers.CharField(
        max_length=30, required=False, allow_blank=True, default=""
    )
    # Transporteurs (3.5) : idem — le front transmet la zone ou le
    # point CHOISI, jamais un montant de livraison.
    zone_id = serializers.IntegerField(
        required=False, allow_null=True, min_value=1
    )
    point_retrait_id = serializers.IntegerField(
        required=False, allow_null=True, min_value=1
    )

    def validate_adresse(self, valeur):
        propre = nettoyer_texte(valeur, longueur_max=500)
        if len(propre) < 5:
            raise serializers.ValidationError(
                "Indique une adresse de livraison complète."
            )
        return propre

    def validate_telephone(self, valeur):
        propre = normaliser_telephone(valeur)
        if len(propre.replace(" ", "").replace("-", "")) < 6:
            raise serializers.ValidationError(
                "Indique un téléphone de contact valide."
            )
        return propre

    def validate_note(self, valeur):
        return nettoyer_texte(valeur, longueur_max=1000)
