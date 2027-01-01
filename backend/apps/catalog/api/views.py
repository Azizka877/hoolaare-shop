from django.core.exceptions import ValidationError
from django.db.models import Avg, Count, F, Prefetch
from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import EstVendeur
from apps.core.pagination import HoolaarePagination
from apps.stores.models import Store
from apps.favorites.services import prevenir_abonnes
from ..models import Category, Product, ProductVariante
from ..serializers import (
    CategorieSerializer,
    MediaSerializer,
    ProduitDetailSerializer,
    ProduitListSerializer,
    ProduitWriteSerializer,
    VarianteSerializer,
    VarianteWriteSerializer,
)
from ..services import ajouter_media, archiver_produit, creer_produit


_PREFETCH_VARIANTES = Prefetch(
    "variantes",
    queryset=ProductVariante.objects.filter(is_active=True),
    to_attr="variantes_cache",
)


def _est_proprietaire(produit, utilisateur):
    """Le vendeur propriétaire de la fiche (accès PATCH/DELETE + vues)."""
    return bool(
        utilisateur.is_authenticated
        and getattr(utilisateur, "role", "") == "vendeur"
        and produit.store.seller_id == utilisateur.id
    )


class CategorieListView(generics.ListAPIView):
    """GET public : catégories actives (l'arbre plat ; parent inclus)."""

    queryset = Category.objects.filter(is_active=True).order_by("name")
    serializer_class = CategorieSerializer
    permission_classes = [AllowAny]
    pagination_class = None


class LocalisationsView(APIView):
    """GET public : localisations proposables au filtre catalogue (lot 20,
    CDC §6 : « recherche par mot-clé, catégorie et localisation ») —
    villes distinctes des boutiques qui ont au moins un produit publié.
    Le front n'invente JAMAIS une liste de villes : elle vient du backend
    (RG-01) et reste donc alignée sur le catalogue réel."""

    permission_classes = [AllowAny]

    def get(self, request):
        localisations = (
            Store.objects.exclude(location="")
            .filter(products__statut="publie", products__is_available=True)
            .values_list("location", flat=True)
            .distinct()
            .order_by("location")
        )
        return Response({"localisations": list(localisations)})


class ProduitListCreateView(generics.ListCreateAPIView):
    """GET public : catalogue publié et filtrable · POST : création (vendeur)."""

    # Lot 19 — agrégats avis (RG-01 : les compteurs viennent du backend).
    # Console admin (4.2) : les produits d'une boutique SUSPENDUE quittent
    # le catalogue public — la suspension a un effet réel, les commandes
    # déjà passées restent intactes (RG-03).
    queryset = (
        Product.objects.filter(statut="publie", is_available=True)
        .exclude(store__statut=Store.Statut.SUSPENDUE)
        .select_related("store", "category")
        .prefetch_related(_PREFETCH_VARIANTES)
        .annotate(note_moyenne=Avg("avis__note"), nb_avis=Count("avis"))
    )
    permission_classes = [AllowAny]
    pagination_class = HoolaarePagination
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = [
    "title",
    "description",
    "category__name",   # « bétail » → tout Bétail & Élevage
    "category__slug",   # « betail » sans accent → pareil
    "store__name",      # « Daral Bi » → ses produits
    "store__slug",      # « daral » → pareil
    "mots_cles",  # « troupeau » → tout produit avec ce mot-clé
]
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
        # Lot 20 — filtres avancés (CDC §6 : prix, localisation,
        # disponibilité, niveau de vérification). Paramètres tolérants :
        # une valeur non numérique pour prix_min/prix_max est ignorée
        # (jamais d'erreur 500 sur une URL forgée).
        prix_min = self.request.query_params.get("prix_min")
        if prix_min:
            try:
                queryset = queryset.filter(price__gte=prix_min)
            except (ValueError, ValidationError):
                pass
        prix_max = self.request.query_params.get("prix_max")
        if prix_max:
            try:
                queryset = queryset.filter(price__lte=prix_max)
            except (ValueError, ValidationError):
                pass
        localisation = self.request.query_params.get("localisation")
        if localisation:
            queryset = queryset.filter(store__location__icontains=localisation)
        if self.request.query_params.get("disponible") in ("1", "true"):
            # « Disponible » = réellement commandable : en stock ET à la
            # vente — is_available est déjà dans le queryset de base, le
            # filtre explicite garde l'intention lisible et sûre.
            queryset = queryset.filter(stock__gt=0, is_available=True)
        if self.request.query_params.get("verifies") in ("1", "true"):
            # Niveau de vérification (CDC §17) : uniquement les boutiques
            # contrôlées — le badge de confiance ne se déduit jamais côté
            # client (RG-01).
            queryset = queryset.filter(store__statut=Store.Statut.VERIFIEE)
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


class ProduitsSimilairesView(APIView):
    """GET public : produits similaires (fonctionnalité n°6).

    La même catégorie d'abord, complétée par la même boutique, jusqu'à
    8 fiches publiées et disponibles — jamais la fiche courante. C'est
    le levier panier n°1 : l'acheteur qui regarde un bazin a souvent
    besoin d'un accessoire de la même catégorie.
    """

    permission_classes = [AllowAny]
    limite = 8

    def get(self, request, pk):
        produit = get_object_or_404(Product, pk=pk, statut="publie")
        base = (
            Product.objects.filter(statut="publie", is_available=True)
            .exclude(pk=produit.pk)
            .select_related("store", "category")
            .prefetch_related("media", _PREFETCH_VARIANTES)
            .annotate(note_moyenne=Avg("avis__note"), nb_avis=Count("avis"))
        )
        similaires = list(
            base.filter(category=produit.category).order_by("-created_at")[
                : self.limite
            ]
        )
        if len(similaires) < self.limite:
            exclus = [fiche.pk for fiche in similaires]
            similaires += list(
                base.filter(store=produit.store)
                .exclude(pk__in=exclus)
                .order_by("-created_at")[: self.limite - len(similaires)]
            )
        return Response(
            ProduitListSerializer(similaires, many=True).data
        )


class ProduitDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET public (si publié) · PATCH/DELETE réservés au vendeur propriétaire."""

    # Lot 19 — agrégats avis pour la fiche produit
    queryset = (
        Product.objects.select_related("store", "category")
        .prefetch_related("media", _PREFETCH_VARIANTES)
        .annotate(note_moyenne=Avg("avis__note"), nb_avis=Count("avis"))
    )
    permission_classes = [AllowAny]

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return ProduitWriteSerializer
        return ProduitDetailSerializer

    def get_object(self):
        produit = get_object_or_404(self.get_queryset(), pk=self.kwargs["pk"])
        if self.request.method in ("PUT", "PATCH", "DELETE"):
            if not _est_proprietaire(produit, self.request.user):
                self.permission_denied(
                    self.request, message="Réservé au vendeur propriétaire."
                )
        elif produit.statut != "publie" and not _est_proprietaire(
            produit, self.request.user
        ):
            raise Http404("Produit introuvable.")
        return produit

    def retrieve(self, request, *args, **kwargs):
        """Fonctionnalité n°4 — compteur de vues.

        Chaque GET de la fiche par un NON-propriétaire incrémente nb_vues
        en un seul UPDATE atomique (F(), pas de lecture-écriture) : ni
        course entre visiteurs, ni relecture inutile. Le propriétaire
        qui relit sa propre fiche ne compte pas — sinon les vues du
        vendeur gonfleraient leur propre preuve sociale.
        """
        produit = self.get_object()
        if not _est_proprietaire(produit, request.user):
            Product.objects.filter(pk=produit.pk).update(
                nb_vues=F("nb_vues") + 1
            )
            produit.nb_vues += 1  # pour le serializer, sans relecture
        serializer = self.get_serializer(produit)
        return Response(serializer.data)

    def destroy(self, request, *args, **kwargs):
        produit = self.get_object()
        archiver_produit(produit)  
        return Response(status=204)
    
    def perform_update(self, serializer):
        """Lot 40 — alerte nouveautés : le passage à « publie » prévient
        les abonnés de la boutique (best effort, jamais une erreur — la
        notification n'est pas le cœur du PUT)."""
        avant = serializer.instance.statut
        produit = serializer.save()
        if avant != "publie" and produit.statut == "publie":
            prevenir_abonnes(produit)    


class ProduitMediaCreateView(APIView):
    """POST : ajoute une photo/vidéo à SON produit (vendeur propriétaire)."""

    permission_classes = [EstVendeur]

    def post(self, request, pk):
        produit = get_object_or_404(Product, pk=pk)
        if produit.store.seller_id != request.user.id:
            return Response({"detail": "Réservé au vendeur propriétaire."}, status=403)
        serializer = MediaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        # SEC-003 : la validation (extension/signature/Pillow) lève une
        # ValidationError Django — DRF ne la traduit PAS seule : sans ce
        # try/except, un fichier refusé produisait un 500 au lieu d'un 400.
        try:
            media = ajouter_media(produit, **serializer.validated_data)
        except ValidationError as erreur:
            return Response({"detail": "; ".join(erreur.messages)}, status=400)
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


class VariantesProduitView(APIView):
    """GET/POST /catalog/products/<pk>/variantes/ — les déclinaisons de
    MA fiche (GET : toutes, même inactives — c'est un écran de gestion)
    et création d'une déclinaison.

    Réservé au vendeur propriétaire. Dès la première variante ACTIVE,
    c'est le stock des déclinaisons qui fait foi (R-1) — le vendeur le
    voit dans sa liste de produits.
    """

    permission_classes = [EstVendeur]

    def get(self, request, pk):
        produit = get_object_or_404(Product, pk=pk)
        if produit.store.seller_id != request.user.id:
            return Response(
                {"detail": "Réservé au vendeur propriétaire."}, status=403
            )
        variantes = produit.variantes.all().order_by("id")
        return Response(VarianteSerializer(variantes, many=True).data)

    def post(self, request, pk):
        produit = get_object_or_404(Product, pk=pk)
        if produit.store.seller_id != request.user.id:
            return Response(
                {"detail": "Réservé au vendeur propriétaire."}, status=403
            )
        entree = VarianteWriteSerializer(data=request.data)
        entree.is_valid(raise_exception=True)
        from django.db import IntegrityError

        try:
            variante = ProductVariante.objects.create(
                product=produit, **entree.validated_data
            )
        except IntegrityError:
            return Response(
                {
                    "detail": "Cette déclinaison existe déjà pour ce produit "
                    "(deux fois le même nom)."
                },
                status=400,
            )
        return Response(VarianteSerializer(variante).data, status=201)


class VarianteDetailView(APIView):
    """PATCH /catalog/variantes/<id>/ — modifie (nom, prix, stock, active).

    DELETE — désactive (R-4) : jamais de suppression dure, les commandes
    passées gardent leur instantané (RG-03) et le FK est PROTECT.
    """

    permission_classes = [EstVendeur]

    def _ma_variante(self, request, pk):
        variante = (
            ProductVariante.objects.select_related("product", "product__store")
            .filter(pk=pk)
            .first()
        )
        if variante is None:
            return None, Response(
                {"detail": "Déclinaison introuvable."}, status=404
            )
        if variante.product.store.seller_id != request.user.id:
            return None, Response(
                {"detail": "Réservé au vendeur propriétaire."}, status=403
            )
        return variante, None

    def patch(self, request, pk):
        variante, erreur = self._ma_variante(request, pk)
        if erreur:
            return erreur
        entree = VarianteWriteSerializer(data=request.data, partial=True)
        entree.is_valid(raise_exception=True)
        champs = entree.validated_data
        if "nom" in champs and champs["nom"] != variante.nom:
            if ProductVariante.objects.filter(
                product=variante.product, nom=champs["nom"]
            ).exclude(pk=variante.pk).exists():
                return Response(
                    {"detail": "Cette déclinaison existe déjà."}, status=400
                )
        for champ, valeur in champs.items():
            setattr(variante, champ, valeur)
        variante.save()
        return Response(VarianteSerializer(variante).data)

    def delete(self, request, pk):
        variante, erreur = self._ma_variante(request, pk)
        if erreur:
            return erreur
        variante.is_active = False  # R-4 : désactivation, pas suppression
        variante.save(update_fields=["is_active", "updated_at"])
        return Response(status=204)
