"""API favoris — tout est personnel (F-1) et idempotent (F-3).

  GET   /api/v1/favorites/products/    la wishlist du compte connecté
  POST  /api/v1/favorites/products/    bascule {produit: id} → {favori: bool}
  GET   /api/v1/favorites/stores/      les boutiques suivies
  POST  /api/v1/favorites/stores/      bascule {boutique: id} → {abonne: bool}
  GET   /api/v1/favorites/resume/      les ids (cœurs + boutons boutiques)
"""

from django.core.exceptions import ValidationError
from django.db.models import Avg, Count, Prefetch
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Product
from apps.stores.models import Store

from ..models import Abonnement, Favori
from ..serializers import AbonnementSerializer, FavoriSerializer
from ..services import basculer_abonnement, basculer_favori, ids_abonnements, ids_favoris


def _produits_annotes():
    """Gabarit du catalogue public : moyenne et nombre d'avis portés par
    l'annotation, jamais recalculés côté front (RG-01)."""
    from django.db.models import Prefetch
    from apps.catalog.models import ProductVariante

    return (
        Product.objects.select_related("store", "category")
        .prefetch_related(
            "media",
            Prefetch(
                "variantes",
                queryset=ProductVariante.objects.filter(is_active=True),
                to_attr="variantes_cache",
            ),
        )
        .annotate(note_moyenne=Avg("avis__note"), nb_avis=Count("avis"))
    )


class FavoriListBasculeView(APIView):
    """GET : la wishlist du compte connecté.
    POST : bascule un produit (ajoute s'il est absent, retire sinon)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        favoris = (
            Favori.objects.filter(utilisateur=request.user)
            .select_related("utilisateur")
            .prefetch_related(
                Prefetch("produit", queryset=_produits_annotes())
            )
        )
        serializer = FavoriSerializer(favoris, many=True)
        return Response(serializer.data)

    def post(self, request):
        produit_id = request.data.get("produit")
        try:
            produit_id = int(produit_id)
        except (TypeError, ValueError):
            return Response(
                {"detail": "Le champ « produit » doit être un identifiant."},
                status=400,
            )
        produit = get_object_or_404(
            _produits_annotes().filter(statut="publie"), pk=produit_id
        )
        try:
            ajoute = basculer_favori(request.user, produit)
        except ValidationError as erreur:
            return Response(
                {"detail": "; ".join(erreur.messages)}, status=400
            )
        return Response(
            {"favori": ajoute, "produit": produit.pk},
            status=status.HTTP_200_OK,
        )


class AbonnementListBasculeView(APIView):
    """GET : les boutiques suivies par le compte connecté.
    POST : bascule l'abonnement (s'abonne / se désabonne)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        abonnements = Abonnement.objects.filter(
            utilisateur=request.user
        ).select_related("boutique", "boutique__seller")
        serializer = AbonnementSerializer(abonnements, many=True)
        return Response(serializer.data)

    def post(self, request):
        boutique_id = request.data.get("boutique")
        try:
            boutique_id = int(boutique_id)
        except (TypeError, ValueError):
            return Response(
                {"detail": "Le champ « boutique » doit être un identifiant."},
                status=400,
            )
        boutique = get_object_or_404(Store, pk=boutique_id, is_active=True)
        try:
            abonne = basculer_abonnement(request.user, boutique)
        except ValidationError as erreur:
            return Response(
                {"detail": "; ".join(erreur.messages)}, status=400
            )
        return Response(
            {"abonne": abonne, "boutique": boutique.pk},
            status=status.HTTP_200_OK,
        )


class ResumeFavorisView(APIView):
    """GET : deux listes d'identifiants pour colorer l'interface
    (cœurs des cartes + état des boutons « S'abonner ») en un seul
    appel, quel que soit le nombre de cartes affichées."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(
            {
                "produits": ids_favoris(request.user),
                "boutiques": ids_abonnements(request.user),
            }
        )