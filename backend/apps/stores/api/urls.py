from django.urls import path

from . import views

urlpatterns = [
    path("", views.BoutiqueListCreateView.as_view(), name="boutique-liste"),
    path("mine/", views.MaBoutiqueView.as_view(), name="ma-boutique"),
    # Lot 21 — tableau de bord vendeur (CDC §7) : route LITTÉRALE avant
    # le gabarit <slug:slug>/ (même règle que mine/ et annuaire/).
    path(
        "tableau-bord/",
        views.TableauDeBordView.as_view(),
        name="tableau-bord",
    ),
    # Lot 17 — pages publiques (CDC §15) : routes LITTÉRALES avant le
    # gabarit <slug:slug>/ sans quoi « annuaire » serait un slug.
    path("annuaire/", views.BoutiqueAnnuaireView.as_view(), name="boutique-annuaire"),
    path(
        "publiques/<slug:slug>/",
        views.BoutiquePubliqueDetailView.as_view(),
        name="boutique-publique",
    ),
    path("<slug:slug>/", views.BoutiqueDetailView.as_view(), name="boutique-detail"),
]
