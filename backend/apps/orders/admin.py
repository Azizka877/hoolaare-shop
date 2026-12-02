"""Admin de l'app orders — supervision des paniers et commandes (CDC §9)."""

from django.contrib import admin

from .models import Cart, CartItem, Order, OrderItem


class ArticlePanierInline(admin.TabularInline):
    model = CartItem
    extra = 0


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ("id", "owner", "nb_articles", "created_at")
    search_fields = ("owner__username",)
    inlines = [ArticlePanierInline]

    def nb_articles(self, obj):
        return obj.articles.count()


class LigneCommandeInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("titre", "description", "prix_unitaire", "quantite")

    def has_add_permission(self, request, obj=None):
        return False  # les lignes sont des instantanés RG-01 : jamais éditées


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "buyer",
        "statut",
        "total",
        "created_at",
    )
    list_filter = ("statut",)
    search_fields = ("reference", "buyer__username")
    readonly_fields = ("reference", "buyer", "total", "adresse", "telephone")
    inlines = [LigneCommandeInline]
