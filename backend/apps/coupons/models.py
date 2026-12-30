# -*- coding: utf-8 -*-
"""App coupons — codes de réduction boutique (feuille de route Niveau 2).

« Coupons & ventes flash » : modèle Coupon (code, %, plafond, expiration,
par boutique ou global) + compteur d'utilisations.

C-1  le code est unique en base, en MAJUSCULES (le vendeur tape
     « Promo10 », l'acheteur « promo10 » — même code) ;
C-2  la remise est un POURCENTAGE (1 à 90) avec plafond optionnel en
     FCFA — jamais de remise qui tombe à 0 ou négative ;
C-3  l'expiration est TOUJOURS fixée (jamais de code fantôme qui
     traîne) ; le revalidation à la commande refuse l'expiré ;
C-4  les limites (globale et par utilisateur) sont vérifiées à
     l'APPLICATION, sous verrou — un rejeu de commande ne consomme
     jamais deux fois une utilisation (RG-06) ;
C-5  la remise est écrite DANS les lignes de commande (prix unitaire
     réduit au prorata) : total = somme des lignes reste l'invariant du
     projet — l'escrow (paiement, reversements, analytics) ne change
     pas d'un iota (RG-01/03/08).

Un coupon sans boutique (null) est GLOBAL : il s'applique à tout le
panier, au prorata de toutes les lignes. Seul un admin peut le créer.
"""

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel
from apps.stores.models import Store


class Coupon(TimeStampedModel):
    """Un code de réduction émis par une boutique (ou la plateforme)."""

    boutique = models.ForeignKey(
        Store,
        on_delete=models.PROTECT,
        related_name="coupons",
        verbose_name="Boutique émettrice",
        null=True,
        blank=True,
        help_text="Vide = code global de la plateforme (créé par un admin).",
    )
    code = models.CharField(
        "Code",
        max_length=30,
        unique=True,
        db_index=True,
        help_text="En majuscules, sans espaces (ex : PROMO10).",
    )
    remise_percent = models.PositiveSmallIntegerField(
        "Remise (%)",
        help_text="Pourcentage appliqué au sous-total concerné, 1 à 90.",
    )
    plafond_fcfa = models.DecimalField(
        "Plafond de remise (FCFA)",
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Remise maximale par commande — vide = sans plafond.",
    )
    expire_le = models.DateTimeField(
        "Expire le",
        help_text="La commande refuse le code après cette date (C-3).",
    )
    limite_globale = models.PositiveIntegerField(
        "Limite totale d'utilisations",
        null=True,
        blank=True,
        help_text="Vide = illimité.",
    )
    limite_par_utilisateur = models.PositiveSmallIntegerField(
        "Limite par utilisateur",
        default=1,
        help_text="Nombre de fois où UN compte peut consommer ce code.",
    )
    nb_utilisations = models.PositiveIntegerField(
        "Utilisations consommées", default=0, editable=False
    )
    is_active = models.BooleanField("Actif", default=True)

    class Meta:
        verbose_name = "Coupon"
        verbose_name_plural = "Coupons"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(remise_percent__gte=1)
                & models.Q(remise_percent__lte=90),
                name="coupon_remise_entre_1_et_90",
            ),
        ]

    def __str__(self):
        cible = self.boutique.name if self.boutique else "Plateforme"
        return f"{self.code} −{self.remise_percent} % ({cible})"

    def save(self, *args, **kwargs):
        # C-1 : majuscules + suppression de TOUT espace (intérieur
        # compris) — « promo 10 » et « PROMO10 » sont le même code.
        self.code = "".join((self.code or "").split()).upper()
        super().save(*args, **kwargs)


class UtilisationCoupon(TimeStampedModel):
    """Trace d'un coupon consommé — audit et limites (C-4).

    Une ligne par (coupon, commande) : le rejeu de la MÊME commande ne
    consomme rien, le compteur global n'est incrémenté qu'une fois.
    """

    coupon = models.ForeignKey(
        Coupon,
        on_delete=models.PROTECT,
        related_name="utilisations",
        verbose_name="Coupon",
    )
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="coupons_utilises",
        verbose_name="Utilisateur",
    )
    commande = models.OneToOneField(
        "orders.Order",
        on_delete=models.PROTECT,
        related_name="utilisation_coupon",
        verbose_name="Commande",
    )

    class Meta:
        verbose_name = "Utilisation de coupon"
        verbose_name_plural = "Utilisations de coupons"
        constraints = [
            # C-4 : un même compte ne peut pas consommer deux fois le
            # même coupon pour la même commande (idempotence RG-06).
            models.UniqueConstraint(
                fields=("coupon", "utilisateur", "commande"),
                name="utilisation_coupon_unique_par_commande",
            ),
        ]

    def __str__(self):
        return f"{self.coupon.code} × {self.utilisateur.username}"
