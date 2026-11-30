from django.contrib import admin

from apps.catalog.models import Category, Product, ProductMedia


class ProductMediaInline(admin.TabularInline):
    model = ProductMedia
    extra = 1


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "parent", "is_active")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("title", "store", "category", "price", "etat", "statut", "stock")
    list_filter = ("statut", "etat", "category")
    search_fields = ("title", "store__name")
    inlines = [ProductMediaInline]
