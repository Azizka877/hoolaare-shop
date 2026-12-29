from django.contrib import admin

from .models import Abonnement, Favori


@admin.register(Favori)
class FavoriAdmin(admin.ModelAdmin):
    list_display = ("utilisateur", "produit", "created_at")
    search_fields = ("utilisateur__username", "produit__title")
    list_filter = ("created_at",)


@admin.register(Abonnement)
class AbonnementAdmin(admin.ModelAdmin):
    list_display = ("utilisateur", "boutique", "created_at")
    search_fields = ("utilisateur__username", "boutique__name")
    list_filter = ("created_at",)