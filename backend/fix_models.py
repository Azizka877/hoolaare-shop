import shutil
from pathlib import Path

BACKEND = Path(__file__).resolve().parent

# ---------------------------------------------------------------------------
# 1. apps/accounts/models.py
# ---------------------------------------------------------------------------
ACCOUNTS_MODELS = '''from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Utilisateur Hoolaare (CDC §12 : identité, téléphone, email, statut, rôles)."""

    class Role(models.TextChoices):
        ACHETEUR = "acheteur", "Acheteur"
        VENDEUR = "vendeur", "Vendeur"
        ADMIN = "admin", "Admin"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.ACHETEUR)
    phone = models.CharField("Téléphone", max_length=20, blank=True)
    is_phone_verified = models.BooleanField("Téléphone vérifié", default=False)

    # OTP — inscription / connexion par téléphone (CDC §8)
    otp_code = models.CharField("Code OTP", max_length=6, blank=True, default="")
    otp_expires_at = models.DateTimeField("Expiration OTP", null=True, blank=True)

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"


class SellerProfile(models.Model):
    """Profil vendeur : informations professionnelles et statut de vérification (CDC §12).

    Badge de vérification à plusieurs niveaux (CDC §14) :
      - téléphone vérifié   -> User.is_phone_verified
      - identité vérifiée   -> SellerProfile.is_identity_verified
      - boutique contrôlée  -> SellerProfile.is_store_checked
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="seller_profile",
        limit_choices_to={"role": "vendeur"},
    )
    id_type = models.CharField(
        "Type de pièce", max_length=30, blank=True, default=""
    )  # CNI, passeport…
    id_document = models.FileField(
        "Pièce d'identité", upload_to="vendeurs/documents/", blank=True, null=True
    )
    is_identity_verified = models.BooleanField("Identité vérifiée", default=False)
    is_store_checked = models.BooleanField("Boutique contrôlée", default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Profil vendeur"
        verbose_name_plural = "Profils vendeurs"

    def __str__(self):
        return f"Vendeur : {self.user.username}"
'''

# ---------------------------------------------------------------------------
# 2. apps/stores/models.py
# ---------------------------------------------------------------------------
STORES_MODELS = '''from django.db import models


class Store(models.Model):
    """Boutique d'un vendeur (CDC §12 : nom, slug, description, logo, bannière, localisation, statut)."""

    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente de vérification"
        VERIFIEE = "verifiee", "Vérifiée"
        REJETEE = "rejetee", "Rejetée"
        SUSPENDUE = "suspendue", "Suspendue"

    seller = models.OneToOneField(
        "accounts.User",
        on_delete=models.CASCADE,
        related_name="store",
        limit_choices_to={"role": "vendeur"},
    )
    name = models.CharField("Nom de la boutique", max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    description = models.TextField(blank=True)
    phone = models.CharField("Téléphone de la boutique", max_length=20, blank=True)
    location = models.CharField("Localisation", max_length=120, blank=True)
    logo = models.ImageField(upload_to="stores/logos/", blank=True, null=True)
    banner = models.ImageField(upload_to="stores/bannieres/", blank=True, null=True)
    statut = models.CharField(
        "Statut de vérification",
        max_length=20,
        choices=Statut.choices,
        default=Statut.EN_ATTENTE,
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Boutique"
        verbose_name_plural = "Boutiques"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.seller.username})"
'''

# ---------------------------------------------------------------------------
# 3. apps/catalog/models.py
# ---------------------------------------------------------------------------
CATALOG_MODELS = '''from django.db import models


class Category(models.Model):
    """Catégories et sous-catégories (CDC §12)."""

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="children",
    )
    icon = models.CharField(max_length=50, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Catégorie"
        verbose_name_plural = "Catégories"
        ordering = ["name"]

    def __str__(self):
        if self.parent:
            return f"{self.parent.name} > {self.name}"
        return self.name


class Product(models.Model):
    """Produit (CDC §12 : boutique, titre, description, prix, état, catégorie, disponibilité, statut).

    RG-01/03 : le prix affiché provient uniquement du backend (une seule source de
    vérité) et les données commandées sont figées dans orders.OrderItem — le vendeur
    ne peut pas les modifier rétroactivement.
    """

    class Etat(models.TextChoices):
        NEUF = "neuf", "Neuf"
        OCCASION = "occasion", "Occasion"

    class Statut(models.TextChoices):
        BROUILLON = "brouillon", "Brouillon"
        PUBLIE = "publie", "Publié"
        ARCHIVE = "archive", "Archivé"

    store = models.ForeignKey(
        "stores.Store", on_delete=models.CASCADE, related_name="products"
    )
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="products"
    )
    title = models.CharField("Titre", max_length=150)
    slug = models.SlugField(max_length=170, blank=True, db_index=True)
    description = models.TextField(blank=True)
    price = models.DecimalField("Prix (FCFA)", max_digits=12, decimal_places=2)
    etat = models.CharField("État", max_length=10, choices=Etat.choices, default=Etat.NEUF)
    stock = models.PositiveIntegerField("Quantité disponible", default=0)
    is_available = models.BooleanField("Disponible", default=True)
    statut = models.CharField(max_length=12, choices=Statut.choices, default=Statut.BROUILLON)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Produit"
        verbose_name_plural = "Produits"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(price__gt=0),
                name="product_prix_positif",
            ),
        ]

    def __str__(self):
        return f"{self.title} — {self.price} FCFA"


class ProductMedia(models.Model):
    """Images/vidéos du produit, ordre d'affichage et métadonnées (CDC §12)."""

    class TypeMedia(models.TextChoices):
        IMAGE = "image", "Image"
        VIDEO = "video", "Vidéo"

    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="media"
    )
    file = models.FileField(upload_to="produits/%Y/%m/")
    media_type = models.CharField(
        "Type de média",
        max_length=10,
        choices=TypeMedia.choices,
        default=TypeMedia.IMAGE,
    )
    position = models.PositiveSmallIntegerField("Ordre d'affichage", default=0)
    metadata = models.JSONField(default=dict, blank=True)  # dimensions, taille, durée…
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Média produit"
        verbose_name_plural = "Médias produits"
        ordering = ["position", "id"]

    def __str__(self):
        return f"{self.product.title} — {self.media_type} #{self.position}"
'''

# ---------------------------------------------------------------------------
# 4. apps/stores/admin.py
# ---------------------------------------------------------------------------
STORES_ADMIN = '''from django.contrib import admin

from apps.stores.models import Store


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    list_display = ("name", "seller", "statut", "is_active", "created_at")
    list_filter = ("statut", "is_active")
    search_fields = ("name", "seller__username")
    prepopulated_fields = {"slug": ("name",)}
'''

# ---------------------------------------------------------------------------
# 5. apps/catalog/admin.py
# ---------------------------------------------------------------------------
CATALOG_ADMIN = '''from django.contrib import admin

from apps.catalog.models import Category, Product, ProductMedia


class ProductMediaInline(admin.TabularInline):
    model = ProductMedia
    extra = 1


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "parent", "is_active")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("title", "store", "category", "price", "etat", "statut", "stock")
    list_filter = ("statut", "etat", "category")
    search_fields = ("title", "store__name")
    inlines = [ProductMediaInline]
'''

# ---------------------------------------------------------------------------
# 6. config/settings/dev.py
# ---------------------------------------------------------------------------
DEV_SETTINGS = '''"""
Settings de développement Hoolaare Shop.

- Charge automatiquement backend/.env s'il existe : plus besoin de retaper
  `export DATABASE_URL=...` à chaque session.
- PostgreSQL Docker par défaut sur localhost:5433 (le 5432 natif de Windows
  est déjà occupé par l'installation locale de PostgreSQL).
"""
import os
from pathlib import Path

import dj_database_url

from .base import *  # noqa: F401,F403

DEBUG = True

ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

# --- 1. Chargement de backend/.env (sans dépendance externe) ---
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent  # backend/
ENV_FILE = BACKEND_DIR / ".env"
if ENV_FILE.exists():
    for _ligne in ENV_FILE.read_text(encoding="utf-8").splitlines():
        _ligne = _ligne.strip()
        if not _ligne or _ligne.startswith("#") or "=" not in _ligne:
            continue
        _cle, _, _valeur = _ligne.partition("=")
        os.environ.setdefault(_cle.strip(), _valeur.strip().strip('"').strip("'"))

# --- 2. Base de données : PostgreSQL (Docker, port 5433) ---
DATABASES = {
    "default": dj_database_url.parse(
        os.environ.get(
            "DATABASE_URL",
            "postgresql://hoolaare:hoolaare_dev_password@localhost:5433/hoolaare",
        ),
        conn_max_age=600,
    )
}

# --- 3. CORS : autoriser le frontend Next.js ---
CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]
'''

# ---------------------------------------------------------------------------
# 7. backend/.env (créé seulement s'il n'existe pas)
# ---------------------------------------------------------------------------
ENV_CONTENT = """# Hoolaare Shop — environnement de développement local
# Ce fichier est chargé automatiquement par config/settings/dev.py.
# PostgreSQL tourne dans Docker sur le port 5433 (le 5432 natif Windows est occupé).
DATABASE_URL=postgresql://hoolaare:hoolaare_dev_password@localhost:5433/hoolaare
"""

# ---------------------------------------------------------------------------
# Écriture des fichiers
# ---------------------------------------------------------------------------
FILES = {
    "apps/accounts/models.py": ACCOUNTS_MODELS,
    "apps/stores/models.py": STORES_MODELS,
    "apps/catalog/models.py": CATALOG_MODELS,
    "apps/stores/admin.py": STORES_ADMIN,
    "apps/catalog/admin.py": CATALOG_ADMIN,
    "config/settings/dev.py": DEV_SETTINGS,
}


def main():
    print(f"Dossier backend détecté : {BACKEND}\n")

    # Sanity check : les apps doivent exister
    for app in ("accounts", "stores", "catalog"):
        if not (BACKEND / "apps" / app).is_dir():
            print(f"[ERREUR] Le dossier apps/{app} est introuvable — lance le script depuis backend/")
            raise SystemExit(1)

    for rel_path, content in FILES.items():
        target = BACKEND / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            shutil.copy2(target, target.with_suffix(target.suffix + ".bak"))
            note = "(ancien fichier gardé en .bak)"
        else:
            note = "(nouveau)"
        target.write_text(content, encoding="utf-8")
        print(f"[OK] {rel_path} — {len(content)} caractères {note}")

    env_file = BACKEND / ".env"
    if env_file.exists():
        print("[SKIP] .env existe déjà — conservé tel quel")
    else:
        env_file.write_text(ENV_CONTENT, encoding="utf-8")
        print("[OK] .env créé")

    print("\nTerminé. Enchaîne avec :")
    print("  python manage.py makemigrations accounts stores catalog")
    print("  python manage.py migrate")


if __name__ == "__main__":
    main()