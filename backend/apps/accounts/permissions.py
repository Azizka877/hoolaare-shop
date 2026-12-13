from rest_framework.permissions import BasePermission


class EstVendeur(BasePermission):
    """Autorise uniquement les utilisateurs au rôle « vendeur »."""

    message = "Réservé aux vendeurs."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == "vendeur"
        )


# --- Lot 34 : administration de la plateforme --------------------------------

class EstAdministrateur(BasePermission):
    """Staff Django OU compte au rôle « admin » (traitement des vérifications)."""

    message = "Réservé aux administrateurs de la plateforme."

    def has_permission(self, request, view):
        utilisateur = request.user
        return bool(
            utilisateur
            and utilisateur.is_authenticated
            and (utilisateur.is_staff or utilisateur.role == "admin")
        )
