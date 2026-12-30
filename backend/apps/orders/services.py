"""Services de l'app orders — toute la logique métier du panier et de la
commande (les vues DRF ne font qu'orchestrer, CDC §8 / conventions).

Règles appliquées :
  - le panier ne contient que des produits PUBLIÉS et disponibles ;
  - un vendeur ne commande pas son propre produit ;
  - passer_commande() revalide le stock sous verrou (select_for_update),
    décrémente le stock, écrit les instantanés RG-01 et vide le panier
    dans UNE transaction PostgreSQL — pas de commande à moitié créée ;
  - la commande naît « en_attente_paiement » (RG-08 : le paiement est
    un flux distinct, traité par l'app payments au lot suivant).
"""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.catalog.models import Product

from .models import Cart, CartItem, Order, OrderItem


def obtenir_panier(utilisateur):
    """Le panier du compte connecté, créé à la volée s'il n'existe pas."""
    panier, _ = Cart.objects.get_or_create(owner=utilisateur)
    return panier


def _valider_ajout(produit, utilisateur):
    """Un produit commandable : publié, disponible, pas le sien."""
    if produit.statut != "publie" or not produit.is_available:
        raise ValidationError("Ce produit n'est pas disponible à la vente.")
    if produit.store.seller_id == utilisateur.id:
        raise ValidationError("Vous ne pouvez pas commander votre propre produit.")


def ajouter_article(utilisateur, produit, quantite=1):
    """Ajoute (ou cumule) un produit dans le panier, dans la limite du stock."""
    _valider_ajout(produit, utilisateur)
    if quantite < 1:
        raise ValidationError("La quantité doit être au moins 1.")
    panier = obtenir_panier(utilisateur)
    article, cree = CartItem.objects.get_or_create(
        cart=panier,
        product=produit,
        defaults={"quantite": quantite},
    )
    if not cree:
        article.quantite += quantite
    if article.quantite > produit.stock:
        raise ValidationError(
            f"Stock insuffisant : {produit.stock} disponible(s) pour « {produit.title} »."
        )
    article.save()
    return article


def modifier_quantite(utilisateur, article_id, quantite):
    """Change la quantité d'une ligne (stock revalidé) ; 0 supprime la ligne."""
    panier = obtenir_panier(utilisateur)
    try:
        article = panier.articles.select_related("product").get(pk=article_id)
    except CartItem.DoesNotExist:
        raise ValidationError("Cet article n'est pas dans votre panier.")
    if quantite < 0:
        raise ValidationError("La quantité ne peut pas être négative.")
    if quantite == 0:
        article.delete()
        return None
    if quantite > article.product.stock:
        raise ValidationError(
            f"Stock insuffisant : {article.product.stock} disponible(s)."
        )
    article.quantite = quantite
    article.save()
    return article


def supprimer_article(utilisateur, article_id):
    """Retire une ligne du panier (idempotent : ligne absente = déjà retirée)."""
    panier = obtenir_panier(utilisateur)
    CartItem.objects.filter(cart=panier, pk=article_id).delete()


def vider_panier(utilisateur):
    """Vide entièrement le panier (après commande ou sur demande)."""
    panier = obtenir_panier(utilisateur)
    panier.articles.all().delete()


def _reference_commande(commande):
    """Référence lisible et unique : HOL-20261202-00042 (date + pk)."""
    return f"HOL-{commande.created_at:%Y%m%d}-{commande.pk:05d}"


@transaction.atomic
def passer_commande(utilisateur, *, adresse, telephone, note="", code_coupon=""):
    """Transforme le panier en commande (RG-01) et vide le panier.

    Le stock est décrémenté ici : la réservation naît avec la commande.
    Une annulation ultérieure (lot paiement) remettra la quantité en
    stock — jamais de décrément sans trace.

    Coupons : le code est REVALIDÉ au moment T (comme le stock) — un
    code vérifié dans le panier peut avoir expiré entre-temps. La
    remise est écrite dans les lignes (C-5) : total = somme des lignes.
    """
    from apps.catalog.services import prix_effectif
    from apps.coupons import services as coupons

    panier = obtenir_panier(utilisateur)
    articles = list(
        panier.articles.select_related("product", "product__store").order_by(
            "created_at"
        )
    )
    if not articles:
        raise ValidationError("Votre panier est vide.")

    produit_ids = [a.product_id for a in articles]
    produits_verrouilles = {
        p.pk: p
        for p in Product.objects.select_for_update().filter(pk__in=produit_ids)
    }

    lignes = []
    total = Decimal("0")
    for article in articles:
        produit = produits_verrouilles[article.product_id]
        _valider_ajout(produit, utilisateur)  # toujours publié, jamais le sien
        if article.quantite > produit.stock:
            raise ValidationError(
                f"Stock insuffisant : {produit.stock} disponible(s) pour "
                f"« {produit.title} »."
            )
        prix = prix_effectif(produit)  # RG-01 : relu du backend au moment T
        lignes.append(
            OrderItem(
                product=produit,
                titre=produit.title,
                description=produit.description,
                prix_unitaire=prix,
                quantite=article.quantite,
            )
        )
        total += prix * article.quantite

    # Coupon : revalidation complète sous verrou, puis écriture dans les
    # lignes (le total est recalculé depuis les lignes — jamais l'inverse).
    coupon_applique = None
    remise = Decimal("0")
    if code_coupon:
        coupon_applique = coupons._verrouiller_coupon(code_coupon)
        remise = coupons.valider_coupon(utilisateur, coupon_applique, lignes)
        coupons.appliquer_aux_lignes(coupon_applique, lignes, remise)
        total = sum(
            (l.prix_unitaire * l.quantite for l in lignes), Decimal("0")
        )

    commande = Order.objects.create(
        buyer=utilisateur,
        adresse=adresse,
        telephone=telephone,
        note=note,
        total=total,
        coupon=coupon_applique,
        remise=remise,
    )
    commande.reference = _reference_commande(commande)
    commande.save(update_fields=["reference"])

    for ligne in lignes:
        ligne.order = commande
    OrderItem.objects.bulk_create(lignes)

    if coupon_applique is not None:  # trace + compteur (RG-06)
        coupons.consommer(utilisateur, coupon_applique, commande)

    for article in articles:  # réservation du stock
        produit = produits_verrouilles[article.product_id]
        produit.stock -= article.quantite
        rupture = produit.stock <= 0
        if rupture:
            produit.is_available = False
        produit.save(update_fields=["stock", "is_available"])
        if rupture:
            _prevenir_rupture(produit)

    panier.articles.all().delete()  # le panier est converti, il se vide
    return commande


def _prevenir_rupture(produit):
    """Fonctionnalité n°3 — alerte rupture au vendeur.

    Best effort (N-2) : une notification qui échoue ne fait jamais
    échouer la commande. Le vendeur est prévenu dès que la réservation
    épuise son dernier exemplaire — c'est lui qui réapprovisionne
    (is_available repasse à True quand il remonte le stock).
    """
    from apps.notifications.services import notifier

    notifier(
        produit.store.seller,
        "rupture_stock",
        "Rupture de stock",
        f"« {produit.title} » est épuisé — ta fiche est passée "
        f"« momentanément indisponible ». Réapprovisionne-la vite : "
        f"les acheteurs ne peuvent plus commander.",
        "/vendeur",
    )
