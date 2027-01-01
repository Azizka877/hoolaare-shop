"""Admin Django de la gamification — consultation et réglage rapide.

La console « vivante » reste l'API /admin/gamification/ (front) ;
l'admin Django sert au diagnostic (ledger, parrainages, réglage).
"""

from django.contrib import admin

from .models import MouvementPoints, PalierFidelite, Parrainage, RegleGamification


@admin.register(RegleGamification)
class RegleGamificationAdmin(admin.ModelAdmin):
    list_display = ("is_active", "points_par_1000_fcfa", "valeur_point_fcfa", "updated_at")
    fieldsets = (
        (None, {"fields": ("is_active", "points_par_1000_fcfa", "valeur_point_fcfa")}),
        ("Parrainage", {"fields": ("points_parrainage_parrain", "points_parrainage_filleul")}),
        ("Badges & régularité", {"fields": ("seuil_reponse_minutes", "nb_achats_mois_regulier", "points_regulier_mois")}),
    )


@admin.register(PalierFidelite)
class PalierFideliteAdmin(admin.ModelAdmin):
    list_display = ("nb_achats", "points_bonus", "is_active", "updated_at")
    list_editable = ("points_bonus", "is_active")


@admin.register(MouvementPoints)
class MouvementPointsAdmin(admin.ModelAdmin):
    list_display = ("user", "type", "points", "commande", "created_at")
    list_filter = ("type",)
    search_fields = ("user__username", "note")
    readonly_fields = ("user", "type", "points", "commande", "note", "created_at")

    def has_add_permission(self, request):
        # Le ledger n'est écrit QUE par les services (RG-01/06) —
        # aucune saisie manuelle depuis l'admin Django.
        return False


@admin.register(Parrainage)
class ParrainageAdmin(admin.ModelAdmin):
    list_display = ("parrain", "filleul", "statut", "points_filleul", "points_parrain", "recompense_le")
    list_filter = ("statut",)
    search_fields = ("parrain__username", "filleul__username")
    readonly_fields = ("statut", "points_filleul", "points_parrain", "recompense_le")
