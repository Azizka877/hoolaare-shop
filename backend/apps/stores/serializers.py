from rest_framework import serializers

from .models import Store


class BoutiqueSerializer(serializers.ModelSerializer):
    vendeur = serializers.CharField(source="seller.username", read_only=True)

    class Meta:
        model = Store
        fields = (
            "id", "name", "slug", "description", "phone", "location",
            "logo", "banner", "statut", "is_active", "vendeur", "created_at",
        )
        read_only_fields = ("id", "slug", "statut", "is_active", "vendeur", "created_at")


class BoutiquePubliqueSerializer(serializers.ModelSerializer):
    """Boutique vue par les VISITEURS (lot 17 — CDC §15 : annuaire,
    profils vendeurs et indicateurs de confiance ; §17 : badges à
    plusieurs niveaux).

    Vie privée : ni téléphone ni e-mail du vendeur. Les indicateurs
    sont calculés côté backend (RG-01) — le front n'en déduit jamais
    un nombre lui-même."""

    vendeur = serializers.CharField(source="seller.username", read_only=True)
    telephone_verifie = serializers.BooleanField(
        source="seller.is_phone_verified", read_only=True
    )
    identite_verifiee = serializers.SerializerMethodField()
    boutique_controlee = serializers.SerializerMethodField()
    nb_produits = serializers.SerializerMethodField()

    class Meta:
        model = Store
        fields = (
            "id", "name", "slug", "description", "location",
            "logo", "banner", "statut", "vendeur", "created_at",
            "telephone_verifie", "identite_verifiee",
            "boutique_controlee", "nb_produits",
        )

    def _profil_vendeur(self, boutique):
        """Le SellerProfile peut ne pas exister encore — jamais 500."""
        return getattr(boutique.seller, "seller_profile", None)

    def get_identite_verifiee(self, boutique) -> bool:
        profil = self._profil_vendeur(boutique)
        return bool(profil and profil.is_identity_verified)

    def get_boutique_controlee(self, boutique) -> bool:
        profil = self._profil_vendeur(boutique)
        return bool(profil and profil.is_store_checked)

    def get_nb_produits(self, boutique) -> int:
        """Annonces visibles du catalogue public (catalog.Product.
        Statut.PUBLIE + disponibles)."""
        return boutique.products.filter(
            statut="publie", is_available=True
        ).count()
