# -*- coding: utf-8 -*-
"""Lot 19 — avis vérifiés (CDC §16 « Review », RG-09)."""

from django.conf import settings
from django.db import models

from apps.catalog.models import Product
from apps.core.models import TimeStampedModel
from apps.orders.models import Order


class Avis(TimeStampedModel):
    """Avis d'un acheteur sur un produit, rattaché à une commande réalisée.

    RG-09 : « Un avis ne peut être publié que par un acheteur ayant une
    commande effectivement réalisée. » L'avis porte donc TOUJOURS la
    trace de la commande qui le justifie (achat vérifié) :
      - acheteur == commande.buyer (invariant vérifié au save)
      - commande.statut ∈ {livrée, terminée} (service, à la publication)
      - un seul avis par (commande, produit)
    """

    class Meta:
        verbose_name = "Avis"
        verbose_name_plural = "Avis"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=("commande", "produit"),
                name="avis_unique_par_commande_produit",
            ),
            models.CheckConstraint(
                condition=models.Q(note__gte=1) & models.Q(note__lte=5),
                name="avis_note_entre_1_et_5",
            ),
        ]

    commande = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        related_name="avis",
        verbose_name="Commande réalisée (RG-09)",
    )
    produit = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="avis",
        verbose_name="Produit évalué",
    )
    acheteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="avis",
        verbose_name="Acheteur",
    )
    note = models.PositiveSmallIntegerField("Note (1 à 5)")
    commentaire = models.TextField("Commentaire", blank=True, default="")

    def __str__(self):
        return f"{self.produit.title} — {self.note}/5 ({self.acheteur.username})"

    def save(self, *args, **kwargs):
        # Invariant RG-09 : l'avis est toujours celui de l'acheteur de la
        # commande qui le justifie — jamais un tiers.
        if (
            self.acheteur_id
            and self.commande_id
            and self.acheteur_id != self.commande.buyer_id
        ):
            raise ValueError(
                "RG-09 : l'avis doit être signé par l'acheteur de la commande."
            )
        super().save(*args, **kwargs)
