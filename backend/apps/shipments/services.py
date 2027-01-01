"""Services de l'app shipments — livraison protégée de bout en bout.

Règles appliquées (CDC §5.1, §8, §13.1 + §10) :
  - le vendeur ne peut JAMAIS marquer « livrée » sans l'OTP de remise
    fourni par l'acheteur (RG-07 + CDC §8 : preuve de remise indépendante) ;
  - l'OTP est stocké HASHÉ (SHA-256 salé par la référence), comparé en
    temps constant, avec compteur de tentatives en base et verrouillage
    temporaire (anti brute force, CDC §14) ;
  - les transitions se font sous verrou (select_for_update) dans UNE
    transaction et sont idempotentes (RG-06) ;
  - les statuts commande / livraison / reversement restent DISTINCTS
    (RG-08) — synchronisés par des transitions explicites uniquement ;
  - le reversement n'est demandé qu'après la fenêtre d'inspection
    (confirmée ou expirée sans litige — RG-05) et son montant vient
    toujours de commande.total relu en base (RG-01, RG-04).
"""

import hashlib
import hmac
import logging
import random
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.commissions.services import calculer_commission_commande
from apps.gamification.services import attribuer_points_commande
from apps.orders.models import Order

from .models import (
    EvenementReversement,
    EvenementSuivi,
    Livraison,
    Reversement,
    _reference_livraison,
    _reference_reversement,
)

# Réglages de sécurité (CDC §14 : « limitation des tentatives ») —
# surchargeables via settings.LIVRAISONS.
_REGLAGES = lambda: {  # noqa: E731  (évalué à l'appel : settings chargés)
    "FENETRE_INSPECTION_HEURES": 48,
    "OTP_TENTATIVES_MAX": 5,
    "OTP_VERROU_MINUTES": 15,
    "OTP_VALIDITE_HEURES": 24,
    **getattr(settings, "LIVRAISONS", {}),
}

# Chaîne de transitions du vendeur (CDC §11). « Livrée » n'y figure PAS :
# elle n'est atteignable QUE par la vérification OTP (preuve de remise).
SUIVANTS = {
    Livraison.Statut.A_PLANIFIER: (Livraison.Statut.PRISE_EN_CHARGE,),
    Livraison.Statut.PRISE_EN_CHARGE: (Livraison.Statut.EN_TRANSIT,),
    Livraison.Statut.EN_TRANSIT: (Livraison.Statut.ARRIVEE,),
    Livraison.Statut.ARRIVEE: (Livraison.Statut.PRESENTEE,),
    Livraison.Statut.PRESENTEE: (),  # livrée → OTP uniquement
}
# Sorties d'exception : echec / refus / retour, depuis n'importe quelle
# étape en cours (hors livrée et a_planifier).
SORTIES_EXCEPTION = (
    Livraison.Statut.ECHEC,
    Livraison.Statut.REFUSEE,
    Livraison.Statut.RETOUR_EXPEDITEUR,
)
ETAPES_EN_COURS = (
    Livraison.Statut.PRISE_EN_CHARGE,
    Livraison.Statut.EN_TRANSIT,
    Livraison.Statut.ARRIVEE,
    Livraison.Statut.PRESENTEE,
)


# --- Journalisation ---------------------------------------------------------


def _journaliser(livraison, type_evenement, *, acteur=None, empreinte="", **preuve):
    """Écrit un événement de suivi (RG-06). Le doublon d'empreinte est
    ignoré : un rejeu d'API ne crée jamais un double état."""
    EvenementSuivi.objects.get_or_create(
        livraison=livraison,
        empreinte=empreinte,
        defaults={
            "type": type_evenement,
            "acteur": acteur,
            "preuve": preuve,
        },
    )


def _journaliser_reversement(reversement, type_evenement, *, empreinte="", **detail):
    EvenementReversement.objects.get_or_create(
        reversement=reversement,
        empreinte=empreinte,
        defaults={"type": type_evenement, "detail": detail},
    )


# --- Accès et verrous -------------------------------------------------------


def _verrouiller(livraison_id):
    """Recharge la livraison + sa commande sous verrou, dans la transaction
    (RG-06 : transitions idempotentes même sous concurrence)."""
    livraison = (
        Livraison.objects.select_for_update()
        .select_related("commande", "vendeur")
        .get(pk=livraison_id)
    )
    commande = (
        Order.objects.select_for_update()
        .select_related("buyer")
        .get(pk=livraison.commande_id)
    )
    return livraison, commande


def commande_du_vendeur(utilisateur, reference):
    """Retrouve la commande dont l'utilisateur est le VENDEUR porteur
    (via les boutiques des lignes). Sinon None — et l'API répond 404 :
    aucune information sur l'existence des commandes d'autrui."""
    return (
        Order.objects.filter(
            reference=reference,
            lignes__product__store__seller=utilisateur,
        )
        .distinct()
        .first()
    )


def commande_de_lacheteur(utilisateur, reference):
    """Retrouve la commande dont l'utilisateur est l'ACHETEUR."""
    return (
        Order.objects.filter(reference=reference, buyer=utilisateur)
        .select_related("buyer")
        .first()
    )


def commandes_a_expedier(utilisateur):
    """Les commandes payées des boutiques du vendeur, SANS livraison.

    C'est la file de travail de l'espace vendeur (CDC §8 : le vendeur
    prend en charge les colis) : seules les commandes payées — fonds
    protégés (RG-02) — et pas encore expédiées apparaissent ici, avec
    l'adresse de remise transmise au seul vendeur concerné."""
    return (
        Order.objects.filter(
            statut__in=(
                Order.Statut.PAYEE,
                Order.Statut.ACCEPTEE,
                Order.Statut.EN_PREPARATION,
            ),
            lignes__product__store__seller=utilisateur,
            livraison__isnull=True,
        )
        .distinct()
        .select_related("buyer")
        .prefetch_related("lignes")
        .order_by("-created_at")[:50]
    )


# --- OTP de remise (CDC §8, RG-07) ------------------------------------------


def _hasher_otp(livraison, code):
    """Empreinte du code : SHA-256 salé par la RÉFÉRENCE de la livraison
    (unique — les empreintes ne sont pas réutilisables entre colis).
    Le code ne vit JAMAIS en clair en base (CDC §14 : secrets protégés)."""
    sel = f"hoolaare-otp:{livraison.reference}"
    return hashlib.sha256(f"{sel}:{code}".encode("utf-8")).hexdigest()


def generer_otp(livraison, *, acteur=None):
    """(Re)génère le code de remise : 6 chiffres aléatoires via secrets
    (générateur cryptographique), valable OTP_VALIDITE_HEURES. L'ancien
    code est invalidé, le compteur d'échecs et le verrou réinitialisés.

    Retour : le code EN CLAIR — affiché une seule fois à l'acheteur,
    comme un SMS. Aucune route ne le renverra plus tard.
    """
    durees = _REGLAGES()
    code = f"{secrets.randbelow(10**6):06d}"
    livraison.otp_hash = _hasher_otp(livraison, code)
    maintenant = timezone.now()
    livraison.otp_emis_le = maintenant
    livraison.otp_expire_le = maintenant + timedelta(
        hours=durees["OTP_VALIDITE_HEURES"]
    )
    livraison.otp_tentatives = 0
    livraison.otp_verrouille_le = None
    livraison.save(
        update_fields=[
            "otp_hash",
            "otp_emis_le",
            "otp_expire_le",
            "otp_tentatives",
            "otp_verrouille_le",
            "updated_at",
        ]
    )
    _journaliser(
        livraison,
        EvenementSuivi.Type.OTP_EMIS,
        acteur=acteur,
        empreinte=f"otp:{livraison.otp_emis_le.isoformat()}",
        validite_heures=durees["OTP_VALIDITE_HEURES"],
    )
    # Trace serveur (comme l'OTP des comptes) : utile en local, sans
    # valeur en production où le code partira par SMS.
    print(f"[OTP remise] {livraison.reference} code {code}")
    return code


def verifier_otp(livraison, code, *, acteur=None):
    """Vérifie le code de remise fourni par le vendeur/livreur.

    Anti brute force en profondeur (CDC §14) :
      1. code borné par le sérialiseur (regex ^\\d{6}$ — rien d'autre
         n'atteint cette fonction) ;
      2. verrouillage temporaire : au-delà de OTP_TENTATIVES_MAX codes
         erronés, la vérification refuse pendant OTP_VERROU_MINUTES
         (compteur en BASE : survit aux redémarrages, pas contournable
         par un cache vidé) ;
      3. expiration du code ;
      4. comparaison en temps constant (hmac.compare_digest) ;
      5. chaque échec est journalisé — une attaque laisse une trace.

    En cas de succès : colis « livré — preuve OTP vérifiée » (RG-07),
    fenêtre d'inspection posée, commande « livrée » (RG-08, transition
    explicite), verrou réinitialisé.
    """
    durees = _REGLAGES()
    maintenant = timezone.now()
    code = str(code).strip()
    if not livraison.otp_hash:
        raise ValidationError("Aucun code de remise n'a été émis pour ce colis.")
    if livraison.otp_verrouille_le and maintenant < livraison.otp_verrouille_le:
        raise ValidationError(
            "Trop de codes incorrects — vérification bloquée. "
            "L'acheteur peut régénérer son code."
        )
    if livraison.otp_expire_le and maintenant > livraison.otp_expire_le:
        raise ValidationError(
            "Code de remise expiré — l'acheteur doit en régénérer un."
        )
    if not hmac.compare_digest(livraison.otp_hash, _hasher_otp(livraison, code)):
        livraison.otp_tentatives += 1
        journal = {"tentative": livraison.otp_tentatives}
        if livraison.otp_tentatives >= durees["OTP_TENTATIVES_MAX"]:
            livraison.otp_verrouille_le = maintenant + timedelta(
                minutes=durees["OTP_VERROU_MINUTES"]
            )
            _journaliser(
                livraison,
                EvenementSuivi.Type.OTP_VERROUILLE,
                acteur=acteur,
                empreinte=f"verrou:{maintenant.isoformat()}",
                tentatives=livraison.otp_tentatives,
                jusqu_a=livraison.otp_verrouille_le.isoformat(),
            )
        else:
            _journaliser(
                livraison,
                EvenementSuivi.Type.OTP_ECUEC,
                acteur=acteur,
                empreinte=f"echec:{maintenant.isoformat()}:{secrets.token_hex(4)}",
                **journal,
            )
        livraison.save(
            update_fields=["otp_tentatives", "otp_verrouille_le", "updated_at"]
        )
        raise ValidationError(
            "Code de remise incorrect."
            if not livraison.otp_verrouille_le
            else "Code de remise incorrect — vérification bloquée."
        )

    # Succès : remise confirmée par preuve indépendante (RG-07).
    livraison.statut = Livraison.Statut.LIVREE
    livraison.otp_tentatives = 0
    livraison.otp_verrouille_le = None
    livraison.fenetre_heures = durees["FENETRE_INSPECTION_HEURES"]
    livraison.fenetre_expire_le = maintenant + timedelta(
        hours=durees["FENETRE_INSPECTION_HEURES"]
    )
    livraison.save(
        update_fields=[
            "statut",
            "otp_tentatives",
            "otp_verrouille_le",
            "fenetre_heures",
            "fenetre_expire_le",
            "updated_at",
        ]
    )
    _journaliser(
        livraison,
        EvenementSuivi.Type.OTP_VERIFIE,
        acteur=acteur,
        empreinte=f"remise:{maintenant.isoformat()}",
        fenetre_heures=durees["FENETRE_INSPECTION_HEURES"],
    )
    _journaliser(
        livraison,
        EvenementSuivi.Type.LIVREE,
        acteur=acteur,
        empreinte="livree",
        preuve="code de remise vérifié",
    )
    return livraison


# --- Expédition et transitions vendeur --------------------------------------


@transaction.atomic
def expedier(utilisateur, reference):
    """Le vendeur prend en charge la commande payée : naissance de la
    livraison (idempotent) + émission du premier OTP de remise.

    Le vendeur ne connaît JAMAIS le code : il est affiché une seule fois
    à l'acheteur, qui le communique à la remise (preuve indépendante).
    """
    commande = commande_du_vendeur(utilisateur, reference)
    if commande is None:
        raise ValidationError("Commande introuvable.")
    # Idempotence RG-06 D'ABORD : re-expédier un colis déjà en route
    # (à n'importe quelle étape) ne change RIEN — c'est un no-op, sans
    # regarder le statut de la commande.
    livraison = (
        Livraison.objects.select_for_update()
        .filter(commande=commande)
        .first()
    )
    if livraison is not None:
        return livraison
    if commande.statut not in (
        Order.Statut.PAYEE,
        Order.Statut.ACCEPTEE,
        Order.Statut.EN_PREPARATION,
    ):
        raise ValidationError(
            "Seule une commande payée peut être expédiée (statut : "
            f"{commande.get_statut_display()})."
        )
    livraison = Livraison(commande=commande, vendeur=utilisateur)
    livraison.save()
    livraison.refresh_from_db()  # created_at rempli pour la référence
    livraison.reference = _reference_livraison(livraison)
    livraison.statut = Livraison.Statut.PRISE_EN_CHARGE
    livraison.save(update_fields=["reference", "statut", "updated_at"])
    generer_otp(livraison)
    _journaliser(
        livraison,
        EvenementSuivi.Type.CREATION,
        acteur=utilisateur,
        empreinte="creation",
        mode=livraison.mode,
    )
    _journaliser(
        livraison,
        EvenementSuivi.Type.PRISE_EN_CHARGE,
        acteur=utilisateur,
        empreinte="prise_en_charge",
    )
    if commande.statut != Order.Statut.EXPEDIEE:
        commande.statut = Order.Statut.EXPEDIEE
        commande.save(update_fields=["statut", "updated_at"])
        # Feuille de route 2.3/3.2 : colis en route — cloche + WhatsApp.
        from apps.notifications.services import notifier  # noqa: PLC0415

        notifier(
            commande.buyer,
            "maj_commande",
            "Colis expédié 📦",
            f"Commande {commande.reference} en route. Ton code de remise "
            "t'attend sur la page de suivi — communique-le au livreur à "
            "la remise.",
            f"/commandes/{commande.reference}",
        )
    return livraison


@transaction.atomic
def transition(utilisateur, reference, nouveau_statut):
    """Fait avancer la livraison le long de la chaîne CDC §11.

    « Livrée » est volontairement ABSENT des cibles possibles : sans la
    preuve OTP, le vendeur ne peut pas déclarer un colis remis (CDC §8 :
    « empêcher la confirmation de livraison par le seul vendeur »).
    """
    commande = commande_du_vendeur(utilisateur, reference)
    if commande is None:
        raise ValidationError("Commande introuvable.")
    livraison = (
        Livraison.objects.select_for_update().filter(commande=commande).first()
    )
    if livraison is None:
        raise ValidationError("Aucune livraison pour cette commande.")
    livraisons_valides = {v for s in SUIVANTS.values() for v in s}
    livraisons_valides |= set(SORTIES_EXCEPTION)
    if nouveau_statut not in livraisons_valides:
        raise ValidationError(
            "Transition impossible — « livrée » exige le code de remise "
            "de l'acheteur (RG-07)."
        )
    if livraison.statut != nouveau_statut and nouveau_statut in SORTIES_EXCEPTION:
        if livraison.statut not in ETAPES_EN_COURS:
            raise ValidationError(
                f"Transition impossible depuis « "
                f"{livraison.get_statut_display()} »."
            )
        _appliquer(livraison, commande, nouveau_statut, acteur=utilisateur)
        return livraison
    successeurs = SUIVANTS.get(livraison.statut, ())
    if nouveau_statut not in successeurs:
        raise ValidationError(
            "Transition impossible : de « "
            f"{livraison.get_statut_display()} » vers « "
            f"{Livraison.Statut(nouveau_statut).label} »."
        )
    _appliquer(livraison, commande, nouveau_statut, acteur=utilisateur)
    return livraison


def _appliquer(livraison, commande, nouveau_statut, *, acteur):
    """Transition effective : statut livraison + événement journalisé +
    statut commande synchronisé par une transition EXPLICITE (RG-08 :
    trois statuts distincts, jamais déduits l'un de l'autre)."""
    livraison.statut = nouveau_statut
    livraison.save(update_fields=["statut", "updated_at"])
    _journaliser(
        livraison,
        nouveau_statut,
        acteur=acteur,
        empreinte=f"{nouveau_statut}",
        commande=commande.reference,
    )
    # Sortie d'exception : la commande reste « expédiée » — le
    # remboursement est l'affaire du lot litiges (RG-05).


# --- Remise, inspection, reversement ----------------------------------------


def livrer_avec_otp(utilisateur, reference, code):
    """Vérification OTP (vendeur/livreur) → colis remis.

    Deux phases, séparées volontairement (CDC §14) :
      1. vérification sous verrou — en cas de code faux, le compteur /
         verrou persisté par verifier_otp est COMMITÉ (l'exception est
         capturée PUIS re-levée APRÈS la fermeture de la transaction) :
         aucun rollback ne peut effacer la trace d'une attaque ;
      2. synchronisation de la commande sous verrou, atomique (RG-06,
         RG-08).
    """
    commande = commande_du_vendeur(utilisateur, reference)
    if commande is None:
        raise ValidationError("Commande introuvable.")
    echec = None
    livraison_pk = None
    with transaction.atomic():
        livraison = (
            Livraison.objects.select_for_update()
            .filter(commande=commande)
            .first()
        )
        if livraison is None:
            raise ValidationError("Aucune livraison pour cette commande.")
        if livraison.statut not in ETAPES_EN_COURS:
            raise ValidationError(
                f"Remise impossible depuis « {livraison.get_statut_display()} »."
            )
        livraison_pk = livraison.pk
        try:
            verifier_otp(livraison, code, acteur=utilisateur)
        except ValidationError as erreur:
            # Sortie PROPRE : la transaction committe le compteur et le
            # journal d'attaque, puis l'erreur est re-levée ci-dessous.
            echec = erreur
    if echec is not None:
        raise echec
    # Succès : la livraison est « livrée — preuve OTP vérifiée » ; la
    # commande est synchronisée sous verrou (transition explicite RG-08).
    with transaction.atomic():
        livraison = Livraison.objects.select_for_update().get(pk=livraison_pk)
        commande = (
            Order.objects.select_for_update().get(pk=commande.pk)
        )
        if commande.statut not in (Order.Statut.EXPEDIEE, Order.Statut.LIVREE):
            raise ValidationError(
                "Remise impossible : commande « "
                f"{commande.get_statut_display()} »."
            )
        commande.statut = Order.Statut.LIVREE
        commande.save(update_fields=["statut", "updated_at"])
    # Feuille de route 2.3/3.2 : colis remis contre code — l'acheteur
    # confirme la conformité pour libérer les fonds (RG-04).
    from apps.notifications.services import notifier  # noqa: PLC0415

    notifier(
        commande.buyer,
        "maj_commande",
        "Colis livré 🎉",
        f"Commande {commande.reference} remise. Vérifie ton colis puis "
        "confirme la conformité pour libérer le paiement au vendeur.",
        f"/commandes/{commande.reference}",
    )
    return livraison


@transaction.atomic
def regenerer_otp_acheteur(utilisateur, reference):
    """L'ACHETEUR (lui seul) régénère son code de remise : l'ancien code
    est invalidé, le verrou est levé (l'attaquant qui a verrouillé ne
    peut pas empêcher la remise légitime), le nouveau est affiché une
    seule fois."""
    commande = commande_de_lacheteur(utilisateur, reference)
    if commande is None:
        raise ValidationError("Commande introuvable.")
    livraison = Livraison.objects.filter(commande=commande).first()
    if livraison is None:
        raise ValidationError("Aucune livraison pour cette commande.")
    if not livraison.otp_en_cours and livraison.statut in SORTIES_EXCEPTION:
        raise ValidationError(
            f"Cette livraison est « {livraison.get_statut_display()} »."
        )
    if livraison.statut == Livraison.Statut.LIVREE:
        raise ValidationError("Colis déjà remis — plus de code de remise.")
    # Verrou réel sur la ligne avant (re)génération : deux appels
    # simultanés aboutissent à UN code vivant (RG-06).
    livraison = (
        Livraison.objects.select_for_update().get(pk=livraison.pk)
    )
    return generer_otp(livraison, acteur=utilisateur)


@transaction.atomic
def confirmer_inspection(utilisateur, reference):
    """L'ACHETEUR confirme la conformité PENDANT la fenêtre d'inspection
    → le reversement peut être demandé immédiatement (CDC §5.1)."""
    commande = commande_de_lacheteur(utilisateur, reference)
    if commande is None:
        raise ValidationError("Commande introuvable.")
    livraison = (
        Livraison.objects.select_for_update().filter(commande=commande).first()
    )
    if livraison is None:
        raise ValidationError("Aucune livraison pour cette commande.")
    if livraison.statut != Livraison.Statut.LIVREE:
        raise ValidationError("Le colis n'est pas encore livré.")
    if livraison.inspection_confirmee_le is not None:
        return livraison  # idempotent (RG-06)
    livraison.inspection_confirmee_le = timezone.now()
    livraison.save(update_fields=["inspection_confirmee_le", "updated_at"])
    _journaliser(
        livraison,
        EvenementSuivi.Type.INSPECTION_CONFIRMEE,
        acteur=utilisateur,
        empreinte="inspection_confirmee",
    )
    _demander_reversement(livraison, commande, acteur=utilisateur)
    return livraison


def _demander_reversement(livraison, commande, *, acteur=None):
    """Crée (ou retrouve) le reversement puis le confirme en mode
    simulation. Idempotent (RG-06). RG-05 : litige actif → bloqué."""
    if livraison.statut_reversement == Livraison.StatutReversement.CONFIRME:
        return livraison
    if commande.statut == Order.Statut.EN_LITIGE:
        livraison.statut_reversement = Livraison.StatutReversement.BLOQUE_LITIGE
        livraison.save(update_fields=["statut_reversement", "updated_at"])
        _journaliser(
            livraison,
            EvenementSuivi.Type.REVERSEMENT_BLOQUE,
            acteur=acteur,
            empreinte="reversement_bloque",
            motif="litige ouvert (RG-05)",
        )
        return livraison

    reversement = getattr(livraison, "reversement", None)
    if reversement is None:
        # Commission plateforme (feuille de route 4.1) : calculée ICI, au
        # seul moment où les fonds sont libérés — sur les lignes produits
        # remisées, selon la catégorie et le niveau du vendeur. Le total
        # encaissé (`montant`, RG-01) est conservé tel quel ; le vendeur
        # reçoit `montant_net`, la plateforme garde `commission_montant`.
        # Aucune règle active → commission nulle, comportement identique
        # au lot précédent (RG-06 : idempotent, historique inchangé).
        calc = calculer_commission_commande(commande, vendeur=livraison.vendeur)
        reversement = Reversement(
            livraison=livraison,
            montant=commande.total,  # RG-01 : source de vérité backend
            montant_brut=calc["montant_brut"],
            commission_montant=calc["commission_montant"],
            montant_net=calc["montant_net"],
            commission_detail=calc["detail"],
            mode="simulation",
        )
        reversement.save()
        reversement.refresh_from_db()
        reversement.reference = _reference_reversement(reversement)
        reversement.save(update_fields=["reference"])
        _journaliser_reversement(
            reversement,
            EvenementReversement.Type.DEMANDE,
            empreinte="demande",
            montant=str(reversement.montant),
            brut=str(reversement.montant_brut),
            commission=str(reversement.commission_montant),
            net=str(reversement.montant_net),
            commande=commande.reference,
        )
    elif reversement.statut == Reversement.Statut.CONFIRME:
        livraison.statut_reversement = Livraison.StatutReversement.CONFIRME
        livraison.save(update_fields=["statut_reversement", "updated_at"])
        return livraison
    elif reversement.statut == Reversement.Statut.ECHOUÉE:
        # Nouvelle tentative après un échec prestataire : la demande est
        # rejouée (RG-06 : idempotent côté métier).
        reversement.statut = Reversement.Statut.DEMANDE
        reversement.save(update_fields=["statut", "updated_at"])

    if reversement.montant != commande.total.quantize(reversement.montant):
        _journaliser_reversement(
            reversement,
            EvenementReversement.Type.MONTANT_ECART,
            empreinte="montant_ecart",
            annonce=str(reversement.montant),
            attendu=str(commande.total),
        )
        raise ValidationError(
            "Montant divergent entre la commande et le reversement — "
            "opération refusée, support notifié."
        )

    # Prestataire de reversement — simulation (aucun transfert réel) :
    # même contrat que le paiement du lot 8 ; le branchement PayDunya
    # (transfert réel) est contractualisé hors MVP (LIVRAISON.md).
    reversement.statut = Reversement.Statut.CONFIRME
    reversement.statut_prestataire = "completed"
    reversement.save(
        update_fields=["statut", "statut_prestataire", "updated_at"]
    )
    _journaliser_reversement(
        reversement,
        EvenementReversement.Type.CONFIRMATION,
        empreinte="confirmation",
        statut_prestataire="completed",
        mode="simulation",
        commission=str(reversement.commission_montant),
        net=str(reversement.montant_net),
    )
    livraison.statut_reversement = Livraison.StatutReversement.CONFIRME
    livraison.save(update_fields=["statut_reversement", "updated_at"])
    _journaliser(
        livraison,
        EvenementSuivi.Type.REVERSEMENT_DEMANDE,
        acteur=acteur,
        empreinte="reversement_demande",
        reference=reversement.reference,
    )
    _journaliser(
        livraison,
        EvenementSuivi.Type.REVERSEMENT_CONFIRME,
        acteur=acteur,
        empreinte="reversement_confirme",
        reference=reversement.reference,
    )
    if commande.statut != Order.Statut.TERMINEE:
        commande.statut = Order.Statut.TERMINEE
        commande.save(update_fields=["statut", "updated_at"])
        # Gamification (feuille de route 3.7) : les points de fidélité
        # de l'acheteur (achat + paliers + client régulier + parrainage)
        # sont crédités ICI, au seul moment où la commande est terminée
        # (G-1) — comme la commission côté vendeur. Idempotent et
        # best effort : aucun échec de gamification ne peut faire
        # échouer un reversement déjà confirmé (G-3, G-6).
        try:
            attribuer_points_commande(commande)
        except Exception:  # noqa: BLE001 — volontairement large (G-6)
            logging.getLogger("hoolaare").exception(
                "Gamification : points non crédités pour %s", commande.reference
            )
    return livraison


def demander_reversement_apres_litige(commande, *, acteur=None):
    """Point d'entrée public pour l'app disputes (lot 10, RG-04/05/06) :
    exécute le reversement après une décision admin en faveur du vendeur.
    Idempotent — tout est délégué à _demander_reversement (verrous,
    journaux, référence prestataire, RG-06)."""
    livraison = getattr(commande, "livraison", None)
    if livraison is None:
        raise ValidationError("Aucune livraison pour cette commande.")
    return _demander_reversement(livraison, commande, acteur=acteur)


@transaction.atomic
def expirer_fenetres():
    """Ferme les fenêtres d'inspection expirées (tâche périodique).

    Pour chaque livraison « livrée » dont la fenêtre est dépassée sans
    confirmation ni litige : reversement demandé au vendeur (CDC §5.1 :
    « si la fenêtre expire sans contestation selon les conditions
    acceptées, le prestataire exécute le reversement »).
    RG-05 : une commande EN_LITIGE voit son reversement bloqué.
    """
    maintenant = timezone.now()
    livraisons = (
        Livraison.objects.select_for_update()
        .select_related("commande")
        .filter(
            statut=Livraison.Statut.LIVREE,
            fenetre_expire_le__lte=maintenant,
            inspection_confirmee_le__isnull=True,
            statut_reversement=Livraison.StatutReversement.AUCUN,
        )
        .order_by("id")
    )
    traitees = []
    for livraison in livraisons:
        commande = livraison.commande
        _journaliser(
            livraison,
            EvenementSuivi.Type.FENETRE_EXPIREE,
            empreinte="fenetre_expiree",
            expire_le=livraison.fenetre_expire_le.isoformat(),
        )
        _demander_reversement(livraison, commande)
        traitees.append(livraison.reference)
    return traitees
