# -*- coding: utf-8 -*-
"""Vues des signalements (CDC §6, §9 ; fonctionnalité n°2).

Quatre points d'entrée :
  - POST /api/v1/reports/            : dépôt (connecté, écrêté anti-spam) ;
  - GET  /api/v1/reports/mes/        : historique personnel (CDC §6) ;
  - GET  /api/v1/reports/file/       : file de modération (admin, RG-10) ;
  - POST /api/v1/reports/<id>/decision/ : décision motivée (admin, RG-10).

La vue résout la cible (404 si inconnue), le service applique les règles
S-1/S-2/S-4 — aucune règle métier ne vit ici (vues fines).
"""

from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import EstAdministrateur
from apps.catalog.models import Product
from apps.core.pagination import HoolaarePagination
from apps.reviews.models import Avis
from apps.stores.models import Store

from ..models import Signalement
from ..serializers import (
    SignalementAdminSerializer,
    SignalementCreationSerializer,
    SignalementDecisionSerializer,
    SignalementSerializer,
)
from ..services import creer_signalement, trancher_signalement

_MODELES_CIBLE = {
    Signalement.Cible.PRODUIT: Product,
    Signalement.Cible.BOUTIQUE: Store,
    Signalement.Cible.AVIS: Avis,
}


class CreerSignalementView(APIView):
    """POST /api/v1/reports/ — dépose un signalement (throttle 10/min)."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "signalements"

    def post(self, request):
        entree = SignalementCreationSerializer(data=request.data)
        entree.is_valid(raise_exception=True)
        donnees = entree.validated_data
        modele = _MODELES_CIBLE[donnees["cible"]]
        objet = get_object_or_404(modele.objects.all(), pk=donnees["cible_id"])
        try:
            signalement = creer_signalement(
                signaleur=request.user,
                cible=donnees["cible"],
                objet=objet,
                motif=donnees["motif"],
                details=donnees["details"],
            )
        except ValidationError as erreur:
            return Response(
                {"detail": "; ".join(erreur.messages)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            SignalementSerializer(signalement).data,
            status=status.HTTP_201_CREATED,
        )


class MesSignalementsView(APIView):
    """GET /api/v1/reports/mes/ — historique personnel (CDC §6, S-5)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset = (
            Signalement.objects.filter(signaleur=request.user)
            .select_related("produit", "boutique", "avis")
        )
        paginateur = HoolaarePagination()
        page = paginateur.paginate_queryset(queryset, request)
        return paginateur.get_paginated_response(
            SignalementSerializer(page, many=True).data
        )


class FileModerationView(APIView):
    """GET /api/v1/reports/file/ — file de modération (RG-10, admin).

    Filtres : ?statut= (défaut en_attente), ?cible=, ?motif=."""

    permission_classes = [EstAdministrateur]

    def get(self, request):
        queryset = Signalement.objects.select_related(
            "signaleur",
            "decide_par",
            "produit__store",
            "boutique__seller",
            "avis__produit",
            "avis__acheteur",
        )
        statut = (request.query_params.get("statut") or "").strip()
        if statut and statut != "tous":
            if statut not in Signalement.Statut.values:
                return Response(
                    {"detail": "Statut inconnu : " + statut},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(statut=statut)
        cible = (request.query_params.get("cible") or "").strip()
        if cible:
            champ = {
                Signalement.Cible.PRODUIT: "produit__isnull",
                Signalement.Cible.BOUTIQUE: "boutique__isnull",
                Signalement.Cible.AVIS: "avis__isnull",
            }.get(cible)
            if champ is None:
                return Response(
                    {"detail": "Cible inconnue : " + cible},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(**{champ: False})
        motif = (request.query_params.get("motif") or "").strip()
        if motif:
            if motif not in Signalement.Motif.values:
                return Response(
                    {"detail": "Motif inconnu : " + motif},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(motif=motif)
        paginateur = HoolaarePagination()
        page = paginateur.paginate_queryset(queryset, request)
        return paginateur.get_paginated_response(
            SignalementAdminSerializer(page, many=True).data
        )


class DecisionSignalementView(APIView):
    """POST /api/v1/reports/<id>/decision/ — trancher (RG-10, admin)."""

    permission_classes = [EstAdministrateur]

    def post(self, request, signalement_id):
        signalement = get_object_or_404(Signalement, pk=signalement_id)
        entree = SignalementDecisionSerializer(data=request.data)
        entree.is_valid(raise_exception=True)
        try:
            trancher_signalement(
                signalement=signalement,
                admin=request.user,
                action=entree.validated_data["action"],
                decision_motif=entree.validated_data["decision_motif"],
            )
        except ValidationError as erreur:
            return Response(
                {"detail": "; ".join(erreur.messages)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        signalement.refresh_from_db()
        return Response(SignalementAdminSerializer(signalement).data)