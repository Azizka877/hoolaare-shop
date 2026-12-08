from django.core.exceptions import ValidationError
from django.db.models import Avg, Count
from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import EstVendeur
from apps.core.pagination import HoolaarePagination

from ..models import Category, Product
from ..serializers import (
    CategorieSerializer,
    MediaSerializer,
    ProduitDetailSerializer,
    ProduitListSerializer,
    ProduitWriteSerializer,
)
from ..services import ajouter_media, archiver_produit, creer_produit


class CategorieListView(generics.ListAPIView):
    """GET public : catégories actives (l'arbre plat ; parent inclus)."""

    queryset = Category.objects.filter(is_active=True).order_by("name")
    serializer_class = CategorieSerializer
    permission_classes = [AllowAny]
    pagination_class = None


class ProduitListCreateView(generics.ListCreateAPIView):
    """GET public : catalogue publié et filtrable · POST : création (vendeur)."""

    # Lot 19 — agrégats avis (RG-01 : les compteurs viennent du backend)
    queryset = (
        Product.objects.filter(statut="publie", is_available=True)
        .select_related("store", "category")
        .annotate(note_moyenne=Avg("avis__note"), nb_avis=Count("avis"))
    )
    permission_classes = [AllowAny]
    pagination_class = HoolaarePagination
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ["title", "description"]
    ordering_fields = ["price", "created_at"]
    ordering = ["-created_at"]

    def get_permissions(self):
        if self.request.method == "POST":
            return [EstVendeur()]
        return [AllowAny()]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return ProduitWriteSerializer
        return ProduitListSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        category_slug = self.request.query_params.get("category")
        if category_slug:
            queryset = queryset.filter(category__slug=category_slug)
        store_slug = self.request.query_params.get("store")
        if store_slug:
            queryset = queryset.filter(store__slug=store_slug)
        etat = self.request.query_params.get("etat")
        if etat:
            queryset = queryset.filter(etat=etat)
        return queryset

    def create(self, request, *args, **kwargs):
        serializer = ProduitWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        boutique = getattr(request.user, "store", None)
        if boutique is None:
            return Response(
                {"detail": "Créez d'abord votre boutique (POST /api/v1/stores/)."},
                status=400,
            )
        try:
            produit = creer_produit(boutique, **serializer.validated_data)
        except ValidationError as erreur:
            return Response({"detail": "; ".join(erreur.messages)}, status=400)
        sortie = ProduitDetailSerializer(produit, context=self.get_serializer_context())
        return Response(sortie.data, status=201)


class ProduitDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET public (si publié) · PATCH/DELETE réservés au vendeur propriétaire."""

    # Lot 19 — agrégats avis pour la fiche produit
    queryset = (
        Product.objects.select_related("store", "category")
        .annotate(note_moyenne=Avg("avis__note"), nb_avis=Count("avis"))
    )
    permission_classes = [AllowAny]

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return ProduitWriteSerializer
        return ProduitDetailSerializer

    def get_object(self):
        produit = get_object_or_404(self.get_queryset(), pk=self.kwargs["pk"])
        utilisateur = self.request.user
        est_proprietaire = (
            utilisateur.is_authenticated
            and getattr(utilisateur, "role", "") == "vendeur"
            and produit.store.seller_id == utilisateur.id
        )
        if self.request.method in ("PUT", "PATCH", "DELETE"):
            if not est_proprietaire:
                self.permission_denied(
                    self.request, message="Réservé au vendeur propriétaire."
                )
        elif produit.statut != "publie" and not est_proprietaire:
            raise Http404("Produit introuvable.")
        return produit

    def destroy(self, request, *args, **kwargs):
        produit = self.get_object()
        archiver_produit(produit)  # soft delete, jamais de perte de trace
        return Response(status=204)


class ProduitMediaCreateView(APIView):
    """POST : ajoute une photo/vidéo à SON produit (vendeur propriétaire)."""

    permission_classes = [EstVendeur]

    def post(self, request, pk):
        produit = get_object_or_404(Product, pk=pk)
        if produit.store.seller_id != request.user.id:
            return Response({"detail": "Réservé au vendeur propriétaire."}, status=403)
        serializer = MediaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        media = ajouter_media(produit, **serializer.validated_data)
        return Response(MediaSerializer(media).data, status=201)

class MesProduitsView(generics.ListAPIView):
    """GET /api/v1/catalog/products/mine/ — TOUS les produits du vendeur
    connecté (brouillons inclus), pour son tableau de bord."""

    serializer_class = ProduitListSerializer
    permission_classes = [EstVendeur]
    pagination_class = None

    def get_queryset(self):
        boutique = getattr(self.request.user, "store", None)
        if boutique is None:
            return Product.objects.none()
        return (
            Product.objects.filter(store=boutique)
            .select_related("store", "category")
            .order_by("-created_at")
        )
