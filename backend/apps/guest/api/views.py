"""Vues API de l'achat sans compte — feuille de route 3.3.

Vues minces : toute la règle vit dans services.py. Trois routes :
  1. demander-code   : AllowAny + throttle « otp » (5/min par IP) —
     émet l'OTP, même réponse quel que soit l'état du numéro ;
  2. verifier-code   : AllowAny + throttle « otp » — le code prouve la
     possession du numéro, émet la session JWT et la commande ;
  3. mot-de-passe    : IsAuthenticated — transforme le compte OTP en
     compte complet (« éventuellement créer un compte après l'achat »).

Le JWT est émis par simplejwt standard (RefreshToken.for_user) : le
front l'utilise comme une connexion normale — /me/, /commandes/,
/paiement/<ref> et la gamification fonctionnent d'emblée.
"""

from django.core.exceptions import ValidationError
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.serializers import UtilisateurSerializer
from apps.orders.serializers import CommandeSerializer

from .. import services


def _erreur(erreur):
    return Response(
        {"detail": "; ".join(erreur.messages)}, status=status.HTTP_400_BAD_REQUEST
    )


class DemanderCodeAchatView(APIView):
    """POST /api/v1/guest/achat/demander-code/ — {telephone, articles}.

    La réponse est identique que le numéro soit neuf ou connu (pas
    d'énumération, même discipline que OtpRequestView du socle). En
    DEBUG, le code est renvoyé (code_dev) pour faciliter les tests.
    """

    permission_classes = [AllowAny]
    throttle_scope = "otp"

    def post(self, request):
        try:
            resultat = services.demander_code_achat(
                request.data.get("telephone"),
                request.data.get("articles"),
            )
        except ValidationError as erreur:
            return _erreur(erreur)
        reponse = {
            "detail": "Si le numéro est correct, un code vient d'être "
            "envoyé par SMS — il est valable 10 minutes.",
            "telephone": services.normaliser_telephone(
                request.data.get("telephone")
            ),
        }
        if resultat["code_dev"]:
            reponse["code_dev"] = resultat["code_dev"]
        return Response(reponse)


class FinaliserAchatView(APIView):
    """POST /api/v1/guest/achat/verifier-code/ — le code + le détail de
    livraison. Succès : session JWT + commande « en_attente_paiement ».

    Le front retransmet ses articles (flux sans état côté serveur) :
    ils sont REVALIDÉS au moment T par le socle (RG-01) — le total ne
    peut jamais venir du client.
    """

    permission_classes = [AllowAny]
    throttle_scope = "otp"

    def post(self, request):
        try:
            resultat = services.finaliser_achat(
                request.data.get("telephone"),
                request.data.get("code"),
                request.data.get("articles"),
                adresse=request.data.get("adresse"),
                telephone_contact=request.data.get("telephone_contact"),
                note=request.data.get("note") or "",
                zone_id=request.data.get("zone_id"),
                point_retrait_id=request.data.get("point_retrait_id"),
            )
        except ValidationError as erreur:
            return _erreur(erreur)

        user = resultat["utilisateur"]
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "utilisateur": UtilisateurSerializer(user).data,
                "a_mot_de_passe": resultat["a_mot_de_passe"],
                "commande": CommandeSerializer(
                    resultat["commande"],
                    context={"request": request},
                ).data,
            },
            status=status.HTTP_201_CREATED,
        )


class DefinirMotDePasseView(APIView):
    """POST /api/v1/guest/mot-de-passe/ — {password} du compte connecté
    sans mot de passe (compte OTP devenu compte complet)."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        mot = str(request.data.get("password") or "")
        try:
            services.definir_mot_de_passe(request.user, mot)
        except ValidationError as erreur:
            return _erreur(erreur)
        return Response(
            {
                "detail": "Mot de passe défini — ton compte est complet. "
                "Tu peux maintenant te connecter avec."
            }
        )
