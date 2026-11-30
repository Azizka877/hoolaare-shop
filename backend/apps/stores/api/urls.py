from django.urls import path

from . import views

urlpatterns = [
    path("", views.BoutiqueListCreateView.as_view(), name="boutique-liste"),
    path("mine/", views.MaBoutiqueView.as_view(), name="ma-boutique"),
    path("<slug:slug>/", views.BoutiqueDetailView.as_view(), name="boutique-detail"),
]
