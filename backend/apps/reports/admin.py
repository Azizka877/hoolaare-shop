"""Supervision des signalements (interface admin, RG-10)."""

from django.contrib import admin

from .models import Signalement


@admin.register(Signalement)
class SignalementAdmin(admin.ModelAdmin):
    list_display = ("id", "motif", "statut", "signaleur", "created_at", "decide_par")
    list_filter = ("statut", "motif")
    search_fields = ("details", "signaleur__username")
    date_hierarchy = "created_at"
    readonly_fields = ("decide_par", "date_decision", "decision_motif")