"""Admin Django de l'app disputes — supervision (CDC §9).

Les journaux (EvenementLitige, EvenementRemboursement) sont en LECTURE
SEULE — ils sont la trace d'audit RG-06/RG-10 : personne ne doit pouvoir
les retoucher, pas même l'administrateur Django. Les décisions se
prennent via l'API dédiée (RG-10 : trace tranche_par) ; l'admin Django
sert à CONSULTER les dossiers, pièces et montants.
"""

from django.contrib import admin

from .models import (
    EvenementLitige,
    EvenementRemboursement,
    Litige,
    PieceJointe,
    Remboursement,
)


@admin.register(Litige)
class LitigeAdmin(admin.ModelAdmin):
    """Dossiers de litige : lecture et filtrage ; aucune création manuelle
    (les litiges naissent de l'API), aucune suppression (traçabilité)."""

    list_display = (
        "reference",
        "commande",
        "motif",
        "statut",
        "issue",
        "ouvert_par",
        "vendeur",
        "tranche_par",
        "created_at",
    )
    list_filter = ("statut", "motif", "issue", "created_at")
    search_fields = ("reference", "commande__reference", "ouvert_par__username", "vendeur__username")
    readonly_fields = (
        "reference",
        "commande",
        "ouvert_par",
        "vendeur",
        "motif",
        "description",
        "statut",
        "issue",
        "decision",
        "tranche_par",
        "tranche_le",
        "delai_reponse_heures",
        "created_at",
        "updated_at",
    )
    ordering = ("-created_at",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PieceJointe)
class PieceJointeAdmin(admin.ModelAdmin):
    """Preuves déposées : consultation seule (lecture seule intégrale)."""

    list_display = (
        "nom_original",
        "litige",
        "depot_role",
        "depot_par",
        "media_type",
        "taille_octets",
        "created_at",
    )
    list_filter = ("media_type", "depot_role")
    search_fields = ("nom_original", "litige__reference", "depot_par__username")
    readonly_fields = (
        "litige",
        "depot_par",
        "depot_role",
        "fichier",
        "nom_original",
        "media_type",
        "taille_octets",
        "legende",
        "empreinte",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(EvenementLitige)
class EvenementLitigeAdmin(admin.ModelAdmin):
    """Journal du litige — LECTURE SEULE stricte (RG-06, RG-10)."""

    list_display = ("litige", "type", "acteur", "empreinte", "created_at")
    list_filter = ("type",)
    search_fields = ("litige__reference", "acteur__username", "empreinte")
    readonly_fields = ("litige", "type", "acteur", "empreinte", "detail", "created_at", "updated_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Remboursement)
class RemboursementAdmin(admin.ModelAdmin):
    """Remboursements (CDC §12 : Refund) — supervision seule."""

    list_display = (
        "reference",
        "litige",
        "montant",
        "devise",
        "mode",
        "statut",
        "paiement_reference",
        "created_at",
    )
    list_filter = ("statut", "mode")
    search_fields = ("reference", "litige__reference", "paiement_reference")
    readonly_fields = (
        "reference",
        "litige",
        "montant",
        "devise",
        "paiement_reference",
        "prestataire",
        "mode",
        "statut",
        "statut_prestataire",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(EvenementRemboursement)
class EvenementRemboursementAdmin(admin.ModelAdmin):
    """Journal du remboursement — LECTURE SEULE stricte (RG-06)."""

    list_display = ("remboursement", "type", "empreinte", "created_at")
    list_filter = ("type",)
    search_fields = ("remboursement__reference", "empreinte")
    readonly_fields = ("remboursement", "type", "empreinte", "detail", "created_at", "updated_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
