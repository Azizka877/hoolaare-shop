"""Modèles de l'app orders — panier et commande (CDC §6, §11, §12).

RG-01 : une commande conserve un INSTANTANÉ du titre, du prix et de la
description du produit au moment de l'achat (OrderItem) — une
modification ultérieure de la fiche produit ne change jamais une
commande passée (RG-03).
RG-08 : le statut de la commande est distinct des statuts de paiement
(app payments, lot suivant) et de livraison (app shipments).
"""

from django.conf import settings
from django.db import models

from apps.catalog.models import Product
from apps.core.models import TimeStampedModel


class Cart(TimeStampedModel):
    """Panier d'un utilisateur connecté (OneToOne : un panier par compte)."""

    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="panier",
        verbose_name="Propriétaire",
    )

    class Meta:
        verbose_name = "Panier"
        verbose_name_plural = "Paniers"

    def __str__(self):
        return f"Panier de {self.owner.username}"


class CartItem(TimeStampedModel):
    """Ligne de panier : un produit (ou une de ses VARIANTES), une
    quantité.

    Le prix N'EST PAS stocké ici : il est toujours relu du Product au
    moment de l'affichage ET de la commande — le panier ne peut jamais
    servir à contourner le prix du backend (CDC §8).
    """

    cart = models.ForeignKey(
        Cart, on_delete=models.CASCADE, related_name="articles"
    )
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="paniers"
    )
    # Variantes (Niveau 2) : null = le produit sans déclinaison
    # (comportement d'avant, inchangé). Deux contraintes partielles :
    # un produit simple reste une seule ligne (cumul), un produit à
    # variantes a une ligne par (produit, variante).
    variante = models.ForeignKey(
        "catalog.ProductVariante",
        on_delete=models.CASCADE,
        related_name="articles_panier",
        null=True,
        blank=True,
    )
    quantite = models.PositiveIntegerField("Quantité", default=1)

    class Meta:
        verbose_name = "Article de panier"
        verbose_name_plural = "Articles de panier"
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=("cart", "product"),
                condition=models.Q(variante__isnull=True),
                name="panier_produit_sans_variante_unique",
            ),
            models.UniqueConstraint(
                fields=("cart", "product", "variante"),
                condition=models.Q(variante__isnull=False),
                name="panier_produit_variante_unique",
            ),
            models.CheckConstraint(
                condition=models.Q(quantite__gt=0),
                name="panier_quantite_positive",
            ),
        ]

    def __str__(self):
        nom = self.product.title
        if self.variante_id:
            nom += " (" + self.variante.nom + ")"
        return f"{self.quantite} × {nom}"


class ZoneLivraison(TimeStampedModel):
    """Une zone tarifaire de livraison (feuille de route 3.5).

    La plateforme définit les zones et leurs frais : Dakar centre
    1 000 FCFA, banlieue 2 000, Thiès 2 500… Les intégrations tierces
    (Yobante, Diass) viendront PLUS TARD brancher leurs tarifs sur ce
    modèle — le champ transporteur reste côté Livraison (réservé).
    """

    nom = models.CharField("Nom de la zone", max_length=100, unique=True)
    cout = models.DecimalField(
        "Frais de livraison (FCFA)", max_digits=12, decimal_places=2
    )
    delai_indicatif = models.CharField(
        "Délai indicatif", max_length=60, blank=True, default=""
    )
    is_active = models.BooleanField("Active", default=True)

    class Meta:
        verbose_name = "Zone de livraison"
        verbose_name_plural = "Zones de livraison"
        ordering = ["cout", "nom"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(cout__gte=0), name="zone_cout_positif"
            ),
        ]

    def __str__(self):
        detail = f" — {self.cout} FCFA"
        if self.delai_indicatif:
            detail += f" ({self.delai_indicatif})"
        return self.nom + detail


class PointRetrait(TimeStampedModel):
    """Un relais de quartier où retirer son colis (Wari, boutique…).

    Le paiement des frais suit la ZONE du point — l'acheteur qui
    choisit un relais paie le tarif de la zone couverte.
    """

    zone = models.ForeignKey(
        ZoneLivraison,
        on_delete=models.PROTECT,
        related_name="points_retrait",
        verbose_name="Zone couverte",
    )
    nom = models.CharField("Nom du relais", max_length=100)
    adresse = models.TextField("Adresse du relais")
    contact = models.CharField("Contact sur place", max_length=30, blank=True, default="")
    is_active = models.BooleanField("Actif", default=True)

    class Meta:
        verbose_name = "Point de retrait"
        verbose_name_plural = "Points de retrait"
        ordering = ["zone__nom", "nom"]
        constraints = [
            models.UniqueConstraint(
                fields=("zone", "nom"), name="point_retrait_unique_par_zone"
            ),
        ]

    def __str__(self):
        return f"{self.nom} ({self.zone.nom})"


class Order(TimeStampedModel):
    """Commande (CDC §11 : brouillon → payée → livrée → terminée…).

    Le lot 7 s'arrête à la création : la commande naît
    « en_attente_paiement ». Le lot 8 (app payments) fera avancer ce
    statut après confirmation serveur du prestataire (RG-02).
    """

    class Statut(models.TextChoices):
        EN_ATTENTE_PAIEMENT = "en_attente_paiement", "En attente de paiement"
        PAYEE = "payee", "Payée — fonds protégés"
        ACCEPTEE = "acceptee", "Acceptée"
        EN_PREPARATION = "en_preparation", "En préparation"
        EXPEDIEE = "expediee", "Expédiée"
        LIVREE = "livree", "Livrée"
        TERMINEE = "terminee", "Terminée"
        ANNULEE = "annulee", "Annulée"
        EN_LITIGE = "en_litige", "En litige"
        RETOURNEE = "retournee", "Retournée"

    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="commandes",
        verbose_name="Acheteur",
    )
    reference = models.CharField(
        "Référence", max_length=30, unique=True, blank=True, db_index=True
    )
    statut = models.CharField(
        max_length=20, choices=Statut.choices, default=Statut.EN_ATTENTE_PAIEMENT
    )
    # Instantanés de la demande de livraison (CDC §5.1 : adresse ou point
    # de retrait) — figés à la commande, jamais modifiés par le vendeur.
    adresse = models.TextField("Adresse de livraison")
    telephone = models.CharField("Téléphone de contact", max_length=20)
    note = models.TextField("Note pour le vendeur", blank=True, default="")
    # Total calculé au moment de la commande depuis les instantanés des
    # lignes — une seule source de vérité, jamais recalculée après coup.
    total = models.DecimalField("Total (FCFA)", max_digits=12, decimal_places=2)
    # Coupons (Niveau 2) : la remise est DÉJÀ dans les lignes (prix
    # unitaires réduits) — ces deux champs sont la TRACE lisible de
    # l'opération pour l'acheteur et la boutique. RG-03 : figés à la
    # commande, même si le code est désactivé ensuite.
    coupon = models.ForeignKey(
        "coupons.Coupon",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="commandes",
        verbose_name="Coupon appliqué",
    )
    remise = models.DecimalField(
        "Remise du coupon (FCFA)",
        max_digits=12,
        decimal_places=2,
        default=0,
    )
    # Transporteurs (Niveau 3.5) : la zone tarifaire choisie et ses
    # frais, FIGÉS à la commande (RG-03 — la zone peut changer de prix
    # ensuite, la commande paie ce qui était affiché). Le total devient
    # lignes − remise + frais_livraison : le PAIEMENT facture tout, les
    # reversements attendus suivent commande.total (le vendeur encaisse
    # la livraison et règle le transporteur), les analytics vendeur
    # restent basés lignes (les frais ne sont pas du chiffre d'affaires).
    zone = models.ForeignKey(
        ZoneLivraison,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="commandes",
        verbose_name="Zone de livraison",
    )
    zone_nom = models.CharField(
        "Zone (instantané)", max_length=100, blank=True, default=""
    )
    frais_livraison = models.DecimalField(
        "Frais de livraison (FCFA)", max_digits=12, decimal_places=2, default=0
    )
    point_retrait = models.ForeignKey(
        PointRetrait,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="commandes",
        verbose_name="Point de retrait",
    )
    point_retrait_nom = models.CharField(
        "Point de retrait (instantané)", max_length=100, blank=True, default=""
    )

    class Meta:
        verbose_name = "Commande"
        verbose_name_plural = "Commandes"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.reference} — {self.buyer.username} ({self.get_statut_display()})"


class OrderItem(TimeStampedModel):
    """Ligne de commande : instantané RG-01 des données du produit.

    Le lien vers Product est PROTECT (traçabilité) mais TOUT ce qui est
    affiché à l'acheteur vient des colonnes figées ci-dessous : même si
    le vendeur renomme son produit ou change son prix, la commande
    conserve ce qui a été vendu (RG-03).
    """

    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, related_name="lignes"
    )
    product = models.ForeignKey(
        Product, on_delete=models.PROTECT, related_name="commandes"
    )
    # Variantes (Niveau 2) : la déclinaison commandée, figée par son
    # nom dans variante_nom (RG-03) — même si elle est désactivée puis
    # renommée après la commande, la trace reste exacte.
    variante = models.ForeignKey(
        "catalog.ProductVariante",
        on_delete=models.PROTECT,
        related_name="lignes",
        null=True,
        blank=True,
    )
    variante_nom = models.CharField(
        "Variante (instantané)", max_length=100, blank=True, default=""
    )
    titre = models.CharField("Titre (instantané)", max_length=150)
    description = models.TextField("Description (instantané)", blank=True)
    prix_unitaire = models.DecimalField(
        "Prix unitaire (instantané)", max_digits=12, decimal_places=2
    )
    quantite = models.PositiveIntegerField("Quantité")

    class Meta:
        verbose_name = "Ligne de commande"
        verbose_name_plural = "Lignes de commande"
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantite__gt=0),
                name="commande_quantite_positive",
            ),
        ]

    def __str__(self):
        return f"{self.quantite} × {self.titre} @ {self.prix_unitaire} FCFA"
