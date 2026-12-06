"""Sérialiseurs de l'app notifications — lecture et marquage « lu »."""

from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    """Lecture d'une notification — aucun calcul côté front : titre,
    corps, lien et horodatage sortent tels quels de la base."""

    class Meta:
        model = Notification
        fields = (
            "id",
            "type_notification",
            "titre",
            "corps",
            "url",
            "lu",
            "cree_le",
        )


class NotificationLueSerializer(serializers.Serializer):
    """PATCH /notifications/<id>/ — seul « lu » est modifiable."""

    lu = serializers.BooleanField()
