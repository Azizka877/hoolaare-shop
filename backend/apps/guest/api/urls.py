"""Routage API guest — monté sous /api/v1/guest/ (feuille de route 3.3).

GV-2 : les deux routes du flux d'achat sont publiques MAIS écrêtées par
le throttle « otp » (5/min par IP, settings base) et le cooldown 60 s
par numéro du service — un attaquant ne peut ni spammer des SMS ni
tester des codes en série. La troisième route exige la session émise
par le code vérifié.
"""

from django.urls import path

from . import views

urlpatterns = [
    path("achat/demander-code/", views.DemanderCodeAchatView.as_view(), name="guest-demander-code"),
    path("achat/verifier-code/", views.FinaliserAchatView.as_view(), name="guest-finaliser"),
    path("mot-de-passe/", views.DefinirMotDePasseView.as_view(), name="guest-mot-de-passe"),
]
