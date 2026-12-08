# -*- coding: utf-8 -*-
"""Services avis vérifiés — la règle RG-09 vit ICI, pas dans les vues."""

from django.core.exceptions import ValidationError

from apps.orders.models import Order, OrderItem

from .models import Avis

# « Commande effectivement réalisée » (RG-09) : livrée — preuve de
# remise exigée par RG-07 — ou terminée (inspection passée, fonds
# reversés). Une commande annulée, retournée ou en litige ne donne
# JAMAIS droit à un avis.
STATUTS_REALISEES = (Order.Statut.LIVREE, Order.Statut.TERMINEE)


def commandes_eligibles(acheteur, produit):
    """Commandes réalisées de cet acheteur contenant ce produit, pas
    encore évaluées — la liste exacte que le front propose au formulaire."""
    commandes = {}
    for ligne in OrderItem.objects.filter(
        product=produit,
        order__buyer=acheteur,
        order__statut__in=STATUTS_REALISEES,
    ).select_related("order"):
        commandes.setdefault(ligne.order, ligne)
    deja_evaluees = set(
        Avis.objects.filter(acheteur=acheteur, produit=produit).values_list(
            "commande_id", flat=True
        )
    )
    return [commande for commande in commandes if commande.id not in deja_evaluees]


def publier_avis(acheteur, produit, reference, note, commentaire=""):
    """Publication d'un avis — chaque refus cite la règle qui s'applique."""
    try:
        commande = Order.objects.get(reference=reference)
    except Order.DoesNotExist:
        raise ValidationError("Commande introuvable.")
    if commande.buyer_id != acheteur.id:
        raise ValidationError(
            "RG-09 : seul l'acheteur de la commande peut la noter."
        )
    if commande.statut not in STATUTS_REALISEES:
        raise ValidationError(
            "RG-09 : l'avis exige une commande effectivement réalisée "
            "(livrée ou terminée). Statut actuel : "
            + commande.get_statut_display() + "."
        )
    if not commande.lignes.filter(product=produit).exists():
        raise ValidationError(
            "RG-09 : ce produit ne figure pas dans la commande citée."
        )
    if Avis.objects.filter(commande=commande, produit=produit).exists():
        raise ValidationError(
            "Vous avez déjà évalué ce produit pour cette commande."
        )
    if not isinstance(note, int) or not 1 <= note <= 5:
        raise ValidationError("La note doit être un entier de 1 à 5.")
    return Avis.objects.create(
        commande=commande,
        produit=produit,
        acheteur=acheteur,
        note=note,
        commentaire=(commentaire or "").strip()[:2000],
    )
