from django.db import models

from apps.core.models import TimeStampedModel


class Category(models.Model):
    """Catégories et sous-catégories (CDC §12)."""

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="children",
    )
    icon = models.CharField(max_length=50, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Catégorie"
        verbose_name_plural = "Catégories"
        ordering = ["name"]

    def __str__(self):
        if self.parent:
            return f"{self.parent.name} > {self.name}"
        return self.name


class Product(models.Model):
    """Produit (CDC §12 : boutique, titre, description, prix, état, catégorie, disponibilité, statut).

    RG-01/03 : le prix affiché provient uniquement du backend (une seule source de
    vérité) et les données commandées sont figées dans orders.OrderItem — le vendeur
    ne peut pas les modifier rétroactivement.
    """

    class Etat(models.TextChoices):
        NEUF = "neuf", "Neuf"
        OCCASION = "occasion", "Occasion"

    class Statut(models.TextChoices):
        BROUILLON = "brouillon", "Brouillon"
        PUBLIE = "publie", "Publié"
        ARCHIVE = "archive", "Archivé"

    store = models.ForeignKey(
        "stores.Store", on_delete=models.CASCADE, related_name="products"
    )
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="products"
    )
    title = models.CharField("Titre", max_length=150)
    # SEO (Niveau 2) : unique — slug_produit_unique() garantit les
    # doublons titrés (bazin-riche, bazin-riche-2…) ; la migration de
    # données 0007 dédoublonne l'existant avant la contrainte.
    slug = models.SlugField(max_length=180, unique=True, blank=True)
    description = models.TextField(blank=True)
    mots_cles = models.CharField(
        "Mots-clés",
        max_length=300,
        blank=True,
        default="",
        help_text="Synonymes séparés par des virgules : troupeau, troupeaux, animal…",
    )
    price = models.DecimalField("Prix (FCFA)", max_digits=12, decimal_places=2)
    # Fonctionnalité « Coupons & ventes flash » : prix barré. Le prix
    # EFFECTIF (utilisé par le panier et la commande, RG-01) est
    # prix_promo quand la promotion est active, sinon price — voir
    # apps.catalog.services.prix_effectif, source unique de vérité.
    prix_promo = models.DecimalField(
        "Prix promo (FCFA)",
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Prix barré de la vente flash — vide = pas de promo.",
    )
    fin_promo = models.DateTimeField(
        "Fin de la promo",
        null=True,
        blank=True,
        help_text="Date/heure de fin — la promo s'arrête toute seule.",
    )
    etat = models.CharField("État", max_length=10, choices=Etat.choices, default=Etat.NEUF)
    stock = models.PositiveIntegerField("Quantité disponible", default=0)
    is_available = models.BooleanField("Disponible", default=True)
    statut = models.CharField(max_length=12, choices=Statut.choices, default=Statut.BROUILLON)
    # Fonctionnalité n°4 — preuve sociale : compteur de vues de la fiche
    # (incrémenté par la vue détail en UN update atomique F(), jamais
    # côté client — un compteur piloté par le front ne vaudrait rien).
    nb_vues = models.PositiveIntegerField("Vues de la fiche", default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Produit"
        verbose_name_plural = "Produits"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(price__gt=0),
                name="product_prix_positif",
            ),
        ]

    def __str__(self):
        return f"{self.title} — {self.price} FCFA"


class ProductVariante(TimeStampedModel):
    """Une déclinaison d'un produit (feuille de route Niveau 2) :
    taille, couleur… — le bazin brodé S/M/L/bleu/rouge reste UNE fiche
    au lieu de cinq.

      R-1  dès qu'une fiche a des variantes ACTIVES, le stock de la
           VARIANTE fait foi : le stock de la fiche ne sert plus à la
           commande (panier et commande décrémentent la variante) ;
      R-2  le prix de la variante est optionnel : sans prix, c'est le
           prix EFFECTIF de la fiche (promo comprise) qui s'applique ;
      R-3  le nom est unique par fiche ; le catalogue public ne montre
           que les variantes actives ;
      R-4  « supprimer » = désactiver : les commandes passées gardent
           leur instantané variante_nom (RG-03) et le FK est PROTECT.
    """

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="variantes",
        verbose_name="Produit",
    )
    nom = models.CharField(
        "Nom (ex : Taille M — Bleu)", max_length=100
    )
    attributs = models.JSONField(
        "Attributs",
        default=dict,
        blank=True,
        help_text="Ex : {\"taille\": \"M\", \"couleur\": \"bleu\"}.",
    )
    prix = models.DecimalField(
        "Prix spécifique (FCFA)",
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Vide = prix effectif de la fiche (promo comprise).",
    )
    stock = models.PositiveIntegerField("Stock de la variante", default=0)
    is_active = models.BooleanField("Active", default=True)

    class Meta:
        verbose_name = "Variante de produit"
        verbose_name_plural = "Variantes de produit"
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=("product", "nom"),
                name="variante_nom_unique_par_produit",
            ),
            models.CheckConstraint(
                condition=models.Q(stock__gte=0),
                name="variante_stock_positif",
            ),
        ]

    def __str__(self):
        return f"{self.product.title} — {self.nom}"

    def stock_disponible(self):
        """R-1 : le stock qui fait foi pour la commande."""
        return self.stock


class ProductMedia(models.Model):
    """Images/vidéos du produit, ordre d'affichage et métadonnées (CDC §12)."""

    class TypeMedia(models.TextChoices):
        IMAGE = "image", "Image"
        VIDEO = "video", "Vidéo"

    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="media"
    )
    file = models.FileField(upload_to="produits/%Y/%m/")
    media_type = models.CharField(
        "Type de média",
        max_length=10,
        choices=TypeMedia.choices,
        default=TypeMedia.IMAGE,
    )
    position = models.PositiveSmallIntegerField("Ordre d'affichage", default=0)
    metadata = models.JSONField(default=dict, blank=True)  # dimensions, taille, durée…
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Média produit"
        verbose_name_plural = "Médias produits"
        ordering = ["position", "id"]

    def __str__(self):
        return f"{self.product.title} — {self.media_type} #{self.position}"
