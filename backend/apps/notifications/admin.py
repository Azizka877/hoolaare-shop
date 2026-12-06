"""Supervision des notifications (interface admin)."""

from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("id", "titre", "user", "type_notification", "lu", "cree_le")
    list_filter = ("type_notification", "lu")
    search_fields = ("titre", "corps", "user__username")
    date_hierarchy = "cree_le"
    readonly_fields = ("cree_le",)
