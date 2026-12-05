"""Routage API de l'app disputes (monté sous /api/v1/disputes/)."""

from django.urls import path

from . import views

urlpatterns = [
    # Consultation
    path(
        "commande/<str:reference>/",
        views.LitigeDetailView.as_view(),
        name="litige-detail",
    ),
    path("mes-litiges/", views.MesLitigesView.as_view(), name="mes-litiges"),
    path("vendeur/", views.LitigesVendeurView.as_view(), name="litiges-vendeur"),
    path("admin/", views.LitigesAdminView.as_view(), name="litiges-admin"),
    # Actions ACHETEUR
    path(
        "commande/<str:reference>/ouvrir/",
        views.OuvrirLitigeView.as_view(),
        name="litige-ouvrir",
    ),
    # Dépôt de preuves (acheteur ET vendeur)
    path(
        "commande/<str:reference>/pieces/",
        views.DepotPieceView.as_view(),
        name="litige-pieces",
    ),
    # Action VENDEUR
    path(
        "commande/<str:reference>/repondre/",
        views.RepondreLitigeView.as_view(),
        name="litige-repondre",
    ),
    path(
        "commande/<str:reference>/retour-recu/",
        views.RetourRecuLitigeView.as_view(),
        name="litige-retour-recu",
    ),
    # Actions ADMIN (RG-10)
    path(
        "commande/<str:reference>/examen/",
        views.ExamenLitigeView.as_view(),
        name="litige-examen",
    ),
    path(
        "commande/<str:reference>/trancher/",
        views.TrancherLitigeView.as_view(),
        name="litige-trancher",
    ),
]
