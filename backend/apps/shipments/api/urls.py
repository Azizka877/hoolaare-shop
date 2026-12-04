from django.urls import path

from . import views

app_name = "shipments"

urlpatterns = [
    path(
        "commande/<str:reference>/expedier/",
        views.ExpedierView.as_view(),
        name="expedier",
    ),
    path(
        "commande/<str:reference>/transition/",
        views.TransitionView.as_view(),
        name="transition",
    ),
    path(
        "commande/<str:reference>/otp/verifier/",
        views.VerifierOtpView.as_view(),
        name="otp-verifier",
    ),
    path(
        "commande/<str:reference>/otp/regenerer/",
        views.RegenererOtpView.as_view(),
        name="otp-regenerer",
    ),
    path(
        "commande/<str:reference>/inspection/confirmer/",
        views.InspectionConfirmerView.as_view(),
        name="inspection-confirmer",
    ),
    path("vendeur/", views.LivraisonVendeurListView.as_view(), name="vendeur"),
    path(
        "a-expedier/",
        views.AExpedierListView.as_view(),
        name="a-expedier",
    ),
    path(
        "commande/<str:reference>/",
        views.LivraisonDetailView.as_view(),
        name="detail",
    ),
]
