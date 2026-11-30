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
