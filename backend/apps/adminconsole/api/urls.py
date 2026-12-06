"""Routage API de la console admin (monté sous /api/v1/admin/)."""

from django.urls import path

from . import views

urlpatterns = [
    path(
        "overview/",
        views.VueEnsembleAdminView.as_view(),
        name="admin-overview",
    ),
]
