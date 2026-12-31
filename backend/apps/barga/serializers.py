# -*- coding: utf-8 -*-
"""Sérialiseurs barga."""

from rest_framework import serializers

from .models import Offre


class OffreSerializer(serializers.ModelSerializer):
    """Une offre, lisible des deux côtés de la négociation."""

    produit_titre = serializers.CharField(source="produit.title", read_only=True)
    produit_prix = serializers.SerializerMethodField()
    variante_nom = serializers.CharField(
        source="variante.nom", read_only=True, default=""
    )
    acheteur_nom = serializers.CharField(source="acheteur.username", read_only=True)
    statut_affiche = serializers.CharField(
        source="get_statut_display", read_only=True
    )
    expire_dans = serializers.SerializerMethodField()

    class Meta:
        model = Offre
        fields = (
            "id",
            "produit",
            "produit_titre",
            "produit_prix",
            "acheteur_nom",
            "variante",
            "variante_nom",
            "montant",
            "statut",
            "statut_affiche",
            "provenance",
            "reponse_a",
            "expire_le",
            "expire_dans",
            "created_at",
        )

    def get_produit_prix(self, offre):
        """Le prix affiché au moment de la lecture (l'écart offre/prix
        est l'information que les deux parties veulent voir)."""
        from apps.catalog.services import prix_effectif

        return str(prix_effectif(offre.produit))

    def get_expire_dans(self, offre):
        """« 23 h restantes » pour un verrou, « 47 h » pour une
        réponse — None si l'offre n'attend plus rien."""
        from django.utils import timezone

        if offre.statut not in (Offre.Statut.EN_ATTENTE, Offre.Statut.ACCEPTEE):
            return None
        heures = (offre.expire_le - timezone.now()).total_seconds() / 3600
        return max(0, round(heures))


class ReponseOffreSerializer(serializers.Serializer):
    """Entrée de réponse : l'action, et le montant pour une
    contre-offre (validé par le service, jamais ici)."""

    action = serializers.ChoiceField(choices=("accepter", "refuser", "contre_offre"))
    montant = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False, allow_null=True
    )
