# -*- coding: utf-8 -*-
"""Services barga — toute la logique de négociation.

Même discipline que le stock et les coupons : tout est REVALIDÉ au
moment de la commande (RG-01) — une offre vue dans le panier peut avoir
expiré entre-temps, le refus est propre et motivé.
"""

from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.catalog.services import prix_effectif
from apps.notifications.services import notifier

from .models import Offre

DELAI_REPONSE = timedelta(hours=48)  # une offre attend 48 h
DELAI_VERROU = timedelta(hours=24)  # un prix négocié tient 24 h (B-3)


def _prix_reference(produit, variante=None):
    """Le prix affiché de la cible (B-1) : celui de la déclinaison si
    l'offre en vise une, sinon le prix effectif de la fiche."""
    if variante is not None and variante.prix:
        return variante.prix
    return prix_effectif(produit)


def faire_offre(acheteur, produit, montant, variante=None):
    """L'acheteur propose un prix (B-1, B-2). Retourne l'Offre créée."""
    if produit.store.seller_id == acheteur.pk:
        raise ValidationError("On ne négocie pas sa propre boutique.")
    if produit.statut != "publie":
        raise ValidationError("Cette fiche n'est plus disponible.")
    if variante is not None:
        if variante.product_id != produit.pk:
            raise ValidationError(
                "Cette déclinaison n'appartient pas à ce produit."
            )
        if not variante.is_active:
            raise ValidationError("Cette déclinaison n'est plus disponible.")

    montant = Decimal(str(montant)).quantize(Decimal("0.01"))
    reference = _prix_reference(produit, variante)
    if montant <= 0:
        raise ValidationError("L'offre doit être supérieure à 0.")
    if montant >= reference:
        raise ValidationError(
            f"Une offre doit rester inférieure au prix affiché "
            f"({reference} FCFA) — sinon autant acheter directement."
        )

    en_attente = Offre.objects.filter(
        acheteur=acheteur, produit=produit, statut=Offre.Statut.EN_ATTENTE
    ).exists()
    if en_attente:  # B-2
        raise ValidationError(
            "Tu as déjà une offre en attente sur ce produit — attends la "
            "réponse du vendeur ou retire-la."
        )

    offre = Offre.objects.create(
        produit=produit,
        variante=variante,
        acheteur=acheteur,
        vendeur=produit.store.seller,
        montant=montant,
        expire_le=timezone.now() + DELAI_REPONSE,
    )
    _message_chat(offre, acheteur, f"🎁 Offre : {montant} FCFA")
    notifier(
        offre.vendeur,
        "nouvelle_offre",
        "Nouvelle offre (barga)",
        f"{acheteur.username} propose {montant} FCFA pour « {produit.title} ».",
        "/barga",
    )
    return offre


def repondre(utilisateur, offre, *, action, montant=None):
    """Répondre à une offre EN ATTENTE.

    L'auteur de l'offre attend la réponse de l'AUTRE partie : le vendeur
    répond à une offre d'acheteur, l'acheteur répond à une contre-offre
    du vendeur (B-5). Actions : accepter / refuser / contre_offre
    (contre_offre : vendeur uniquement).
    """
    expirer_si_passe(offre)
    if offre.statut != Offre.Statut.EN_ATTENTE:
        raise ValidationError(
            "Cette offre n'attend plus de réponse (" + offre.get_statut_display() + ")."
        )

    attendu = offre.vendeur if offre.provenance == "acheteur" else offre.acheteur
    if utilisateur.pk != attendu.pk:
        raise ValidationError("Ce n'est pas à toi de répondre à cette offre.")

    if action == "accepter":
        offre.statut = Offre.Statut.ACCEPTEE
        offre.expire_le = timezone.now() + DELAI_VERROU
        offre.save(update_fields=["statut", "expire_le", "updated_at"])
        _message_chat(
            offre, utilisateur, f"🤝 Prix accepté : {offre.montant} FCFA — valable 24 h."
        )
        notifier(
            offre.acheteur,
            "reponse_offre",
            "Offre acceptée 🎉",
            f"Le vendeur accepte ton offre de {offre.montant} FCFA pour "
            f"« {offre.produit.title} » — commande dans les 24 h pour en profiter.",
            f"/produit/{offre.produit.pk}",
        )
        return offre

    if action == "refuser":
        offre.statut = Offre.Statut.REFUSEE
        offre.save(update_fields=["statut", "updated_at"])
        _message_chat(offre, utilisateur, "❌ Offre refusée.")
        notifier(
            offre.acheteur if offre.provenance == "acheteur" else offre.vendeur,
            "reponse_offre",
            "Offre refusée",
            f"L'offre de {offre.montant} FCFA sur « {offre.produit.title} » a été refusée.",
            "/barga",
        )
        return offre

    if action == "contre_offre":
        if offre.provenance != "acheteur":
            raise ValidationError(
                "Seul le vendeur peut faire une contre-offre — accepte ou refuse."
            )
        if montant is None:
            raise ValidationError("Indique le montant de ta contre-offre.")
        montant = Decimal(str(montant)).quantize(Decimal("0.01"))
        reference = _prix_reference(offre.produit, offre.variante)
        if montant <= 0 or montant >= reference:
            raise ValidationError(
                f"La contre-offre doit être entre 0 et le prix affiché ({reference} FCFA)."
            )
        with transaction.atomic():  # dépassée + contre : inséparables
            offre.statut = Offre.Statut.DEPASSEE  # B-5 : la chaîne garde tout
            offre.save(update_fields=["statut", "updated_at"])
            contre = Offre.objects.create(
                produit=offre.produit,
                variante=offre.variante,
                acheteur=offre.acheteur,
                vendeur=offre.vendeur,
                montant=montant,
                provenance=Offre.Provenance.VENDEUR,
                reponse_a=offre,
                expire_le=timezone.now() + DELAI_REPONSE,
            )
        _message_chat(contre, utilisateur, f"↩️ Contre-offre : {montant} FCFA")
        notifier(
            contre.acheteur,
            "reponse_offre",
            "Contre-offre du vendeur",
            f"Le vendeur propose {montant} FCFA pour « {contre.produit.title} » "
            f"(il demandait {offre.produit.price} FCFA) — à toi de jouer.",
            "/barga",
        )
        return contre

    raise ValidationError("Action inconnue : " + str(action))


def expirer_si_passe(offre):
    """B-3 : expiration paresseuse — une offre dépassée est marquée au
    moment où on la regarde (aucune tâche planifiée à faire tourner)."""
    if offre.statut == Offre.Statut.EN_ATTENTE and offre.expire_le <= timezone.now():
        offre.statut = Offre.Statut.EXPIREE
        offre.save(update_fields=["statut", "updated_at"])
    elif (
        offre.statut == Offre.Statut.ACCEPTEE and offre.expire_le <= timezone.now()
    ):
        offre.statut = Offre.Statut.EXPIREE
        offre.save(update_fields=["statut", "updated_at"])
    return offre


def offres_verrouillees(acheteur, produit_ids):
    """Les offres ACCEPTÉES de cet acheteur sur ces produits, sous
    verrou d'écriture — appelé par passer_commande AVANT de prixer les
    lignes (B-4 : un accord = un achat, même en course parallèle).
    Les expirées sont marquées ici (paresseux) puis écartées."""
    offres = list(
        Offre.objects.select_for_update().filter(
            acheteur=acheteur,
            produit_id__in=produit_ids,
            statut=Offre.Statut.ACCEPTEE,
        )
    )
    return [expirer_si_passe(o) for o in offres]


def offre_pour(offres, produit, variante=None):
    """Dans les offres verrouillées, celle qui s'applique à CE produit
    (et à cette déclinaison si l'offre en vise une) et reste acceptée."""
    for offre in offres:
        if offre.statut != Offre.Statut.ACCEPTEE:
            continue
        if offre.produit_id != produit.pk:
            continue
        if variante is None and offre.variante_id is not None:
            continue  # une offre de déclinaison ne couvre pas la fiche
        if variante is not None and offre.variante_id != variante.pk:
            continue
        return offre
    return None


def prix_negocie(acheteur, produit, variante=None):
    """Le prix négocié ACTIF pour cet acheteur sur ce produit — None si
    rien de valable (l'offre acceptée non expirée, non consommée)."""
    offre = (
        Offre.objects.filter(
            acheteur=acheteur,
            produit=produit,
            statut=Offre.Statut.ACCEPTEE,
        )
        .order_by("-expire_le")
        .first()
    )
    if offre is None:
        return None
    expirer_si_passe(offre)
    if offre.statut != Offre.Statut.ACCEPTEE:
        return None
    if variante is not None and offre.variante_id != variante.pk:
        return None
    if variante is None and offre.variante_id is not None:
        # Une offre sur une DÉCLINAISON ne s'applique pas à la fiche nue.
        return None
    return offre


def consommer(offre):
    """L'offre acceptée a servi à une commande (B-4) : verrouillée,
    une seule utilisation."""
    Offre.objects.filter(pk=offre.pk).update(statut=Offre.Statut.UTILISEE)


def _message_chat(offre, auteur, texte):
    """La négociation vit AUSSI dans la messagerie existante : chaque
    proposition DE L'ACHETEUR laisse une trace dans le fil produit
    (envoyer_message impose le sens acheteur → vendeur, C-1/C-2 : les
    réponses du vendeur passent par la notification et /barga — on ne
    contourne jamais une règle du chat)."""
    from apps.chat.services import envoyer_message

    if auteur.pk != offre.acheteur.pk:
        return
    try:
        envoyer_message(auteur, offre.produit.pk, texte)
    except Exception:  # noqa: BLE001 — best effort (N-2)
        pass
