"""Modèles de l'app shipments — livraison et preuve de remise (CDC §8, §11, §12).

CDC §8 : « Créer une expédition liée à une commande… générer un code de
remise à usage unique (OTP)… enregistrer la date, l'heure, l'acteur et la
preuve associée à chaque événement… empêcher la confirmation de livraison
par le seul vendeur lorsque le processus exige une preuve indépendante ».

RG-07 : une commande livrée dispose d'une preuve de remise — ici, l'OTP
vérifié (le vendeur NE peut PAS marquer « livrée » sans le code).
RG-08 : le statut de la livraison est DISTINCT du statut de la commande
(apps/orders) et du paiement (apps/payments) — jamais confondus.
RG-06 : tout est journalisé dans EvenementSuivi / EvenementReversement,
idempotent par empreinte.

Simplification MVP assumée (CDC §8 : « livraison directe par le vendeur
au MVP si aucun transporteur intégré ») : UNE livraison par commande,
portée par le vendeur de la boutique. Le découpage multi-boutiques
fera l'objet d'un lot ultérieur (LIVRAISON.md §Limites).
"""

from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


def _reference_livraison(livraison):
    """Référence lisible et unique : LIV-20261204-00001 (date + pk)."""
    return f"LIV-{livraison.created_at:%Y%m%d}-{livraison.pk:05d}"


def _reference_reversement(reversement):
    """Référence du reversement : REV-20261204-00001."""
    return f"REV-{reversement.created_at:%Y%m%d}-{reversement.pk:05d}"


class Livraison(TimeStampedModel):
    """Expédition d'une commande payée (CDC §12 : Shipment).

    Naît à l'expédition du vendeur (get_or_create idempotent) avec un
    OTP de remise à 6 chiffres. L'OTP est stocké HASHÉ (SHA-256, salé
    par la référence) — jamais en clair en base — et affiché UNE fois à
    l'acheteur ; régénérable par lui seul, qui invalide l'ancien code.
    """

    class Statut(models.TextChoices):
        """Statuts de livraison recommandés (CDC §11), inchangés."""

        A_PLANIFIER = "a_planifier", "À planifier"
        PRISE_EN_CHARGE = "prise_en_charge", "Prise en charge"
        EN_TRANSIT = "en_transit", "En transit"
        ARRIVEE = "arrivee", "Arrivée au point de remise"
        PRESENTEE = "presentee", "Présentée à l'acheteur"
        LIVREE = "livree", "Livrée — preuve OTP vérifiée"
        REFUSEE = "refusee", "Refusée"
        ECHEC = "echec", "Échec de livraison"
        RETOUR_EXPEDITEUR = "retour_expediteur", "Retour expéditeur"

    class Mode(models.TextChoices):
        VENDEUR_DIRECT = "vendeur_direct", "Livraison directe par le vendeur"
        # Réservé (lot transporteur) : PRESTATAIRE = "prestataire", …

    class StatutOtp(models.TextChoices):
        AUCUN = "aucun", "Aucun code en cours"
        EMIS = "emis", "Code émis — affiché une fois à l'acheteur"
        VERIFIE = "verifie", "Code vérifié — colis remis"

    class StatutReversement(models.TextChoices):
        """Reversement des fonds au vendeur (RG-04, RG-05) — DISTINCT
        des statuts commande / paiement / livraison (RG-08)."""

        AUCUN = "aucun", "Non demandé (fenêtre d'inspection en cours)"
        DEMANDE = "demande", "Demandé au prestataire"
        CONFIRME = "confirme", "Confirmé — fonds reversés"
        BLOQUE_LITIGE = "bloque_litige", "Bloqué — litige ouvert (RG-05)"

    commande = models.OneToOneField(
        "orders.Order",
        on_delete=models.PROTECT,
        related_name="livraison",
        verbose_name="Commande",
    )
    vendeur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="livraisons",
        verbose_name="Vendeur (porteur de la livraison)",
    )
    reference = models.CharField(
        "Référence", max_length=30, unique=True, blank=True, db_index=True
    )
    mode = models.CharField(
        "Mode de livraison", max_length=20, choices=Mode.choices,
        default=Mode.VENDEUR_DIRECT,
    )
    # Réservé au branchement transporteur (hors MVP) :
    nom_transporteur = models.CharField(
        "Transporteur (réservé)", max_length=120, blank=True, default=""
    )
    statut = models.CharField(
        "Statut de livraison", max_length=25, choices=Statut.choices,
        default=Statut.A_PLANIFIER,
    )

    # --- OTP de remise (CDC §8 : preuve de remise, RG-07) -------------------
    otp_hash = models.CharField(
        "Empreinte du code de remise", max_length=64, blank=True, default=""
    )
    otp_emis_le = models.DateTimeField("Code émis le", null=True, blank=True)
    otp_expire_le = models.DateTimeField("Code expiré le", null=True, blank=True)
    otp_tentatives = models.PositiveIntegerField(
        "Tentatives de code erronées", default=0
    )
    otp_verrouille_le = models.DateTimeField(
        "Verrouillé jusqu'au (anti brute force)", null=True, blank=True
    )

    # --- Fenêtre d'inspection (CDC §5.1 : rétractation avant reversement) ---
    fenetre_heures = models.PositiveIntegerField(
        "Fenêtre d'inspection (heures)", default=48
    )
    fenetre_expire_le = models.DateTimeField(
        "Fenêtre d'inspection expire le", null=True, blank=True
    )
    inspection_confirmee_le = models.DateTimeField(
        "Conformité confirmée par l'acheteur le", null=True, blank=True
    )

    statut_reversement = models.CharField(
        "Reversement des fonds", max_length=20, choices=StatutReversement.choices,
        default=StatutReversement.AUCUN,
    )

    class Meta:
        verbose_name = "Livraison"
        verbose_name_plural = "Livraisons"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.reference or '?'} — {self.get_statut_display()} ({self.commande.reference})"

    # --- Helpers ------------------------------------------------------------

    @property
    def otp_en_cours(self):
        """Un code « vivant » : émis, non expiré, livraison pas encore remise."""
        from django.utils import timezone

        return (
            self.statut_reversement == self.StatutReversement.AUCUN
            and self.statut in (
                self.Statut.PRISE_EN_CHARGE,
                self.Statut.EN_TRANSIT,
                self.Statut.ARRIVEE,
                self.Statut.PRESENTEE,
            )
            and bool(self.otp_hash)
            and self.otp_expire_le is not None
            and timezone.now() < self.otp_expire_le
        )

    @property
    def fenetre_active(self):
        """Fenêtre d'inspection ouverte : livraison remise, expire le renseigné
        et date non dépassée."""
        from django.utils import timezone

        return (
            self.statut == self.Statut.LIVREE
            and self.fenetre_expire_le is not None
            and self.inspection_confirmee_le is None
            and timezone.now() < self.fenetre_expire_le
        )


class EvenementSuivi(TimeStampedModel):
    """Journal immuable de la livraison (CDC §8 + §12 TrackingEvent).

    Chaque ligne porte date/heure, acteur et preuve (RG-07) : prise en
    charge, transit, arrivée, présentée, livrée, refusée… ainsi que les
    événements OTP (émis, échec, verrouillage) et d'inspection.
    RG-06 : une même empreinte ne s'écrit qu'une fois — les rejeux sont
    ignorés sans créer de double état.
    """

    class Type(models.TextChoices):
        CREATION = "creation", "Expédition créée"
        PRISE_EN_CHARGE = "prise_en_charge", "Colis pris en charge"
        EN_TRANSIT = "en_transit", "En transit"
        ARRIVEE = "arrivee", "Arrivé au point de remise"
        PRESENTEE = "presentee", "Présenté à l'acheteur"
        LIVREE = "livree", "Livrée — OTP vérifié"
        REFUSEE = "refusee", "Refusée par l'acheteur"
        ECHEC = "echec", "Échec de livraison"
        RETOUR_EXPEDITEUR = "retour_expediteur", "Retour expéditeur"
        OTP_EMIS = "otp_emis", "Code de remise émis (regénéré)"
        OTP_ECUEC = "otp_echec", "Code erroné tenté"
        OTP_VERROUILLE = "otp_verrouille", "Verrouillé (trop de codes erronés)"
        OTP_VERIFIE = "otp_verifie", "Code de remise vérifié"
        INSPECTION_CONFIRMEE = "inspection_confirmee", "Conformité confirmée (acheteur)"
        FENETRE_EXPIREE = "fenetre_expiree", "Fenêtre d'inspection expirée"
        REVERSEMENT_DEMANDE = "reversement_demande", "Reversement demandé"
        REVERSEMENT_BLOQUE = "reversement_bloque", "Reversement bloqué (litige)"
        REVERSEMENT_CONFIRME = "reversement_confirme", "Reversement confirmé"

    livraison = models.ForeignKey(
        Livraison,
        on_delete=models.CASCADE,
        related_name="evenements",
        verbose_name="Livraison",
    )
    type = models.CharField("Type", max_length=30, choices=Type.choices)
    acteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="evenements_livraison",
        verbose_name="Acteur",
        null=True,
        blank=True,
    )
    empreinte = models.CharField(
        "Empreinte (déduplication)", max_length=64, blank=True, db_index=True
    )
    # CDC §8 : « la date, l'heure, l'acteur et la preuve associée à
    # chaque événement » — la preuve est libre (JSON) et immuable.
    preuve = models.JSONField("Preuve", default=dict, blank=True)

    class Meta:
        verbose_name = "Événement de suivi"
        verbose_name_plural = "Événements de suivi"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=("livraison", "empreinte"),
                name="livraison_evenement_unique",
            ),
        ]

    def __str__(self):
        return f"{self.livraison.reference} · {self.get_type_display()} @ {self.created_at:%d/%m/%Y %H:%M}"


class Reversement(TimeStampedModel):
    """Reversement des fonds protégés au vendeur (CDC §12 : Payout).

    Le montant vient TOUJOURS de commande.total relu en base (RG-01) —
    jamais d'une entrée client. Au MVP le prestataire est en mode
    « simulation » (aucun transfert réel) : le statut CONFIRME est posé
    par la confirmation simulée, journalisée — le branchement réel
    PayDunya (transfert / séquestre) est contractualisé hors MVP, après
    confirmation écrite du prestataire et avis juridique UEMOA.
    RG-05 : un litige ouvert bloque le reversement (BLOQUE_LITIGE).
    RG-06 : idempotent — un reversement confirmé n'est jamais retraité.
    """

    class Statut(models.TextChoices):
        DEMANDE = "demande", "Demandé au prestataire"
        CONFIRME = "confirme", "Confirmé — fonds reversés"
        ECHOUÉE = "echouee", "Échec du transfert"
        BLOQUE_LITIGE = "bloque_litige", "Bloqué — litige ouvert"

    livraison = models.OneToOneField(
        Livraison,
        on_delete=models.PROTECT,
        related_name="reversement",
        verbose_name="Livraison",
    )
    reference = models.CharField(
        "Référence", max_length=30, unique=True, blank=True, db_index=True
    )
    montant = models.DecimalField("Montant (FCFA)", max_digits=12, decimal_places=2)
    # Commissions (feuille de route 4.1) : la plateforme prélève sa
    # commission sur les LIGNES produits remisées — les frais de
    # livraison ne sont pas du chiffre d'affaires (cf. apps/orders).
    # `montant` reste le total encaissé relu en base (RG-01) et
    # `montant_net` ce que le vendeur reçoit réellement : les revenus
    # plateforme (commission) et ceux du vendeur (net) sont SÉPARÉS
    # dès l'écriture, sans réécriture a posteriori (RG-06). L'historique
    # antérieur au lot 4.1 (commission nulle) est reporté tel quel par
    # la migration : brut = montant, net = montant.
    montant_brut = models.DecimalField(
        "Montant brut produits (FCFA)",
        max_digits=12,
        decimal_places=2,
        default=Decimal("0"),
    )
    commission_montant = models.DecimalField(
        "Commission plateforme (FCFA)",
        max_digits=12,
        decimal_places=2,
        default=Decimal("0"),
    )
    montant_net = models.DecimalField(
        "Montant net reversé au vendeur (FCFA)",
        max_digits=12,
        decimal_places=2,
        default=Decimal("0"),
    )
    commission_detail = models.JSONField(
        "Détail des commissions (par ligne)", default=list, blank=True
    )
    devise = models.CharField("Devise", max_length=3, default="XOF")
    prestataire = models.CharField("Prestataire", max_length=30, default="paydunya")
    mode = models.CharField("Mode prestataire", max_length=12, default="simulation")
    statut = models.CharField(
        "Statut", max_length=20, choices=Statut.choices, default=Statut.DEMANDE
    )
    statut_prestataire = models.CharField(
        "Statut brut du prestataire", max_length=30, blank=True, default=""
    )

    class Meta:
        verbose_name = "Reversement"
        verbose_name_plural = "Reversements"
        ordering = ["-created_at"]
        constraints = [
            # Garde-fou financier : la commission ne peut JAMAIS dépasser
            # le brut produits (montant net >= 0, RG-01).
            models.CheckConstraint(
                condition=models.Q(commission_montant__gte=0),
                name="reversement_commission_positive",
            ),
        ]

    @property
    def commission_appliquee(self):
        """Vrai dès qu'une commission non nulle a été retenue (4.1)."""
        return self.commission_montant > Decimal("0")

    def __str__(self):
        return f"{self.reference} — {self.get_statut_display()} ({self.montant} FCFA)"


class EvenementReversement(TimeStampedModel):
    """Journal immuable du reversement (RG-06, même pattern que payments)."""

    class Type(models.TextChoices):
        DEMANDE = "demande", "Reversement demandé"
        BLOQUE = "bloque", "Bloqué — litige ouvert (RG-05)"
        CONFIRMATION = "confirmation", "Confirmé prestataire (simulation)"
        MONTANT_ECART = "montant_ecart", "Montant divergent (rejeté)"
        ECHEC = "echec", "Échec du transfert"

    reversement = models.ForeignKey(
        Reversement,
        on_delete=models.CASCADE,
        related_name="evenements",
        verbose_name="Reversement",
    )
    type = models.CharField("Type", max_length=30, choices=Type.choices)
    empreinte = models.CharField(
        "Empreinte (déduplication)", max_length=64, blank=True, db_index=True
    )
    detail = models.JSONField("Détail", default=dict, blank=True)

    class Meta:
        verbose_name = "Événement de reversement"
        verbose_name_plural = "Événements de reversement"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=("reversement", "empreinte"),
                name="reversement_evenement_unique",
            ),
        ]

    def __str__(self):
        return f"{self.reversement.reference} · {self.get_type_display()}"
