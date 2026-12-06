from django.contrib import admin

from .models import Message


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    """Supervision des échanges internes (CDC §14 : traçabilité)."""

    list_display = ("id", "produit", "sender", "receiver", "apercu", "is_read", "created_at")
    list_filter = ("is_read", "est_modifie", "created_at")
    search_fields = ("content", "sender__username", "receiver__username", "produit__title")
    date_hierarchy = "created_at"
    readonly_fields = ("created_at", "updated_at")

    @admin.display(description="Aperçu")
    def apercu(self, obj):
        return "vocal" if obj.audio else (obj.content[:60] or "—")
