"""Sérialiseurs de l'app payments.

L'entrée « initier » n'accepte QUE l'identifiant de commande et le canal :
le montant, les lignes et l'acheteur sont relu du backend (RG-01, CDC
§13.1). Le statut renvoyé au front vient des transitions validées côté
serveur — jamais du prestataire tel quel.
"""

from rest_framework import serializers

from apps.accounts.services import trouver_utilisateur  # noqa: F401 (doc)

from .models import EvenementPaiement, Paiement


class InitierPaiementSerializer(serializers.Serializer):
    """Entrée du POST /payments/initier/ — surface minimale, rien d'autre."""

    commande = serializers.IntegerField(min_value=1)
    canal = serializers.ChoiceField(
        choices=Paiement.Canal.choices, default=Paiement.Canal.AUTO
    )


class PaiementSerializer(serializers.ModelSerializer):
    """Sortie GET /payments/<id>/ — ce que le front peut afficher."""

    commande_reference = serializers.CharField(
        source="commande.reference", read_only=True
    )
    statut_affiche = serializers.CharField(source="get_statut_display", read_only=True)
    canal_affiche = serializers.CharField(source="get_canal_display", read_only=True)

    class Meta:
        model = Paiement
        fields = (
            "id",
            "reference",
            "commande",
            "commande_reference",
            "montant",
            "devise",
            "canal",
            "canal_affiche",
            "prestataire",
            "mode",
            "statut",
            "statut_affiche",
            "statut_prestataire",
            "url_facture",
            "recu_url",
            "created_at",
        )
        read_only_fields = fields


class ResultatSimulationSerializer(serializers.Serializer):
    """Entrée du POST /payments/<id>/simulation/ — sandbox uniquement."""

    resultat = serializers.ChoiceField(choices=("succes", "echec"))


class EvenementPaiementSerializer(serializers.ModelSerializer):
    """Journal lisible dans l'admin (jamais exposé au public)."""

    class Meta:
        model = EvenementPaiement
        fields = ("id", "type", "empreinte", "detail", "created_at")
        read_only_fields = fields
