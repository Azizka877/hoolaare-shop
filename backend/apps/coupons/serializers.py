# -*- coding: utf-8 -*-
"""Sérialiseurs des coupons."""

from django.utils import timezone
from rest_framework import serializers

from apps.core.validation import nettoyer_texte

from .models import Coupon


class CouponSerializer(serializers.ModelSerializer):
    """Un coupon, vu par son émetteur (vendeur ou admin)."""

    boutique_nom = serializers.CharField(
        source="boutique.name", read_only=True, default=None
    )

    class Meta:
        model = Coupon
        fields = (
            "id",
            "code",
            "remise_percent",
            "plafond_fcfa",
            "expire_le",
            "limite_globale",
            "limite_par_utilisateur",
            "nb_utilisations",
            "is_active",
            "boutique",
            "boutique_nom",
            "created_at",
        )
        read_only_fields = (
            "id",
            "nb_utilisations",
            "boutique",
            "created_at",
        )


class CouponCreationSerializer(serializers.Serializer):
    """Entrée de création — la boutique est DÉDUITE du vendeur connecté
    (jamais confiance au client). Un admin peut omettre la boutique :
    le coupon est alors global (plateforme)."""

    code = serializers.CharField(min_length=3, max_length=30)
    remise_percent = serializers.IntegerField(min_value=1, max_value=90)
    plafond_fcfa = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False, allow_null=True
    )
    expire_le = serializers.DateTimeField()
    limite_globale = serializers.IntegerField(
        min_value=1, required=False, allow_null=True
    )
    limite_par_utilisateur = serializers.IntegerField(min_value=1, default=1)
    boutique = serializers.IntegerField(
        required=False, allow_null=True
    )  # ignoré pour un vendeur ; admin + vide = global

    def validate_code(self, valeur):
        propre = nettoyer_texte(valeur, longueur_max=30).strip().upper()
        sans_espaces = "".join(propre.split())
        if len(sans_espaces) < 3:
            raise serializers.ValidationError(
                "Le code doit faire au moins 3 caractères."
            )
        return sans_espaces

    def validate_expire_le(self, valeur):
        if valeur <= timezone.now():
            raise serializers.ValidationError(
                "La date d'expiration doit être dans le futur."
            )
        return valeur


class VerificationCouponSerializer(serializers.Serializer):
    code = serializers.CharField(min_length=3, max_length=30)
