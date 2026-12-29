# -*- coding: utf-8 -*-
"""Routage API des signalements (monté sous /api/v1/reports/)."""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.CreerSignalementView.as_view(), name="creer-signalement"),
    path("mes/", views.MesSignalementsView.as_view(), name="mes-signalements"),
    path("file/", views.FileModerationView.as_view(), name="file-signalements"),
    path(
        "<int:signalement_id>/decision/",
        views.DecisionSignalementView.as_view(),
        name="decision-signalement",
    ),
]