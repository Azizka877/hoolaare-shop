from django.contrib import admin

from .models import Coupon, UtilisationCoupon


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "boutique",
        "remise_percent",
        "plafond_fcfa",
        "expire_le",
        "nb_utilisations",
        "is_active",
    )
    list_filter = ("is_active", "boutique")
    search_fields = ("code", "boutique__name")


@admin.register(UtilisationCoupon)
class UtilisationCouponAdmin(admin.ModelAdmin):
    list_display = ("coupon", "utilisateur", "commande", "created_at")
    search_fields = ("coupon__code", "utilisateur__username")
