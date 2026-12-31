from django.contrib import admin

from .models import Offre


@admin.register(Offre)
class OffreAdmin(admin.ModelAdmin):
    list_display = (
        "produit",
        "acheteur",
        "vendeur",
        "montant",
        "statut",
        "provenance",
        "expire_le",
    )
    list_filter = ("statut", "provenance")
    search_fields = ("produit__title", "acheteur__username", "vendeur__username")
