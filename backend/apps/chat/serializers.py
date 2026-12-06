from rest_framework import serializers

from .models import Message


class MessageSerializer(serializers.ModelSerializer):
    """Lecture d'un message — noms affichables inclus (aucun calcul front)."""

    produit_titre = serializers.CharField(source="produit.title", read_only=True)
    sender_nom = serializers.CharField(source="sender.username", read_only=True)
    receiver_nom = serializers.CharField(source="receiver.username", read_only=True)

    class Meta:
        model = Message
        fields = (
            "id",
            "produit",
            "produit_titre",
            "sender",
            "sender_nom",
            "receiver",
            "receiver_nom",
            "content",
            "audio",
            "duree",
            "is_read",
            "est_modifie",
            "created_at",
        )


class MessageEnvoiSerializer(serializers.Serializer):
    """Envoi : texte (JSON) OU vocal (multipart fichier_audio + duree).

    Le receiver n'existe PAS ici (C-2 : dérivé serveur). Le contenu ne
    passe pas par ce serializer côté stockage — le service applique
    nettoyer_texte et la validation binaire du vocal.
    """

    produit = serializers.IntegerField(min_value=1)
    content = serializers.CharField(required=False, allow_blank=True, max_length=4000)
    fichier_audio = serializers.FileField(required=False, allow_null=True)
    duree = serializers.IntegerField(
        required=False, allow_null=True, min_value=1, max_value=300
    )


class MessageCorrectionSerializer(serializers.Serializer):
    """Correction d'un message texte (PATCH) — l'expéditeur seul (C-5)."""

    content = serializers.CharField(max_length=4000)
