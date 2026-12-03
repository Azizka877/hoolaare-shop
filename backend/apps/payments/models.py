"""Modèles de l'app payments — paiement protégé (CDC §6, §11, §12).

CDC §12 : « Payment / PaymentEvent — référence prestataire, montant,
devise, statut, événements et rapprochement ».
RG-02 : un paiement n'est confirmé qu'après vérification SERVEUR de la
notification du prestataire (hash + relecture serveur-à-serveur), jamais
après le seul retour navigateur.
RG-06 : tout traitement est idempotent et journalisé (EvenementPaiement).
RG-08 : le statut du paiement est distinct du statut de la commande.
"""

from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


def _reference_paiement(paiement):
    """Référence lisible et unique : PAY-20261203-00007 (date + pk)."""
    return f"PAY-{paiement.created_at:%Y%m%d}-{paiement.pk:05d}"


class Paiement(TimeStampedModel):
    """Tentative de paiement d'une commande via le prestataire.

    Une commande peut avoir PLUSIEURS paiements (échec, puis nouvel
    essai) : FK, pas OneToOne. Le montant vient TOUJOURS de
    commande.total relu en base — le client n'envoie jamais un montant.
    """

    class Statut(models.TextChoices):
        INITIEE = "initiee", "Initiée"
        EN_ATTENTE = "en_attente", "En attente de confirmation"
        CONFIRMEE = "confirmee", "Confirmée — fonds protégés"
        ECHOUÉE = "echouee", "Échouée"
        ANNULEE = "annulee", "Annulée"

    class Canal(models.TextChoices):
        WAVE = "wave", "Wave"
        ORANGE_MONEY = "orange_money", "Orange Money"
        AUTO = "auto", "Choix sur la page PayDunya"

    class ModePrestataire(models.TextChoices):
        SIMULATION = "simulation", "Simulation (sans clés)"
        TEST = "test", "Sandbox PayDunya"
        LIVE = "live", "Production PayDunya"

    # Statuts BRUTS renvoyés par PayDunya (confirm serveur-à-serveur) :
    # « completed », « pending », « cancelled » — journalisés tels quels.
    commande = models.ForeignKey(
        "orders.Order",
        on_delete=models.PROTECT,
        related_name="paiements",
        verbose_name="Commande",
    )
    acheteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="paiements",
        verbose_name="Acheteur",
    )
    reference = models.CharField(
        "Référence", max_length=30, unique=True, blank=True, db_index=True
    )
    montant = models.DecimalField("Montant (FCFA)", max_digits=12, decimal_places=2)
    devise = models.CharField("Devise", max_length=3, default="XOF")
    canal = models.CharField(
        "Canal", max_length=20, choices=Canal.choices, default=Canal.AUTO
    )
    prestataire = models.CharField("Prestataire", max_length=30, default="paydunya")
    mode = models.CharField(
        "Mode prestataire",
        max_length=12,
        choices=ModePrestataire.choices,
        default=ModePrestataire.TEST,
    )
    statut = models.CharField(
        "Statut", max_length=20, choices=Statut.choices, default=Statut.INITIEE
    )
    statut_prestataire = models.CharField(
        "Statut brut du prestataire", max_length=30, blank=True, default=""
    )
    token_prestataire = models.CharField(
        "Token prestataire",
        max_length=60,
        unique=True,
        blank=True,
        null=True,
        db_index=True,
    )
    url_facture = models.URLField("Page de paiement", max_length=500, blank=True)
    recu_url = models.URLField("Reçu PDF", max_length=500, blank=True, default="")

    class Meta:
        verbose_name = "Paiement"
        verbose_name_plural = "Paiements"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.reference} — {self.get_statut_display()} ({self.montant} FCFA)"

    # --- Helpers utilisés par services.py ---------------------------------

    @property
    def est_terminal(self):
        """Un paiement terminal ne change plus d'état (idempotence RG-06)."""
        return self.statut in (
            self.Statut.CONFIRMEE,
            self.Statut.ECHOUÉE,
            self.Statut.ANNULEE,
        )

    def montant_identique(self, montant_prestataire):
        """Compare le montant annoncé par le prestataire au total de la
        commande relu du backend (CDC §13.1 : le backend est la source
        de vérité ; XOF n'a pas de centimes, comparaison en entier)."""
        try:
            annonce = Decimal(str(montant_prestataire)).quantize(Decimal("1"))
        except Exception:
            return False
        return annonce == self.montant.quantize(Decimal("1"))


class EvenementPaiement(TimeStampedModel):
    """Journal immuable de chaque événement de paiement (CDC §10).

    Tout ce qui entre par l'IPN ou par une relecture serveur est
    horodaté ICI, y compris les notifications rejetées : c'est la trace
    qui permet de rapprocher nos commandes du prestataire (RG-06) et
    d'auditer une tentative d'usurpation.
    """

    class Type(models.TextChoices):
        CREATION = "creation", "Paiement initié"
        IPN_RECU = "ipn_recu", "IPN reçu (payload brut)"
        IPN_REJETE = "ipn_rejete", "IPN rejeté (hash/params invalides)"
        CONFIRMATION = "confirmation", "Confirmé serveur-à-serveur"
        MONTANT_ECART = "montant_ecart", "Montant divergent (rejeté)"
        ECHEC = "echec", "Échec du paiement"
        ANNULATION = "annulation", "Annulation du paiement"
        SIMULATION = "simulation", "Confirmation simulée (sandbox)"
        LECTURE = "lecture", "Relecture serveur (statut rafraîchi)"

    paiement = models.ForeignKey(
        Paiement,
        on_delete=models.CASCADE,
        related_name="evenements",
        verbose_name="Paiement",
    )
    type = models.CharField("Type", max_length=30, choices=Type.choices)
    empreinte = models.CharField(
        "Empreinte (déduplication)", max_length=64, blank=True, db_index=True
    )
    detail = models.JSONField("Détail", default=dict, blank=True)

    class Meta:
        verbose_name = "Événement de paiement"
        verbose_name_plural = "Événements de paiement"
        ordering = ["-created_at"]
        constraints = [
            # Idempotence RG-06 : le même événement (même empreinte pour
            # le même paiement) n'est écrit qu'une fois.
            models.UniqueConstraint(
                fields=("paiement", "empreinte"),
                name="paiement_evenement_unique",
            ),
        ]

    def __str__(self):
        return f"{self.paiement.reference} · {self.get_type_display()} @ {self.created_at:%d/%m/%Y %H:%M}"
