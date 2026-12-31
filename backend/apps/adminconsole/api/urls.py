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
]
