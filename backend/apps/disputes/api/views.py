"""Vues API de l'app disputes — routes fines, décisions dans services.py.

Trois acteurs, trois périmètres stricts (aucun débordement) :
  - ACHETEUR : ouvrir un litige dans les délais, déposer ses preuves,
    suivre le dossier ;
  - VENDEUR : répondre, déposer ses preuves, confirmer la réception du
    retour colis ;
  - ADMIN (RG-10) : faire passer en examen, TRANCHER avec une décision
    motivée — trace complète (tranche_par + journal immuable).

Tout ce qui n'appartient pas au demandeur renvoie un 404 générique sans
information exploitable (CDC §14). Le dépôt de preuves accepte le
multipart (photos/vidéos), validé en profondeur côté service.
"""

from django.core.exceptions import ValidationError
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .. import services
from ..models import Litige
from ..serializers import (
    LitigeListeSerializer,
    LitigeSerializer,
    OuvrirLitigeSerializer,
    PieceJointeLectureSerializer,
    PieceJointeSerializer,
    ReponseVendeurSerializer,
    TrancherLitigeSerializer,
)


def _reponse_validation(erreur):
    return Response({"detail": "; ".join(erreur.messages)}, status=400)


class _LitigeBase(APIView):
    """Récupère la commande par référence + rôle du demandeur.

    404 volontairement générique (« Commande introuvable ») pour tout ce
    qui n'appartient pas au demandeur : l'existence d'un litige d'autrui
    ne fuit pas (CDC §14)."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "litiges"

    def _est_partie(self, request, reference):
        try:
            services.litige_de_la_partie(request.user, reference)
        except ValidationError:
            return False
        return True


class LitigeDetailView(_LitigeBase):
    """GET /api/v1/disputes/commande/<reference>/ — parties + admin."""

    def get(self, request, reference):
        try:
            if services.est_admin(request.user):
                litige = services.litige_admin(request.user, reference)
            else:
                litige = services.litige_de_la_partie(request.user, reference)
        except ValidationError as erreur:
            return Response(
                {"detail": "Commande introuvable."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(LitigeSerializer(litige).data)


class OuvrirLitigeView(_LitigeBase):
    """POST /api/v1/disputes/commande/<reference>/ouvrir/ — ACHETEUR."""

    def post(self, request, reference):
        # Le service d'ouverture vérifie lui-même l'appartenance
        # (« Commande introuvable » si l'acheteur n'est pas le propriétaire)
        # — aucune fuite d'existence via cette route.
        serializer = OuvrirLitigeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            litige = services.ouvrir_litige(
                request.user,
                reference,
                serializer.validated_data["motif"],
                serializer.validated_data["description"],
            )
        except ValidationError as erreur:
            return _reponse_validation(erreur)
        return Response(LitigeSerializer(litige).data, status=201)


class DepotPieceView(_LitigeBase):
    """POST /api/v1/disputes/commande/<reference>/pieces/ — parties.

    Multipart : fichier (photo/vidéo validée en profondeur) + légende."""

    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, reference):
        serializer = PieceJointeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            piece = services.depot_piece(
                request.user,
                reference,
                serializer.validated_data["fichier"],
                serializer.validated_data.get("legende", ""),
            )
        except ValidationError as erreur:
            return _reponse_validation(erreur)
        return Response(PieceJointeLectureSerializer(piece).data, status=201)


class RepondreLitigeView(_LitigeBase):
    """POST /api/v1/disputes/commande/<reference>/repondre/ — VENDEUR."""

    def post(self, request, reference):
        serializer = ReponseVendeurSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            litige = services.repondre_vendeur(
                request.user, reference, serializer.validated_data["texte"]
            )
        except ValidationError as erreur:
            return _reponse_validation(erreur)
        return Response(LitigeSerializer(litige).data)


class ExamenLitigeView(_LitigeBase):
    """POST /api/v1/disputes/commande/<reference>/examen/ — ADMIN (RG-10)."""

    def post(self, request, reference):
        if not services.est_admin(request.user):
            return Response(
                {"detail": "Réservé aux administrateurs (RG-10)."},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            litige = services.passer_en_examen(request.user, reference)
        except ValidationError as erreur:
            return _reponse_validation(erreur)
        return Response(LitigeSerializer(litige).data)


class TrancherLitigeView(_LitigeBase):
    """POST /api/v1/disputes/commande/<reference>/trancher/ — ADMIN (RG-10).

    Body : {issue: "remboursement_acheteur"|"reversement_vendeur",
    decision: "…motivée…"}. Effet financier idempotent (RG-06)."""

    def post(self, request, reference):
        if not services.est_admin(request.user):
            return Response(
                {"detail": "Réservé aux administrateurs (RG-10)."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = TrancherLitigeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            litige = services.trancher(
                request.user,
                reference,
                serializer.validated_data["issue"],
                serializer.validated_data["decision"],
            )
        except ValidationError as erreur:
            return _reponse_validation(erreur)
        return Response(LitigeSerializer(litige).data)


class RetourRecuLitigeView(_LitigeBase):
    """POST /api/v1/disputes/commande/<reference>/retour-recu/ — VENDEUR.

    Confirme la réception du colis retourné → remboursement confirmé
    (simulation, RG-06) puis litige clos."""

    def post(self, request, reference):
        try:
            litige = services.retour_recu(request.user, reference)
        except ValidationError as erreur:
            return _reponse_validation(erreur)
        return Response(LitigeSerializer(litige).data)


class MesLitigesView(_LitigeBase):
    """GET /api/v1/disputes/mes-litiges/ — litiges ouverts par l'acheteur."""

    def get(self, request):
        if services.est_admin(request.user):
            litiges = services.litiges_admin_tous(request.user)
        else:
            litiges = services.litiges_acheteur(request.user)
        return Response(LitigeListeSerializer(litiges, many=True).data)


class LitigesVendeurView(_LitigeBase):
    """GET /api/v1/disputes/vendeur/ — litiges des commandes du vendeur."""

    def get(self, request):
        litiges = services.litiges_vendeur(request.user)
        return Response(LitigeListeSerializer(litiges, many=True).data)


class LitigesAdminView(_LitigeBase):
    """GET /api/v1/disputes/admin/ — centre de résolution (RG-10)."""

    def get(self, request):
        if not services.est_admin(request.user):
            return Response(
                {"detail": "Réservé aux administrateurs (RG-10)."},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            litiges = services.litiges_admin_tous(request.user)
        except ValidationError as erreur:
            return _reponse_validation(erreur)
        return Response(LitigeListeSerializer(litiges, many=True).data)
