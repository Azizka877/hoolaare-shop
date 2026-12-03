"""Supervision des paiements dans l'admin (CDC §9, §10).

Les EvenementPaiement sont en LECTURE SEULE : le journal d'audit d'un
paiement ne doit jamais être modifiable depuis l'admin (RG-06, §10 —
« Journal d'audit non modifiable par les rôles ordinaires »).
"""

from django.contrib import admin

from .models import EvenementPaiement, Paiement


class EvenementPaiementInline(admin.TabularInline):
    model = EvenementPaiement
    extra = 0
    fields = ("type", "empreinte", "detail", "created_at")
    readonly_fields = fields
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Paiement)
class PaiementAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "commande",
        "montant",
        "canal",
        "mode",
        "statut",
        "statut_prestataire",
        "created_at",
    )
    list_filter = ("statut", "canal", "mode", "prestataire")
    search_fields = ("reference", "commande__reference", "acheteur__username",
                     "token_prestataire")
    inlines = [EvenementPaiementInline]
    readonly_fields = (
        "reference",
        "montant",
        "devise",
        "canal",
        "prestataire",
        "mode",
        "statut",
        "statut_prestataire",
        "token_prestataire",
        "url_facture",
        "recu_url",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        # Un paiement ne naît QUE du flux API (source de vérité backend).
        return False


@admin.register(EvenementPaiement)
class EvenementPaiementAdmin(admin.ModelAdmin):
    list_display = ("paiement", "type", "created_at")
    list_filter = ("type",)
    search_fields = ("paiement__reference", "paiement__commande__reference")
    readonly_fields = ("paiement", "type", "empreinte", "detail", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
