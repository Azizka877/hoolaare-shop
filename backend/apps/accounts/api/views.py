from django.conf import settings
from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from ..models import Adresse, User
from ..serializers import AdresseSerializer, ChangementMotDePasseSerializer, InscriptionSerializer, MonProfilSerializer, UtilisateurSerializer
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


class MonProfilView(generics.RetrieveUpdateAPIView):
    """GET /api/v1/auth/me/ — profil · PATCH /api/v1/auth/me/ — modification (CDC §6)."""

    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user

    def get_serializer_class(self):
        if self.request.method in ("PATCH", "PUT"):
            return MonProfilSerializer
        return UtilisateurSerializer



# --- Lot 31 : adresses + sécurité du compte (CDC §6) -------------------------

class AdresseListCreateView(generics.ListCreateAPIView):
    """GET + POST /api/v1/auth/adresses/ — adresses de l'utilisateur connecté."""

    serializer_class = AdresseSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Adresse.objects.filter(utilisateur=self.request.user)


class AdresseDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET + PATCH + DELETE /api/v1/auth/adresses/<id>/."""

    serializer_class = AdresseSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Adresse.objects.filter(utilisateur=self.request.user)


class ChangementMotDePasseView(APIView):
    """POST /api/v1/auth/changer-mot-de-passe/ — ancien + nouveau + confirmation."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangementMotDePasseSerializer(
            instance=request.user, data=request.data
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"detail": "Mot de passe mis à jour avec succès."})


class SuppressionCompteView(APIView):
    """POST /api/v1/auth/supprimer-compte/ — suppression définitive du compte.

    À la GitHub / Vercel : la requête doit renvoyer la propre adresse e-mail
    (ou l'identifiant si aucun e-mail) de l'utilisateur pour confirmation.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        confirmation = (request.data.get("confirmation") or "").strip().lower()
        email = (request.user.email or "").strip().lower()
        username = (request.user.username or "").strip().lower()
        attendu = email or username
        if not confirmation or confirmation != attendu:
            champ = "adresse e-mail" if email else "identifiant"
            return Response(
                {"detail": "La confirmation ne correspond pas à votre " + champ + "."},
                status=400,
            )
        try:
            request.user.delete()
        except ProtectedError:
            return Response(
                {
                    "detail": "Des données protégées référencent encore ce compte ; "
                    "contactez le support pour finaliser la suppression."
                },
                status=400,
            )
        return Response({"detail": "Compte supprimé définitivement."})
