"""Supervision des livraisons et reversements dans l'admin (CDC §9, §10).

Les journaux (EvenementSuivi, EvenementReversement) sont en LECTURE
SEULE : une trace d'audit ne doit jamais être modifiable depuis l'admin
(RG-06, §10 — « journal d'audit non modifiable par les rôles ordinaires »).
Le champ otp_hash n'est jamais affiché en clair (il n'est PAS le code).
"""

from django.contrib import admin

from .models import (
    EvenementReversement,
    EvenementSuivi,
    Livraison,
    Reversement,
)


class EvenementSuiviInline(admin.TabularInline):
    model = EvenementSuivi
    extra = 0
    fields = ("type", "acteur", "empreinte", "preuve", "created_at")
    readonly_fields = fields
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Livraison)
class LivraisonAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "commande",
        "vendeur",
        "mode",
        "statut",
        "statut_reversement",
        "fenetre_expire_le",
        "created_at",
    )
    list_filter = ("statut", "statut_reversement", "mode")
    search_fields = ("reference", "commande__reference", "vendeur__username")
    inlines = [EvenementSuiviInline]
    readonly_fields = (
        "commande",
        "vendeur",
        "reference",
        "mode",
        "nom_transporteur",
        "statut",
        "otp_hash",
        "otp_emis_le",
        "otp_expire_le",
        "otp_tentatives",
        "otp_verrouille_le",
        "fenetre_heures",
        "fenetre_expire_le",
        "inspection_confirmee_le",
        "statut_reversement",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        # Une livraison ne naît QUE du flux API (expédition vendeur).
        return False

    def has_delete_permission(self, request, obj=None):
        # Une livraison existe pour toujours (trace d'audit, RG-06).
        return False


class EvenementReversementInline(admin.TabularInline):
    model = EvenementReversement
    extra = 0
    fields = ("type", "empreinte", "detail", "created_at")
    readonly_fields = fields
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Reversement)
class ReversementAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "livraison",
        "montant",
        "devise",
        "prestataire",
        "mode",
        "statut",
        "created_at",
    )
    list_filter = ("statut", "mode", "prestataire")
    search_fields = ("reference", "livraison__reference", "livraison__commande__reference")
    inlines = [EvenementReversementInline]
    readonly_fields = (
        "livraison",
        "reference",
        "montant",
        "devise",
        "prestataire",
        "mode",
        "statut",
        "statut_prestataire",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False
