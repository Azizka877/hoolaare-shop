# -*- coding: utf-8 -*-
"""Services des coupons — les vues ne décident rien.

Tout est revalidé AU MOMENT DE LA COMMANDE (RG-01, comme le stock) :
un code vérifié dans le panier peut très bien avoir expiré entre-temps.
La remise est écrite dans les lignes (C-5) : le total de la commande
reste la somme de ses lignes — l'escrow ne change pas.
"""

from decimal import Decimal, ROUND_HALF_UP

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.orders.models import Order, OrderItem

from .models import Coupon, UtilisationCoupon

CENTIME = Decimal("0.01")


def _verrouiller_coupon(code):
    """Le coupon sous verrou d'écriture (course de deux commandes)."""
    coupon = (
        Coupon.objects.select_for_update()
        .filter(code=(code or "").strip().upper())
        .first()
    )
    if coupon is None:
        raise ValidationError("Ce code n'existe pas.")
    return coupon


def valider_coupon(utilisateur, coupon, lignes):
    """Vérifie TOUTES les règles (C-2 à C-4) — lève ValidationError
    avec la règle citée. `lignes` : les OrderItem candidates (non
    encore créées), la remise se calcule sur leur sous-total.

    Retourne le montant de la remise (Decimal, quantifié au centime).
    """
    maintenant = timezone.now()

    if not coupon.is_active:
        raise ValidationError("Ce code promo n'est plus actif.")
    if coupon.expire_le <= maintenant:
        raise ValidationError("Ce code promo a expiré.")
    if coupon.limite_globale is not None and (
        coupon.nb_utilisations >= coupon.limite_globale
    ):
        raise ValidationError("Ce code promo a atteint sa limite d'utilisations.")

    # Les lignes concernées : celles de la boutique émettrice (un code
    # boutique ne s'applique qu'à elle), toutes les lignes si global.
    if coupon.boutique_id:
        concernees = [
            l for l in lignes if l.product.store_id == coupon.boutique_id
        ]
        if not concernees:
            raise ValidationError(
                "Ce code ne s'applique qu'à la boutique « "
                + coupon.boutique.name
                + " » — elle n'est pas dans ton panier."
            )
    else:
        concernees = list(lignes)

    deja_utilise = UtilisationCoupon.objects.filter(
        coupon=coupon, utilisateur=utilisateur
    ).count()
    if deja_utilise >= coupon.limite_par_utilisateur:
        raise ValidationError(
            "Tu as déjà utilisé ce code promo "
            f"{coupon.limite_par_utilisateur} fois."
        )

    sous_total = sum(
        (l.prix_unitaire * l.quantite for l in concernees), Decimal("0")
    )
    if sous_total <= 0:
        raise ValidationError("Ton panier est vide pour ce code promo.")

    remise = sous_total * coupon.remise_percent / Decimal("100")
    if coupon.plafond_fcfa is not None:
        remise = min(remise, coupon.plafond_fcfa)
    remise = remise.quantize(CENTIME, rounding=ROUND_HALF_UP)
    if remise <= 0:
        raise ValidationError("La remise de ce code est de 0 FCFA ici.")
    return remise


def appliquer_aux_lignes(coupon, lignes, remise):
    """Écrit la remise DANS les lignes concernées (C-5).

    Réduction au prorata du sous-total de chaque ligne, le reliquat
    (arrondis) imputé à la dernière ligne : la somme des réductions
    vaut EXACTEMENT la remise — le total commande = somme des lignes.
    """
    if coupon.boutique_id:
        concernees = [l for l in lignes if l.product.store_id == coupon.boutique_id]
    else:
        concernees = list(lignes)

    sous_total = sum(
        (l.prix_unitaire * l.quantite for l in concernees), Decimal("0")
    )
    applique = Decimal("0")
    for position, ligne in enumerate(concernees):
        part_ligne = ligne.prix_unitaire * ligne.quantite
        if position == len(concernees) - 1:
            reduction = remise - applique  # reliquat exact
        else:
            reduction = (part_ligne * remise / sous_total).quantize(
                CENTIME, rounding=ROUND_HALF_UP
            )
            applique += reduction
        # La réduction se répartit sur les quantités : on réduit le
        # prix unitaire, la quantité reste l'entier commandé.
        nouveau_prix = (
            (part_ligne - reduction) / ligne.quantite
        ).quantize(CENTIME, rounding=ROUND_HALF_UP)
        if nouveau_prix <= 0:
            nouveau_prix = CENTIME  # jamais gratuit (C-2)
        ligne.prix_unitaire = nouveau_prix


@transaction.atomic
def consommer(utilisateur, coupon, commande):
    """Trace l'utilisation + incrément (une seule fois par commande).

    Idempotent (RG-06) : si la trace existe déjà (commande déjà
    comptée), le compteur ne bouge pas.
    """
    utilisation, cree = UtilisationCoupon.objects.get_or_create(
        coupon=coupon, utilisateur=utilisateur, commande=commande
    )
    if cree:
        Coupon.objects.filter(pk=coupon.pk).update(
            nb_utilisations=F("nb_utilisations") + 1
        )
    return utilisation
