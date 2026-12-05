"""Sérialiseurs de l'app disputes — entrées blindées, sorties complètes.

Anti-XSS / anti-injection (CDC §14) : TOUTES les entrées texte passent
par apps.core.validation.nettoyer_texte ; le motif et l'issue sont des
choix fermés ; les pièces jointes sont validées en profondeur (service).
Les sorties ne contiennent RIEN de dangereux : les légendes et textes
sont stockés déjà nettoyés, le front React échappe tout rendu.
"""

from rest_framework import serializers

from apps.core.validation import nettoyer_texte
from apps.orders.models import Order

from .models import (
    EvenementLitige,
    Litige,
    PieceJointe,
    Remboursement,
)
from . import services


class OuvrirLitigeSerializer(serializers.Serializer):
    """POST ouvrir/ — motif (choix fermé CDC §5.3) + description."""

    motif = serializers.ChoiceField(choices=Litige.Motif.values)
    description = serializers.CharField(min_length=5, max_length=5000)

    def validate_description(self, valeur):
        nettoye = nettoyer_texte(valeur, longueur_max=2000)
        if len(nettoye) < services.reglages()["DESCRIPTION_MIN"]:
            raise serializers.ValidationError(
                f"Décris le problème en au moins "
                f"{services.reglages()['DESCRIPTION_MIN']} caractères."
            )
        return nettoye


class ReponseVendeurSerializer(serializers.Serializer):
    """POST repondre/ — texte de réponse du vendeur."""

    texte = serializers.CharField(min_length=5, max_length=5000)

    def validate_texte(self, valeur):
        nettoye = nettoyer_texte(valeur, longueur_max=2000)
        if len(nettoye) < 10:
            raise serializers.ValidationError(
                "Écris une réponse d'au moins 10 caractères."
            )
        return nettoye


class TrancherLitigeSerializer(serializers.Serializer):
    """POST trancher/ — issue (choix fermé) + décision MOTIVÉE (CDC §9)."""

    issue = serializers.ChoiceField(choices=Litige.Issue.values)
    decision = serializers.CharField(min_length=5, max_length=5000)

    def validate_decision(self, valeur):
        nettoye = nettoyer_texte(valeur, longueur_max=2000)
        if len(nettoye) < services.reglages()["DECISION_MIN"]:
            raise serializers.ValidationError(
                "La décision doit être motivée (au moins "
                f"{services.reglages()['DECISION_MIN']} caractères)."
            )
        return nettoye


class PieceJointeSerializer(serializers.Serializer):
    """POST pieces/ — multipart : fichier + légende.

    La validation profonde (extension / taille / signature binaire /
    décodage image) vit dans services._valider_fichier_piece — ici on
    vérifie seulement la présence du fichier.
    """

    fichier = serializers.FileField(required=True, allow_null=False, allow_empty_file=False)
    legende = serializers.CharField(required=False, allow_blank=True, max_length=500)

    def validate_legende(self, valeur):
        return nettoyer_texte(valeur, longueur_max=200)


class EvenementLitigeSerializer(serializers.ModelSerializer):
    acteur = serializers.SerializerMethodField()

    class Meta:
        model = EvenementLitige
        fields = ["type", "acteur", "detail", "created_at"]

    def get_acteur(self, evenement):
        return evenement.acteur.username if evenement.acteur else None


class PieceJointeLectureSerializer(serializers.ModelSerializer):
    depot_par = serializers.SerializerMethodField()

    class Meta:
        model = PieceJointe
        fields = [
            "id",
            "nom_original",
            "fichier",
            "media_type",
            "taille_octets",
            "legende",
            "depot_par",
            "depot_role",
            "created_at",
        ]

    def get_depot_par(self, piece):
        return piece.depot_par.username if piece.depot_par else None


class RemboursementSerializer(serializers.ModelSerializer):
    statut_affiche = serializers.CharField(source="get_statut_display", read_only=True)

    class Meta:
        model = Remboursement
        fields = [
            "reference",
            "montant",
            "devise",
            "prestataire",
            "mode",
            "statut",
            "statut_affiche",
            "created_at",
        ]


class LitigeSerializer(serializers.ModelSerializer):
    """Sortie complète d'un litige — acheteur, vendeur et admin lisent le
    MÊME détail (transparence CDC §3 « Neutralité ») ; aucune information
    sensible au-delà du litige lui-même n'est exposée."""

    motif_affiche = serializers.CharField(source="get_motif_display", read_only=True)
    statut_affiche = serializers.CharField(source="get_statut_display", read_only=True)
    issue_affiche = serializers.SerializerMethodField()
    acheteur = serializers.SerializerMethodField()
    vendeur = serializers.SerializerMethodField()
    commande_reference = serializers.CharField(source="commande.reference", read_only=True)
    commande_statut = serializers.CharField(source="commande.statut", read_only=True)
    commande_statut_affiche = serializers.CharField(
        source="commande.get_statut_display", read_only=True
    )
    commande_total = serializers.DecimalField(
        source="commande.total", max_digits=12, decimal_places=2, read_only=True
    )
    delai_reponse_expire_le = serializers.SerializerMethodField()
    pieces = PieceJointeLectureSerializer(many=True, read_only=True)
    evenements = EvenementLitigeSerializer(many=True, read_only=True)
    remboursement = RemboursementSerializer(read_only=True)

    class Meta:
        model = Litige
        fields = [
            "reference",
            "commande_reference",
            "commande_statut",
            "commande_statut_affiche",
            "commande_total",
            "acheteur",
            "vendeur",
            "motif",
            "motif_affiche",
            "description",
            "statut",
            "statut_affiche",
            "issue",
            "issue_affiche",
            "decision",
            "tranche_le",
            "delai_reponse_heures",
            "delai_reponse_expire_le",
            "pieces",
            "evenements",
            "remboursement",
            "created_at",
        ]

    def get_issue_affiche(self, litige):
        return litige.get_issue_display() if litige.issue else None

    def get_acheteur(self, litige):
        return litige.ouvert_par.username if litige.ouvert_par else None

    def get_vendeur(self, litige):
        return litige.vendeur.username if litige.vendeur else None

    def get_delai_reponse_expire_le(self, litige):
        return services.delai_reponse_expire_le(litige)


class LitigeListeSerializer(serializers.ModelSerializer):
    """Version compacte pour les listes (mes litiges, panneau vendeur,
    centre de résolution admin)."""

    motif_affiche = serializers.CharField(source="get_motif_display", read_only=True)
    statut_affiche = serializers.CharField(source="get_statut_display", read_only=True)
    issue_affiche = serializers.SerializerMethodField()
    commande_reference = serializers.CharField(source="commande.reference", read_only=True)
    commande_total = serializers.DecimalField(
        source="commande.total", max_digits=12, decimal_places=2, read_only=True
    )
    acheteur = serializers.SerializerMethodField()
    vendeur = serializers.SerializerMethodField()

    class Meta:
        model = Litige
        fields = [
            "reference",
            "commande_reference",
            "commande_total",
            "acheteur",
            "vendeur",
            "motif",
            "motif_affiche",
            "statut",
            "statut_affiche",
            "issue",
            "issue_affiche",
            "created_at",
        ]

    def get_acheteur(self, litige):
        return litige.ouvert_par.username if litige.ouvert_par else None

    def get_vendeur(self, litige):
        return litige.vendeur.username if litige.vendeur else None

    def get_issue_affiche(self, litige):
        return litige.get_issue_display() if litige.issue else None
