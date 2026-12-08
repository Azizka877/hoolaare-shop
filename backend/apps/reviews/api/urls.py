from django.urls import path

from . import views

urlpatterns = [
    path(
        "products/<int:produit_id>/avis/",
        views.AvisListCreateView.as_view(),
        name="avis-liste-publication",
    ),
    path(
        "products/<int:produit_id>/avis/eligibilite/",
        views.AvisEligibiliteView.as_view(),
        name="avis-eligibilite",
    ),
]
