# -*- coding: utf-8 -*-
"""
lot2_api.py — Lot 2 : API JWT Hoolaare Shop (inscription, OTP, boutiques, catalogue).

À placer DANS backend/ (à côté de manage.py) puis :
    python lot2_api.py

Écrit (chaque fichier écrasé est gardé en .bak) :

  accounts  : services.py, serializers.py, permissions.py, api/{views,urls}.py
  stores    : services.py, serializers.py, api/{views,urls}.py
  catalog   : services.py, serializers.py, api/{views,urls}.py
  core      : pagination.py
  config    : urls.py (admin + /api/v1/auth|stores|catalog + Swagger)
  dev.py    : ajoute MEDIA_URL / MEDIA_ROOT (idempotent)

Endpoints créés :
  POST /api/v1/auth/register/       inscription acheteur/vendeur
  POST /api/v1/auth/otp/request/    émet un code OTP (dev : renvoyé + console)
  POST /api/v1/auth/otp/verify/     vérifie le code -> téléphone vérifié
  POST /api/v1/auth/token/          login JWT (username + mot de passe)
  POST /api/v1/auth/token/refresh/
  GET  /api/v1/auth/me/             profil connecté
  GET  /api/v1/stores/              liste publique (+?statut=verifiee)
  POST /api/v1/stores/              création boutique (vendeur, une seule)
  GET/PATCH /api/v1/stores/mine/    sa boutique (vendeur)
  GET  /api/v1/stores/{slug}/       page boutique publique
  GET  /api/v1/catalog/categories/
  GET  /api/v1/catalog/products/    ?search= &category= &store= &etat= &ordering=price
  POST /api/v1/catalog/products/    création produit (vendeur, sa boutique)
  GET/PATCH/DELETE products/{id}/   DELETE = archivage (soft delete)
  POST /api/v1/catalog/products/{id}/media/  photo/vidéo du produit
"""
import shutil
from pathlib import Path

BACKEND = Path(__file__).resolve().parent

# ---------------------------------------------------------------------------
# ACCOUNTS
# ---------------------------------------------------------------------------
ACCOUNTS_SERVICES = '''"""Services du domaine accounts : création de comptes et flux OTP.

Règle du projet : la logique métier vit ici, jamais dans les vues (vues fines).
"""
import random
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import SellerProfile

User = get_user_model()

OTP_DUREE_MINUTES = 10
ROLES_AUTORISES_API = ("acheteur", "vendeur")


def creer_utilisateur(*, username, password, email="", phone="", role="acheteur"):
    """Crée un compte acheteur ou vendeur (+ profil vendeur vide).

    Le rôle admin ne peut JAMAIS être obtenu via l'API — uniquement via /admin.
    """
    if role not in ROLES_AUTORISES_API:
        role = "acheteur"
    user = User(username=username, email=email, phone=phone, role=role)
    user.set_password(password)
    user.save()
    if role == "vendeur":
        SellerProfile.objects.get_or_create(user=user)
    return user


def trouver_utilisateur(identifiant):
    """Retrouve un compte par nom d'utilisateur OU par téléphone."""
    return (
        User.objects.filter(username=identifiant).first()
        or User.objects.filter(phone=identifiant).first()
    )


def emettre_otp(user):
    """Génère un code OTP à 6 chiffres, valable 10 minutes.

    MVP : pas encore de prestataire SMS — le code est affiché dans la console
    du serveur et renvoyé dans la réponse uniquement quand DEBUG=True.
    En production (Phase 2) : brancher un prestataire SMS et ne plus jamais
    renvoyer le code dans la réponse.
    """
    code = f"{random.randint(0, 999999):06d}"
    user.otp_code = code
    user.otp_expires_at = timezone.now() + timedelta(minutes=OTP_DUREE_MINUTES)
    user.save(update_fields=["otp_code", "otp_expires_at"])
    print(f"[OTP] code pour {user.phone or user.username} : {code}")
    return code


def verifier_otp(user, code):
    """Vérifie le code ; si OK : téléphone marqué vérifié, code effacé."""
    if not user.otp_code or user.otp_expires_at is None:
        raise ValidationError("Aucun code OTP en cours — demandez un nouveau code.")
    if timezone.now() > user.otp_expires_at:
        raise ValidationError("Code OTP expiré — demandez un nouveau code.")
    if code != user.otp_code:
        raise ValidationError("Code OTP incorrect.")
    user.is_phone_verified = True
    user.otp_code = ""
    user.otp_expires_at = None
    user.save(update_fields=["is_phone_verified", "otp_code", "otp_expires_at"])
    return True
'''

ACCOUNTS_SERIALIZERS = '''from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import User
from .services import creer_utilisateur


class InscriptionSerializer(serializers.Serializer):
    """Inscription acheteur/vendeur (CDC §8 : téléphone/email + mot de passe)."""

    username = serializers.CharField(max_length=150)
    email = serializers.EmailField(required=False, allow_blank=True, default="")
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
    role = serializers.ChoiceField(
        choices=[("acheteur", "Acheteur"), ("vendeur", "Vendeur")],
        default="acheteur",
    )
    password = serializers.CharField(write_only=True, min_length=8)

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("Ce nom d'utilisateur est déjà pris.")
        return value

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        return creer_utilisateur(**validated_data)


class UtilisateurSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "email", "phone", "role", "is_phone_verified", "date_joined")
        read_only_fields = fields
'''

ACCOUNTS_PERMISSIONS = '''from rest_framework.permissions import BasePermission


class EstVendeur(BasePermission):
    """Autorise uniquement les utilisateurs au rôle « vendeur »."""

    message = "Réservé aux vendeurs."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == "vendeur"
        )
'''

ACCOUNTS_VIEWS = '''from django.conf import settings
from django.core.exceptions import ValidationError
from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ..models import User
from ..serializers import InscriptionSerializer, UtilisateurSerializer
from ..services import emettre_otp, trouver_utilisateur, verifier_otp


class InscriptionView(APIView):
    """POST /api/v1/auth/register/ — création d'un compte acheteur/vendeur."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = InscriptionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UtilisateurSerializer(user).data, status=201)


class OtpRequestView(APIView):
    """POST /api/v1/auth/otp/request/ — émet un code OTP (dev : renvoyé + console)."""

    permission_classes = [AllowAny]

    def post(self, request):
        identifiant = (request.data.get("identifiant") or "").strip()
        user = trouver_utilisateur(identifiant) if identifiant else None
        if user is None:
            return Response(
                {"detail": "Compte introuvable pour cet identifiant."}, status=404
            )
        code = emettre_otp(user)
        reponse = {"detail": "Code OTP émis, valable 10 minutes."}
        if settings.DEBUG:
            reponse["code_dev"] = code  # uniquement en développement
        return Response(reponse)


class OtpVerifyView(APIView):
    """POST /api/v1/auth/otp/verify/ — vérifie le code et valide le téléphone."""

    permission_classes = [AllowAny]

    def post(self, request):
        identifiant = (request.data.get("identifiant") or "").strip()
        code = (request.data.get("code") or "").strip()
        user = trouver_utilisateur(identifiant) if identifiant else None
        if user is None:
            return Response(
                {"detail": "Compte introuvable pour cet identifiant."}, status=404
            )
        try:
            verifier_otp(user, code)
        except ValidationError as erreur:
            return Response({"detail": "; ".join(erreur.messages)}, status=400)
        return Response({"detail": "Téléphone vérifié. Vous pouvez vous connecter."})


class MonProfilView(generics.RetrieveAPIView):
    """GET /api/v1/auth/me/ — profil de l'utilisateur connecté."""

    permission_classes = [IsAuthenticated]
    serializer_class = UtilisateurSerializer

    def get_object(self):
        return self.request.user
'''

ACCOUNTS_URLS = '''from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from . import views

urlpatterns = [
    path("register/", views.InscriptionView.as_view(), name="register"),
    path("otp/request/", views.OtpRequestView.as_view(), name="otp-request"),
    path("otp/verify/", views.OtpVerifyView.as_view(), name="otp-verify"),
    path("token/", TokenObtainPairView.as_view(), name="token-obtain"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("me/", views.MonProfilView.as_view(), name="me"),
]
'''

# ---------------------------------------------------------------------------
# STORES
# ---------------------------------------------------------------------------
STORES_SERVICES = '''from django.core.exceptions import ValidationError
from django.utils.text import slugify

from .models import Store


def slug_boutique_unique(nom):
    """Slug lisible et unique : chez-fatou, chez-fatou-2…"""
    base = slugify(nom) or "boutique"
    candidat, numero = base, 2
    while Store.objects.filter(slug=candidat).exists():
        candidat = f"{base}-{numero}"
        numero += 1
    return candidat


def creer_boutique(vendeur, *, name, description="", phone="", location="",
                   logo=None, banner=None):
    """Un vendeur ne possède qu'UNE boutique (OneToOne, CDC §12)."""
    if hasattr(vendeur, "store"):
        raise ValidationError("Vous possédez déjà une boutique.")
    boutique = Store(
        seller=vendeur,
        name=name,
        description=description,
        phone=phone,
        location=location,
        logo=logo,
        banner=banner,
    )
    boutique.slug = slug_boutique_unique(name)
    boutique.save()
    return boutique
'''

STORES_SERIALIZERS = '''from rest_framework import serializers

from .models import Store


class BoutiqueSerializer(serializers.ModelSerializer):
    vendeur = serializers.CharField(source="seller.username", read_only=True)

    class Meta:
        model = Store
        fields = (
            "id", "name", "slug", "description", "phone", "location",
            "logo", "banner", "statut", "is_active", "vendeur", "created_at",
        )
        read_only_fields = ("id", "slug", "statut", "is_active", "vendeur", "created_at")
'''

STORES_VIEWS = '''from django.core.exceptions import ValidationError
from django.http import Http404
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.accounts.permissions import EstVendeur
from apps.core.pagination import HoolaarePagination

from ..models import Store
from ..serializers import BoutiqueSerializer
from ..services import creer_boutique


class BoutiqueListCreateView(generics.ListCreateAPIView):
    """GET public : liste des boutiques actives · POST : création (vendeur)."""

    queryset = Store.objects.filter(is_active=True).select_related("seller")
    serializer_class = BoutiqueSerializer
    permission_classes = [AllowAny]
    pagination_class = HoolaarePagination
    filterset_fields = ["statut"]

    def get_permissions(self):
        if self.request.method == "POST":
            return [EstVendeur()]
        return [AllowAny()]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            boutique = creer_boutique(request.user, **serializer.validated_data)
        except ValidationError as erreur:
            return Response({"detail": "; ".join(erreur.messages)}, status=400)
        sortie = BoutiqueSerializer(boutique, context=self.get_serializer_context())
        return Response(sortie.data, status=201)


class MaBoutiqueView(generics.RetrieveUpdateAPIView):
    """GET/PATCH /api/v1/stores/mine/ — la boutique du vendeur connecté."""

    serializer_class = BoutiqueSerializer
    permission_classes = [EstVendeur]

    def get_object(self):
        boutique = getattr(self.request.user, "store", None)
        if boutique is None:
            raise Http404("Vous n'avez pas encore de boutique — créez-en une d'abord.")
        return boutique


class BoutiqueDetailView(generics.RetrieveAPIView):
    """GET public : page boutique par slug (CDC §10)."""

    queryset = Store.objects.filter(is_active=True).select_related("seller")
    serializer_class = BoutiqueSerializer
    permission_classes = [AllowAny]
    lookup_field = "slug"
'''

STORES_URLS = '''from django.urls import path

from . import views

urlpatterns = [
    path("", views.BoutiqueListCreateView.as_view(), name="boutique-liste"),
    path("mine/", views.MaBoutiqueView.as_view(), name="ma-boutique"),
    path("<slug:slug>/", views.BoutiqueDetailView.as_view(), name="boutique-detail"),
]
'''

# ---------------------------------------------------------------------------
# CATALOG
# ---------------------------------------------------------------------------
CATALOG_SERVICES = '''from django.core.exceptions import ValidationError
from django.utils.text import slugify

from .models import Product, ProductMedia


def creer_produit(boutique, *, category, title, price, description="", etat="neuf",
                  stock=0, statut="brouillon", is_available=True):
    """Crée un produit dans la boutique du vendeur connecté.

    RG-01/03 : le prix provient uniquement du backend ; un instantané sera
    copié dans orders.OrderItem au moment de la commande.
    """
    if price is None or price <= 0:
        raise ValidationError("Le prix doit être supérieur à 0.")
    if statut not in ("brouillon", "publie", "archive"):
        statut = "brouillon"
    produit = Product(
        store=boutique,
        category=category,
        title=title,
        slug=slugify(title),
        description=description,
        price=price,
        etat=etat if etat in ("neuf", "occasion") else "neuf",
        stock=max(0, int(stock)),
        is_available=bool(is_available),
        statut=statut,
    )
    produit.save()
    return produit


def ajouter_media(produit, *, file, media_type="image", position=0, metadata=None):
    """Ajoute une photo/vidéo à la fiche produit (CDC : photos obligatoires)."""
    return ProductMedia.objects.create(
        product=produit,
        file=file,
        media_type=media_type if media_type in ("image", "video") else "image",
        position=max(0, int(position)),
        metadata=metadata or {},
    )


def archiver_produit(produit):
    """Soft delete : retiré de la vente mais conservé en base (CDC §8 vendeur)."""
    produit.statut = "archive"
    produit.is_available = False
    produit.save(update_fields=["statut", "is_available"])
    return produit
'''

CATALOG_SERIALIZERS = '''from decimal import Decimal

from rest_framework import serializers

from .models import Category, Product, ProductMedia


class CategorieSerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "slug", "parent", "icon", "is_active")
        read_only_fields = fields


class MediaSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductMedia
        fields = ("id", "file", "media_type", "position", "metadata", "created_at")
        read_only_fields = ("id", "created_at")


class ProduitListSerializer(serializers.ModelSerializer):
    boutique = serializers.CharField(source="store.name", read_only=True)
    categorie = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Product
        fields = (
            "id", "title", "slug", "price", "etat", "stock", "is_available",
            "statut", "boutique", "categorie", "created_at",
        )
        read_only_fields = fields


class ProduitDetailSerializer(ProduitListSerializer):
    medias = MediaSerializer(source="media", many=True, read_only=True)

    class Meta(ProduitListSerializer.Meta):
        fields = ProduitListSerializer.Meta.fields + ("description", "medias")


class ProduitWriteSerializer(serializers.ModelSerializer):
    """Entrée de création/modification. La boutique est déduite du vendeur."""

    class Meta:
        model = Product
        fields = ("category", "title", "description", "price", "etat", "stock",
                  "is_available", "statut")
        extra_kwargs = {
            "price": {"min_value": Decimal("0.01")},
            "description": {"required": False, "allow_blank": True, "default": ""},
            "stock": {"min_value": 0, "default": 0},
            "is_available": {"default": True},
            "statut": {"default": "brouillon"},
        }
'''

CATALOG_VIEWS = '''from django.core.exceptions import ValidationError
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

    queryset = Product.objects.filter(statut="publie", is_available=True).select_related(
        "store", "category"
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

    queryset = Product.objects.select_related("store", "category")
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
'''

CATALOG_URLS = '''from django.urls import path

from . import views

urlpatterns = [
    path("categories/", views.CategorieListView.as_view(), name="categories"),
    path("products/", views.ProduitListCreateView.as_view(), name="produits"),
    path("products/<int:pk>/", views.ProduitDetailView.as_view(), name="produit-detail"),
    path("products/<int:pk>/media/", views.ProduitMediaCreateView.as_view(), name="produit-media"),
]
'''

# ---------------------------------------------------------------------------
# CORE + CONFIG
# ---------------------------------------------------------------------------
CORE_PAGINATION = '''from rest_framework.pagination import PageNumberPagination


class HoolaarePagination(PageNumberPagination):
    """Pagination uniforme de l'API (?page=…&page_size=…)."""

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100
'''

CONFIG_URLS = '''"""Routage racine Hoolaare Shop : admin Django + API v1 + Swagger."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),

    # API v1 — un include par domaine métier (apps/<domaine>/api/urls.py)
    path("api/v1/auth/", include("apps.accounts.api.urls")),
    path("api/v1/stores/", include("apps.stores.api.urls")),
    path("api/v1/catalog/", include("apps.catalog.api.urls")),

    # OpenAPI / Swagger
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/v1/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
'''

MEDIA_APPEND = '''

# --- Médias : photos/vidéos produits et boutiques (ajouté par lot2_api.py) ---
MEDIA_URL = "media/"
MEDIA_ROOT = BACKEND_DIR / "media"
'''

FILES = {
    "apps/accounts/services.py": ACCOUNTS_SERVICES,
    "apps/accounts/serializers.py": ACCOUNTS_SERIALIZERS,
    "apps/accounts/permissions.py": ACCOUNTS_PERMISSIONS,
    "apps/accounts/api/__init__.py": "",
    "apps/accounts/api/views.py": ACCOUNTS_VIEWS,
    "apps/accounts/api/urls.py": ACCOUNTS_URLS,
    "apps/stores/services.py": STORES_SERVICES,
    "apps/stores/serializers.py": STORES_SERIALIZERS,
    "apps/stores/api/__init__.py": "",
    "apps/stores/api/views.py": STORES_VIEWS,
    "apps/stores/api/urls.py": STORES_URLS,
    "apps/catalog/services.py": CATALOG_SERVICES,
    "apps/catalog/serializers.py": CATALOG_SERIALIZERS,
    "apps/catalog/api/__init__.py": "",
    "apps/catalog/api/views.py": CATALOG_VIEWS,
    "apps/catalog/api/urls.py": CATALOG_URLS,
    "apps/core/pagination.py": CORE_PAGINATION,
    "config/urls.py": CONFIG_URLS,
}


def main():
    print(f"Dossier backend détecté : {BACKEND}\n")

    for dossier in ("accounts", "stores", "catalog", "core"):
        if not (BACKEND / "apps" / dossier).is_dir():
            print(f"[ERREUR] apps/{dossier} introuvable — lance le script depuis backend/")
            raise SystemExit(1)

    for rel_path, content in FILES.items():
        target = BACKEND / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and content:
            shutil.copy2(target, target.with_suffix(target.suffix + ".bak"))
            note = "(ancien gardé en .bak)"
        elif target.exists():
            note = "(déjà présent, inchangé)"
        else:
            note = "(nouveau)"
        target.write_text(content, encoding="utf-8")
        print(f"[OK] {rel_path} — {len(content)} caractères {note}")

    dev_path = BACKEND / "config" / "settings" / "dev.py"
    if dev_path.exists():
        contenu = dev_path.read_text(encoding="utf-8")
        if "MEDIA_ROOT" not in contenu:
            dev_path.write_text(contenu + MEDIA_APPEND, encoding="utf-8")
            print("[OK] config/settings/dev.py — MEDIA_URL / MEDIA_ROOT ajoutés")
        else:
            print("[SKIP] dev.py contient déjà MEDIA_ROOT")
    else:
        print("[ATTENTION] config/settings/dev.py introuvable — lance d'abord fix_models.py")

    print("\nTerminé. Vérifie puis lance le serveur :")
    print("  python manage.py check")
    print("  python manage.py runserver")
    print("Puis ouvre http://localhost:8000/api/v1/docs/")


if __name__ == "__main__":
    main()