from django.conf import settings
from django.core.exceptions import ValidationError
from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from ..models import User
from ..serializers import InscriptionSerializer, UtilisateurSerializer
from ..services import emettre_otp, trouver_utilisateur, verifier_otp


class ConnexionView(TokenObtainPairView):
    """POST /api/v1/auth/token/ — connexion JWT écrêtée (CDC §14).

    Le throttling scoped « connexion » (8/min par IP, settings base)
    limite le brute force de mot de passe ; les erreurs restent volontairement
    génériques (« No active account found ») pour ne pas révéler si le
    compte existe.
    """

    throttle_scope = "connexion"


class InscriptionView(APIView):
    """POST /api/v1/auth/register/ — création d'un compte acheteur/vendeur."""

    permission_classes = [AllowAny]
    throttle_scope = "inscription"

    def post(self, request):
        serializer = InscriptionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UtilisateurSerializer(user).data, status=201)


class OtpRequestView(APIView):
    """POST /api/v1/auth/otp/request/ — émet un code OTP (dev : renvoyé + console)."""

    permission_classes = [AllowAny]
    throttle_scope = "otp"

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
    throttle_scope = "otp"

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
