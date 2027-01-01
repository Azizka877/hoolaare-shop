"""Routage API gamification (monté sous /api/v1/gamification/).

P-1  /points/ et /parrainage/ — le compte CONNECTÉ seulement ;
     aucun identifiant client accepté (N-1 : rien ne fuit) ;
P-2  /badges/ — badges du vendeur connecté (progression complète) ;
P-3  /boutiques/<slug>/badges/ — PUBLIC : badges mérités d'une
     boutique (vitrine) — seuls les gains sont exposés, jamais les
     délais / classements internes ;
P-4  tout est READ-ONLY ici, sauf le lien de parrainage (saisie du
     code ami), volontaire et une seule fois par compte.
"""

from django.urls import path

from . import views

urlpatterns = [
    path("points/", views.MesPointsView.as_view(), name="mes-points"),
    path("parrainage/", views.MonParrainageView.as_view(), name="mon-parrainage"),
    path("parrainage/lier/", views.LierParrainageView.as_view(), name="lier-parrainage"),
    path("badges/", views.MesBadgesView.as_view(), name="mes-badges"),
    path(
        "boutiques/<str:slug>/badges/",
        views.BadgesBoutiqueView.as_view(),
        name="badges-boutique",
    ),
]
