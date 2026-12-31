from django.urls import path

from . import views

urlpatterns = [
    path("panier/", views.PanierView.as_view(), name="panier"),
    # Transporteurs (3.5) : zones tarifaires + relais (lecture publique)
    path("zones/", views.ZonesLivraisonView.as_view(), name="zones-livraison"),
    path(
        "panier/articles/",
        views.ArticlesPanierView.as_view(),
        name="panier-articles",
    ),
    path(
        "panier/articles/<int:pk>/",
        views.ArticlePanierDetailView.as_view(),
        name="panier-article-detail",
    ),
    path(
        "commandes/",
        views.CommandeListCreateView.as_view(),
        name="commandes",
    ),
    path(
        "commandes/<int:pk>/",
        views.CommandeDetailView.as_view(),
        name="commande-detail",
    ),
    path(
        "commandes/reference/<str:reference>/",
        views.CommandeParReferenceView.as_view(),
        name="commande-par-reference",
    ),
    path(
        "commandes/reference/<str:reference>/facture/",
        views.FactureCommandeView.as_view(),
        name="commande-facture",
    ),
]
