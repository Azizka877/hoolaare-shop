# -*- coding: utf-8 -*-
"""Sérialiseurs avis — lecture publique, écriture RG-09."""

from rest_framework import serializers

from .models import Avis


class AvisSerializer(serializers.ModelSerializer):
    """Lecture publique — « Achat vérifié » (RG-09) : chaque avis est
    adossé à une commande réalisée ; on n'expose PAS la référence de
    commande ni l'e-mail de l'acheteur (vie privée)."""

    achat_verifie = serializers.SerializerMethodField()
    acheteur = serializers.SerializerMethodField()

    class Meta:
        model = Avis
        fields = (
            "id", "note", "commentaire", "acheteur", "achat_verifie", "created_at",
        )
        read_only_fields = fields

    def get_acheteur(self, obj):
        return obj.acheteur.username

    def get_achat_verifie(self, obj):
        return True


class AvisCreateSerializer(serializers.Serializer):
    """Écriture : référence de commande réalisée + note 1-5 + commentaire."""

    reference = serializers.CharField(max_length=30)
    note = serializers.IntegerField(min_value=1, max_value=5)
    commentaire = serializers.CharField(
        max_length=2000, required=False, allow_blank=True, default=""
    )
