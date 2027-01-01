"""Modèles de la gamification — feuille de route 3.7.

« Gamification des vendeurs et acheteurs » : encourager l'activité.

Côté ACHETEURS :
  - points de fidélité / cashback en points : chaque commande TERMINÉE
    (reversement confirmé — cf. apps.shipments) rapporte des points sur
    les LIGNES produits remisées, jamais sur les frais de livraison
    (cohérence avec la commission 4.1 : la livraison n'est pas du CA) ;
  - récompenses après plusieurs achats : PalierFidelite (bonus au
    N-ième achat terminé) ;
  - récompenses des clients réguliers : bonus quand le N-ième achat
    TERMINÉ du mois civil est atteint (réglable, 0 = désactivé) ;
  - parrainage « code ami » : CodeParrainage + Parrainage — la
    première commande terminée du filleul récompense les deux comptes.

Côté VENDEURS : les badges sont CALCULÉS à la demande (services.py), pas
stockés — « Réponse rapide » (délai moyen du chat), « ventes » avec
paliers évolutifs (10 / 50 / 100 livraisons confirmées), « Top vendeur
du mois » (plus de livraisons le mois civil précédent) et la mise en
valeur des trois niveaux de vérification (commissions.services).

RG-06 : tout mouvement de points est idempotent — UniqueConstraint
conditionnelle sur (type, commande, utilisateur) : rejouer un
reversement ne crédite jamais deux fois (le hook répartit les gains à
des types distincts, donc une même commande ne peut produire qu'UN
mouvement par type et par utilisateur).
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.core.models import TimeStampedModel


class RegleGamification(TimeStampedModel):
    """Réglage GLOBAL du programme de fidélité (ligne unique pk=1).

    Créée paresseusement avec ses valeurs par défaut au premier accès
    (services.regle_active) : aucun seed requis, l'admin l'ajuste
    ensuite depuis la console. 0 désactive le bonus mensuel « client
    régulier » ; `is_active` coupe TOUT le programme (aucun point
    attribué, aucune récompense — les soldes déjà gagnés restent).
    """

    is_active = models.BooleanField("Programme actif", default=True)
    # 1 point par tranche de 1 000 FCFA × points_par_1000 (défaut 10 =>
    # ≈ 1 % du montant lignes en points, cashback « sous forme de points »).
    points_par_1000_fcfa = models.PositiveIntegerField(
        "Points par 1 000 FCFA (lignes produits)", default=10
    )
    valeur_point_fcfa = models.PositiveIntegerField(
        "Valeur indicative d'un point (FCFA)", default=10,
        help_text="Affichage front — prépare l'échange points → remise.",
    )
    points_parrainage_parrain = models.PositiveIntegerField(
        "Points du parrain (première commande du filleul)", default=200
    )
    points_parrainage_filleul = models.PositiveIntegerField(
        "Points du filleul (première commande)", default=100
    )
    seuil_reponse_minutes = models.PositiveIntegerField(
        "Badge « Réponse rapide » : délai max (minutes)", default=120
    )
    nb_achats_mois_regulier = models.PositiveIntegerField(
        "Client régulier : achats terminés dans le mois (0 = désactivé)",
        default=3,
    )
    points_regulier_mois = models.PositiveIntegerField(
        "Bonus client régulier (points)", default=150
    )

    class Meta:
        verbose_name = "Règle de gamification"
        verbose_name_plural = "Règle de gamification (réglage global)"

    def __str__(self):
        return (
            f"Gamification — {self.points_par_1000_fcfa} pts / 1 000 FCFA"
            f" (actif : {self.is_active})"
        )

    def clean(self):
        erreurs = {}
        if self.points_par_1000_fcfa == 0:
            erreurs["points_par_1000_fcfa"] = (
                "Le taux de gain ne peut pas être nul — désactivez plutôt "
                "le programme (is_active)."
            )
        if self.nb_achats_mois_regulier == 0 and self.points_regulier_mois > 0:
            erreurs["points_regulier_mois"] = (
                "Un bonus mensuel est défini mais le seuil d'achats du mois "
                "est à 0 — relevez le seuil ou annulez le bonus."
            )
        if erreurs:
            raise ValidationError(erreurs)

    def save(self, *args, **kwargs):
        # Ligne unique : pk forcé à 1 quel que soit le chemin d'appel.
        self.pk = 1
        self.full_clean(exclude=None)
        return super().save(*args, **kwargs)


class PalierFidelite(TimeStampedModel):
    """Bonus de fidélité au N-ième achat TERMINÉ (feuille de route :
    « récompenses après plusieurs achats »).

    Le palier se déclenche quand le compte de mouvements « achat » de
    l'acheteur ATTEINT exactement `nb_achats` (ledger, RG-06 : une
    commande reclassée ensuite ne modifie pas les bonus déjà gagnés).
    """

    nb_achats = models.PositiveIntegerField(
        "N-ième achat déclencheur", unique=True
    )
    points_bonus = models.PositiveIntegerField("Bonus (points)")
    is_active = models.BooleanField("Actif", default=True)

    class Meta:
        verbose_name = "Palier de fidélité"
        verbose_name_plural = "Paliers de fidélité"
        ordering = ["nb_achats"]

    def __str__(self):
        return f"{self.nb_achats}ᵉ achat → {self.points_bonus} pts"


class MouvementPoints(TimeStampedModel):
    """Une écriture du ledger de points d'un utilisateur (jamais
    modifiée ni annulée — l'historique reste la trace exacte, RG-03)."""

    class Type(models.TextChoices):
        ACHAT = "achat", "Points d'achat (commande terminée)"
        PALIER = "palier", "Bonus de palier (fidélité)"
        REGULIER = "regulier_mois", "Bonus client régulier du mois"
        PARRAINAGE_FILLEUL = "parrainage_filleul", "Parrainage (filleul)"
        PARRAINAGE_PARRAIN = "parrainage_parrain", "Parrainage (parrain)"

    # Types qui se déclenchent PAR COMMANDE (idempotence RG-06).
    TYPES_PAR_COMMANDE = (
        Type.ACHAT,
        Type.PALIER,
        Type.REGULIER,
        Type.PARRAINAGE_FILLEUL,
        Type.PARRAINAGE_PARRAIN,
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="points_mouvements",
        verbose_name="Utilisateur crédité",
    )
    type = models.CharField("Type", max_length=30, choices=Type.choices)
    points = models.PositiveIntegerField("Points")
    commande = models.ForeignKey(
        "orders.Order",
        on_delete=models.SET_NULL,
        related_name="points_mouvements",
        verbose_name="Commande à l'origine",
        null=True,
        blank=True,
    )
    note = models.CharField("Note", max_length=200, blank=True, default="")

    class Meta:
        verbose_name = "Mouvement de points"
        verbose_name_plural = "Mouvements de points"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "-created_at"]),
            models.Index(fields=["user", "type"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(points__gt=0),
                name="points_mouvement_positif",
            ),
            # RG-06 : idempotence des gains liés à une commande — rejouer
            # le reversement ne crédite jamais deux fois le même type.
            models.UniqueConstraint(
                fields=("user", "type", "commande"),
                condition=models.Q(commande__isnull=False),
                name="mouvement_unique_par_commande",
            ),
        ]

    def __str__(self):
        return f"{self.points} pts — {self.get_type_display()} ({self.user.username})"


class CodeParrainage(TimeStampedModel):
    """Le « code ami » d'un utilisateur (feuille de route : « système de
    parrainage avec code ami »).

    Modèle SÉPARÉ de accounts.User : aucune migration du socle
    authentification, le code est créé paresseusement au premier accès
    (services.code_ami) — un utilisateur qui n'a jamais partagé son code
    n'en a tout simplement pas encore.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="code_parrainage",
        verbose_name="Utilisateur",
    )
    code = models.CharField("Code ami", max_length=20, unique=True, db_index=True)

    class Meta:
        verbose_name = "Code de parrainage"
        verbose_name_plural = "Codes de parrainage"

    def __str__(self):
        return f"{self.code} → {self.user.username}"


class Parrainage(TimeStampedModel):
    """Le lien parrain → filleul, déclenché quand le filleul saisit un
    code ami. La récompense (points des deux comptes) est versée à la
    PREMIÈRE commande terminée du filleul (un parrainage ne rapporte pas
    à l'inscription : un faux compte ne coûte rien à la plateforme).
    """

    class Statut(models.TextChoices):
        LIE = "lie", "Lié — en attente du premier achat"
        RECOMPENSE = "recompense", "Récompensé — première commande terminée"

    parrain = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="parrainages_offerts",
        verbose_name="Parrain",
    )
    filleul = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="parrainage_recu",
        verbose_name="Filleul",
    )
    statut = models.CharField(
        "Statut", max_length=20, choices=Statut.choices, default=Statut.LIE
    )
    points_filleul = models.PositiveIntegerField("Points filleul", default=0)
    points_parrain = models.PositiveIntegerField("Points parrain", default=0)
    recompense_le = models.DateTimeField("Récompensé le", null=True, blank=True)

    class Meta:
        verbose_name = "Parrainage"
        verbose_name_plural = "Parrainages"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.parrain.username} → {self.filleul.username} ({self.get_statut_display()})"

    def clean(self):
        if self.parrain_id and self.parrain_id == self.filleul_id:
            raise ValidationError(
                {"filleul": "Un utilisateur ne peut pas se parrainer lui-même."}
            )

    def save(self, *args, **kwargs):
        self.full_clean(exclude=None)
        return super().save(*args, **kwargs)
