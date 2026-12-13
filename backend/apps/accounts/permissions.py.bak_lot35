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
