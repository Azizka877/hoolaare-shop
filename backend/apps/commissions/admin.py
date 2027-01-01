"""Admin Django des règles de commission (usage superuser)."""

from django.contrib import admin

from .models import Commission


@admin.register(Commission)
class CommissionAdmin(admin.ModelAdmin):
    list_display = (
        "nom",
        "categorie",
        "niveau_vendeur",
        "pourcentage",
        "montant_fixe",
        "plafond",
        "minimum",
        "is_active",
    )
    list_filter = ("is_active", "niveau_vendeur")
    search_fields = ("nom", "note")
    readonly_fields = ("created_at", "updated_at")
