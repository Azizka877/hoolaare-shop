"""Routage API de l'app notifications (monté sous /api/v1/notifications/)."""

from django.urls import path

from . import views

urlpatterns = [
    path(
        "tout_marquer_lu/",
        views.ToutMarquerLuView.as_view(),
        name="notifications-tout-marquer-lu",
    ),
    path("<int:pk>/", views.NotificationDetailView.as_view(), name="notifications-detail"),
    path("", views.NotificationListView.as_view(), name="notifications-liste"),
]
