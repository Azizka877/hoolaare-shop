# -*- coding: utf-8 -*-
"""Services de l'app reports — dépôt et traitement des signalements.

Règles (CDC §4, §6, §9 ; S-1 à S-5 ; RG-10) :
  - le dépôt exige un utilisateur connecté, une cible qui existe
    (résolue par la vue → 404) et un motif connu ;
  - S-2 : pas d'auto-signalement (son propre contenu) → 400 ;
  - S-1 : un seul signalement EN ATTENTE par (utilisateur, cible) → 400 ;
  - S-4 / RG-10 : la décision (traiter / rejeter) est réservée aux
    administrateurs (contrôle en amont par la permission), MOTIVÉE,
    tracée (décide_par + date) et idempotente : un rejeu identique ne
    change rien (RG-06), une action contraire est refusée ;
  - tout texte libre passe par apps.core.validation.nettoyer_texte
    (anti-XSS stocké, CDC §14).
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.catalog.models import Product
from apps.core.validation import nettoyer_texte
from apps.reviews.models import Avis
from apps.stores.models import Store

from .models import Signalement


def creer_signalement(*, signaleur, cible, objet, motif, details=""):
    """Dépose un signalement sur une cible déjà résolue (S-1, S-2).

    `objet` est le Product / Store / Avis visé — la vue l'a résolu
    (404 si absent). Lève ValidationError (→ 400 côté API), retourne
    le Signalement créé.
    """
    motif = motif if motif in Signalement.Motif.values else Signalement.Motif.AUTRE
    details = nettoyer_texte(details, longueur_max=2000)

    if cible == Signalement.Cible.PRODUIT:
        if not isinstance(objet, Product):
            raise ValidationError("Cible produit attendue.")
        if objet.store.seller_id == signaleur.pk:  # S-2
            raise ValidationError(
                "Vous ne pouvez pas signaler votre propre produit."
            )
        deja_la = Signalement.objects.filter(
            signaleur=signaleur,
            produit=objet,
            statut=Signalement.Statut.EN_ATTENTE,
        ).exists()
    elif cible == Signalement.Cible.BOUTIQUE:
        if not isinstance(objet, Store):
            raise ValidationError("Cible boutique attendue.")
        if objet.seller_id == signaleur.pk:  # S-2
            raise ValidationError(
                "Vous ne pouvez pas signaler votre propre boutique."
            )
        deja_la = Signalement.objects.filter(
            signaleur=signaleur,
            boutique=objet,
            statut=Signalement.Statut.EN_ATTENTE,
        ).exists()
    elif cible == Signalement.Cible.AVIS:
        if not isinstance(objet, Avis):
            raise ValidationError("Cible avis attendue.")
        if objet.acheteur_id == signaleur.pk:  # S-2
            raise ValidationError(
                "Vous ne pouvez pas signaler votre propre avis."
            )
        deja_la = Signalement.objects.filter(
            signaleur=signaleur,
            avis=objet,
            statut=Signalement.Statut.EN_ATTENTE,
        ).exists()
    else:
        raise ValidationError("Cible inconnue : " + str(cible))

    if deja_la:  # S-1
        raise ValidationError(
            "Vous avez déjà un signalement en attente sur ce contenu."
        )

    champ_cible = {
        Signalement.Cible.PRODUIT: "produit",
        Signalement.Cible.BOUTIQUE: "boutique",
        Signalement.Cible.AVIS: "avis",
    }[cible]
    return Signalement.objects.create(
        signaleur=signaleur,
        motif=motif,
        details=details,
        **{champ_cible: objet},
    )


@transaction.atomic
def trancher_signalement(*, signalement, admin, action, decision_motif):
    """Décision d'un administrateur (S-4 / RG-10) : traiter ou rejeter.

    Idempotence RG-06 : un rejeu de la MÊME action ne change rien
    (l'état demandé est déjà celui du signalement) ; une action
    contraire sur un signalement déjà tranché est refusée (la trace
    reste immuable). Lève ValidationError (→ 400 côté API).
    """
    decision_motif = nettoyer_texte(decision_motif, longueur_max=1000)
    if not decision_motif:
        raise ValidationError("RG-10 : la décision doit être motivée.")

    if action == "traiter":
        cible_statut = Signalement.Statut.TRAITE
    elif action == "rejeter":
        cible_statut = Signalement.Statut.REJETE
    else:
        raise ValidationError("Action inconnue : " + str(action))

    if signalement.statut != Signalement.Statut.EN_ATTENTE:
        if signalement.statut == cible_statut:
            return signalement  # rejeu identique : rien à faire
        raise ValidationError(
            "Ce signalement a déjà été tranché : "
            + signalement.get_statut_display() + "."
        )

    signalement.statut = cible_statut
    signalement.decision_motif = decision_motif
    signalement.decide_par = admin
    signalement.date_decision = timezone.now()
    signalement.save(
        update_fields=[
            "statut",
            "decision_motif",
            "decide_par",
            "date_decision",
            "updated_at",
        ]
    )
    return signalement