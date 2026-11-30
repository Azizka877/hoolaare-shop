from django.contrib import admin

from apps.stores.models import Store


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    list_display = ("name", "seller", "statut", "is_active", "created_at")
    list_filter = ("statut", "is_active")
    search_fields = ("name", "seller__username")
    prepopulated_fields = {"slug": ("name",)}
