"""Services de l'app disputes — litiges protégés de bout en bout.

Règles appliquées (CDC §5.1, §5.3, §9, §16.1 + §10) :
  - un litige s'ouvre DANS LES DÉLAIS : fenêtre d'inspection active
    (commande livrée) ou motif « produit non reçu » tant que le colis
    voyage / a échoué — sinon 400 (RG-05 : « un litige ouvert dans les
    délais bloque le processus de reversement ») ;
  - UNE seule transition « en_litige » par commande, sous verrou
    (select_for_update) dans UNE transaction (RG-06, RG-08) ;
  - le vendeur répond avec ses preuves ; l'ADMIN tranche avec une
    décision motivée (RG-10) et l'effet financier est idempotent
    (RG-06) : remboursement (issue acheteur) ou reversement (issue
    vendeur, exécuté via l'app shipments) ;
  - les décisions financières sont journalisées et rapprochées du
    prestataire (RG-06) — au MVP en mode « simulation ».

Toutes les entrées texte passent par apps.core.validation.nettoyer_texte
(anti-XSS stocké) et les pièces jointes sont validées en profondeur
(extension, taille, signature binaire, décodage réel des images).
"""

import hashlib
import os
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.utils import validate_file_name
from django.db import transaction
from django.utils import timezone

from apps.core.validation import nettoyer_texte
from apps.orders.models import Order
from apps.shipments.models import EvenementSuivi, Livraison
from apps.shipments.services import commande_de_lacheteur, commande_du_vendeur

from .models import (
    EvenementLitige,
    EvenementRemboursement,
    Litige,
    PieceJointe,
    Remboursement,
    _nom_fichier_sain,
    _reference_litige,
    _reference_remboursement,
)

# Réglages (CDC §9 : délais ; CDC §14 : validation stricte des fichiers) —
# surchargeables via settings.LITIGES.
def reglages():
    return {  # noqa: E731  (évalué à l'appel : settings chargés)
    "DELAI_REPONSE_VENDEUR_HEURES": 48,
    "DESCRIPTION_MIN": 15,
    "DESCRIPTION_MAX": 2000,
    "DECISION_MIN": 20,
    "PIECE_TAILLE_MAX_MO": 5,
    "VIDEO_TAILLE_MAX_MO": 20,
    **getattr(settings, "LITIGES", {}),
}


_REGLAGES = reglages  # alias interne historique

# Signatures binaires attendues (CDC §14 : « validation stricte des
# fichiers ») — un fichier renommé ne passe PAS : le contenu est relu.
_SIGNATURES_IMAGE = (
    b"\xff\xd8\xff",       # JPEG
    b"\x89PNG\r\n\x1a\n",  # PNG
)
_EXTENSIONS_IMAGE = {".jpg", ".jpeg", ".png", ".webp"}
_EXTENSIONS_VIDEO = {".mp4", ".webm"}


def est_admin(utilisateur):
    """Rôle autorisé à trancher (RG-10) : compte « admin » ou staff."""
    return bool(
        utilisateur
        and getattr(utilisateur, "is_authenticated", False)
        and (getattr(utilisateur, "role", "") == "admin" or utilisateur.is_staff)
    )


def commande_de_la_partie(utilisateur, reference):
    """La commande si le demandeur en est l'acheteur OU le vendeur."""
    if commande_de_lacheteur(utilisateur, reference) is not None:
        return commande_de_lacheteur(utilisateur, reference)
    return commande_du_vendeur(utilisateur, reference)


def litige_de_la_partie(utilisateur, reference):
    """Le litige si le demandeur est acheteur ou vendeur de la commande."""
    commande = commande_de_la_partie(utilisateur, reference)
    if commande is None:
        raise ValidationError("Commande introuvable.")
    litige = getattr(commande, "litige", None)
    if litige is None:
        raise ValidationError("Aucun litige pour cette commande.")
    return litige


def litige_de_lacheteur(utilisateur, reference):
    commande = commande_de_lacheteur(utilisateur, reference)
    if commande is None:
        raise ValidationError("Commande introuvable.")
    litige = getattr(commande, "litige", None)
    if litige is None:
        raise ValidationError("Aucun litige pour cette commande.")
    return litige


def litige_du_vendeur(utilisateur, reference):
    commande = commande_du_vendeur(utilisateur, reference)
    if commande is None:
        raise ValidationError("Commande introuvable.")
    litige = getattr(commande, "litige", None)
    if litige is None:
        raise ValidationError("Aucun litige pour cette commande.")
    return litige


def litige_admin(utilisateur, reference):
    """Le litige pour un ADMIN (RG-10 : rôle autorisé + trace)."""
    if not est_admin(utilisateur):
        raise ValidationError("Réservé aux administrateurs (RG-10).")
    commande = commande_de_lacheteur(utilisateur, reference) or commande_du_vendeur(
        utilisateur, reference
    )
    if commande is not None:
        litige = getattr(commande, "litige", None)
        if litige is not None:
            return litige
    # L'admin n'est pas partie : accès direct par référence (supervision).
    litige = (
        Litige.objects.filter(commande__reference=reference)
        .select_related("commande", "ouvert_par", "vendeur")
        .first()
    )
    if litige is None:
        raise ValidationError("Aucun litige pour cette commande.")
    return litige


def _journaliser(litige, type_evenement, *, acteur=None, empreinte="", **detail):
    """Ajoute un événement au journal immuable (RG-06 : dédupliqué)."""
    EvenementLitige.objects.get_or_create(
        litige=litige,
        empreinte=empreinte,
        defaults={
            "type": type_evenement,
            "acteur": acteur if getattr(acteur, "is_authenticated", False) else acteur,
            "detail": detail or {},
        },
    )


# --- Ouverture ---------------------------------------------------------------


def _livraison_litigeable(commande, motif):
    """Fenêtre de contestation (RG-05 : « litige ouvert dans les délais »).

    Trois cas autorisés :
      1. commande LIVRÉE et fenêtre d'inspection ENCORE OUVERTE (tout
         motif) — le cas CDC §5.1 ;
      2. motif « produit non reçu » et colis en cours de route (le
         vendeur ne peut pas marquer « livré » sans l'OTP : un acheteur
         sans colis a besoin d'ouvrir plus tôt) ;
      3. livraison interrompue (refusée, échec, retour expéditeur) —
         sortie d'exception du lot 9, le remboursement est ici (RG-05).
    """
    livraison = getattr(commande, "livraison", None)
    if livraison is None:
        return False
    if commande.statut == Order.Statut.LIVREE and livraison.fenetre_active:
        return True
    if motif == Litige.Motif.PRODUIT_NON_RECU and livraison.statut in (
        Livraison.Statut.PRISE_EN_CHARGE,
        Livraison.Statut.EN_TRANSIT,
        Livraison.Statut.ARRIVEE,
        Livraison.Statut.PRESENTEE,
    ):
        return True
    if livraison.statut in (
        Livraison.Statut.REFUSEE,
        Livraison.Statut.ECHEC,
        Livraison.Statut.RETOUR_EXPEDITEUR,
    ):
        return True
    return False


@transaction.atomic
def ouvrir_litige(acheteur, reference, motif, description):
    """Ouverture du litige par l'ACHETEUR (CDC §6, RG-05/06/08).

    Idempotence au niveau MÉTIER : un seul litige par commande (OneToOne)
    — toute nouvelle tentative est refusée avec l'état existant.
    Effets atomiques : commande → « en_litige », reversement éventuel
    verrouillé (BLOQUE_LITIGE), événements journalisés.
    """
    commande = commande_de_lacheteur(acheteur, reference)
    if commande is None:
        raise ValidationError("Commande introuvable.")

    motif_net = nettoyer_texte(motif, longueur_max=30)
    if motif_net not in Litige.Motif.values:
        raise ValidationError("Motif de litige inconnu.")

    description_net = nettoyer_texte(description, longueur_max=_REGLAGES()["DESCRIPTION_MAX"])
    if len(description_net) < _REGLAGES()["DESCRIPTION_MIN"]:
        raise ValidationError(
            "Décris le problème en au moins "
            f"{_REGLAGES()['DESCRIPTION_MIN']} caractères — le support en a "
            "besoin pour trancher équitablement."
        )

    if commande.statut in (Order.Statut.TERMINEE, Order.Statut.ANNULEE):
        raise ValidationError(
            "Fonds déjà reversés et commande fermée — pour toute réclamation "
            "après clôture, contacte le support (Centre de confiance)."
        )
    if commande.statut not in (Order.Statut.EXPEDIEE, Order.Statut.LIVREE):
        raise ValidationError(
            "Seule une commande expédiée ou livrée peut être contestée."
        )

    if Litige.objects.filter(commande=commande).exists():
        raise ValidationError(
            "Un litige existe déjà pour cette commande — suis-le depuis "
            "cette page, dépose tes preuves ou attends la décision."
        )
    if not _livraison_litigeable(commande, motif_net):
        raise ValidationError(
            "Délai de contestation dépassé (RG-05) : le litige s'ouvre "
            "pendant la fenêtre d'inspection — passée celle-ci, les fonds "
            "sont reversés au vendeur."
        )

    vendeur_pk = (
        Livraison.objects.filter(commande=commande).values_list("vendeur", flat=True).first()
    )
    if vendeur_pk is None:
        raise ValidationError("Aucune livraison associée — litige impossible.")

    # Transition sous verrou de ligne (RG-08, pattern du lot 9).
    commande = Order.objects.select_for_update().get(pk=commande.pk)
    litige = Litige(
        commande=commande,
        ouvert_par=acheteur,
        vendeur_id=vendeur_pk,
        motif=motif_net,
        description=description_net,
        delai_reponse_heures=_REGLAGES()["DELAI_REPONSE_VENDEUR_HEURES"],
    )
    litige.save()
    litige.refresh_from_db()
    litige.reference = _reference_litige(litige)
    litige.save(update_fields=["reference"])

    _journaliser(
        litige,
        EvenementLitige.Type.OUVERTURE,
        acteur=acheteur,
        empreinte="ouverture",
        motif=motif_net,
    )

    commande.statut = Order.Statut.EN_LITIGE
    commande.save(update_fields=["statut", "updated_at"])

    # Feuille de route 2.3/3.2 : le VENDEUR apprend le litige (l'acheteur,
    # lui, vient de l'ouvrir) — cloche + relais WhatsApp éventuel.
    from apps.accounts.models import User  # noqa: PLC0415
    from apps.notifications.services import notifier  # noqa: PLC0415

    vendeur_litige = User.objects.filter(pk=vendeur_pk).first()
    if vendeur_litige is not None:
        notifier(
            vendeur_litige,
            "nouveau_litige",
            "Litige ouvert ⚠️",
            f"{acheteur.username} conteste la commande {commande.reference} "
            f"({litige.get_motif_display()}). Dépose ta réponse et tes "
            "preuves — un arbitre tranche.",
            f"/commandes/{commande.reference}",
        )

    # RG-05 : le reversement (déjà demandé ou à venir) ne partira pas.
    livraison = Livraison.objects.select_for_update().filter(commande=commande).first()
    if livraison is not None and livraison.statut_reversement in (
        Livraison.StatutReversement.AUCUN,
        Livraison.StatutReversement.DEMANDE,
    ):
        livraison.statut_reversement = Livraison.StatutReversement.BLOQUE_LITIGE
        livraison.save(update_fields=["statut_reversement", "updated_at"])
        EvenementSuivi.objects.get_or_create(
            livraison=livraison,
            empreinte="reversement_bloque_litige",
            defaults={
                "type": EvenementSuivi.Type.REVERSEMENT_BLOQUE,
                "acteur": acheteur,
                "preuve": {"litige": litige.reference, "motif": motif_net},
            },
        )
    return litige


# --- Réponses et preuves ------------------------------------------------------


@transaction.atomic
def repondre_vendeur(vendeur, reference, texte):
    """Réponse du VENDEUR au litige (CDC §7 : « Réponse aux réclamations
    et dépôt de preuves »). Un litige répondu passe en examen. RG-06 :
    l'empreinte du texte déduplique les soumissions en double."""
    litige = litige_du_vendeur(vendeur, reference)
    if litige.statut in (
        Litige.Statut.DECISION_PRISE,
        Litige.Statut.RETOUR_EN_COURS,
        Litige.Statut.REMBOURSE,
        Litige.Statut.CLOS,
    ):
        raise ValidationError("Le litige est déjà tranché — plus de réponse possible.")
    texte_net = nettoyer_texte(texte, longueur_max=_REGLAGES()["DESCRIPTION_MAX"])
    if len(texte_net) < 10:
        raise ValidationError(
            "Écris une réponse d'au moins 10 caractères — explique ta "
            "préparation, tes preuves et ta proposition."
        )
    empreinte = hashlib.sha256(texte_net.encode("utf-8")).hexdigest()
    if litige.statut == Litige.Statut.OUVERT:
        litige.statut = Litige.Statut.EN_EXAMEN
    litige.save(update_fields=["statut", "updated_at"])
    _journaliser(
        litige,
        EvenementLitige.Type.REPONSE,
        acteur=vendeur,
        empreinte=empreinte,
        extrait=texte_net[:200],
    )
    return litige


def _valider_fichier_piece(fichier):
    """Validation profonde d'une preuve (CDC §14) : extension listée,
    taille plafonnée, signature binaire, décodage réel des images."""
    if fichier is None:
        raise ValidationError("Aucun fichier reçu.")
    nom = _nom_fichier_sain(fichier.name)
    if not nom:
        raise ValidationError("Nom de fichier invalide.")
    extension = os.path.splitext(nom)[1].lower()
    taille_max_image = _REGLAGES()["PIECE_TAILLE_MAX_MO"] * 1024 * 1024
    taille_max_video = _REGLAGES()["VIDEO_TAILLE_MAX_MO"] * 1024 * 1024

    if extension in _EXTENSIONS_IMAGE:
        media_type = PieceJointe.TypeMedia.IMAGE
        taille_max = taille_max_image
    elif extension in _EXTENSIONS_VIDEO:
        media_type = PieceJointe.TypeMedia.VIDEO
        taille_max = taille_max_video
    else:
        raise ValidationError(
            "Format de preuve non autorisé — photos JPG / PNG / WebP, "
            "vidéos MP4 / WebM uniquement."
        )
    if fichier.size > taille_max:
        raise ValidationError(
            f"Pièce trop lourde (maximum {taille_max // (1024 * 1024)} Mo)."
        )

    fichier.seek(0)
    tete = fichier.read(16)
    fichier.seek(0)
    if media_type == PieceJointe.TypeMedia.IMAGE:
        if extension == ".webp":
            if not (tete[:4] == b"RIFF" and tete[8:12] == b"WEBP"):
                raise ValidationError("Le contenu du fichier n'est pas une image WebP.")
        elif not any(tete.startswith(sig) for sig in _SIGNATURES_IMAGE):
            raise ValidationError("Le contenu du fichier n'est pas une image valide.")
        # Décodage réel (Pillow) : un .exe renommé .jpg est refusé ici.
        from PIL import Image  # noqa: PLC0415  (import local : Pillow dispo)

        try:
            with Image.open(fichier) as image:
                image.verify()
        except Exception as erreur:  # noqa: BLE001  (toute erreur = refus)
            raise ValidationError("Le contenu du fichier n'est pas une image valide.") from erreur
        fichier.seek(0)
    else:
        if extension == ".mp4" and tete[4:8] != b"ftyp":
            raise ValidationError("Le contenu du fichier n'est pas une vidéo MP4.")
        if extension == ".webm" and tete[:4] != b"\x1aE\xdf\xa3":
            raise ValidationError("Le contenu du fichier n'est pas une vidéo WebM.")
    return media_type, nom


@transaction.atomic
def depot_piece(acteur, reference, fichier, legende):
    """Dépôt d'une preuve par l'ACHETEUR ou le VENDEUR (CDC §6/§7).

    RG-06 : l'empreinte SHA-256 du contenu interdit le même fichier
    deux fois sur le même litige (anti gonflage / replay).
    """
    litige = litige_de_la_partie(acteur, reference)
    if litige.statut == Litige.Statut.CLOS:
        raise ValidationError("Le litige est clos — plus de dépôt possible.")
    if litige.statut == Litige.Statut.REMBOURSE:
        raise ValidationError("Le litige est remboursé — plus de dépôt possible.")

    media_type, nom = _valider_fichier_piece(fichier)
    legende_net = nettoyer_texte(legende, longueur_max=200)

    fichier.seek(0)
    empreinte = hashlib.sha256()
    for bloc in fichier.chunks():
        empreinte.update(bloc)
    empreinte = empreinte.hexdigest()

    est_acheteur = acteur.pk == litige.ouvert_par_id
    piece = PieceJointe(
        litige=litige,
        depot_par=acteur,
        depot_role=(
            PieceJointe.RoleDepot.ACHETEUR if est_acheteur else PieceJointe.RoleDepot.VENDEUR
        ),
        nom_original=validate_file_name(nom),
        media_type=media_type,
        taille_octets=fichier.size,
        legende=legende_net,
        empreinte=empreinte,
    )
    piece.fichier.save(nom, fichier, save=False)
    try:
        piece.save()
    except Exception as erreur:  # noqa: BLE001
        # Doublon (UniqueConstraint litige+empreinte) ou stockage.
        if "litige_piece_unique" in str(erreur).replace(" ", "_"):
            raise ValidationError("Cette preuve est déjà déposée sur le litige.") from erreur
        raise ValidationError("Dépôt de la preuve impossible.") from erreur

    _journaliser(
        litige,
        EvenementLitige.Type.PIECE,
        acteur=acteur,
        empreinte=f"piece:{empreinte[:48]}",
        fichier=nom,
        type=media_type,
    )
    # Un litige « ouvert » qui reçoit des preuves suit son cours.
    if litige.statut == Litige.Statut.OUVERT:
        litige.statut = Litige.Statut.PREUVES_ATTENDUES
        litige.save(update_fields=["statut", "updated_at"])
    return piece


# --- Examen et décision (admin, RG-10) ----------------------------------------


@transaction.atomic
def passer_en_examen(admin, reference):
    """Passage en examen par le SUPPORT (RG-10). Idempotent (RG-06)."""
    litige = litige_admin(admin, reference)
    if litige.statut == Litige.Statut.EN_EXAMEN:
        return litige
    if litige.statut in (
        Litige.Statut.DECISION_PRISE,
        Litige.Statut.RETOUR_EN_COURS,
        Litige.Statut.REMBOURSE,
        Litige.Statut.CLOS,
    ):
        raise ValidationError("Le litige est déjà tranché.")
    litige.statut = Litige.Statut.EN_EXAMEN
    litige.save(update_fields=["statut", "updated_at"])
    _journaliser(
        litige,
        EvenementLitige.Type.EXAMEN,
        acteur=admin,
        empreinte="examen",
    )
    return litige


@transaction.atomic
def trancher(admin, reference, issue, decision):
    """DÉCISION MOTIVÉE par un admin (CDC §9, RG-10) + effet financier.

    issue = « reversement_vendeur »  → réclamation non fondée : la
    commande quitte « en_litige » et le reversement du lot 9 est exécuté
    (idempotent côté shipments, RG-06) ; litige clos.

    issue = « remboursement_acheteur » → réclamation fondée : retour du
    colis au vendeur, Remboursement DEMANDÉ au prestataire (RG-06), litige
    « retour_en_cours » ; le vendeur confirme la réception du retour
    (retour_recu) → remboursement CONFIRMÉ puis litige clos.

    Idempotence RG-06 : re-trancher le MÊME litige avec la MÊME issue
    après une décision déjà enregistrée est un no-op propre.
    """
    litige = litige_admin(admin, reference)
    if issue not in Litige.Issue.values:
        raise ValidationError("Issue inconnue (remboursement acheteur ou reversement vendeur).")
    decision_net = nettoyer_texte(decision, longueur_max=_REGLAGES()["DESCRIPTION_MAX"])
    if len(decision_net) < _REGLAGES()["DECISION_MIN"]:
        raise ValidationError(
            "La décision doit être MOTIVÉE (au moins "
            f"{_REGLAGES()['DECISION_MIN']} caractères) — CDC §9 : elle est "
            "opposable aux deux parties."
        )
    if litige.statut in (Litige.Statut.REMBOURSE, Litige.Statut.CLOS):
        raise ValidationError("Le litige est déjà clos.")
    if litige.statut == Litige.Statut.DECISION_PRISE and litige.issue == issue:
        return litige  # rejeu identique : no-op (RG-06)
    if litige.statut in (
        Litige.Statut.DECISION_PRISE,
        Litige.Statut.RETOUR_EN_COURS,
    ):
        raise ValidationError(
            "Une décision différente existe déjà sur ce litige — annule-la "
            "depuis l'administration Django si nécessaire."
        )

    commande = Order.objects.select_for_update().get(pk=litige.commande_id)
    litige.statut = Litige.Statut.DECISION_PRISE
    litige.issue = issue
    litige.decision = decision_net
    litige.tranche_par = admin
    litige.tranche_le = timezone.now()
    litige.save(
        update_fields=[
            "statut",
            "issue",
            "decision",
            "tranche_par",
            "tranche_le",
            "updated_at",
        ]
    )
    _journaliser(
        litige,
        EvenementLitige.Type.DECISION,
        acteur=admin,
        empreinte=f"decision:{issue}",
        issue=issue,
    )

    # Feuille de route 2.3/3.2 : la décision est OPPOSABLE — les deux
    # parties en sont informées (cloche + relais WhatsApp éventuel).
    from apps.notifications.services import notifier  # noqa: PLC0415

    issue_affichee = litige.get_issue_display()
    for partie in (litige.ouvert_par, litige.vendeur):
        notifier(
            partie,
            "maj_commande",
            "Décision rendue sur ton litige ⚖️",
            f"Litige {litige.reference} ({commande.reference}) : "
            f"{issue_affichee}. La décision motivée t'attend sur la page "
            "de la commande.",
            f"/commandes/{commande.reference}",
        )

    if issue == Litige.Issue.REVERSEMENT_VENDEUR:
        # RG-04 : décision admin = événement admissible → libération.
        if commande.statut == Order.Statut.EN_LITIGE:
            commande.statut = Order.Statut.LIVREE
            commande.save(update_fields=["statut", "updated_at"])
        from apps.shipments.services import (  # noqa: PLC0415
            demander_reversement_apres_litige,
        )

        demander_reversement_apres_litige(commande, acteur=admin)
        litige.statut = Litige.Statut.CLOS
        litige.save(update_fields=["statut", "updated_at"])
        _journaliser(litige, EvenementLitige.Type.CLOTURE, acteur=admin, empreinte="clos")
        # Fraîchissement des relations (le cache de litige.commande porte
        # encore l'état d'avant décision) — la réponse reflète la base.
        return Litige.objects.select_related(
            "commande", "ouvert_par", "vendeur", "tranche_par"
        ).get(pk=litige.pk)

    # issue == REMBOURSEMENT_ACHETEUR (CDC §16.1 : retour + remboursement)
    if commande.statut == Order.Statut.EN_LITIGE:
        commande.statut = Order.Statut.RETOURNEE
        commande.save(update_fields=["statut", "updated_at"])
    livraison = getattr(commande, "livraison", None)
    if livraison is not None and livraison.statut != Livraison.Statut.RETOUR_EXPEDITEUR:
        livraison.statut = Livraison.Statut.RETOUR_EXPEDITEUR
        livraison.save(update_fields=["statut", "updated_at"])
        EvenementSuivi.objects.get_or_create(
            livraison=livraison,
            empreinte="retour_litige",
            defaults={
                "type": EvenementSuivi.Type.RETOUR_EXPEDITEUR,
                "acteur": admin,
                "preuve": {"litige": litige.reference, "issue": issue},
            },
        )
    remboursement = getattr(litige, "remboursement", None)
    if remboursement is None:
        paiement_reference = (
            commande.paiements.order_by("-created_at")
            .values_list("reference", flat=True)
            .first()
            or ""
        )
        remboursement = Remboursement(
            litige=litige,
            montant=commande.total,  # RG-01 : source de vérité backend
            paiement_reference=paiement_reference,
            mode="simulation",
        )
        remboursement.save()
        remboursement.refresh_from_db()
        remboursement.reference = _reference_remboursement(remboursement)
        remboursement.save(update_fields=["reference"])
        EvenementRemboursement.objects.get_or_create(
            remboursement=remboursement,
            empreinte="demande",
            defaults={
                "type": EvenementRemboursement.Type.DEMANDE,
                "detail": {"montant": str(remboursement.montant)},
            },
        )
    litige.statut = Litige.Statut.RETOUR_EN_COURS
    litige.save(update_fields=["statut", "updated_at"])
    _journaliser(
        litige,
        EvenementLitige.Type.RETOUR,
        acteur=admin,
        empreinte="retour",
        remboursement=remboursement.reference,
    )
    # Fraîchissement : commande retournée + remboursement rattaché —
    # la réponse reflète la base, pas le cache de relation pré-décision.
    return Litige.objects.select_related(
        "commande", "ouvert_par", "vendeur", "tranche_par", "remboursement"
    ).get(pk=litige.pk)


@transaction.atomic
def retour_recu(vendeur, reference):
    """Le VENDEUR confirme la réception du colis retourné → remboursement
    confirmé au prestataire (simulation) puis litige clos (CDC §11 :
    retour en cours → remboursé → clos). Idempotent (RG-06)."""
    litige = litige_du_vendeur(vendeur, reference)
    if litige.statut in (Litige.Statut.REMBOURSE, Litige.Statut.CLOS):
        return litige  # rejeu : no-op
    if litige.statut != Litige.Statut.RETOUR_EN_COURS:
        raise ValidationError("Aucun retour en cours sur ce litige.")
    remboursement = getattr(litige, "remboursement", None)
    if remboursement is None:
        raise ValidationError("Aucun remboursement attaché — support notifié.")
    if remboursement.statut != Remboursement.Statut.CONFIRME:
        # Prestataire de remboursement — simulation (aucun transfert réel) :
        # même contrat que le paiement (lot 8) et le reversement (lot 9).
        remboursement.statut = Remboursement.Statut.CONFIRME
        remboursement.statut_prestataire = "completed"
        remboursement.save(update_fields=["statut", "statut_prestataire", "updated_at"])
        EvenementRemboursement.objects.get_or_create(
            remboursement=remboursement,
            empreinte="confirmation",
            defaults={
                "type": EvenementRemboursement.Type.CONFIRMATION,
                "detail": {"statut_prestataire": "completed", "mode": "simulation"},
            },
        )
    litige.statut = Litige.Statut.REMBOURSE
    litige.save(update_fields=["statut", "updated_at"])
    _journaliser(
        litige,
        EvenementLitige.Type.REMBOURSEMENT,
        acteur=vendeur,
        empreinte="remboursement",
        reference=remboursement.reference,
    )
    litige.statut = Litige.Statut.CLOS
    litige.save(update_fields=["statut", "updated_at"])
    _journaliser(litige, EvenementLitige.Type.CLOTURE, acteur=vendeur, empreinte="clos")
    return litige


# --- Consultations ------------------------------------------------------------


def litiges_acheteur(acheteur):
    """Les litiges ouverts par cet acheteur (CDC §6 : « litiges »)."""
    return (
        Litige.objects.filter(ouvert_par=acheteur)
        .select_related("commande", "ouvert_par", "vendeur")
        .order_by("-created_at")[:100]
    )


def litiges_vendeur(vendeur):
    """Les litiges des commandes de ce vendeur (CDC §7)."""
    return (
        Litige.objects.filter(vendeur=vendeur)
        .select_related("commande", "ouvert_par", "vendeur")
        .order_by("-created_at")[:100]
    )


def litiges_admin_tous(admin):
    """Tous les litiges pour le centre de résolution (RG-10)."""
    if not est_admin(admin):
        raise ValidationError("Réservé aux administrateurs (RG-10).")
    return (
        Litige.objects.select_related("commande", "ouvert_par", "vendeur")
        .order_by("-created_at")[:200]
    )


def delai_reponse_expire_le(litige):
    """Échéance VISIBLE du vendeur (CDC §17 : délais affichés)."""
    return litige.created_at + timedelta(hours=litige.delai_reponse_heures)
