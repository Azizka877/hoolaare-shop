# -*- coding: utf-8 -*-
"""App barga — négociation de prix (feuille de route Niveau 3.1).

« Le bargna est le trésor culturel qu'aucun concurrent international
n'a. » L'acheteur fait une offre, le vendeur accepte / refuse /
contre-offre, et une fois d'accord le prix négocié est verrouillé 24 h
pour cet acheteur, sur ce produit (une seule utilisation).

  B-1  une offre est toujours INFÉRIEURE au prix affiché (sinon elle
       n'a pas de sens : il suffit d'acheter) ;
  B-2  une seule chaîne d'offre EN ATTENTE par (acheteur, produit) —
       le bouton ne fait pas de spam ;
  B-3  une offre en attente expire après 48 h, une offre acceptée
       après 24 h (le verrou) — expiration PARESSEUSE, vérifiée à la
       lecture et à la commande, jamais par tâche planifiée ;
  B-4  le prix négocié s'applique UNIQUEMENT à cet acheteur, pour CE
       produit, et une SEULE fois (consommée à la commande, revalidée
       sous verrou — même discipline que le stock, RG-01/RG-06) ;
  B-5  la contre-offre du vendeur crée une NOUVELLE offre dans la
       chaîne (traçabilité complète : chaque proposition est conservée).
"""

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


class Offre(TimeStampedModel):
    """Une proposition de prix entre un acheteur et le vendeur d'une
    fiche. Une contre-offre est une nouvelle ligne liée par `reponse_a`.
    """

    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente de réponse"
        ACCEPTEE = "acceptee", "Acceptée — prix verrouillé 24 h"
        REFUSEE = "refusee", "Refusée"
        DEPASSEE = "depassee", "Dépassée par une contre-offre"
        EXPIREE = "expiree", "Expirée"
        UTILISEE = "utilisee", "Utilisée — commande passée"

    class Provenance(models.TextChoices):
        ACHETEUR = "acheteur", "Proposée par l'acheteur"
        VENDEUR = "vendeur", "Contre-offre du vendeur"

    produit = models.ForeignKey(
        "catalog.Product",
        on_delete=models.PROTECT,
        related_name="offres",
        verbose_name="Produit négocié",
    )
    variante = models.ForeignKey(
        "catalog.ProductVariante",
        on_delete=models.PROTECT,
        related_name="offres",
        null=True,
        blank=True,
        verbose_name="Déclinaison visée",
    )
    acheteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="offres_emises",
        verbose_name="Acheteur",
    )
    vendeur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="offres_recues",
        verbose_name="Vendeur",
    )
    montant = models.DecimalField("Montant offert (FCFA)", max_digits=12, decimal_places=2)
    statut = models.CharField(
        "Statut", max_length=12, choices=Statut.choices, default=Statut.EN_ATTENTE
    )
    provenance = models.CharField(
        "Proposée par",
        max_length=8,
        choices=Provenance.choices,
        default=Provenance.ACHETEUR,
    )
    # Chaîne de négociation : la contre-offre pointe vers l'offre qu'elle
    # remplace (B-5) — l'historique complet reste lisible.
    reponse_a = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="contre_offres",
        verbose_name="Répond à",
    )
    expire_le = models.DateTimeField(
        "Expire le",
        help_text="48 h pour une offre en attente, 24 h pour un prix verrouillé.",
    )

    class Meta:
        verbose_name = "Offre (barga)"
        verbose_name_plural = "Offres (barga)"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(montant__gt=0), name="offre_montant_positif"
            ),
            # B-2 : une seule offre EN ATTENTE par (acheteur, produit).
            models.UniqueConstraint(
                fields=("acheteur", "produit"),
                condition=models.Q(statut="en_attente"),
                name="offre_en_attente_unique",
            ),
        ]

    def __str__(self):
        return (
            f"{self.produit.title} — {self.montant} FCFA "
            f"({self.acheteur.username} → {self.vendeur.username}, {self.statut})"
        )
