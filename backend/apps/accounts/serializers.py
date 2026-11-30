from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import User
from .services import creer_utilisateur


class InscriptionSerializer(serializers.Serializer):
    """Inscription acheteur/vendeur (CDC §8 : téléphone/email + mot de passe)."""

    username = serializers.CharField(max_length=150)
    email = serializers.EmailField(required=False, allow_blank=True, default="")
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
    role = serializers.ChoiceField(
        choices=[("acheteur", "Acheteur"), ("vendeur", "Vendeur")],
        default="acheteur",
    )
    password = serializers.CharField(write_only=True, min_length=8)

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("Ce nom d'utilisateur est déjà pris.")
        return value

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        return creer_utilisateur(**validated_data)


class UtilisateurSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "email", "phone", "role", "is_phone_verified", "date_joined")
        read_only_fields = fields
