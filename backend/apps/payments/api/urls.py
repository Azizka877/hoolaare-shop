from django.urls import path

from . import views

app_name = "payments"

urlpatterns = [
    path("initier/", views.PaiementInitierView.as_view(), name="initier"),
    path("ipn/", views.PaiementIPNView.as_view(), name="ipn"),
    path(
        "<int:pk>/simulation/",
        views.PaiementSimulationView.as_view(),
        name="simulation",
    ),
    path("<int:pk>/", views.PaiementDetailView.as_view(), name="detail"),
]
