# -*- coding: utf-8 -*-
"""Vues barga — trois points d'entrée, aucune règle métier ici.

  POST /api/v1/barga/                l'acheteur fait une offre ;
  GET  /api/v1/barga/                ses offres (chaînes complètes) ;
  GET  /api/v1/barga/recues/         les offres reçues par le vendeur ;
  POST /api/v1/barga/<id>/repondre/  accepter / refuser / contre-offre.
"""

from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Product, ProductVariante

from ..models import Offre
from ..serializers import OffreSerializer, ReponseOffreSerializer
from ..services import expirer_si_passe, faire_offre, repondre


class OffresView(APIView):
    """POST : faire une offre (throttle anti-spam). GET : mes offres."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "offres"

    def get(self, request):
        offres = (
            Offre.objects.filter(acheteur=request.user)
            .select_related("produit", "variante", "vendeur")
            .order_by("-created_at")
        )
        offres = [expirer_si_passe(o) for o in offres]
        return Response(OffreSerializer(offres, many=True).data)

    def post(self, request):
        produit = get_object_or_404(Product, pk=request.data.get("produit"))
        variante = None
        if request.data.get("variante"):
            variante = get_object_or_404(
                ProductVariante, pk=request.data["variante"]
            )
        try:
            offre = faire_offre(
                request.user,
                produit,
                request.data.get("montant"),
                variante=variante,
            )
        except ValidationError as erreur:
            return Response(
                {"detail": "; ".join(erreur.messages)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(OffreSerializer(offre).data, status=status.HTTP_201_CREATED)


class OffresRecuesView(APIView):
    """GET : les offres reçues par le vendeur connecté."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        offres = (
            Offre.objects.filter(vendeur=request.user)
            .select_related("produit", "variante", "acheteur")
            .order_by("-created_at")
        )
        offres = [expirer_si_passe(o) for o in offres]
        return Response(OffreSerializer(offres, many=True).data)


class RepondreOffreView(APIView):
    """POST : accepter / refuser / contre-offre (l'autre partie)."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "offres"

    def post(self, request, offre_id):
        offre = get_object_or_404(Offre, pk=offre_id)
        entree = ReponseOffreSerializer(data=request.data)
        entree.is_valid(raise_exception=True)
        try:
            resultat = repondre(
                request.user,
                offre,
                action=entree.validated_data["action"],
                montant=entree.validated_data.get("montant"),
            )
        except ValidationError as erreur:
            return Response(
                {"detail": "; ".join(erreur.messages)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(OffreSerializer(resultat).data)
