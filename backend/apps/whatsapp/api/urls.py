"""Routage API whatsapp (monté sous /api/v1/whatsapp/)."""

from django.urls import path

from . import views

urlpatterns = [
    path(
        "webhook/",
        views.WebhookWhatsAppView.as_view(),
        name="webhook-whatsapp",
    ),
]
