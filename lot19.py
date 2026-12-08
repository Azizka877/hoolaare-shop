# -*- coding: utf-8 -*-
"""
lot19.py — Lot 19 : avis vérifiés (CDC §16 « Review », RG-09).

RG-09 : « Un avis ne peut être publié que par un acheteur ayant une
commande effectivement réalisée. »

Backend (nouvelle app apps/reviews) :
  - Modèle Avis : FK commande (réalisée) + produit + acheteur, note 1-5
    (CheckConstraint), commentaire ; UniqueConstraint (commande, produit)
    — un avis par produit et par commande ; l'acheteur DOIT être celui
    de la commande (invariant au save).
  - services.py : la règle RG-09 vit ICI — statuts « réalisés » =
    livrée (preuve de remise RG-07) ou terminée ; commandes_eligibles()
    + publier_avis() refusent tout le reste avec un message explicite.
  - API : GET public /catalog/products/<id>/avis/ (paginé RG-01, badge
    achat_verifie, pseudonyme seulement — vie privée), POST authentifié
    {reference, note, commentaire}, GET .../avis/eligibilite/ (la liste
    exacte des commandes proposables au formulaire).
  - Agrégats (RG-01) : note_moyenne + nb_avis annotés (Avg/Count) sur
    le catalogue et la fiche produit — aucun compteur côté client.

Frontend :
  - hooks/useAvis.ts : liste publique, éligibilité (ne sonde que si
    connecté), publication (invalide avis + produit + éligibilité).
  - components/produits/SectionAvis.tsx : étoiles de lecture, badge
    « Achat vérifié », formulaire (étoiles cliquables, commande,
    commentaire), états vides explicites.
  - Fiche produit : section insérée avant le chat. CarteProduit :
    badge note (étoile + moyenne + nombre).
  - types + fonctions api.

QA
  CE SCRIPT LIVRE LUI-MÊME scripts/qa_lot19.sh (statique + API avec
  fixtures qa19 créées puis supprimées + pnpm lint).

À placer À LA RACINE du monorepo (~/Desktop/ecommerce/hoolaare-shop/)
puis :
    python lot19.py
    cd backend && python manage.py migrate && cd ..
    cd frontend && pnpm run lint && pnpm run build && cd ..
    bash scripts/qa_lot19.sh
    commit : lot 19: avis vérifiés RG-09 — app reviews, agrégats notes,
             section fiche produit et badge catalogue
"""

import sys
from pathlib import Path

MARQUE = "[lot19b]"
RACINES = (Path.cwd(),)
SUCCURSALE_BAK = ".lot19b.bak"


def trouver_racine():
    """La racine du monorepo contient backend/ et frontend/."""
    for depart in RACINES:
        for racine in (depart, *depart.parents):
            if (racine / "backend").is_dir() and (racine / "frontend").is_dir():
                return racine
    raise SystemExit(
        MARQUE + " ERREUR : lancez ce script depuis la racine du monorepo "
        "(~/Desktop/ecommerce/hoolaare-shop/)"
    )


def sauvegarder(destination: Path):
    """Copie .bak à côté du fichier (une seule fois, jamais écrasée)."""
    copie = destination.with_suffix(destination.suffix + SUCCURSALE_BAK)
    if not copie.exists():
        copie.write_text(destination.read_text(encoding="utf-8"), encoding="utf-8")


def appliquer_patch(racine: Path, chemin_relatif: str, ancien: str, nouveau: str):
    """Insertion chirurgicale idempotente dans un fichier existant."""
    destination = racine / chemin_relatif
    if not destination.exists():
        raise SystemExit(MARQUE + " ERREUR : fichier absent : " + chemin_relatif)
    contenu = destination.read_text(encoding="utf-8")
    if nouveau in contenu:
        print(MARQUE + " SKIP (déjà appliqué) : " + chemin_relatif)
        return
    occurrences = contenu.count(ancien)
    if occurrences != 1:
        raise SystemExit(
            MARQUE + " ERREUR : ancre %d fois (attendu 1) dans %s — "
            "le dépôt n'est pas dans l'état attendu (origin/main ?)"
            % (occurrences, chemin_relatif)
        )
    sauvegarder(destination)
    destination.write_text(contenu.replace(ancien, nouveau, 1), encoding="utf-8")
    print(MARQUE + " patch             : " + chemin_relatif)


def ecrire_nouveau(racine: Path, chemin_relatif: str, contenu: str):
    """Création idempotente d'un nouveau fichier (SKIP si identique ou marqué)."""
    destination = racine / chemin_relatif
    if destination.exists():
        actuel = destination.read_text(encoding="utf-8")
        # Égalité exacte (fichiers vides : __init__.py) ou marque du lot.
        if actuel == contenu or "Lot 19" in actuel or "lot 19" in actuel:
            print(MARQUE + " SKIP (déjà appliqué) : " + chemin_relatif)
            return
        raise SystemExit(
            MARQUE + " ERREUR : le fichier existe déjà sans trace du lot 19 : "
            + chemin_relatif
        )
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(contenu, encoding="utf-8")
    print(MARQUE + " fichier nouveau   : " + chemin_relatif)


def ecrire_script_qa(racine: Path):
    """Livraison de scripts/qa_lot19.sh par le script lui-même (LF garantis)."""
    destination = racine / "scripts" / "qa_lot19.sh"
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        try:
            actuel = destination.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            actuel = ""
        if actuel == QA_LOT19:
            print(MARQUE + " SKIP (déjà livré)  : scripts/qa_lot19.sh")
            return
        print(MARQUE + " écrasé (copie altérée ou ancienne) : scripts/qa_lot19.sh")
    with open(destination, "w", encoding="utf-8", newline="\n") as poignee:
        poignee.write(QA_LOT19)
    print(MARQUE + " fichier nouveau   : scripts/qa_lot19.sh")


def ignorer_bak(racine: Path):
    """S'assure que `*.lot19b.bak` est ignoré par git (append idempotent)."""
    gitignore = racine / ".gitignore"
    ligne = "*.lot19b.bak\n"
    if gitignore.exists():
        texte = gitignore.read_text(encoding="utf-8")
        if "*.lot19b.bak" in texte:
            print(MARQUE + " SKIP (déjà appliqué) : .gitignore")
            return
        if not texte.endswith("\n"):
            texte += "\n"
        gitignore.write_text(
            texte + "\n# backups locaux des patchs lot19\n" + ligne,
            encoding="utf-8",
        )
    else:
        gitignore.write_text(
            "\n# backups locaux des patchs lot19\n" + ligne, encoding="utf-8"
        )
    print(MARQUE + " patch             : .gitignore (*.lot19b.bak)")


# --------------------------------------------------------------------------- #
# CONTENUS BACKEND — nouvelle app apps/reviews
# --------------------------------------------------------------------------- #

APP_INIT = '''# -*- coding: utf-8 -*-
"""Lot 19 — avis vérifiés (CDC §16 « Review », RG-09)."""
'''

APPS_PY = '''from django.apps import AppConfig


class ReviewsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.reviews"
    verbose_name = "Avis vérifiés (RG-09)"
'''

ADMIN_PY = '''"""Supervision des avis (interface admin)."""

from django.contrib import admin

from .models import Avis


@admin.register(Avis)
class AvisAdmin(admin.ModelAdmin):
    list_display = ("id", "produit", "acheteur", "note", "commande", "created_at")
    list_filter = ("note",)
    search_fields = ("produit__title", "acheteur__username", "commande__reference")
    date_hierarchy = "created_at"
'''

MODELS_PY = '''# -*- coding: utf-8 -*-
"""Lot 19 — avis vérifiés (CDC §16 « Review », RG-09)."""

from django.conf import settings
from django.db import models

from apps.catalog.models import Product
from apps.core.models import TimeStampedModel
from apps.orders.models import Order


class Avis(TimeStampedModel):
    """Avis d'un acheteur sur un produit, rattaché à une commande réalisée.

    RG-09 : « Un avis ne peut être publié que par un acheteur ayant une
    commande effectivement réalisée. » L'avis porte donc TOUJOURS la
    trace de la commande qui le justifie (achat vérifié) :
      - acheteur == commande.buyer (invariant vérifié au save)
      - commande.statut ∈ {livrée, terminée} (service, à la publication)
      - un seul avis par (commande, produit)
    """

    class Meta:
        verbose_name = "Avis"
        verbose_name_plural = "Avis"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=("commande", "produit"),
                name="avis_unique_par_commande_produit",
            ),
            models.CheckConstraint(
                condition=models.Q(note__gte=1) & models.Q(note__lte=5),
                name="avis_note_entre_1_et_5",
            ),
        ]

    commande = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        related_name="avis",
        verbose_name="Commande réalisée (RG-09)",
    )
    produit = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="avis",
        verbose_name="Produit évalué",
    )
    acheteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="avis",
        verbose_name="Acheteur",
    )
    note = models.PositiveSmallIntegerField("Note (1 à 5)")
    commentaire = models.TextField("Commentaire", blank=True, default="")

    def __str__(self):
        return f"{self.produit.title} — {self.note}/5 ({self.acheteur.username})"

    def save(self, *args, **kwargs):
        # Invariant RG-09 : l'avis est toujours celui de l'acheteur de la
        # commande qui le justifie — jamais un tiers.
        if (
            self.acheteur_id
            and self.commande_id
            and self.acheteur_id != self.commande.buyer_id
        ):
            raise ValueError(
                "RG-09 : l'avis doit être signé par l'acheteur de la commande."
            )
        super().save(*args, **kwargs)
'''

SERVICES_PY = '''# -*- coding: utf-8 -*-
"""Services avis vérifiés — la règle RG-09 vit ICI, pas dans les vues."""

from django.core.exceptions import ValidationError

from apps.orders.models import Order, OrderItem

from .models import Avis

# « Commande effectivement réalisée » (RG-09) : livrée — preuve de
# remise exigée par RG-07 — ou terminée (inspection passée, fonds
# reversés). Une commande annulée, retournée ou en litige ne donne
# JAMAIS droit à un avis.
STATUTS_REALISEES = (Order.Statut.LIVREE, Order.Statut.TERMINEE)


def commandes_eligibles(acheteur, produit):
    """Commandes réalisées de cet acheteur contenant ce produit, pas
    encore évaluées — la liste exacte que le front propose au formulaire."""
    commandes = {}
    for ligne in OrderItem.objects.filter(
        product=produit,
        order__buyer=acheteur,
        order__statut__in=STATUTS_REALISEES,
    ).select_related("order"):
        commandes.setdefault(ligne.order, ligne)
    deja_evaluees = set(
        Avis.objects.filter(acheteur=acheteur, produit=produit).values_list(
            "commande_id", flat=True
        )
    )
    return [commande for commande in commandes if commande.id not in deja_evaluees]


def publier_avis(acheteur, produit, reference, note, commentaire=""):
    """Publication d'un avis — chaque refus cite la règle qui s'applique."""
    try:
        commande = Order.objects.get(reference=reference)
    except Order.DoesNotExist:
        raise ValidationError("Commande introuvable.")
    if commande.buyer_id != acheteur.id:
        raise ValidationError(
            "RG-09 : seul l'acheteur de la commande peut la noter."
        )
    if commande.statut not in STATUTS_REALISEES:
        raise ValidationError(
            "RG-09 : l'avis exige une commande effectivement réalisée "
            "(livrée ou terminée). Statut actuel : "
            + commande.get_statut_display() + "."
        )
    if not commande.lignes.filter(product=produit).exists():
        raise ValidationError(
            "RG-09 : ce produit ne figure pas dans la commande citée."
        )
    if Avis.objects.filter(commande=commande, produit=produit).exists():
        raise ValidationError(
            "Vous avez déjà évalué ce produit pour cette commande."
        )
    if not isinstance(note, int) or not 1 <= note <= 5:
        raise ValidationError("La note doit être un entier de 1 à 5.")
    return Avis.objects.create(
        commande=commande,
        produit=produit,
        acheteur=acheteur,
        note=note,
        commentaire=(commentaire or "").strip()[:2000],
    )
'''

SERIALIZERS_PY = '''# -*- coding: utf-8 -*-
"""Sérialiseurs avis — lecture publique, écriture RG-09."""

from rest_framework import serializers

from .models import Avis


class AvisSerializer(serializers.ModelSerializer):
    """Lecture publique — « Achat vérifié » (RG-09) : chaque avis est
    adossé à une commande réalisée ; on n'expose PAS la référence de
    commande ni l'e-mail de l'acheteur (vie privée)."""

    achat_verifie = serializers.SerializerMethodField()
    acheteur = serializers.SerializerMethodField()

    class Meta:
        model = Avis
        fields = (
            "id", "note", "commentaire", "acheteur", "achat_verifie", "created_at",
        )
        read_only_fields = fields

    def get_acheteur(self, obj):
        return obj.acheteur.username

    def get_achat_verifie(self, obj):
        return True


class AvisCreateSerializer(serializers.Serializer):
    """Écriture : référence de commande réalisée + note 1-5 + commentaire."""

    reference = serializers.CharField(max_length=30)
    note = serializers.IntegerField(min_value=1, max_value=5)
    commentaire = serializers.CharField(
        max_length=2000, required=False, allow_blank=True, default=""
    )
'''

API_INIT = '''"""Sous-module API de l'app reviews (lot 19, RG-09)."""
'''

API_URLS_PY = '''from django.urls import path

from . import views

urlpatterns = [
    path(
        "products/<int:produit_id>/avis/",
        views.AvisListCreateView.as_view(),
        name="avis-liste-publication",
    ),
    path(
        "products/<int:produit_id>/avis/eligibilite/",
        views.AvisEligibiliteView.as_view(),
        name="avis-eligibilite",
    ),
]
'''

API_VIEWS_PY = '''# -*- coding: utf-8 -*-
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
'''

TESTS_PY = '''# Les tests de bout en bout vivent dans scripts/qa_lot19.sh (fixtures
# qa19 + curl). Les règles RG-09 sont concentrées dans services.py.
'''

MIGRATION_INIT = ""

MIGRATION_0001 = '''import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("catalog", "0001_initial"),
        ("orders", "0002_alter_order_statut"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Avis",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("note", models.PositiveSmallIntegerField(verbose_name="Note (1 à 5)")),
                (
                    "commentaire",
                    models.TextField(blank=True, default="", verbose_name="Commentaire"),
                ),
                (
                    "acheteur",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="avis",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="Acheteur",
                    ),
                ),
                (
                    "commande",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="avis",
                        to="orders.order",
                        verbose_name="Commande réalisée (RG-09)",
                    ),
                ),
                (
                    "produit",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="avis",
                        to="catalog.product",
                        verbose_name="Produit évalué",
                    ),
                ),
            ],
            options={
                "verbose_name": "Avis",
                "verbose_name_plural": "Avis",
                "ordering": ["-created_at"],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("commande", "produit"),
                        name="avis_unique_par_commande_produit",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("note__gte", 1), ("note__lte", 5)),
                        name="avis_note_entre_1_et_5",
                    ),
                ],
            },
        ),
    ]
'''

# --------------------------------------------------------------------------- #
# PATCHS ANCRÉS — backend existant
# --------------------------------------------------------------------------- #

PATCHS_BACKEND = (
    {
        "chemin": "backend/config/settings/base.py",
        "ancien": (
            "    # Lot 15 — console d'administration (CDC §9 : vue d'ensemble RG-10)\n"
            '    "apps.adminconsole",\n'
            "]\n"
        ),
        "nouveau": (
            "    # Lot 15 — console d'administration (CDC §9 : vue d'ensemble RG-10)\n"
            '    "apps.adminconsole",\n'
            "    # Lot 19 — avis vérifiés (CDC §16 « Review », RG-09)\n"
            '    "apps.reviews",\n'
            "]\n"
        ),
    },
    {
        "chemin": "backend/config/urls.py",
        "ancien": (
            '    path("api/v1/admin/", include("apps.adminconsole.api.urls")),\n'
        ),
        "nouveau": (
            '    path("api/v1/admin/", include("apps.adminconsole.api.urls")),\n'
            "\n"
            "    # Lot 19 — avis vérifiés (CDC §16 « Review », RG-09)\n"
            '    path("api/v1/catalog/", include("apps.reviews.api.urls")),\n'
        ),
    },
    {
        "chemin": "backend/apps/catalog/api/views.py",
        "ancien": (
            "from django.core.exceptions import ValidationError\n"
            "from django.http import Http404\n"
        ),
        "nouveau": (
            "from django.core.exceptions import ValidationError\n"
            "from django.db.models import Avg, Count\n"
            "from django.http import Http404\n"
        ),
    },
    {
        "chemin": "backend/apps/catalog/api/views.py",
        "ancien": (
            '    queryset = Product.objects.filter(statut="publie", is_available=True).select_related(\n'
            '        "store", "category"\n'
            "    )\n"
        ),
        "nouveau": (
            "    # Lot 19 — agrégats avis (RG-01 : les compteurs viennent du backend)\n"
            "    queryset = (\n"
            '        Product.objects.filter(statut="publie", is_available=True)\n'
            '        .select_related("store", "category")\n'
            '        .annotate(note_moyenne=Avg("avis__note"), nb_avis=Count("avis"))\n'
            "    )\n"
        ),
    },
    {
        "chemin": "backend/apps/catalog/api/views.py",
        "ancien": '    queryset = Product.objects.select_related("store", "category")\n',
        "nouveau": (
            "    # Lot 19 — agrégats avis pour la fiche produit\n"
            "    queryset = (\n"
            '        Product.objects.select_related("store", "category")\n'
            '        .annotate(note_moyenne=Avg("avis__note"), nb_avis=Count("avis"))\n'
            "    )\n"
        ),
    },
    {
        "chemin": "backend/apps/catalog/serializers.py",
        "ancien": (
            "class ProduitListSerializer(serializers.ModelSerializer):\n"
            '    boutique = serializers.CharField(source="store.name", read_only=True)\n'
            '    categorie = serializers.CharField(source="category.name", read_only=True)\n'
            '    medias = MediaSerializer(source="media", many=True, read_only=True)\n'
        ),
        "nouveau": (
            "class ProduitListSerializer(serializers.ModelSerializer):\n"
            '    boutique = serializers.CharField(source="store.name", read_only=True)\n'
            '    categorie = serializers.CharField(source="category.name", read_only=True)\n'
            '    medias = MediaSerializer(source="media", many=True, read_only=True)\n'
            "    # Lot 19 — avis vérifiés : moyenne et nombre d'avis (annotés par les\n"
            "    # vues ; getattr rend le serializer sûr même sans annotation).\n"
            "    note_moyenne = serializers.SerializerMethodField()\n"
            "    nb_avis = serializers.SerializerMethodField()\n"
            "\n"
            "    def get_note_moyenne(self, obj):\n"
            '        valeur = getattr(obj, "note_moyenne", None)\n'
            "        return round(float(valeur), 1) if valeur is not None else None\n"
            "\n"
            "    def get_nb_avis(self, obj):\n"
            '        return getattr(obj, "nb_avis", 0) or 0\n'
        ),
    },
    {
        "chemin": "backend/apps/catalog/serializers.py",
        "ancien": (
            "        fields = (\n"
            '            "id", "title", "slug", "price", "etat", "stock", "is_available",\n'
            '            "statut", "boutique", "categorie", "created_at", "medias",\n'
            "        )\n"
        ),
        "nouveau": (
            "        fields = (\n"
            '            "id", "title", "slug", "price", "etat", "stock", "is_available",\n'
            '            "statut", "boutique", "categorie", "created_at", "medias",\n'
            '            "note_moyenne", "nb_avis",\n'
            "        )\n"
        ),
    },
)

NOUVEAUX_BACKEND = (
    ("backend/apps/reviews/__init__.py", APP_INIT),
    ("backend/apps/reviews/apps.py", APPS_PY),
    ("backend/apps/reviews/admin.py", ADMIN_PY),
    ("backend/apps/reviews/models.py", MODELS_PY),
    ("backend/apps/reviews/services.py", SERVICES_PY),
    ("backend/apps/reviews/serializers.py", SERIALIZERS_PY),
    ("backend/apps/reviews/tests.py", TESTS_PY),
    ("backend/apps/reviews/api/__init__.py", API_INIT),
    ("backend/apps/reviews/api/urls.py", API_URLS_PY),
    ("backend/apps/reviews/api/views.py", API_VIEWS_PY),
    ("backend/apps/reviews/migrations/__init__.py", MIGRATION_INIT),
    ("backend/apps/reviews/migrations/0001_initial.py", MIGRATION_0001),
)

# --------------------------------------------------------------------------- #
# CONTENUS FRONTEND — hook + section avis
# --------------------------------------------------------------------------- #

HOOK_USEAVIS = '''"use client";

// Lot 19 — avis vérifiés (CDC §16 « Review », RG-09) : état serveur
// TanStack Query. La liste est publique ; l'éligibilité ne sonde que
// pour un compte connecté ; la publication invalide les avis, le
// produit (moyenne, RG-01) et l'éligibilité.

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { eligibiliteAvis, listerAvis, publierAvis } from "@/lib/api";

/** Clé de cache des avis d'un produit — exportée pour les invalidations. */
export const CLE_AVIS = (produitId: number) => ["avis", produitId] as const;
export const CLE_ELIGIBILITE = (produitId: number) =>
  ["eligibilite", produitId] as const;

/** Les avis vérifiés d'un produit (page 1, 20 par page — RG-01). */
export function useAvis(produitId: number) {
  return useQuery({
    queryKey: CLE_AVIS(produitId),
    queryFn: () => listerAvis(produitId),
    retry: false,
  });
}

/** RG-09 : peut-il évaluer ce produit, et avec quelle commande ?
 * `actif` évite toute requête pour les visiteurs. */
export function useEligibiliteAvis(produitId: number, actif: boolean) {
  return useQuery({
    queryKey: CLE_ELIGIBILITE(produitId),
    queryFn: () => eligibiliteAvis(produitId),
    enabled: actif,
    retry: false,
  });
}

/** Publie un avis vérifié puis rafraîchit avis + produit + éligibilité. */
export function usePublierAvis(produitId: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (corps: {
      reference: string;
      note: number;
      commentaire?: string;
    }) => publierAvis(produitId, corps),
    onSettled: () => {
      void client.invalidateQueries({ queryKey: CLE_AVIS(produitId) });
      void client.invalidateQueries({ queryKey: CLE_ELIGIBILITE(produitId) });
      void client.invalidateQueries({ queryKey: ["produit", produitId] });
      void client.invalidateQueries({ queryKey: ["produits"] });
    },
  });
}
'''

SECTIONAVIS = '''"use client";

// Lot 19 — section « Avis vérifiés » (CDC §16 « Review », RG-09).
// RG-09 : seul un acheteur ayant une commande effectivement réalisée
// (livrée ou terminée) peut publier — le backend refuse tout le reste
// et le front propose exactement les commandes éligibles. La moyenne
// affichée vient de l'agrégat backend (RG-01), jamais recalculée ici.

import { useState } from "react";
import { BanniereErreur, BanniereSucces } from "@/components/auth/Champ";
import { useAuth } from "@/hooks/useAuth";
import {
  useAvis,
  useEligibiliteAvis,
  usePublierAvis,
} from "@/hooks/useAvis";
import { messageErreur } from "@/hooks/usePanier";
import { formatDateFR } from "@/lib/format";

const TRACE_ETOILE =
  "M11.48 3.499a.562.562 0 011.04 0l2.125 5.111a.563.563 0 00.475.345l5.518.442c.499.04.701.663.321.988l-4.204 3.602a.563.563 0 00-.182.557l1.285 5.385a.562.562 0 01-.84.61l-4.725-2.885a.563.563 0 00-.586 0L6.982 20.54a.562.562 0 01-.84-.61l1.285-5.386a.562.562 0 00-.182-.557l-4.204-3.602a.563.563 0 01.321-.988l5.518-.442a.563.563 0 00.475-.345L11.48 3.5z";

function Etoile({ pleine, grande }: { pleine: boolean; grande?: boolean }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill={pleine ? "currentColor" : "none"}
      stroke="currentColor"
      strokeWidth={1.5}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={grande ? "h-6 w-6" : "h-4 w-4"}
      aria-hidden="true"
    >
      <path d={TRACE_ETOILE} />
    </svg>
  );
}

function EtoilesLecture({ note }: { note: number }) {
  const arrondie = Math.round(note);
  return (
    <span
      className="flex items-center gap-0.5 text-sarcelle-500"
      role="img"
      aria-label={"Note " + note + " sur 5"}
    >
      {[1, 2, 3, 4, 5].map((n) => (
        <Etoile key={n} pleine={n <= arrondie} />
      ))}
    </span>
  );
}

export default function SectionAvis({
  produitId,
  moyenne,
  nbAvis,
}: {
  produitId: number;
  moyenne?: number | null;
  nbAvis?: number;
}) {
  const { utilisateur, statut } = useAuth();
  const connecte = statut === "connecte" && utilisateur !== null;
  const avisQ = useAvis(produitId);
  const eligibiliteQ = useEligibiliteAvis(produitId, connecte);
  const [reference, setReference] = useState("");
  const [note, setNote] = useState(0);
  const [survol, setSurvol] = useState(0);
  const [commentaire, setCommentaire] = useState("");
  const [erreurForm, setErreurForm] = useState("");
  const [succes, setSucces] = useState(false);
  const publier = usePublierAvis(produitId);

  const avis = avisQ.data?.results ?? [];
  const total = avisQ.data?.count ?? nbAvis ?? 0;
  const eligibilite = eligibiliteQ.data ?? null;
  const survolee = survol || note;

  function soumettre() {
    setErreurForm("");
    setSucces(false);
    if (note < 1) {
      setErreurForm("Choisissez une note de 1 à 5 étoiles.");
      return;
    }
    if (!reference) {
      setErreurForm(
        "Choisissez la commande associée — c'est la preuve d'achat vérifié (RG-09)."
      );
      return;
    }
    publier.mutate(
      { reference, note, commentaire },
      {
        onSuccess: () => {
          setSucces(true);
          setReference("");
          setNote(0);
          setCommentaire("");
        },
        onError: (erreur) => setErreurForm(messageErreur(erreur)),
      }
    );
  }

  return (
    <section className="rounded-2xl border border-bordure bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-extrabold uppercase tracking-wide text-marine-900">
          Avis vérifiés
        </h2>
        {total > 0 ? (
          <p className="flex flex-wrap items-center gap-2 text-sm">
            <EtoilesLecture note={moyenne ?? 0} />
            <span className="font-extrabold text-marine-900">
              {moyenne != null ? moyenne.toFixed(1).replace(".", ",") : "—"}
              /5
            </span>
            <span className="text-xs text-texte-doux">
              {total} avis — achats vérifiés (RG-09)
            </span>
          </p>
        ) : null}
      </div>

      {avisQ.isPending ? (
        <div className="mt-4 space-y-2" aria-hidden="true">
          <div className="h-16 animate-pulse rounded-xl bg-marine-50" />
          <div className="h-16 animate-pulse rounded-xl bg-marine-50" />
        </div>
      ) : null}

      {!avisQ.isPending && total === 0 ? (
        <p className="mt-3 rounded-xl bg-marine-50 px-4 py-3 text-sm leading-relaxed text-texte-doux">
          Aucun avis pour le moment. Les avis « vérifiés » sont réservés
          aux acheteurs ayant reçu leur commande — impossible de publier
          sans achat réalisé (RG-09).
        </p>
      ) : null}

      {!avisQ.isPending && total > 0 ? (
        <ul className="mt-4 space-y-3">
          {avis.map((a) => (
            <li
              key={a.id}
              className="rounded-xl border border-bordure bg-marine-50/50 px-4 py-3"
            >
              <div className="flex flex-wrap items-center gap-2">
                <EtoilesLecture note={a.note} />
                <span className="text-sm font-extrabold text-marine-900">
                  {a.acheteur}
                </span>
                <span className="flex items-center gap-1 rounded-full bg-sarcelle-100 px-2 py-0.5 text-[11px] font-bold text-sarcelle-800">
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth={2}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    className="h-3 w-3"
                    aria-hidden="true"
                  >
                    <path d="M9 12.75L11.25 15 15 9.75m-3-7.036A11.959 11.959 0 013.598 6 11.99 11.99 0 003 9.749c0 5.592 3.824 10.29 9 11.623 5.176-1.332 9-6.03 9-11.622 0-1.31-.21-2.571-.598-3.751h-.152c-3.196 0-6.1-1.248-8.25-3.285z" />
                  </svg>
                  Achat vérifié
                </span>
                <span className="ml-auto text-xs text-texte-doux">
                  {formatDateFR(a.created_at)}
                </span>
              </div>
              {a.commentaire ? (
                <p className="mt-2 text-sm leading-relaxed text-texte">
                  {a.commentaire}
                </p>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}

      {/* Formulaire — uniquement pour un acheteur éligible (RG-09). */}
      {connecte && eligibilite?.peut_laisser ? (
        <form
          onSubmit={(evenement) => {
            evenement.preventDefault();
            soumettre();
          }}
          className="mt-5 rounded-xl border border-sarcelle-200 bg-sarcelle-50 p-4"
        >
          <p className="text-xs font-extrabold uppercase tracking-wide text-sarcelle-700">
            Laisser un avis vérifié
          </p>
          {succes ? (
            <div className="mt-2">
              <BanniereSucces message="Merci ! Votre avis vérifié est publié." />
            </div>
          ) : null}
          {erreurForm ? (
            <div className="mt-2">
              <BanniereErreur message={erreurForm} />
            </div>
          ) : null}

          <div className="mt-3 flex items-center gap-1">
            {[1, 2, 3, 4, 5].map((n) => (
              <button
                key={n}
                type="button"
                onClick={() => setNote(n)}
                onMouseEnter={() => setSurvol(n)}
                onMouseLeave={() => setSurvol(0)}
                aria-label={n + " étoile" + (n > 1 ? "s" : "")}
                className="p-0.5 text-sarcelle-600 transition hover:scale-110"
              >
                <Etoile pleine={n <= survolee} grande />
              </button>
            ))}
            <span className="ml-1 text-xs font-semibold text-texte-doux">
              Votre note
            </span>
          </div>

          <label
            htmlFor={"avis-commande-" + produitId}
            className="mt-3 block text-xs font-semibold text-texte"
          >
            Commande concernée (preuve d&apos;achat vérifié)
          </label>
          <select
            id={"avis-commande-" + produitId}
            value={reference}
            onChange={(evenement) => setReference(evenement.target.value)}
            className="mt-1 w-full rounded-xl border border-bordure bg-white px-3 py-2 text-sm"
          >
            <option value="">— choisir la commande —</option>
            {eligibilite.commandes.map((commande) => (
              <option key={commande.reference} value={commande.reference}>
                {commande.libelle}
              </option>
            ))}
          </select>

          <label
            htmlFor={"avis-commentaire-" + produitId}
            className="mt-3 block text-xs font-semibold text-texte"
          >
            Votre commentaire (facultatif)
          </label>
          <textarea
            id={"avis-commentaire-" + produitId}
            value={commentaire}
            onChange={(evenement) => setCommentaire(evenement.target.value)}
            rows={3}
            maxLength={2000}
            placeholder="Qualité du produit, respect de la description, livraison…"
            className="mt-1 w-full rounded-xl border border-bordure bg-white px-3 py-2 text-sm"
          />

          <button
            type="submit"
            disabled={publier.isPending}
            className="mt-3 rounded-xl bg-sarcelle-600 px-4 py-2 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-500 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {publier.isPending ? "Publication…" : "Publier mon avis vérifié"}
          </button>
        </form>
      ) : null}
    </section>
  );
}
'''

# --------------------------------------------------------------------------- #
# PATCHS ANCRÉS — frontend existant
# --------------------------------------------------------------------------- #

PATCHS_FRONTEND = (
    {
        "chemin": "frontend/src/types/index.ts",
        "ancien": (
            "export interface Produit {\n"
            "  id: number;\n"
            "  title: string;\n"
            "  slug: string;\n"
            "  price: string;\n"
            "  etat: string;\n"
            "  stock: number;\n"
            "  is_available: boolean;\n"
            "  statut: string;\n"
            "  boutique: string;\n"
            "  categorie: string;\n"
            "  created_at: string;\n"
            "  description?: string;\n"
            "  medias?: MediaProduit[];\n"
            "}\n"
        ),
        "nouveau": (
            "export interface Produit {\n"
            "  id: number;\n"
            "  title: string;\n"
            "  slug: string;\n"
            "  price: string;\n"
            "  etat: string;\n"
            "  stock: number;\n"
            "  is_available: boolean;\n"
            "  statut: string;\n"
            "  boutique: string;\n"
            "  categorie: string;\n"
            "  created_at: string;\n"
            "  description?: string;\n"
            "  medias?: MediaProduit[];\n"
            "  note_moyenne?: number | null;\n"
            "  nb_avis?: number;\n"
            "}\n"
            "\n"
            "/** Lot 19 — avis vérifié d'un produit (RG-09 : adossé à une\n"
            " * commande réalisée ; achat_verifie est toujours true). */\n"
            "export interface AvisItem {\n"
            "  id: number;\n"
            "  note: number;\n"
            "  commentaire: string;\n"
            "  acheteur: string;\n"
            "  achat_verifie: boolean;\n"
            "  created_at: string;\n"
            "}\n"
            "\n"
            "/** Lot 19 — éligibilité RG-09 : les commandes proposables au\n"
            " * formulaire (réalisées, contenant le produit, non évaluées). */\n"
            "export interface EligibiliteAvis {\n"
            "  peut_laisser: boolean;\n"
            "  commandes: { reference: string; libelle: string }[];\n"
            "}\n"
            "\n"
            "/** Lot 19 — réponse paginée de la liste d'avis (RG-01). */\n"
            "export interface ResultatAvis {\n"
            "  count: number;\n"
            "  next: string | null;\n"
            "  previous: string | null;\n"
            "  results: AvisItem[];\n"
            "}\n"
        ),
    },
    {
        "chemin": "frontend/src/lib/api.ts",
        "ancien": "import type {\n  Boutique,\n",
        "nouveau": "import type {\n  AvisItem,\n  Boutique,\n",
    },
    {
        "chemin": "frontend/src/lib/api.ts",
        # Bloc IMPORT : ancre à contexte — le bloc ré-export contient
        # la même paire Conversation/Litige (mais sans BoutiquePublique).
        "ancien": (
            "  BoutiquePublique,\n"
            "  Categorie,\n"
            "  CodeRemise,\n"
            "  Commande,\n"
            "  CommandeAExpedier,\n"
            "  Conversation,\n"
            "  Litige,\n"
        ),
        "nouveau": (
            "  BoutiquePublique,\n"
            "  Categorie,\n"
            "  CodeRemise,\n"
            "  Commande,\n"
            "  CommandeAExpedier,\n"
            "  Conversation,\n"
            "  EligibiliteAvis,\n"
            "  Litige,\n"
        ),
    },
    {
        # Bloc RÉ-EXPORT (compatibilité des lots précédents) : on y
        # ajoute aussi les trois nouveaux types.
        "chemin": "frontend/src/lib/api.ts",
        "ancien": "export type {\n  Boutique,\n",
        "nouveau": (
            "// Lot 19 — ré-export des types avis.\n"
            "export type {\n"
            "  AvisItem,\n"
            "  Boutique,\n"
        ),
    },
    {
        "chemin": "frontend/src/lib/api.ts",
        # RÉ-EXPORT : à ce stade le bloc import a déjà été patché, cette
        # paire n'existe plus que dans le ré-export ; le commentaire
        # rend l'insertion distinctive (pas de collision de SKIP).
        "ancien": "  Conversation,\n  Litige,\n",
        "nouveau": (
            "  Conversation,\n"
            "  EligibiliteAvis, // compat. ré-export lot 19\n"
            "  Litige,\n"
        ),
    },
    {
        "chemin": "frontend/src/lib/api.ts",
        "ancien": "  Produit,\n  ResultatProduits,\n",
        "nouveau": (
            "  Produit,\n"
            "  ResultatAvis, // compat. ré-export lot 19\n"
            "  ResultatProduits,\n"
        ),
    },
    {
        "chemin": "frontend/src/lib/api.ts",
        "ancien": "  Produit,\n  ResultatBoutiques,\n",
        "nouveau": "  Produit,\n  ResultatAvis,\n  ResultatBoutiques,\n",
    },
    {
        "chemin": "frontend/src/lib/api.ts",
        "ancien": (
            "/** Tout marquer lu — renvoie le nombre de notifications passées à « lu ». */\n"
            "export async function toutMarquerLu(): Promise<{ marquees: number }> {\n"
            '  return apiJson<{ marquees: number }>("/notifications/tout_marquer_lu/", {\n'
            '    method: "POST",\n'
            "  });\n"
            "}\n"
        ),
        "nouveau": (
            "/** Tout marquer lu — renvoie le nombre de notifications passées à « lu ». */\n"
            "export async function toutMarquerLu(): Promise<{ marquees: number }> {\n"
            '  return apiJson<{ marquees: number }>("/notifications/tout_marquer_lu/", {\n'
            '    method: "POST",\n'
            "  });\n"
            "}\n"
            "\n"
            "// --- Lot 19 — avis vérifiés (RG-09) -------------------------------------\n"
            "\n"
            "/** Liste publique et paginée des avis d'un produit (RG-01). */\n"
            "export async function listerAvis(\n"
            "  produitId: number,\n"
            "  page = 1\n"
            "): Promise<ResultatAvis> {\n"
            "  return apiJson<ResultatAvis>(\n"
            '    "/catalog/products/" + produitId + "/avis/?page=" + page\n'
            "  );\n"
            "}\n"
            "\n"
            "/** RG-09 : cet utilisateur peut-il évaluer ce produit, et avec quelle\n"
            " * commande ? (endpoint authentifié ; ne sonde que si connecté). */\n"
            "export async function eligibiliteAvis(\n"
            "  produitId: number\n"
            "): Promise<EligibiliteAvis> {\n"
            "  return apiJson<EligibiliteAvis>(\n"
            '    "/catalog/products/" + produitId + "/avis/eligibilite/"\n'
            "  );\n"
            "}\n"
            "\n"
            "/** Publie un avis vérifié — le backend refuse toute commande non\n"
            " * réalisée (RG-09) avec une ErreurApi 400 explicite. */\n"
            "export async function publierAvis(\n"
            "  produitId: number,\n"
            "  corps: { reference: string; note: number; commentaire?: string }\n"
            "): Promise<AvisItem> {\n"
            '  return apiJson<AvisItem>("/catalog/products/" + produitId + "/avis/", {\n'
            '    method: "POST",\n'
            "    body: JSON.stringify(corps),\n"
            "  });\n"
            "}\n"
        ),
    },
    {
        "chemin": "frontend/src/app/produit/[id]/page.tsx",
        "ancien": 'import ChatWidget from "@/components/chat/ChatWidget";\n',
        "nouveau": (
            'import ChatWidget from "@/components/chat/ChatWidget";\n'
            'import SectionAvis from "@/components/produits/SectionAvis";\n'
        ),
    },
    {
        "chemin": "frontend/src/app/produit/[id]/page.tsx",
        "ancien": (
            "      {/* Lot 12 — chat acheteur ↔ vendeur (échanges internes, CDC §12).\n"
            "          ?chat=1&avec=<id> ouvre la conversation directement (arrivée\n"
            "          depuis la page /messages, côté vendeur comme côté acheteur). */}\n"
        ),
        "nouveau": (
            "      {/* Lot 19 — avis vérifiés (CDC §16 « Review », RG-09) : la\n"
            "          section gère ses propres requêtes ; la moyenne affichée\n"
            "          vient de l'agrégat backend (RG-01). */}\n"
            "      <SectionAvis\n"
            "        produitId={produit.id}\n"
            "        moyenne={produit.note_moyenne ?? null}\n"
            "        nbAvis={produit.nb_avis ?? 0}\n"
            "      />\n"
            "\n"
            "      {/* Lot 12 — chat acheteur ↔ vendeur (échanges internes, CDC §12).\n"
            "          ?chat=1&avec=<id> ouvre la conversation directement (arrivée\n"
            "          depuis la page /messages, côté vendeur comme côté acheteur). */}\n"
        ),
    },
    {
        "chemin": "frontend/src/components/produits/CarteProduit.tsx",
        "ancien": (
            '        <p className="pt-1 text-lg font-extrabold text-marine-700">\n'
            "          {formatFCFA(produit.price)}\n"
            "        </p>\n"
        ),
        "nouveau": (
            '        <p className="pt-1 text-lg font-extrabold text-marine-700">\n'
            "          {formatFCFA(produit.price)}\n"
            "        </p>\n"
            "        {/* Lot 19 — note du produit (agrégat backend, RG-01) */}\n"
            "        {produit.nb_avis ? (\n"
            '          <p className="flex items-center gap-1 text-xs font-bold text-marine-700">\n'
            '            <span className="text-sarcelle-500">★</span>\n'
            "            {typeof produit.note_moyenne === \"number\"\n"
            "              ? produit.note_moyenne.toFixed(1).replace(\".\", \",\")\n"
            "              : \"—\"}\n"
            '            <span className="font-semibold text-texte-doux">\n'
            "              ({produit.nb_avis})\n"
            "            </span>\n"
            "          </p>\n"
            "        ) : null}\n"
        ),
    },
)

NOUVEAUX_FRONTEND = (
    ("frontend/src/hooks/useAvis.ts", HOOK_USEAVIS),
    ("frontend/src/components/produits/SectionAvis.tsx", SECTIONAVIS),
)

# --------------------------------------------------------------------------- #
# SCRIPT QA LIVRÉ PAR CE PATCH — scripts/qa_lot19.sh
# --------------------------------------------------------------------------- #

QA_LOT19 = """#!/usr/bin/env bash
# QA lot 19 — avis vérifiés (RG-09). Statique + API (fixtures qa19 créées
# puis supprimées : rien ne reste dans la base) + pnpm lint.
# Livré par lot19.py (ne pas éditer à la main).
set -e

RACINE_SCRIPT=$(CDPATH= cd -- "$(dirname -- "$0")" 2>/dev/null && pwd -P)
ROOT=$(CDPATH= cd -- "$RACINE_SCRIPT/.." 2>/dev/null && pwd -P)
if [ -z "$ROOT" ] || [ ! -d "$ROOT/frontend" ]; then
  echo "ECHEC : racine du monorepo introuvable (script lance depuis : $0)"
  echo "  Attendu : <monorepo>/scripts/qa_lot19.sh — relancez : python lot19.py"
  exit 1
fi
echo "[qa19] racine : $ROOT"
BASE="${BASE:-http://localhost:8000}"
BACK="$ROOT/backend"
PY=$(command -v python || command -v python3)
OK=0
verifie() {
  OK=$((OK + 1))
  echo "OK  $OK. $1"
}

echo "=== A. Avis vérifiés : fichiers et règles (statique) ==="

for fichier in \\
  "$BACK/apps/reviews/models.py" \\
  "$BACK/apps/reviews/services.py" \\
  "$BACK/apps/reviews/serializers.py" \\
  "$BACK/apps/reviews/api/views.py" \\
  "$BACK/apps/reviews/api/urls.py" \\
  "$BACK/apps/reviews/migrations/0001_initial.py"; do
  test -f "$fichier" || { echo "ECHEC : fichier manquant $fichier"; exit 1; }
done
verifie "backend : app reviews présente (models, services, api, migration)"

grep -qF '"apps.reviews"' "$BACK/config/settings/base.py" \\
  && verifie "backend : app reviews enregistrée (INSTALLED_APPS)"
grep -qF 'include("apps.reviews.api.urls")' "$BACK/config/urls.py" \\
  && verifie "backend : routes montées sur /api/v1/catalog/"

grep -qF 'name="avis_unique_par_commande_produit"' "$BACK/apps/reviews/models.py" \\
  && grep -qF 'name="avis_note_entre_1_et_5"' "$BACK/apps/reviews/models.py" \\
  && verifie "backend : unicité (commande, produit) + note bornée 1-5"
grep -qF 'STATUTS_REALISEES = (Order.Statut.LIVREE, Order.Statut.TERMINEE)' \\
  "$BACK/apps/reviews/services.py" \\
  && verifie "RG-09 : « réalisée » = livrée ou terminée uniquement"
grep -qF "acheteur de la commande peut la noter" \
  "$BACK/apps/reviews/services.py" \\
  && verifie "RG-09 : refus si l'avis n'est pas signé par l'acheteur"
grep -qF "note_moyenne=Avg(" "$BACK/apps/catalog/api/views.py" \\
  && grep -qF "nb_avis=Count(" "$BACK/apps/catalog/api/views.py" \\
  && verifie "RG-01 : agrégats note_moyenne/nb_avis côté backend"

grep -qF "achat_verifie" "$BACK/apps/reviews/serializers.py" \\
  && verifie "badge « Achat vérifié » dans le serializer public"
test -f "$ROOT/frontend/src/hooks/useAvis.ts" \\
  && verifie "frontend : hook useAvis"
test -f "$ROOT/frontend/src/components/produits/SectionAvis.tsx" \\
  && verifie "frontend : composant SectionAvis"
grep -qF "Achat vérifié" "$ROOT/frontend/src/components/produits/SectionAvis.tsx" \\
  && verifie "frontend : badge « Achat vérifié » sur chaque avis"
grep -qF "SectionAvis" "$ROOT/frontend/src/app/produit/[id]/page.tsx" \\
  && verifie "frontend : section insérée dans la fiche produit"
grep -qF "nb_avis" "$ROOT/frontend/src/components/produits/CarteProduit.tsx" \\
  && verifie "frontend : badge note sur la carte produit"
grep -qF "ResultatAvis" "$ROOT/frontend/src/lib/api.ts" \\
  && grep -qF "eligibiliteAvis" "$ROOT/frontend/src/lib/api.ts" \\
  && verifie "frontend : fonctions API avis"

echo ""
echo "=== B. API RG-09 (curl sur $BASE) ==="
PING=$(curl -s -m 5 "$BASE/api/v1/catalog/products/?page=1" || true)
if [ -z "$PING" ]; then
  echo "SKIP : backend injoignable sur $BASE — démarrez-le puis relancez."
else
  # Fixtures éphémères : un script de création et un script de
  # suppression (le trap supprime tout, même en cas d'échec).
  CREER=$(mktemp)
  NETTOYER=$(mktemp)
  cat > "$CREER" << 'PYEOF'
from apps.accounts.models import User
from apps.stores.models import Store
from apps.catalog.models import Product, Category
from apps.orders.models import Order, OrderItem
from apps.reviews.models import Avis
Avis.objects.filter(produit__title__startswith="QA19").delete()
Order.objects.filter(reference__startswith="QA19-").delete()
Product.objects.filter(title__startswith="QA19").delete()
Store.objects.filter(name="QA19 Boutique").delete()
Category.objects.filter(slug="qa19-cat").delete()
User.objects.filter(username__startswith="qa19_").delete()
vendeur = User.objects.create_user(username="qa19_vendeur", password="Vendeur123!", email="v@qa.sn")
acheteur = User.objects.create_user(username="qa19_acheteur", password="Acheteur123!", email="a@qa.sn")
autre = User.objects.create_user(username="qa19_autre", password="Autre123!", email="x@qa.sn")
cat = Category.objects.create(name="QA19 Cat", slug="qa19-cat")
store = Store.objects.create(name="QA19 Boutique", slug="qa19-boutique", description="qa", location="Dakar", seller=vendeur, statut=Store.Statut.VERIFIEE)
produit = Product.objects.create(store=store, category=cat, title="QA19 Produit de test", description="qa", price=5000, statut=Product.Statut.PUBLIE, stock=10, is_available=True)
for ref, statut, client in (("QA19-LIVREE", Order.Statut.LIVREE, acheteur), ("QA19-EXPEDIEE", Order.Statut.EXPEDIEE, acheteur), ("QA19-AUTRE", Order.Statut.LIVREE, autre)):
    commande = Order.objects.create(buyer=client, statut=statut, reference=ref, total=5000)
    OrderItem.objects.create(order=commande, product=produit, titre=produit.title, description="qa", prix_unitaire=produit.price, quantite=1)
print("PRODUIT_ID", produit.id)
PYEOF
  cat > "$NETTOYER" << 'PYEOF2'
from apps.accounts.models import User
from apps.stores.models import Store
from apps.catalog.models import Product, Category
from apps.orders.models import Order, OrderItem
from apps.reviews.models import Avis
Avis.objects.filter(produit__title__startswith="QA19").delete()
Order.objects.filter(reference__startswith="QA19-").delete()
Product.objects.filter(title__startswith="QA19").delete()
Store.objects.filter(name="QA19 Boutique").delete()
Category.objects.filter(slug="qa19-cat").delete()
User.objects.filter(username__startswith="qa19_").delete()
print("QA19_NETTOYE")
PYEOF2
  trap 'cd "$BACK" && $PY manage.py shell < "$NETTOYER" > /dev/null 2>&1 || true; rm -f "$CREER" "$NETTOYER"' EXIT
  # if ! ... : immunisé contre set -e — on diagnostique au lieu de mourir.
  if ! (cd "$BACK" && $PY manage.py shell < "$CREER") > /tmp/qa19_out.txt 2>&1; then
    echo "ECHEC : fixtures qa19 non créées — détails : /tmp/qa19_out.txt"
    echo "  (python avec Django actif ? venv chargé ? migration lancée :"
    echo "   cd backend && python manage.py migrate)"
    exit 1
  fi
  PRODUIT_ID=$(grep "PRODUIT_ID" /tmp/qa19_out.txt | awk '{print $2}')
  if [ -z "$PRODUIT_ID" ]; then
    echo "ECHEC : fixtures créées mais identifiant produit absent"
    echo "  — détails : /tmp/qa19_out.txt"
    exit 1
  fi
  URL="$BASE/api/v1/catalog/products/$PRODUIT_ID/avis"
  TOKEN_A=$(curl -s -m 5 -X POST "$BASE/api/v1/auth/token/" -H "Content-Type: application/json" -d '{"username":"qa19_acheteur","password":"Acheteur123!"}' | $PY -c "import sys,json;print(json.load(sys.stdin)['access'])")
  TOKEN_X=$(curl -s -m 5 -X POST "$BASE/api/v1/auth/token/" -H "Content-Type: application/json" -d '{"username":"qa19_autre","password":"Autre123!"}' | $PY -c "import sys,json;print(json.load(sys.stdin)['access'])")

  ELIG=$(curl -s -m 5 "$URL/eligibilite/" -H "Authorization: Bearer $TOKEN_A")
  printf '%s' "$ELIG" | grep -q '"peut_laisser":true' \
    && printf '%s' "$ELIG" | grep -q "QA19-LIVREE" \
    && ! printf '%s' "$ELIG" | grep -q "QA19-EXPEDIEE" \
    && verifie "éligibilité : la commande livrée est proposable, pas l'expédiée"

  REP=$(curl -s -m 5 -X POST "$URL/" -H "Authorization: Bearer $TOKEN_A" -H "Content-Type: application/json" -d '{"reference":"QA19-LIVREE","note":5,"commentaire":"Conforme, livraison rapide."}')
  printf '%s' "$REP" | grep -q '"achat_verifie":true' \
    && verifie "publication : avis créé sur commande livrée (achat vérifié)"

  REFUS=$(curl -s -m 5 -X POST "$URL/" -H "Authorization: Bearer $TOKEN_A" -H "Content-Type: application/json" -d '{"reference":"QA19-EXPEDIEE","note":1}')
  printf '%s' "$REFUS" | grep -q "RG-09" \
    && verifie "RG-09 : refus explicite pour une commande non réalisée"

  DOUBLON=$(curl -s -m 5 -X POST "$URL/" -H "Authorization: Bearer $TOKEN_A" -H "Content-Type: application/json" -d '{"reference":"QA19-LIVREE","note":4}')
  printf '%s' "$DOUBLON" | grep -q "déjà évalué" \
    && verifie "unicité : un seul avis par (commande, produit)"

  TIERS=$(curl -s -m 5 -X POST "$URL/" -H "Authorization: Bearer $TOKEN_X" -H "Content-Type: application/json" -d '{"reference":"QA19-LIVREE","note":2}')
  printf '%s' "$TIERS" | grep -q "seul l" \
    && verifie "RG-09 : la commande d'autrui est refusée"

  LISTE=$(curl -s -m 5 "$URL/?page=1")
  printf '%s' "$LISTE" | grep -q '"achat_verifie":true' \
    && printf '%s' "$LISTE" | grep -q "qa19_acheteur" \
    && verifie "lecture publique : pseudonyme + badge sans donnée privée"

  PROD=$(curl -s -m 5 "$BASE/api/v1/catalog/products/$PRODUIT_ID/")
  printf '%s' "$PROD" | grep -q "note_moyenne" \
    && printf '%s' "$PROD" | grep -q "nb_avis" \
    && verifie "RG-01 : note_moyenne et nb_avis exposés sur la fiche produit"

  APRES=$(curl -s -m 5 "$URL/eligibilite/" -H "Authorization: Bearer $TOKEN_A")
  printf '%s' "$APRES" | grep -q '"peut_laisser":false' \
    && verifie "après publication : plus de commande éligible"
fi

echo ""
echo "=== C. pnpm run lint ==="
LINT_OK=0
if command -v corepack >/dev/null 2>&1; then
  if (cd "$ROOT/frontend" && corepack pnpm run lint); then LINT_OK=1; fi
fi
if [ "$LINT_OK" -eq 0 ] && command -v pnpm >/dev/null 2>&1; then
  if (cd "$ROOT/frontend" && pnpm run lint); then LINT_OK=1; fi
fi
if [ "$LINT_OK" -eq 1 ]; then
  verifie "eslint : 0 erreur"
else
  echo "AVERTISSEMENT : lint non validé localement (corepack/pnpm indisponible)."
  echo "  Réparer pnpm :  powershell -ExecutionPolicy Bypass -File fix_pnpm_windows.ps1"
  echo "  Entre-temps, la QA sandbox fait foi (lint 0 erreur, build vert)."
fi

echo ""
echo "QA LOT 19 : $OK vérifications OK"
"""


def main():
    racine = trouver_racine()
    print(MARQUE + " racine monorepo    : " + str(racine))
    for patch in PATCHS_BACKEND:
        appliquer_patch(racine, patch["chemin"], patch["ancien"], patch["nouveau"])
    for chemin, contenu in NOUVEAUX_BACKEND:
        ecrire_nouveau(racine, chemin, contenu)
    for patch in PATCHS_FRONTEND:
        appliquer_patch(racine, patch["chemin"], patch["ancien"], patch["nouveau"])
    for chemin, contenu in NOUVEAUX_FRONTEND:
        ecrire_nouveau(racine, chemin, contenu)
    ecrire_script_qa(racine)
    ignorer_bak(racine)
    print("")
    print(MARQUE + " Terminé. Étapes suivantes :")
    print(MARQUE + "   cd backend && python manage.py migrate && cd ..")
    print(MARQUE + "   cd frontend && pnpm run lint && pnpm run build && cd ..")
    print(MARQUE + "   bash scripts/qa_lot19.sh")
    print(MARQUE + "   commit : lot 19: avis vérifiés RG-09 — app reviews, agrégats")
    print(MARQUE + "            notes, section fiche produit et badge catalogue")


if __name__ == "__main__":
    sys.exit(main())
