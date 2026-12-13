from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from . import views

urlpatterns = [
    path("register/", views.InscriptionView.as_view(), name="register"),
    path("otp/request/", views.OtpRequestView.as_view(), name="otp-request"),
    path("otp/verify/", views.OtpVerifyView.as_view(), name="otp-verify"),
    # Connexion écrêtée (anti brute force CDC §14) — le refresh reste
    # standard : il est déjà borné par le throttle global « user ».
    path("token/", views.ConnexionView.as_view(), name="token-obtain"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("me/", views.MonProfilView.as_view(), name="me"),
]


# --- Lot 31 : adresses + sécurité du compte (CDC §6) ------------------------
urlpatterns += [
    path("adresses/", views.AdresseListCreateView.as_view(), name="adresses"),
    path("adresses/<int:pk>/", views.AdresseDetailView.as_view(), name="adresse-detail"),
    path(
        "changer-mot-de-passe/",
        views.ChangementMotDePasseView.as_view(),
        name="changer-mot-de-passe",
    ),
    path(
        "supprimer-compte/",
        views.SuppressionCompteView.as_view(),
        name="supprimer-compte",
    ),
]


# --- Lot 34 : vérification plateforme (CDC §14) ------------------------------
urlpatterns += [
    path(
        "verifier-telephone/envoyer/",
        views.EnvoyerCodeTelephoneView.as_view(),
        name="verifier-telephone-envoyer",
    ),
    path(
        "verifier-telephone/verifier/",
        views.VerifierCodeTelephoneView.as_view(),
        name="verifier-telephone-verifier",
    ),
    path("statut-verification/", views.StatutVerificationView.as_view(), name="statut-verification"),
    path("vendeur/verification/", views.DemandeVerificationVendeurView.as_view(), name="vendeur-verification"),
    path(
        "admin/demandes-verification/",
        views.AdminDemandesVerificationView.as_view(),
        name="admin-demandes-verification",
    ),
]
