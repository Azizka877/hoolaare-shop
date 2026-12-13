from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from apps.accounts.models import SellerProfile, User
from apps.accounts.services import decision_verification  # Lot 34


@admin.register(User)
class HoolaareUserAdmin(UserAdmin):
    list_display = (
        "username", "email", "phone", "role", "is_phone_verified", "is_staff",
    )
    list_filter = ("role", "is_phone_verified", "is_staff")
    search_fields = ("username", "email", "phone")
    fieldsets = UserAdmin.fieldsets + (
        ("Hoolaare", {
            "fields": ("role", "phone", "is_phone_verified", "otp_code", "otp_expires_at"),
        }),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Hoolaare", {"fields": ("role", "phone")}),
    )


@admin.register(SellerProfile)
class SellerProfileAdmin(admin.ModelAdmin):
    list_display = (
        "user", "id_type", "statut_demande", "is_identity_verified", "is_store_checked",
        "created_at",
    )
    list_filter = ("is_identity_verified", "is_store_checked")
    search_fields = ("user__username", "id_type")

    # --- Lot 34 : décisions rapides sur les demandes de vérification ----------
    actions = ["valider_identite", "valider_boutique", "rejeter_demandes"]

    @admin.action(description="Valider l'identité du vendeur (badge niveau 2)")
    def valider_identite(self, request, queryset):
        for profil in queryset:
            decision_verification(profil, "valider_identite")
        self.message_user(request, "Identités validées — badge niveau 2 attribué.")

    @admin.action(description="Marquer la boutique contrôlée (badge niveau 3)")
    def valider_boutique(self, request, queryset):
        for profil in queryset:
            decision_verification(profil, "valider_boutique")
        self.message_user(
            request, "Boutiques contrôlées — statut « vérifiée » appliqué si créée."
        )

    @admin.action(description="Rejeter la demande (motif par défaut)")
    def rejeter_demandes(self, request, queryset):
        for profil in queryset:
            decision_verification(
                profil, "rejeter", "Pièce non conforme — redéposez une demande."
            )
        self.message_user(request, "Demandes rejetées (motif par défaut).")


# --- Lot 31 : adresses (CDC §6) ---
from .models import Adresse

admin.site.register(Adresse)
