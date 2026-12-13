from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from apps.accounts.models import SellerProfile, User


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
        "user", "id_type", "is_identity_verified", "is_store_checked", "created_at",
    )
    list_filter = ("is_identity_verified", "is_store_checked")
    search_fields = ("user__username", "id_type")


# --- Lot 31 : adresses (CDC §6) ---
from .models import Adresse

admin.site.register(Adresse)
