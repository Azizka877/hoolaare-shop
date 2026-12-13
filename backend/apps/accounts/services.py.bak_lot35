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
