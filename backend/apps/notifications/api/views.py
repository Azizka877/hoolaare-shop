"""Vues API de l'app notifications — routes fines (conventions du lot 12).

Toutes authentifiées : un visiteur anonyme n'a aucune file (401). Le
listing plafonné à 50 alimente directement la cloche du front — un
seul appel par minute (polling) suffit, l'écran global « user » de
120/min le laisse respirer sans throttle dédié.
"""

from django.core.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .. import services
from ..serializers import NotificationSerializer


def _reponse_validation(erreur):
    """Traduit une ValidationError en 400/403/404 avec le statut prévu."""
    statut = getattr(erreur, "statut_http", 400)
    return Response({"detail": "; ".join(erreur.messages)}, status=statut)


class NotificationListView(APIView):
    """GET /api/v1/notifications/ — les 50 dernières du compte connecté."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        notifications = services.liste_de(request.user)
        return Response(NotificationSerializer(notifications, many=True).data)


class NotificationDetailView(APIView):
    """PATCH /api/v1/notifications/<id>/ — marquer une notification lue.

    Seul {"lu": true} est accepté : la cloche ne décoche rien (comportement
    MVP assumé — relire sa file suffit à remettre l'état au propre).
    """

    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        lu = request.data.get("lu") if isinstance(request.data, dict) else None
        if lu is not True:
            return Response(
                {"detail": 'Seul {"lu": true} est accepté.'}, status=400
            )
        try:
            notification = services.marquer_lue(request.user, pk)
        except ValidationError as erreur:
            return _reponse_validation(erreur)
        return Response(NotificationSerializer(notification).data)


class ToutMarquerLuView(APIView):
    """POST /api/v1/notifications/tout_marquer_lu/ — tout marquer lu."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        nombre = services.tout_marquer_lu(request.user)
        return Response({"marquees": nombre})
