"""Services du domaine accounts : création de comptes et flux OTP.

Règle du projet : la logique métier vit ici, jamais dans les vues (vues fines).

Lot 8 (CDC §14 : « limitation des tentatives ») : les vérifications OTP
sont verrouillées — 5 codes faux consécutifs invalident le code en cours
et forcent un nouveau « demande de code ». Les routes OTP sont en plus
écrêtées par le throttling DRF (5/min, settings base).
"""
import random
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import SellerProfile

User = get_user_model()

OTP_DUREE_MINUTES = 10
OTP_MAX_TENTATIVES = 5
OTP_VERROU_SECONDES = 15 * 60
ROLES_AUTORISES_API = ("acheteur", "vendeur")


def creer_utilisateur(*, username, password, email="", phone="", role="acheteur"):
    """Crée un compte acheteur ou vendeur (+ profil vendeur vide).

    Le rôle admin ne peut JAMAIS être obtenu via l'API — uniquement via /admin.
    """
    if role not in ROLES_AUTORISES_API:
        role = "acheteur"
    user = User(username=username, email=email, phone=phone, role=role)
    user.set_password(password)
    user.save()
    if role == "vendeur":
        SellerProfile.objects.get_or_create(user=user)
    return user


def trouver_utilisateur(identifiant):
    """Retrouve un compte par nom d'utilisateur OU par téléphone."""
    return (
        User.objects.filter(username=identifiant).first()
        or User.objects.filter(phone=identifiant).first()
    )


def _cle_tentatives(user):
    """Clé de compteur en cache : par utilisateur, impossible à contourner
    depuis le navigateur (le throttling DRF écrête déjà par IP)."""
    return f"otp:tentatives:{user.pk}"


def emettre_otp(user):
    """Génère un code OTP à 6 chiffres, valable 10 minutes.

    MVP : pas encore de prestataire SMS — le code est affiché dans la console
    du serveur et renvoyé dans la réponse uniquement quand DEBUG=True.
    En production (Phase 2) : brancher un prestataire SMS et ne plus jamais
    renvoyer le code dans la réponse.
    """
    code = f"{random.randint(0, 999999):06d}"
    user.otp_code = code
    user.otp_expires_at = timezone.now() + timedelta(minutes=OTP_DUREE_MINUTES)
    user.save(update_fields=["otp_code", "otp_expires_at"])
    cache.set(_cle_tentatives(user), 0, OTP_VERROU_SECONDES)
    print(f"[OTP] code pour {user.phone or user.username} : {code}")
    return code


def verifier_otp(user, code):
    """Vérifie le code ; si OK : téléphone marqué vérifié, code effacé.

    Anti brute force : au-delà de OTP_MAX_TENTATIVES codes faux, le code
    en cours est invalidé (on doit en redemander un) — un attaquant ne
    peut donc pas tester un million de combinaisons sur un code vivant.
    """
    if not user.otp_code or user.otp_expires_at is None:
        raise ValidationError("Aucun code OTP en cours — demandez un nouveau code.")
    if timezone.now() > user.otp_expires_at:
        raise ValidationError("Code OTP expiré — demandez un nouveau code.")
    tentatives = cache.get(_cle_tentatives(user), 0)
    if tentatives >= OTP_MAX_TENTATIVES:
        user.otp_code = ""
        user.otp_expires_at = None
        user.save(update_fields=["otp_code", "otp_expires_at"])
        raise ValidationError(
            "Trop de codes incorrects — demandez un nouveau code."
        )
    if code != user.otp_code:
        cache.set(_cle_tentatives(user), tentatives + 1, OTP_VERROU_SECONDES)
        reste = OTP_MAX_TENTATIVES - tentatives - 1
        message = "Code OTP incorrect."
        if reste > 0:
            message += f" {reste} tentative(s) avant invalidation."
        raise ValidationError(message)
    user.is_phone_verified = True
    user.otp_code = ""
    user.otp_expires_at = None
    user.save(update_fields=["is_phone_verified", "otp_code", "otp_expires_at"])
    cache.delete(_cle_tentatives(user))
    return True


# --- Lot 34 : vérification plateforme (numéro + vendeur, CDC §14) ------------

COOLDOWN_OTP_SECONDES = 60


def envoyer_sms(numero, message):
    """Envoie un SMS via le prestataire configuré (point d'entrée unique).

    MVP : impression console — aucun prestataire SMS n'est branché tant que
    la Phase 2 n'est pas engagée. En production, brancher ICI le prestataire
    réel et ne plus jamais renvoyer le code dans la réponse HTTP.
    """
    print("[SMS] -> " + str(numero) + " : " + str(message))


def emettre_otp_profil(user):
    """Émet un OTP pour vérifier LE numéro du compte connecté (anti-abus).

    Différences avec emettre_otp() (flux public inscription/connexion) :
      - délai minimum de 60 s entre deux envois (anti-spam) ;
      - le code est aussi « envoyé » par SMS via envoyer_sms().
    """
    if user.otp_code and user.otp_expires_at:
        emission = user.otp_expires_at - timedelta(minutes=OTP_DUREE_MINUTES)
        if timezone.now() < emission + timedelta(seconds=COOLDOWN_OTP_SECONDES):
            raise ValidationError(
                "Un code vient d'être envoyé — patientez une minute avant de redemander."
            )
    code = emettre_otp(user)
    envoyer_sms(
        user.phone or user.username,
        "Hoolaare Shop : votre code de vérification est " + code
        + " (valable 10 minutes).",
    )
    return code


def statut_verification(user):
    """Statut consolidé des badges de vérification (CDC §14).

    Le CDC impose d'« expliquer précisément ce que chaque badge signifie » :
    chaque niveau renvoie donc verifie + libelle + explication.
    """
    profil_vendeur = None
    if user.role == "vendeur":
        profil_vendeur = SellerProfile.objects.filter(user=user).first()
    boutique = getattr(user, "store", None) if user.role == "vendeur" else None
    telephone_verifie = bool(user.is_phone_verified)
    identite_verifiee = bool(profil_vendeur and profil_vendeur.is_identity_verified)
    boutique_controlee = bool(profil_vendeur and profil_vendeur.is_store_checked)
    return {
        "role": user.role,
        "telephone": {
            "verifie": telephone_verifie,
            "libelle": "Téléphone vérifié" if telephone_verifie else "Téléphone non vérifié",
            "explication": (
                "Votre numéro a été confirmé par code OTP — il sert aux codes de "
                "remise des colis (OTP livraison) et aux alertes de commande."
                if telephone_verifie
                else "Vérifiez votre numéro par code OTP : il servira à la remise des colis et aux alertes."
            ),
        },
        "identite": {
            "verifie": identite_verifiee,
            "libelle": "Identité vérifiée" if identite_verifiee else "Identité non vérifiée",
            "explication": "Une pièce d'identité (CNI, passeport ou registre de commerce) a été déposée puis contrôlée par l'administration.",
        },
        "boutique_controlee": {
            "verifie": boutique_controlee,
            "libelle": "Boutique contrôlée" if boutique_controlee else "Boutique non contrôlée",
            "explication": "L'administration a contrôlé la boutique : articles, localisation et conformité aux règles de la place de marché.",
        },
        "vendeur_verifie": telephone_verifie and identite_verifiee and boutique_controlee,
        "statut_demande": profil_vendeur.statut_demande if profil_vendeur else "aucune",
        "motif_rejet": (profil_vendeur.motif_rejet or "") if profil_vendeur else "",
        "id_type": (profil_vendeur.id_type or "") if profil_vendeur else "",
        "a_document": bool(profil_vendeur and bool(profil_vendeur.id_document)),
        "boutique_statut": boutique.statut if boutique else None,
        "boutique_nom": boutique.name if boutique else "",
    }


def soumettre_demande_verification(user, *, id_type, document):
    """Dépôt de la demande de vérification vendeur (niveau 2 : identité)."""
    if user.role != "vendeur":
        raise ValidationError(
            "Seuls les comptes vendeurs peuvent déposer une demande de vérification."
        )
    if not (id_type or "").strip():
        raise ValidationError(
            "Indiquez le type de pièce (CNI, passeport, registre de commerce…)."
        )
    if document is None:
        raise ValidationError("Joignez la pièce justificative (image ou PDF, 5 Mo max).")
    profil_vendeur, _ = SellerProfile.objects.get_or_create(user=user)
    profil_vendeur.id_type = id_type.strip()[:30]
    profil_vendeur.id_document = document
    profil_vendeur.statut_demande = SellerProfile.StatutDemande.EN_ATTENTE
    profil_vendeur.motif_rejet = ""
    profil_vendeur.save()
    return profil_vendeur


def decision_verification(profil_vendeur, action, motif=""):
    """Décision d'administration sur une demande de vérification.

    action ∈ {"valider_identite", "valider_boutique", "rejeter"} :
      - valider_identite -> badge niveau 2 (SellerProfile.is_identity_verified) ;
      - valider_boutique -> badge niveau 3 (is_store_checked) et, si la
        boutique existe, son statut passe à « vérifiée » (affichage public) ;
      - rejeter          -> demande rejetée + motif renvoyé au vendeur.
    """
    from apps.stores.models import Store  # import tardif : évite tout cycle

    action = (action or "").strip()
    if action == "valider_identite":
        profil_vendeur.is_identity_verified = True
        profil_vendeur.statut_demande = SellerProfile.StatutDemande.ACCEPTEE
        profil_vendeur.save()
    elif action == "valider_boutique":
        profil_vendeur.is_store_checked = True
        profil_vendeur.save()
        boutique = getattr(profil_vendeur.user, "store", None)
        if boutique is not None and boutique.statut == Store.Statut.EN_ATTENTE:
            boutique.statut = Store.Statut.VERIFIEE
            boutique.save(update_fields=["statut", "updated_at"])
    elif action == "rejeter":
        if not (motif or "").strip():
            raise ValidationError(
                "Indiquez le motif du rejet — le vendeur verra ce motif."
            )
        profil_vendeur.statut_demande = SellerProfile.StatutDemande.REJETEE
        profil_vendeur.motif_rejet = motif.strip()
        profil_vendeur.save()
    else:
        raise ValueError("Action inconnue : " + str(action))
    return profil_vendeur





# --- SEC-006 (audit 2026-12) : révocation des sessions ----------------------

def revoquer_sessions(utilisateur) -> int:
    """Blackliste TOUS les refresh tokens actifs d'un compte (SEC-006).

    Appelé au changement de mot de passe (un token volé ne survit pas à
    la reprise du compte par son propriétaire) et à la suppression du
    compte (les sessions mortes ne doivent pas traîner).

    La blacklist simplejwt peut être indisponible (app non installée,
    table non migrée) : on n'empêche JAMAIS l'opération principale — le
    mot de passe ou la suppression primem. Retourne le nombre de jetons
    révoqués (0 si la blacklist est absente), utile en logs et en tests.
    """
    try:
        from rest_framework_simplejwt.token_blacklist.models import (
            BlacklistedToken,
            OutstandingToken,
        )

        total = 0
        for jeton in OutstandingToken.objects.filter(user=utilisateur):
            _, cree = BlacklistedToken.objects.get_or_create(token=jeton)
            total += int(cree)
        return total
    except Exception:  # noqa: BLE001 — blacklist absente : l'opération prime
        return 0