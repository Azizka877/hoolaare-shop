"""Routage API de l'app chat (monté sous /api/v1/chat/)."""

from django.urls import path

from . import views

urlpatterns = [
    path("conversations/", views.ConversationsView.as_view(), name="chat-conversations"),
    path("messages/", views.MessagesView.as_view(), name="chat-messages"),
    path("messages/<int:pk>/", views.MessageDetailView.as_view(), name="chat-message-detail"),
]
