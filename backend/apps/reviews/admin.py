"""Supervision des avis (interface admin)."""

from django.contrib import admin

from .models import Avis


@admin.register(Avis)
class AvisAdmin(admin.ModelAdmin):
    list_display = ("id", "produit", "acheteur", "note", "commande", "created_at")
    list_filter = ("note",)
    search_fields = ("produit__title", "acheteur__username", "commande__reference")
    date_hierarchy = "created_at"
