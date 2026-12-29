from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from ..models import Adresse, SellerProfile, User  # SellerProfile : Lot 34
from ..serializers import AdresseSerializer, ChangementMotDePasseSerializer, InscriptionSerializer, MonProfilSerializer, UtilisateurSerializer
from ..services import (  # noqa: F401 — Lot 34 : vérification plateforme
    decision_verification,
    emettre_otp,
    emettre_otp_profil,
    soumettre_demande_verification,
    statut_verification,
    trouver_utilisateur,
    verifier_otp,
)


class ConnexionView(TokenObtainPairView):
    """POST /api/v1/auth/token/ — connexion JWT écrêtée (CDC §14).

    Deux barrières anti brute force (audit 2026-12, SEC-004) :
      1. throttling scoped « connexion » (8/min par IP, settings base) ;
      2. verrouillage PAR COMPTE (cache) : au-delà de 5 échecs en 15 min,
         le compte refuse toute tentative 15 min — indépendant de l'IP
         (derrière un ingress multi-instances, la limite par IP seule peut
         être contournée). Le compteur est effacé à la réussite.
    Les erreurs restent volontairement génériques (« No active account
    found ») pour ne pas révéler si le compte existe.
    """

    throttle_scope = "connexion"

    def post(self, request, *args, **kwargs):
        identifiant = str(request.data.get("username") or "").strip().lower()
        cle = f"connexion:echecs:{identifiant}" if identifiant else None
        if cle and cache.get(cle, 0) >= 5:
            return Response(
                {
                    "detail": "Trop de tentatives de connexion — "
                    "réessayez dans un quart d'heure."
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )
        try:
            # Un échec de connexion LÈVE AuthenticationFailed (traduite en
            # 401 par DRF au niveau dispatch) : le compteur doit être
            # incrémenté dans le except, pas après le return.
            reponse = super().post(request, *args, **kwargs)
        except Exception:
            if cle:
                echecs = cache.get(cle, 0) + 1
                cache.set(cle, echecs, 15 * 60)
            raise
        if cle:
            if reponse.status_code < 400:
                cache.delete(cle)
            else:
                echecs = cache.get(cle, 0) + 1
                cache.set(cle, echecs, 15 * 60)
        return reponse


class OtpRequestView(APIView):
    """POST /api/v1/auth/otp/request/ — émet un code OTP (dev : renvoyé + console).

    SEC-001 (audit 2026-12) : la réponse est IDENTIQUE que le compte existe
    ou non — plus d'énumération de usernames / téléphones via le 404.
    """

    permission_classes = [AllowAny]
    throttle_scope = "otp"

    def post(self, request):
        identifiant = (request.data.get("identifiant") or "").strip()
        user = trouver_utilisateur(identifiant) if identifiant else None
        if user is not None:
            emettre_otp(user)
        reponse = {
            "detail": "Si un compte correspond à cet identifiant, "
            "un code vient d'être envoyé."
        }
        if settings.DEBUG and user is not None:
            reponse["code_dev"] = user.otp_code  # uniquement en développement
        return Response(reponse)


class InscriptionView(APIView):
    """POST /api/v1/auth/register/ — création d'un compte acheteur/vendeur."""

    permission_classes = [AllowAny]
    throttle_scope = "inscription"

    def post(self, request):
        serializer = InscriptionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UtilisateurSerializer(user).data, status=201)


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
            # SEC-006 : les refresh tokens du compte deviennent inutilisables.
            from rest_framework_simplejwt.token_blacklist.models import (
                BlacklistedToken,
                OutstandingToken,
            )

            for jeton in OutstandingToken.objects.filter(user=request.user):
                BlacklistedToken.objects.get_or_create(token=jeton)
        except Exception:  # noqa: BLE001 — blacklist absente : la suppression prime
            pass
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


# --- Lot 34 : vérification plateforme (CDC §14) ------------------------------

from ..permissions import EstAdministrateur
from ..serializers import DemandeVerificationSerializer


class EnvoyerCodeTelephoneView(APIView):
    """POST /auth/verifier-telephone/envoyer/ — OTP pour le numéro connecté.

    Contrairement à /auth/otp/request/ (flux public inscription/connexion),
    ce endpoint authentifié n'accepte JAMAIS d'identifiant : le code part
    uniquement vers le compte connecté — impossible de vérifier le téléphone
    de quelqu'un d'autre.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not (request.user.phone or "").strip():
            return Response(
                {"detail": "Renseignez d'abord votre numéro de téléphone."},
                status=400,
            )
        try:
            code = emettre_otp_profil(request.user)
        except ValidationError as erreur:
            return Response({"detail": "; ".join(erreur.messages)}, status=429)
        reponse = {"detail": "Code envoyé par SMS, valable 10 minutes."}
        if settings.DEBUG:
            reponse["code_dev"] = code  # uniquement en développement
        return Response(reponse)


class VerifierCodeTelephoneView(APIView):
    """POST /auth/verifier-telephone/verifier/ — confirme le code (connecté)."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        code = (request.data.get("code") or "").strip()
        try:
            verifier_otp(request.user, code)
        except ValidationError as erreur:
            return Response({"detail": "; ".join(erreur.messages)}, status=400)
        return Response({"detail": "Téléphone vérifié.", "is_phone_verified": True})


class StatutVerificationView(APIView):
    """GET /auth/statut-verification/ — badges consolidés du compte connecté."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(statut_verification(request.user))


class DemandeVerificationVendeurView(APIView):
    """GET/POST /auth/vendeur/verification/ — demande de vérification vendeur.

    POST (multipart/form-data) : id_type ∈ {CNI, Passeport, Registre de
    commerce, Autre} + id_document (image ou PDF, 5 Mo max).
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(statut_verification(request.user))

    def post(self, request):
        if request.user.role != "vendeur":
            return Response(
                {
                    "detail": "Seuls les comptes vendeurs peuvent déposer une "
                    "demande de vérification."
                },
                status=403,
            )
        serializer = DemandeVerificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            soumettre_demande_verification(
                request.user,
                id_type=serializer.validated_data["id_type"],
                document=serializer.validated_data["id_document"],
            )
        except ValidationError as erreur:
            return Response({"detail": "; ".join(erreur.messages)}, status=400)
        return Response(statut_verification(request.user), status=201)


class AdminDemandesVerificationView(APIView):
    """GET/POST /auth/admin/demandes-verification/ — traitement par l'admin.

    GET  : liste des demandes en attente de validation.
    POST : {"vendeur_id": <id>,
            "action": "valider_identite" | "valider_boutique" | "rejeter",
            "motif": "…"} (motif obligatoire pour un rejet).
    """

    permission_classes = [EstAdministrateur]

    def get(self, request):
        demandes = []
        en_attente = SellerProfile.objects.filter(
            statut_demande=SellerProfile.StatutDemande.EN_ATTENTE
        ).select_related("user")
        for profil_vendeur in en_attente:
            boutique = getattr(profil_vendeur.user, "store", None)
            demandes.append(
                {
                    "vendeur_id": profil_vendeur.user_id,
                    "username": profil_vendeur.user.username,
                    "id_type": profil_vendeur.id_type,
                    "a_document": bool(profil_vendeur.id_document),
                    "telephone_verifie": profil_vendeur.user.is_phone_verified,
                    "boutique": boutique.name if boutique else "",
                }
            )
        return Response({"demandes": demandes})

    def post(self, request):
        vendeur_id = request.data.get("vendeur_id")
        action = (request.data.get("action") or "").strip()
        motif = (request.data.get("motif") or "").strip()
        profil_vendeur = SellerProfile.objects.filter(user_id=vendeur_id).first()
        if profil_vendeur is None:
            return Response({"detail": "Profil vendeur introuvable."}, status=404)
        try:
            decision_verification(profil_vendeur, action, motif)
        except ValidationError as erreur:
            return Response({"detail": "; ".join(erreur.messages)}, status=400)
        except ValueError as erreur:
            return Response({"detail": str(erreur)}, status=400)
        return Response(
            {
                "detail": "Décision appliquée.",
                "statut": statut_verification(profil_vendeur.user),
            }
        )
