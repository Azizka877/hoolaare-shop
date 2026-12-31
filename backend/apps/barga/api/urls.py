# -*- coding: utf-8 -*-
"""Routage API barga (monté sous /api/v1/barga/)."""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.OffresView.as_view(), name="offres"),
    path("recues/", views.OffresRecuesView.as_view(), name="offres-recues"),
    path(
        "<int:offre_id>/repondre/",
        views.RepondreOffreView.as_view(),
        name="repondre-offre",
    ),
]
