from django.urls import path

from . import views

urlpatterns = [
    path("categories/", views.CategorieListView.as_view(), name="categories"),
    # Lot 20 — localisations du filtre catalogue (CDC §6)
    path("localisations/", views.LocalisationsView.as_view(), name="catalogue-localisations"),
    path("products/", views.ProduitListCreateView.as_view(), name="produits"),
    path("products/mine/", views.MesProduitsView.as_view(), name="mes-produits"),
    path("products/<int:pk>/", views.ProduitDetailView.as_view(), name="produit-detail"),
    # Fonctionnalité n°6 — produits similaires (levier panier)
    path(
        "products/<int:pk>/similaires/",
        views.ProduitsSimilairesView.as_view(),
        name="produits-similaires",
    ),
    path("products/<int:pk>/media/", views.ProduitMediaCreateView.as_view(), name="produit-media"),
    # Variantes (Niveau 2, item 2) — gestion par le vendeur propriétaire
    path(
        "products/<int:pk>/variantes/",
        views.VariantesProduitView.as_view(),
        name="produit-variantes",
    ),
    path(
        "variantes/<int:pk>/",
        views.VarianteDetailView.as_view(),
        name="variante-detail",
    ),
]
