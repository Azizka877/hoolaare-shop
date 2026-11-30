"""Services du domaine accounts : création de comptes et flux OTP.

Règle du projet : la logique métier vit ici, jamais dans les vues (vues fines).
"""
import random
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import SellerProfile

User = get_user_model()

OTP_DUREE_MINUTES = 10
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
    print(f"[OTP] code pour {user.phone or user.username} : {code}")
    return code


def verifier_otp(user, code):
    """Vérifie le code ; si OK : téléphone marqué vérifié, code effacé."""
    if not user.otp_code or user.otp_expires_at is None:
        raise ValidationError("Aucun code OTP en cours — demandez un nouveau code.")
    if timezone.now() > user.otp_expires_at:
        raise ValidationError("Code OTP expiré — demandez un nouveau code.")
    if code != user.otp_code:
        raise ValidationError("Code OTP incorrect.")
    user.is_phone_verified = True
    user.otp_code = ""
    user.otp_expires_at = None
    user.save(update_fields=["is_phone_verified", "otp_code", "otp_expires_at"])
    return True
