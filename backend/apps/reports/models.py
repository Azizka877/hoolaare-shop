# -*- coding: utf-8 -*-
"""App reports — signalements de contenus (CDC §4, §6, §9, RG-10).

Fonctionnalité n°2 de la feuille de route : signaler un produit, une
boutique ou un avis ; la file est traitée par les administrateurs
(CDC §9 : « gestion des boutiques, catégories, annonces, signalements
et contenus interdits »). Quatre règles :

  S-1  UN SEUL signalement ACTIF par (utilisateur, cible) : un rejeu,
       un double-clic ou deux onglets ne créent jamais de doublon
       (philosophie RG-06) — une fois la décision rendue, le contenu
       peut être signalé à nouveau s'il reste problématique ;
  S-2  pas d'auto-signalement : on ne signale pas son propre produit,
       sa propre boutique ni son propre avis ;
  S-3  la cible est UNE et UNE SEULE (produit XOR boutique XOR avis),
       garantie par contrainte en base — pas de signalement flou ;
  S-4  RG-10 : la décision (traiter / rejeter) exige un rôle autorisé,
       est MOTIVÉE et reste tracée (décide_par + date, immuables) ;
  S-5  vie privée (CDC §14) : les signalements sont personnels — la
       file de modération ne montre un signalement qu'aux admins et
       l'historique qu'à son auteur ; suppression du compte = ses
       signalements partent avec lui (minimisation des données).
"""

from django.conf import settings
from django.db import models

from apps.catalog.models import Product
from apps.core.models import TimeStampedModel
from apps.reviews.models import Avis
from apps.stores.models import Store


class Signalement(TimeStampedModel):
    """Signalement d'un contenu par un utilisateur connecté (CDC §9)."""

    class Meta:
        verbose_name = "Signalement"
        verbose_name_plural = "Signalements"
        ordering = ["-created_at"]
        constraints = [
            # S-3 : exactement UNE cible renseignée.
            models.CheckConstraint(
                condition=(
                    models.Q(
                        produit__isnull=False, boutique__isnull=True, avis__isnull=True
                    )
                    | models.Q(
                        produit__isnull=True, boutique__isnull=False, avis__isnull=True
                    )
                    | models.Q(
                        produit__isnull=True, boutique__isnull=True, avis__isnull=False
                    )
                ),
                name="signalement_cible_unique",
            ),
            # S-1 : un signalement EN ATTENTE par (utilisateur, cible).
            models.UniqueConstraint(
                fields=("signaleur", "produit"),
                condition=models.Q(statut="en_attente"),
                name="signalement_actif_unique_produit",
            ),
            models.UniqueConstraint(
                fields=("signaleur", "boutique"),
                condition=models.Q(statut="en_attente"),
                name="signalement_actif_unique_boutique",
            ),
            models.UniqueConstraint(
                fields=("signaleur", "avis"),
                condition=models.Q(statut="en_attente"),
                name="signalement_actif_unique_avis",
            ),
        ]

    class Cible(models.TextChoices):
        PRODUIT = "produit", "Produit"
        BOUTIQUE = "boutique", "Boutique"
        AVIS = "avis", "Avis"

    class Motif(models.TextChoices):
        ARNAQUE = "arnaque", "Arnaque / prix trompeur"
        NON_CONFORME = "non_conforme", "Description non conforme"
        CONTENU_INTERDIT = "contenu_interdit", "Contenu interdit (CDC §9)"
        CONTREFACON = "contrefacon", "Contrefaçon suspectée"
        SPAM = "spam", "Spam / publicité hors sujet"
        AUTRE = "autre", "Autre"

    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente"
        TRAITE = "traite", "Traité"
        REJETE = "rejete", "Rejeté"

    signaleur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,  # S-5 : les signalements suivent le compte
        related_name="signalements_emis",
        verbose_name="Auteur du signalement",
    )
    produit = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="signalements",
        verbose_name="Produit visé",
        blank=True,
        null=True,
    )
    boutique = models.ForeignKey(
        Store,
        on_delete=models.CASCADE,
        related_name="signalements",
        verbose_name="Boutique visée",
        blank=True,
        null=True,
    )
    avis = models.ForeignKey(
        Avis,
        on_delete=models.CASCADE,
        related_name="signalements",
        verbose_name="Avis visé",
        blank=True,
        null=True,
    )
    motif = models.CharField("Motif", max_length=30, choices=Motif.choices)
    details = models.TextField("Détails libres", blank=True, default="")
    statut = models.CharField(
        "Statut",
        max_length=12,
        choices=Statut.choices,
        default=Statut.EN_ATTENTE,
        db_index=True,
    )
    # S-4 / RG-10 : décision motivée, tracée et immuable.
    decision_motif = models.TextField("Motif de la décision", blank=True, default="")
    decide_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="signalements_decides",
        verbose_name="Décidé par",
        blank=True,
        null=True,
    )
    date_decision = models.DateTimeField("Date de décision", blank=True, null=True)

    def __str__(self):
        objet = self.objet_vise()
        cible = type(objet).__name__ if objet is not None else "cible supprimée"
        return (
            f"#{self.pk} {self.get_motif_display()} — {cible} "
            f"({self.get_statut_display()})"
        )

    def objet_vise(self):
        """Le contenu visé (Product, Store ou Avis) — None si supprimé."""
        if self.produit_id:
            return self.produit
        if self.boutique_id:
            return self.boutique
        if self.avis_id:
            return self.avis
        return None