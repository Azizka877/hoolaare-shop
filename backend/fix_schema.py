# -*- coding: utf-8 -*-
"""
fix_schema.py — Corrige Swagger pour les 3 vues « auth » (register, otp/request,
otp/verify) qui affichaient « No parameters » sans panneau Request body.

Cause : ces 3 vues sont des APIView brutes sans annotation de schéma —
l'API FONCTIONNAIT, c'est seulement la documentation qui ne montrait pas
les champs. On ajoute les annotations @extend_schema de drf-spectacular.

À placer DANS backend/ (à côté de manage.py) puis :
    python fix_schema.py

Ne touche qu'à UN SEUL FICHIER :
  apps/accounts/api/views.py  (l'ancien est gardé en .bak)

Après : relance le serveur, puis Ctrl+F5 sur http://localhost:8000/api/v1/docs/
  POST /register/     -> panneau « Request body » avec username/email/phone/role/password
                         et réponse 201 détaillée (id, role, is_phone_verified...)
  POST /otp/request/  -> champ « identifiant »
  POST /otp/verify/   -> champs « identifiant » + « code »
"""
import shutil
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
TARGET = BACKEND / "apps" / "accounts" / "api" / "views.py"

NEW_VIEWS = '''from django.conf import settings
from django.core.exceptions import ValidationError
from drf_spectacular.utils import OpenApiResponse, extend_schema, inline_serializer
from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ..models import User
from ..serializers import InscriptionSerializer, UtilisateurSerializer
from ..services import emettre_otp, trouver_utilisateur, verifier_otp


class InscriptionView(APIView):
    """POST /api/v1/auth/register/ — création d'un compte acheteur/vendeur."""

    permission_classes = [AllowAny]

    @extend_schema(
        request=InscriptionSerializer,
        responses={
            201: UtilisateurSerializer,
            400: OpenApiResponse(
                description="Erreur de validation (nom déjà pris, mot de passe faible...)"
            ),
        },
        summary="Créer un compte acheteur ou vendeur",
    )
    def post(self, request):
        serializer = InscriptionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UtilisateurSerializer(user).data, status=201)


class OtpRequestView(APIView):
    """POST /api/v1/auth/otp/request/ — émet un code OTP (dev : renvoyé + console)."""

    permission_classes = [AllowAny]

    @extend_schema(
        request=inline_serializer(
            name="OtpRequestInput",
            fields={
                "identifiant": serializers.CharField(
                    help_text="Nom d'utilisateur OU numéro de téléphone du compte."
                ),
            },
        ),
        responses={
            200: inline_serializer(
                name="OtpRequestOutput",
                fields={
                    "detail": serializers.CharField(),
                    "code_dev": serializers.CharField(
                        required=False,
                        help_text="Code OTP renvoyé uniquement quand DEBUG=True.",
                    ),
                },
            ),
            404: OpenApiResponse(description="Compte introuvable pour cet identifiant"),
        },
        summary="Demander un code OTP (valable 10 minutes)",
    )
    def post(self, request):
        identifiant = (request.data.get("identifiant") or "").strip()
        user = trouver_utilisateur(identifiant) if identifiant else None
        if user is None:
            return Response(
                {"detail": "Compte introuvable pour cet identifiant."}, status=404
            )
        code = emettre_otp(user)
        reponse = {"detail": "Code OTP émis, valable 10 minutes."}
        if settings.DEBUG:
            reponse["code_dev"] = code  # uniquement en développement
        return Response(reponse)


class OtpVerifyView(APIView):
    """POST /api/v1/auth/otp/verify/ — vérifie le code et valide le téléphone."""

    permission_classes = [AllowAny]

    @extend_schema(
        request=inline_serializer(
            name="OtpVerifyInput",
            fields={
                "identifiant": serializers.CharField(
                    help_text="Nom d'utilisateur OU numéro de téléphone du compte."
                ),
                "code": serializers.CharField(help_text="Code à 6 chiffres reçu."),
            },
        ),
        responses={
            200: inline_serializer(
                name="OtpVerifyOutput",
                fields={"detail": serializers.CharField()},
            ),
            400: OpenApiResponse(description="Code incorrect ou expiré"),
            404: OpenApiResponse(description="Compte introuvable pour cet identifiant"),
        },
        summary="Vérifier le code OTP",
    )
    def post(self, request):
        identifiant = (request.data.get("identifiant") or "").strip()
        code = (request.data.get("code") or "").strip()
        user = trouver_utilisateur(identifiant) if identifiant else None
        if user is None:
            return Response(
                {"detail": "Compte introuvable pour cet identifiant."}, status=404
            )
        try:
            verifier_otp(user, code)
        except ValidationError as erreur:
            return Response({"detail": "; ".join(erreur.messages)}, status=400)
        return Response({"detail": "Téléphone vérifié. Vous pouvez vous connecter."})


class MonProfilView(generics.RetrieveAPIView):
    """GET /api/v1/auth/me/ — profil de l'utilisateur connecté."""

    permission_classes = [IsAuthenticated]
    serializer_class = UtilisateurSerializer

    def get_object(self):
        return self.request.user
'''


def main():
    print(f"Dossier backend détecté : {BACKEND}\n")

    if not (BACKEND / "apps" / "accounts").is_dir():
        print("[ERREUR] apps/accounts introuvable — lance le script depuis backend/")
        raise SystemExit(1)

    if TARGET.exists():
        shutil.copy2(TARGET, TARGET.with_suffix(TARGET.suffix + ".bak"))
        note = "(ancien gardé en .bak)"
    else:
        note = "(nouveau)"
    TARGET.write_text(NEW_VIEWS, encoding="utf-8")
    print(f"[OK] apps/accounts/api/views.py — {len(NEW_VIEWS)} caractères {note}")

    print("\nTerminé. Puis, une commande à la fois :")
    print("  python manage.py check")
    print("  python manage.py runserver")
    print("Puis Ctrl+F5 sur http://localhost:8000/api/v1/docs/ :")
    print("  POST /register/     -> Request body avec username/email/phone/role/password")
    print("  POST /otp/request/  -> champ identifiant")
    print("  POST /otp/verify/   -> champs identifiant + code")


if __name__ == "__main__":
    main()