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


def _valider_variante(produit, variante):
    """La variante appartient bien à CE produit et reste active."""
    if variante.product_id != produit.pk:
        raise ValidationError(
            "Cette déclinaison n'appartient pas à ce produit."
        )
    if not variante.is_active:
        raise ValidationError("Cette déclinaison n'est plus disponible.")


def _stock_de(article):
    """R-1 : le stock qui fait foi — celui de la VARIANTE si la ligne en
    porte une, sinon celui de la fiche (produit sans variantes)."""
    return (
        article.variante.stock if article.variante_id else article.product.stock
    )


def ajouter_article(utilisateur, produit, quantite=1, variante=None):
    """Ajoute (ou cumule) un produit — ou l'une de ses variantes — dans
    le panier, dans la limite du stock qui fait foi (R-1)."""
    _valider_ajout(produit, utilisateur)
    if variante is not None:
        _valider_variante(produit, variante)
    if quantite < 1:
        raise ValidationError("La quantité doit être au moins 1.")
    panier = obtenir_panier(utilisateur)
    article, cree = CartItem.objects.get_or_create(
        cart=panier,
        product=produit,
        variante=variante,
        defaults={"quantite": quantite},
    )
    if not cree:
        article.quantite += quantite
    stock = variante.stock if variante is not None else produit.stock
    libelle = produit.title + (
        " — " + variante.nom if variante is not None else ""
    )
    if article.quantite > stock:
        raise ValidationError(
            f"Stock insuffisant : {stock} disponible(s) pour « {libelle} »."
        )
    article.save()
    return article


def modifier_quantite(utilisateur, article_id, quantite):
    """Change la quantité d'une ligne (stock revalidé) ; 0 supprime la ligne."""
    panier = obtenir_panier(utilisateur)
    try:
        article = panier.articles.select_related(
            "product", "variante"
        ).get(pk=article_id)
    except CartItem.DoesNotExist:
        raise ValidationError("Cet article n'est pas dans votre panier.")
    if quantite < 0:
        raise ValidationError("La quantité ne peut pas être négative.")
    if quantite == 0:
        article.delete()
        return None
    stock = _stock_de(article)  # R-1 : variante si présente, fiche sinon
    if quantite > stock:
        raise ValidationError(f"Stock insuffisant : {stock} disponible(s).")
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
def passer_commande(
    utilisateur,
    *,
    adresse,
    telephone,
    note="",
    code_coupon="",
    zone_id=None,
    point_retrait_id=None,
):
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
        panier.articles.select_related(
            "product", "product__store", "variante"
        ).order_by("created_at")
    )
    if not articles:
        raise ValidationError("Votre panier est vide.")

    # Transporteurs (3.5) : la zone tarifaire est REVALIDÉE ici (RG-01)
    # — le front n'envoie qu'un identifiant, jamais un montant. Le
    # point de retrait impose SA zone (l'acheteur ne choisit pas le
    # tarif d'un relais d'une autre zone). RG-03 : nom + frais figés.
    from .models import PointRetrait, ZoneLivraison

    point_retrait = None
    zone = None
    if point_retrait_id is not None:
        point_retrait = PointRetrait.objects.filter(
            pk=point_retrait_id, is_active=True, zone__is_active=True
        ).first()
        if point_retrait is None:
            raise ValidationError("Ce point de retrait n'est plus disponible.")
        zone = point_retrait.zone
        adresse = f"{point_retrait.nom} — {point_retrait.adresse}"
    elif zone_id is not None:
        zone = ZoneLivraison.objects.filter(
            pk=zone_id, is_active=True
        ).first()
        if zone is None:
            raise ValidationError("Cette zone de livraison n'est plus disponible.")

    produit_ids = [a.product_id for a in articles]
    produits_verrouilles = {
        p.pk: p
        for p in Product.objects.select_for_update().filter(pk__in=produit_ids)
    }
    # Variantes (Niveau 2) : verrou d'écriture sur les déclinaisons
    # commandées — deux acheteurs sur le dernier « Taille M » ne peuvent
    # pas passer tous les deux (même garantie que pour le stock fiche).
    variante_ids = [a.variante_id for a in articles if a.variante_id]
    variantes_verrouillees = {}
    if variante_ids:
        from apps.catalog.models import ProductVariante

        variantes_verrouillees = {
            v.pk: v
            for v in ProductVariante.objects.select_for_update().filter(
                pk__in=variante_ids
            )
        }

    # Barga (Niveau 3.1) : les offres ACCEPTÉES de cet acheteur sur ces
    # produits, verrouillées — deux commandes simultanées ne peuvent pas
    # consommer deux fois le même accord (B-4, même discipline stock).
    from apps.barga import services as barga

    offres_barga = barga.offres_verrouillees(utilisateur, produit_ids)

    lignes = []
    offres_a_consommer = []
    total = Decimal("0")
    for article in articles:
        produit = produits_verrouilles[article.product_id]
        _valider_ajout(produit, utilisateur)  # toujours publié, jamais le sien
        variante = (
            variantes_verrouillees.get(article.variante_id)
            if article.variante_id
            else None
        )
        if variante is None and article.variante_id:
            raise ValidationError(
                "Une déclinaison de ton panier n'existe plus."
            )
        if variante is not None:
            _valider_variante(produit, variante)  # R-1 : active + au bon produit
        stock = variante.stock if variante is not None else produit.stock
        if article.quantite > stock:
            libelle = produit.title + (
                " — " + variante.nom if variante is not None else ""
            )
            raise ValidationError(
                f"Stock insuffisant : {stock} disponible(s) pour "
                f"« {libelle} »."
            )
        # R-2 : prix de la variante s'il en a un, sinon prix effectif
        # de la fiche (promo comprise) — RG-01, relu au moment T.
        prix = (
            variante.prix
            if variante is not None and variante.prix
            else prix_effectif(produit)
        )
        # Barga : un prix NÉGOCIÉ accepté (et non expiré, non
        # consommé) remplace le prix affiché pour CET acheteur sur CE
        # produit/déclinaison — revalidé ici, sous verrou (RG-01).
        offre = barga.offre_pour(offres_barga, produit, variante)
        if offre is not None:
            offres_a_consommer.append(offre)
            prix = offre.montant
        lignes.append(
            OrderItem(
                product=produit,
                variante=variante,
                variante_nom=variante.nom if variante is not None else "",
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

    frais_livraison = zone.cout if zone is not None else Decimal("0")
    commande = Order.objects.create(
        buyer=utilisateur,
        adresse=adresse,
        telephone=telephone,
        note=note,
        total=total + frais_livraison,
        coupon=coupon_applique,
        remise=remise,
        zone=zone,
        zone_nom=zone.nom if zone else "",
        frais_livraison=frais_livraison,
        point_retrait=point_retrait,
        point_retrait_nom=point_retrait.nom if point_retrait else "",
    )
    commande.reference = _reference_commande(commande)
    commande.save(update_fields=["reference"])

    for ligne in lignes:
        ligne.order = commande
    OrderItem.objects.bulk_create(lignes)

    if coupon_applique is not None:  # trace + compteur (RG-06)
        coupons.consommer(utilisateur, coupon_applique, commande)

    # Barga : chaque offre utilisée est consommée (B-4 — un accord
    # vaut UN achat ; la commande qui paie au prix négocié l'épuise).
    for offre in offres_a_consommer:
        barga.consommer(offre)

    for article in articles:  # réservation du stock
        produit = produits_verrouilles[article.product_id]
        if article.variante_id:
            # R-1 : c'est le stock de la déclinaison qui est réservé —
            # la rupture de la fiche n'a plus de sens, celle de la
            # taille M prévient le vendeur avec son nom.
            variante = variantes_verrouillees[article.variante_id]
            variante.stock -= article.quantite
            rupture = variante.stock <= 0
            variante.save(update_fields=["stock"])
            if rupture:
                _prevenir_rupture(produit, variante.nom)
        else:
            produit.stock -= article.quantite
            rupture = produit.stock <= 0
            if rupture:
                produit.is_available = False
            produit.save(update_fields=["stock", "is_available"])
            if rupture:
                _prevenir_rupture(produit)

    panier.articles.all().delete()  # le panier est converti, il se vide
    return commande


def _prevenir_rupture(produit, nom_variante=None):
    """Fonctionnalité n°3 — alerte rupture au vendeur.

    Best effort (N-2) : une notification qui échoue ne fait jamais
    échouer la commande. Le vendeur est prévenu dès que la réservation
    épuise son dernier exemplaire — c'est lui qui réapprovisionne
    (is_available repasse à True quand il remonte le stock). Avec les
    variantes, c'est la DÉCLINAISON qui est nommée (le dernier « Taille
    M » parti n'épuise pas la fiche).
    """
    from apps.notifications.services import notifier

    if nom_variante:
        notifier(
            produit.store.seller,
            "rupture_stock",
            "Rupture de stock",
            f"« {produit.title} » ({nom_variante}) est épuisé — "
            f"réapprovisionne cette déclinaison ou désactive-la : les "
            f"acheteurs ne peuvent plus la commander.",
            "/vendeur",
        )
        return
    notifier(
        produit.store.seller,
        "rupture_stock",
        "Rupture de stock",
        f"« {produit.title} » est épuisé — ta fiche est passée "
        f"« momentanément indisponible ». Réapprovisionne-la vite : "
        f"les acheteurs ne peuvent plus commander.",
        "/vendeur",
    )
