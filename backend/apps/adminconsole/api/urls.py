"""Routage API de la console admin (monté sous /api/v1/admin/)."""

from django.urls import path

from . import views

urlpatterns = [
    path(
        "overview/",
        views.VueEnsembleAdminView.as_view(),
        name="admin-overview",
    ),
    # Transporteurs (3.5) : zones tarifaires + relais (admin)
    path("zones/", views.ZonesAdminView.as_view(), name="admin-zones"),
    path(
        "zones/<int:zone_id>/points/",
        views.PointsRetraitAdminView.as_view(),
        name="admin-zone-points",
    ),
    path(
        "zones/<int:zone_id>/desactiver/",
        views.DesactiverZoneAdminView.as_view(),
        name="admin-zone-desactiver",
    ),
    # Commissions (4.1) : règles de tarification + revenus plateforme
    path(
        "commissions/revenus/",
        views.RevenusAdminView.as_view(),
        name="admin-commissions-revenus",
    ),
    path(
        "commissions/",
        views.CommissionsAdminView.as_view(),
        name="admin-commissions",
    ),
    path(
        "commissions/<int:regle_id>/etat/",
        views.CommissionEtatAdminView.as_view(),
        name="admin-commission-etat",
    ),
    # Gamification (3.7) : réglage fidélité + paliers + top vendeurs
    path(
        "gamification/regle/",
        views.RegleGamificationAdminView.as_view(),
        name="admin-gamification-regle",
    ),
    path(
        "gamification/paliers/",
        views.PaliersAdminView.as_view(),
        name="admin-gamification-paliers",
    ),
    path(
        "gamification/paliers/<int:palier_id>/etat/",
        views.PalierEtatAdminView.as_view(),
        name="admin-gamification-palier-etat",
    ),
    path(
        "gamification/top-vendeurs/",
        views.TopVendeursAdminView.as_view(),
        name="admin-gamification-top-vendeurs",
    ),
    # Console enrichie (4.2) : statistiques globales + suivi des boutiques.
    path(
        "statistiques/",
        views.StatistiquesAdminView.as_view(),
        name="admin-statistiques",
    ),
    path(
        "boutiques/",
        views.BoutiquesAdminView.as_view(),
        name="admin-boutiques",
    ),
    path(
        "boutiques/<int:boutique_id>/statut/",
        views.StatutBoutiqueAdminView.as_view(),
        name="admin-boutique-statut",
    ),
]
