"""Sérialiseurs de l'app shipments.

Rien n'entre sans validation : le code de remise est borné par une
regex ^\\d{6}$ (anti-XSS par construction — rien qu'un chiffre ne
passe). Les sorties n'exposent JAMAIS l'empreinte OTP ni le code : le
code n'est renvoyé qu'une fois, dans la réponse de (re)génération.
"""

from django.utils import timezone
from rest_framework import serializers

from apps.orders.models import Order

from .models import EvenementSuivi, Livraison, Reversement


class CommandeAExpedierSerializer(serializers.ModelSerializer):
    """Commande payée du vendeur, prête à être expédiée.

    L'adresse et le téléphone sont transmis au vendeur PORTEUR DE LA
    LIVRAISON uniquement (il en a besoin pour livrer — CDC §5.1/§8) ;
    le queryset de la vue ne renvoie QUE les commandes de ses boutiques.
    Les lignes sont les instantanés RG-01 (ce qui a été vendu).
    """

    lignes = serializers.SerializerMethodField()
    statut_affiche = serializers.CharField(
        source="get_statut_display", read_only=True
    )

    class Meta:
        model = Order
        fields = (
            "reference",
            "statut_affiche",
            "total",
            "adresse",
            "telephone",
            "note",
            "created_at",
            "lignes",
        )
        read_only_fields = fields

    def get_lignes(self, commande):
        return [
            {
                "titre": ligne.titre,
                "quantite": ligne.quantite,
                "prix_unitaire": ligne.prix_unitaire,
            }
            for ligne in commande.lignes.all()
        ]


class EvenementSuiviSerializer(serializers.ModelSerializer):
    type_affiche = serializers.CharField(source="get_type_display", read_only=True)
    acteur = serializers.SerializerMethodField()

    class Meta:
        model = EvenementSuivi
        fields = ("type", "type_affiche", "acteur", "preuve", "created_at")
        read_only_fields = fields

    def get_acteur(self, evenement):
        return evenement.acteur.username if evenement.acteur else None


class ReversementSerializer(serializers.ModelSerializer):
    """Vue vendeur / admin d'un reversement (feuille de route 4.1) :
    le vendeur voit le brut produits, la commission plateforme et son
    net — séparation claire des revenus. Le détail par ligne est
    sérialisé tel quel (liste JSON sérialisable, figée à la création)."""

    statut_affiche = serializers.CharField(
        source="get_statut_display", read_only=True
    )
    commission_appliquee = serializers.BooleanField(read_only=True)

    class Meta:
        model = Reversement
        fields = (
            "reference",
            "montant",
            "montant_brut",
            "commission_montant",
            "montant_net",
            "commission_appliquee",
            "commission_detail",
            "devise",
            "prestataire",
            "mode",
            "statut",
            "statut_affiche",
            "created_at",
        )
        read_only_fields = fields


class LivraisonSerializer(serializers.ModelSerializer):
    """Sortie commune acheteur / vendeur.

    L'OTP n'est JAMAIS exposé ici : seulement son état (aucun code en
    cours / émis / vérifié), son émission et son expiration — l'acheteur
    récupère le code via la route de (re)génération, affiché une seule
    fois. La fenêtre d'inspection est rendue avec son reste (secondes)
    pour un affichage de compte à rebours honnête côté front.
    """

    statut_affiche = serializers.CharField(
        source="get_statut_display", read_only=True
    )
    statut_reversement_affiche = serializers.CharField(
        source="get_statut_reversement_display", read_only=True
    )
    commande_reference = serializers.CharField(
        source="commande.reference", read_only=True
    )
    commande_statut = serializers.CharField(
        source="commande.statut", read_only=True
    )
    vendeur = serializers.CharField(source="vendeur.username", read_only=True)
    otp_statut = serializers.SerializerMethodField()
    fenetre_restante_secondes = serializers.SerializerMethodField()
    evenements = EvenementSuiviSerializer(many=True, read_only=True)
    reversement = ReversementSerializer(read_only=True)

    class Meta:
        model = Livraison
        fields = (
            "reference",
            "commande_reference",
            "commande_statut",
            "mode",
            "nom_transporteur",
            "vendeur",
            "statut",
            "statut_affiche",
            "otp_statut",
            "otp_emis_le",
            "otp_expire_le",
            "otp_verrouille_le",
            "fenetre_heures",
            "fenetre_expire_le",
            "fenetre_restante_secondes",
            "inspection_confirmee_le",
            "statut_reversement",
            "statut_reversement_affiche",
            "evenements",
            "reversement",
            "created_at",
        )
        read_only_fields = fields

    def get_otp_statut(self, livraison):
        if livraison.statut == Livraison.Statut.LIVREE:
            return Livraison.StatutOtp.VERIFIE
        if livraison.otp_en_cours:
            return Livraison.StatutOtp.EMIS
        return Livraison.StatutOtp.AUCUN

    def get_fenetre_restante_secondes(self, livraison):
        if livraison.fenetre_expire_le is None or livraison.statut != Livraison.Statut.LIVREE:
            return None
        reste = livraison.fenetre_expire_le - timezone.now()
        return max(0, int(reste.total_seconds()))


class TransitionLivraisonSerializer(serializers.Serializer):
    """Entrée du POST <ref>/transition/ — cible bornée aux statuts du
    CDC §11 ; « livrée » est refusée ici (elle exige l'OTP, RG-07)."""

    statut = serializers.ChoiceField(
        choices=(
            "en_transit",
            "arrivee",
            "presentee",
            "echec",
            "refusee",
            "retour_expediteur",
        )
    )


class VerifierOtpSerializer(serializers.Serializer):
    """Entrée du POST <ref>/otp/verifier/ — 6 chiffres, rien d'autre."""

    code = serializers.RegexField(
        r"^\d{6}$",
        min_length=6,
        max_length=6,
        trim_whitespace=False,
        error_messages={
            "invalid": "Le code de remise comporte 6 chiffres.",
            "required": "Indique le code de remise de l'acheteur.",
        },
    )
