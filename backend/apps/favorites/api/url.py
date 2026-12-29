from django.urls import path

from . import views

urlpatterns = [
    path("products/", views.FavoriListBasculeView.as_view(), name="favoris-produits"),
    path("stores/", views.AbonnementListBasculeView.as_view(), name="favoris-boutiques"),
    path("resume/", views.ResumeFavorisView.as_view(), name="favoris-resume"),
]