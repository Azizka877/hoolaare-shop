"""Services de gamification — feuille de route 3.7.

Conventions du lot (G-1..G-6) :
  G-1  les points sont attribués au SEUL moment où la commande est
       terminée (reversement confirmé, apps.shipments) — un panier, un
       remboursement ou un litige n'ouvrent aucun droit ;
  G-2  la base de gain est la somme des LIGNES produits remisées — les
       frais de livraison ne sont pas du chiffre d'affaires (cohérence
       commission 4.1) ;
  G-3  tout gain est idempotent (RG-06) : get_or_create sur le ledger +
       UniqueConstraint (user, type, commande) — rejouer un reversement
       ne crédite jamais deux fois ;
  G-4  le programme coupe net si la règle est inactive : aucun point,
       aucune récompense, comportement identique à l'avant-lot ;
  G-5  les BADGES vendeurs sont CALCULÉS à la demande (aucune table de
       badges) : « ventes » d'après les livraisons confirmées OTP
       (statut LIVREE — RG-08 : statut de livraison distinct), « Top
       vendeur du mois » d'après le journal EvenementSuivi daté du mois
       civil précédent, « Réponse rapide » d'après le chat ;
  G-6  les notifications sont « best effort » (apps.notifications N-2) :
       la gamification ne peut jamais faire échouer un reversement.

La conversion points → remise (coupon montant fixe) est HORS périmètre
de ce lot : le modèle Coupon actuel est un pourcentage (C-2) et toucher
au calcul du total / à l'escrow serait un lot à part entière. Les points
portent une valeur indicative (`valeur_point_fcfa`) qui prépare cet
échange sans y engager le modèle financier.
"""

import secrets
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Count, Sum
from django.utils import timezone

from apps.notifications.services import notifier

from .models import (
    CodeParrainage,
    MouvementPoints,
    PalierFidelite,
    Parrainage,
    RegleGamification,
)

TRANCHE = Decimal("1000")
# Alphabet du code ami : sans I, O, 0, 1 — lisible en dictée orale.
ALPHABET_CODE = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
TAILLE_CODE = 6

# Badges « ventes » évolutifs (feuille de route : « badges évolutifs
# selon les performances » + « 50 ventes réalisées »).
PALIERS_VENTES = ((10, "bronze", "Vendeur en herbe"), (50, "argent", "50 ventes réalisées"), (100, "or", "Vendeur confirmé"))
# Minimum de réponses mesurées pour décerner « Réponse rapide ».
MIN_REPONSES_RAPIDE = 3


def regle_active():
    """La règle globale, créée paresseusement avec ses défauts."""
    regle, _ = RegleGamification.objects.get_or_create(pk=1)
    return regle


def points_par_base(base, regle):
    """Points d'achat pour un montant de lignes (pur, testable).

    floor(base / 1000 × points_par_1000) : déterministe, jamais
    sur-crédité ; un montant inférieur à la tranche rapporte 0 point.
    """
    if base <= 0 or regle.points_par_1000_fcfa == 0:
        return 0
    return int(base // TRANCHE * regle.points_par_1000_fcfa)


def solde_points(utilisateur):
    """Solde agrégé du ledger (0 si aucun mouvement)."""
    if utilisateur is None or not getattr(utilisateur, "is_authenticated", False):
        return 0
    total = MouvementPoints.objects.filter(user=utilisateur).aggregate(
        total=Sum("points")
    )["total"]
    return int(total) if total is not None else 0


def code_ami(utilisateur):
    """Le code ami de l'utilisateur, créé paresseusement (G-5 dérogation :
    ceci EST une écriture, demandée explicitement par l'utilisateur)."""
    code_parrain, created = CodeParrainage.objects.get_or_create(user=utilisateur)
    if not created:
        return code_parrain
    for _ in range(50):  # collision improbable : 32^6 ≈ 1 Md de codes
        code = "HOOL-" + "".join(secrets.choice(ALPHABET_CODE) for _ in range(TAILLE_CODE))
        if not CodeParrainage.objects.filter(code=code).exists():
            code_parrain.code = code
            code_parrain.save(update_fields=["code", "updated_at"])
            break
    else:
        code_parrain.code = f"HOOL-{utilisateur.pk:06d}"
        code_parrain.save(update_fields=["code", "updated_at"])
    return code_parrain


def _accorder(user, type_mouvement, points, commande, note):
    """get_or_create idempotent du ledger (G-3) ; True si NOUVEAU gain."""
    if points <= 0:
        return None, False
    mouvement, created = MouvementPoints.objects.get_or_create(
        user=user,
        type=type_mouvement,
        commande=commande,
        defaults={"points": points, "note": note[:200]},
    )
    return mouvement, created


def attribuer_points_commande(commande):
    """Hook principal appelé par apps.shipments au reversement confirmé
    (G-1) : crédite les points d'achat puis enchaîne paliers, bonus
    client régulier et récompense de parrainage.

    Retour (dict, pour la journalisation du lot appelant) :
      {"points_achat", "bonus": [(type, points), ...], "parrainage": bool}
    ou None si le programme est inactif / déjà crédité / sans acheteur.
    """
    regle = regle_active()
    if not regle.is_active or commande is None or commande.buyer_id is None:
        return None

    lignes = commande.lignes.all()
    base = sum(
        (Decimal(str(l.prix_unitaire)) * l.quantite for l in lignes),
        Decimal("0"),
    )
    points = points_par_base(base, regle)
    buyer = commande.buyer

    with transaction.atomic():
        mouvement, created = _accorder(
            buyer,
            MouvementPoints.Type.ACHAT,
            points,
            commande,
            note=f"Commande {commande.reference}",
        )
        if not created:
            return None  # déjà crédité (rejeu reversement — G-3)
        resultats = {"points_achat": points, "bonus": [], "parrainage": False}

        notifier(
            buyer,
            "points",
            f"Vous avez gagné {points} points",
            f"Votre commande {commande.reference} est terminée : +{points} "
            "points de fidélité sur vos lignes produits.",
            "/points",
        )

        # --- Palier de fidélité (N-ième achat terminé) ------------------
        nb_achats = MouvementPoints.objects.filter(
            user=buyer, type=MouvementPoints.Type.ACHAT
        ).count()
        palier = PalierFidelite.objects.filter(
            nb_achats=nb_achats, is_active=True
        ).first()
        if palier is not None:
            _, cree = _accorder(
                buyer,
                MouvementPoints.Type.PALIER,
                palier.points_bonus,
                commande,
                note=f"Palier {nb_achats} achats",
            )
            if cree:
                resultats["bonus"].append(("palier", palier.points_bonus))
                notifier(
                    buyer,
                    "points",
                    f"Palier atteint : {nb_achats} achats",
                    f"Félicitations — votre {nb_achats}ᵉ commande terminée "
                    f"débloque un bonus de {palier.points_bonus} points.",
                    "/points",
                )

        # --- Client régulier (N-ième achat terminé DU MOIS) --------------
        seuil_mois = regle.nb_achats_mois_regulier
        if seuil_mois > 0 and regle.points_regulier_mois > 0:
            maintenant = timezone.now()
            nb_mois = MouvementPoints.objects.filter(
                user=buyer,
                type=MouvementPoints.Type.ACHAT,
                created_at__year=maintenant.year,
                created_at__month=maintenant.month,
            ).count()
            if nb_mois == seuil_mois:
                _, cree = _accorder(
                    buyer,
                    MouvementPoints.Type.REGULIER,
                    regle.points_regulier_mois,
                    commande,
                    note=f"{seuil_mois} achats terminés ce mois",
                )
                if cree:
                    resultats["bonus"].append(
                        ("regulier_mois", regle.points_regulier_mois)
                    )
                    notifier(
                        buyer,
                        "points",
                        "Client régulier : bonus du mois",
                        f"{seuil_mois} commandes terminées ce mois — vous "
                        f"gagnez {regle.points_regulier_mois} points de plus.",
                        "/points",
                    )

        # --- Parrainage : première commande terminée du filleul ---------
        parrainage = (
            Parrainage.objects.select_for_update()
            .filter(filleul=buyer, statut=Parrainage.Statut.LIE)
            .first()
        )
        if parrainage is not None:
            parrainage.statut = Parrainage.Statut.RECOMPENSE
            parrainage.points_filleul = regle.points_parrainage_filleul
            parrainage.points_parrain = regle.points_parrainage_parrain
            parrainage.recompense_le = timezone.now()
            parrainage.save(
                update_fields=[
                    "statut",
                    "points_filleul",
                    "points_parrain",
                    "recompense_le",
                    "updated_at",
                ]
            )
            _accorder(
                buyer,
                MouvementPoints.Type.PARRAINAGE_FILLEUL,
                regle.points_parrainage_filleul,
                commande,
                note=f"Parrainage de {parrainage.parrain.username}",
            )
            _accorder(
                parrainage.parrain,
                MouvementPoints.Type.PARRAINAGE_PARRAIN,
                regle.points_parrainage_parrain,
                commande,
                note=f"Filleul : {buyer.username}",
            )
            resultats["parrainage"] = True
            notifier(
                parrainage.parrain,
                "points",
                "Parrainage récompensé",
                f"{buyer.username} a terminé sa première commande : vous "
                f"gagnez {regle.points_parrainage_parrain} points.",
                "/points",
            )

    return resultats


# --- Badges vendeurs (G-5 : calculés à la demande) --------------------------


def stats_ventes_vendeur(vendeur):
    """Ventes du vendeur : livraisons confirmées par OTP (statut LIVREE).

    Le statut de LIVRAISON est stable après confirmation (RG-08) — un
    litige ou un retour ultérieur ne décrémente pas une vente réelle.
    """
    from apps.shipments.models import Livraison

    return Livraison.objects.filter(
        vendeur=vendeur, statut=Livraison.Statut.LIVREE
    ).count()


def top_vendeurs_mois():
    """Classement du MOIS CIVIL PRÉCÉDENT (badge « Top vendeur du mois »).

    Source : journal EvenementSuivi type « livree » (RG-06 : chaque
    remise OTP est datée et idempotente) — le classement reste stable
    même si une commande est reclassée plus tard. Départages : ventes
    décroissantes, puis identifiant de vendeur (déterministe).
    """
    from apps.accounts.models import User
    from apps.shipments.models import EvenementSuivi, Livraison

    aujourd_hui = timezone.localdate()
    # Mois civil précédent : (annee, mois) en reculant d'un jour sur le 1er.
    premier_mois = aujourd_hui.replace(day=1)
    fin_mois_passe = premier_mois - timedelta(days=1)
    mois_passe = fin_mois_passe.month
    annee_passe = fin_mois_passe.year

    lignes = (
        EvenementSuivi.objects.filter(
            type=EvenementSuivi.Type.LIVREE,
            created_at__year=annee_passe,
            created_at__month=mois_passe,
        )
        .values("livraison__vendeur_id", "livraison__vendeur__username")
        .annotate(ventes=Count("id"))
        .order_by("-ventes", "livraison__vendeur_id")[:10]
    )
    gagnant = User.objects.filter(pk=lignes[0]["livraison__vendeur_id"]).first() if lignes else None
    return {
        "annee": annee_passe,
        "mois": mois_passe,
        "gagnant_id": gagnant.pk if gagnant else None,
        "classement": [
            {
                "vendeur_id": ligne["livraison__vendeur_id"],
                "vendeur": ligne["livraison__vendeur__username"],
                "ventes": ligne["ventes"],
            }
            for ligne in lignes
        ],
    }


def temps_reponse_vendeur(vendeur, jours=30):
    """Délai moyen de réponse du vendeur aux MESSAGES acheteurs (chat).

    Pour chaque message acheteur → vendeur des N derniers jours, on
    mesure le délai jusqu'au PROCHAIN message du vendeur dans la même
    conversation ; aucun plafond de conversation appliqué au MVP, la
    fenêtre de 30 jours borne la charge (calcul borné + index chat).
    Retour : {"delai_moyen_minutes": int, "nb_reponses": int} ou None
    si aucune demande de réponse mesurable.
    """
    from apps.chat.models import Message

    debut = timezone.now() - timedelta(days=jours)
    demandes = (
        Message.objects.filter(
            receiver=vendeur,
            created_at__gte=debut,
        )
        .exclude(sender=vendeur)
        .order_by("created_at")[:500]
    )
    # Réponses du vendeur, indexées par conversation (produit, acheteur).
    reponses = (
        Message.objects.filter(
            sender=vendeur,
            created_at__gte=debut,
        )
        .order_by("created_at")[:2000]
    )
    index_reponses = {}
    for reponse in reponses:
        cle = (reponse.produit_id, reponse.receiver_id)
        # La PREMIÈRE réponse du vendeur après chaque demande suffit :
        # on garde la liste triée par created_at et on avance.
        index_reponses.setdefault(cle, []).append(reponse)

    delais = []
    for demande in demandes:
        cle = (demande.produit_id, demande.sender_id)
        for reponse in index_reponses.get(cle, []):
            # >= et non > : une réponse à la même seconde compte aussi
            # (chats rapides) — la comparaison stricte perdait la paire
            # quand deux messages partagent le même created_at
            # (granularité d'horloge grossière, ex. Windows).
            if reponse.created_at >= demande.created_at:
                delais.append((reponse.created_at - demande.created_at).total_seconds())
                break
    if not delais:
        return None
    return {
        "delai_moyen_minutes": int(sum(delais) / len(delais) // 60),
        "nb_reponses": len(delais),
    }


def niveau_ventes(ventes):
    """(niveau, libellé, prochain palier) pour un compteur de ventes —
    pur et testable : 0 → aucun ; 10 → bronze ; 50 → argent ; 100 → or
    ; au-delà de 100, plus de palier à atteindre (None)."""
    niveau, libelle = "aucun", "Aucune vente confirmée"
    for seuil, lib_niveau, lib_badge in PALIERS_VENTES:
        if ventes >= seuil:
            niveau, libelle = lib_niveau, lib_badge
    for seuil, _, _ in PALIERS_VENTES:
        if ventes < seuil:
            return niveau, libelle, seuil
    return niveau, libelle, None


def badges_vendeur(vendeur):
    """Les badges du vendeur connecté (progression complète, G-5).

    Retour : dict {niveau_verification: 0-3, badges: [..]} — la mise en
    valeur des trois niveaux de vérification existants (CDC §14) est
    portée par `niveau_verification` (commissions.services, source
    unique du calcul).
    """
    from apps.commissions.services import niveau_vendeur

    regle = regle_active()
    ventes = stats_ventes_vendeur(vendeur)
    niveau, libelle, prochain = niveau_ventes(ventes)

    badges = [
        {
            "code": "ventes",
            "nom": "Ventes réalisées",
            "obtenu": ventes >= PALIERS_VENTES[0][0],
            "niveau": niveau,
            "description": "Badges évolutifs : 10 (bronze), 50 (argent), 100 (or) livraisons confirmées.",
            "progression": {
                "ventes": ventes,
                "libelle": libelle,
                "prochain_palier": prochain,
            },
        }
    ]

    temps = temps_reponse_vendeur(vendeur)
    seuil_minutes = regle.seuil_reponse_minutes
    # 3 réponses minimum : un vendeur qui n'a répondu qu'une fois dans
    # le mois n'a pas encore « fait ses preuves » (anti faux badge).
    rapide = (
        temps is not None
        and temps["nb_reponses"] >= MIN_REPONSES_RAPIDE
        and temps["delai_moyen_minutes"] <= seuil_minutes
    )
    badges.append(
        {
            "code": "reponse_rapide",
            "nom": "Réponse rapide",
            "obtenu": rapide,
            "niveau": None,
            "description": f"Répond aux messages en moins de {seuil_minutes} minutes (30 derniers jours, 3 réponses minimum).",
            "progression": {
                "delai_moyen_minutes": temps["delai_moyen_minutes"] if temps else None,
                "nb_reponses": temps["nb_reponses"] if temps else 0,
                "seuil_minutes": seuil_minutes,
            },
        }
    )

    top = top_vendeurs_mois()
    est_top = top["gagnant_id"] == vendeur.pk
    classement_perso = None
    for rang, ligne in enumerate(top["classement"], start=1):
        if ligne["vendeur_id"] == vendeur.pk:
            classement_perso = rang
            break
    badges.append(
        {
            "code": "top_mois",
            "nom": "Top vendeur du mois",
            "obtenu": est_top,
            "niveau": None,
            "description": "Le vendeur ayant le plus de livraisons confirmées le mois dernier.",
            "progression": {
                "mois": f"{top['annee']}-{top['mois']:02d}",
                "ventes_mois": next(
                    (l["ventes"] for l in top["classement"] if l["vendeur_id"] == vendeur.pk),
                    0,
                ),
                "rang": classement_perso,
            },
        }
    )
    return {"niveau_verification": niveau_vendeur(vendeur), "badges": badges}


def badges_publics_boutique(store):
    """Version VITRINE des badges (page boutique publique) : seuls les
    badges MÉRITÉS sont exposés, sans progression fine interne."""
    donnees = badges_vendeur(store.seller)
    visibles = []
    for badge in donnees["badges"]:
        if not badge["obtenu"]:
            continue
        visibles.append(
            {
                "code": badge["code"],
                "nom": badge["nom"],
                "niveau": badge["niveau"],
            }
        )
    return {"niveau_verification": donnees["niveau_verification"], "badges": visibles}
