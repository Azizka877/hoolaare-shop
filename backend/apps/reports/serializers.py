# -*- coding: utf-8 -*-
"""Sérialiseurs des signalements — dépôt, historique, file admin."""

from rest_framework import serializers

from apps.catalog.models import Product
from apps.stores.models import Store

from .models import Signalement


class SignalementSerializer(serializers.ModelSerializer):
    """Historique d'un utilisateur + réponse de création (S-5 : chaque
    queryset est filtré sur request.user côté vue, jamais ici)."""

    cible = serializers.SerializerMethodField()
    cible_libelle = serializers.SerializerMethodField()

    class Meta:
        model = Signalement
        fields = (
            "id",
            "cible",
            "cible_libelle",
            "motif",
            "details",
            "statut",
            "decision_motif",
            "date_decision",
            "created_at",
        )
        read_only_fields = fields

    def get_cible(self, obj):
        if obj.produit_id:
            return Signalement.Cible.PRODUIT
        if obj.boutique_id:
            return Signalement.Cible.BOUTIQUE
        return Signalement.Cible.AVIS

    def get_cible_libelle(self, obj):
        objet = obj.objet_vise()
        if objet is None:
            return "Contenu supprimé"
        if isinstance(objet, Product):
            return objet.title
        if isinstance(objet, Store):
            return objet.name
        return f"Avis ({objet.note}/5)"


class SignalementAdminSerializer(SignalementSerializer):
    """File de modération (RG-10) : ajoute l'auteur du signalement et
    un résumé de la cible pour décider sans quitter la liste."""

    signaleur = serializers.SerializerMethodField()
    cible_resume = serializers.SerializerMethodField()

    class Meta(SignalementSerializer.Meta):
        fields = SignalementSerializer.Meta.fields + (
            "signaleur",
            "cible_resume",
        )

    def get_signaleur(self, obj):
        return obj.signaleur.username

    def get_cible_resume(self, obj):
        objet = obj.objet_vise()
        if objet is None:
            return None
        if isinstance(objet, Product):
            return {
                "titre": objet.title,
                "prix": str(objet.price),
                "statut": objet.statut,
                "boutique": objet.store.name,
            }
        if isinstance(objet, Store):
            return {
                "nom": objet.name,
                "statut": objet.statut,
                "vendeur": objet.seller.username,
            }
        return {
            "note": objet.note,
            "commentaire": objet.commentaire[:140],
            "produit": objet.produit.title,
            "acheteur": objet.acheteur.username,
        }


class SignalementCreationSerializer(serializers.Serializer):
    """Écriture : une cible + un motif + des détails libres (nettoyés)."""

    cible = serializers.ChoiceField(choices=Signalement.Cible.choices)
    cible_id = serializers.IntegerField(min_value=1)
    motif = serializers.ChoiceField(choices=Signalement.Motif.choices)
    details = serializers.CharField(
        max_length=2000, required=False, allow_blank=True, default=""
    )


class SignalementDecisionSerializer(serializers.Serializer):
    """Écriture admin : action + motif obligatoire (RG-10)."""

    action = serializers.ChoiceField(choices=("traiter", "rejeter"))
    decision_motif = serializers.CharField(max_length=1000)