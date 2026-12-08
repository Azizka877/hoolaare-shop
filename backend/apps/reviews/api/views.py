# -*- coding: utf-8 -*-
"""Vues publiques des avis vérifiés (RG-09)."""

from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Product
from apps.core.pagination import HoolaarePagination

from ..serializers import AvisCreateSerializer, AvisSerializer
from ..services import commandes_eligibles, publier_avis


class AvisListCreateView(APIView):
    """GET public : avis d'un produit (paginés, RG-01) — POST authentifié :
    publication d'un avis vérifié (RG-09, contrôle côté service)."""

    permission_classes = [AllowAny]

    def _produit(self, produit_id):
        return get_object_or_404(Product, pk=produit_id)

    def get(self, request, produit_id):
        produit = self._produit(produit_id)
        queryset = produit.avis.select_related("acheteur", "produit")
        paginateur = HoolaarePagination()
        page = paginateur.paginate_queryset(queryset, request)
        return paginateur.get_paginated_response(
            AvisSerializer(page, many=True).data
        )

    def post(self, request, produit_id):
        if not request.user.is_authenticated:
            return Response(
                {"detail": "Connectez-vous pour publier un avis."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        produit = self._produit(produit_id)
        entree = AvisCreateSerializer(data=request.data)
        entree.is_valid(raise_exception=True)
        try:
            avis = publier_avis(
                acheteur=request.user,
                produit=produit,
                reference=entree.validated_data["reference"],
                note=entree.validated_data["note"],
                commentaire=entree.validated_data.get("commentaire", ""),
            )
        except ValidationError as erreur:
            return Response(
                {"detail": "; ".join(erreur.messages)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(AvisSerializer(avis).data, status=status.HTTP_201_CREATED)


class AvisEligibiliteView(APIView):
    """GET authentifié : cet acheteur peut-il évaluer ce produit (RG-09) ?
    Le front reçoit la liste exacte des commandes proposables."""

    permission_classes = [IsAuthenticated]

    def get(self, request, produit_id):
        produit = get_object_or_404(Product, pk=produit_id)
        eligibles = commandes_eligibles(request.user, produit)
        return Response(
            {
                "peut_laisser": bool(eligibles),
                "commandes": [
                    {
                        "reference": commande.reference,
                        "libelle": (
                            "Commande "
                            + commande.reference
                            + " — "
                            + commande.get_statut_display()
                        ),
                    }
                    for commande in eligibles
                ],
            }
        )
