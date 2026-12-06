"""Vues API de l'app chat — routes fines, décisions dans services.py.

Acteurs et périmètres (C-1..C-6) :
  - tout utilisateur connecté peut écrire AU VENDEUR d'un produit publié
    (le destinataire est dérivé serveur — C-2) ;
  - seuls les participants lisent une conversation (C-4) : un tiers
    reçoit le 404 générique, sans information exploitable (CDC §14) ;
  - l'expéditeur seul modifie (texte) ou supprime son message (C-5) —
    403 explicite pour l'autre participant, 404 générique pour l'étranger.

Throttle dédié « chat » (settings) : le polling 10 s du front passe
largement, l'envoi en série est écrêté.
"""

from django.core.exceptions import ValidationError
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .. import services
from ..serializers import MessageCorrectionSerializer, MessageEnvoiSerializer, MessageSerializer


def _reponse_validation(erreur):
    statut = getattr(erreur, "statut_http", status.HTTP_400_BAD_REQUEST)
    return Response({"detail": "; ".join(erreur.messages)}, status=statut)


class MessagesView(APIView):
    """GET/POST /api/v1/chat/messages/ — la conversation autour d'un produit.

    GET  ?produit=<id>&avec=<id> :
           acheteur → sa discussion avec le vendeur (`avec` implicite) ;
           vendeur → la discussion de l'acheteur `avec` (requis pour lui).
         Les messages reçus sont marqués lus au chargement (C-6).
    POST : texte (JSON {produit, content}) ou vocal (multipart produit,
           fichier_audio, duree) — jamais les deux (C-3).
    """

    permission_classes = [IsAuthenticated]
    throttle_scope = "chat"
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get(self, request):
        produit_id = request.query_params.get("produit")
        avec_id = request.query_params.get("avec")
        try:
            _, _, messages = services.conversation_de(request.user, produit_id, avec_id)
        except ValidationError as erreur:
            return _reponse_validation(erreur)
        return Response(MessageSerializer(messages, many=True).data)

    def post(self, request):
        serializer = MessageEnvoiSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            message = services.envoyer_message(
                request.user,
                serializer.validated_data["produit"],
                serializer.validated_data.get("content", ""),
                audio=serializer.validated_data.get("fichier_audio"),
                duree=serializer.validated_data.get("duree"),
            )
        except ValidationError as erreur:
            return _reponse_validation(erreur)
        return Response(MessageSerializer(message).data, status=status.HTTP_201_CREATED)


class MessageDetailView(APIView):
    """PATCH/DELETE /api/v1/chat/messages/<id>/ — l'expéditeur seul (C-5).

    PATCH : correction du texte (un vocal ne se modifie pas).
    DELETE : retrait du message (texte ou vocal) de la discussion.
    """

    permission_classes = [IsAuthenticated]
    throttle_scope = "chat"

    def patch(self, request, pk):
        serializer = MessageCorrectionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            message = services.modifier_message(
                request.user, pk, serializer.validated_data["content"]
            )
        except ValidationError as erreur:
            return _reponse_validation(erreur)
        return Response(MessageSerializer(message).data)

    def delete(self, request, pk):
        try:
            services.supprimer_message(request.user, pk)
        except ValidationError as erreur:
            return _reponse_validation(erreur)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ConversationsView(APIView):
    """GET /api/v1/chat/conversations/ — le fil de l'utilisateur connecté.

    Acheteur : les vendeurs qu'il a contactés, par produit. Vendeur : les
    acheteurs qui ont écrit sur ses produits. Compteur de non-lus inclus.
    """

    permission_classes = [IsAuthenticated]
    throttle_scope = "chat"

    def get(self, request):
        return Response(services.conversations_de(request.user))
