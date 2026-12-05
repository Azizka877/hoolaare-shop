"""Modèles de l'app disputes — litiges et remboursements (CDC §5.3, §6, §9, §11, §12).

CDC §9 : « Gestion des litiges : collecte des preuves, échanges, décision
motivée, délais et historique » ; §5.3 : les motifs sont DISTINGUÉS
(produit non reçu, colis endommagé, produit différent, quantité manquante,
défaut non annoncé, simple changement d'avis) car leurs conséquences
diffèrent ; §11 : statuts litige Ouvert → preuves attendues → en examen →
décision prise → retour en cours → remboursé → clos.

RG-05 : un litige ouvert dans les délais bloque le reversement — l'app
shipments vérifie commande.statut == EN_LITIGE à chaque demande ; ici la
transition « en_litige » est posée dans UNE transaction sous verrou.
RG-06 : toute décision de remboursement est idempotente (empreintes
uniques, rejeux ignorés), journalisée (EvenementLitige /
EvenementRemboursement) et rapprochée du prestataire (statut_prestataire).
RG-08 : statut du litige DISTINCT des statuts commande / livraison /
paiement / reversement — jamais déduits l'un de l'autre.
RG-10 : la décision (trancher) exige un rôle admin et laisse une trace
(tranche_par + événement DECISION immuable).

Au MVP le prestataire de paiement est en mode « simulation » : le
Remboursement (CDC §12 : Refund) est confirmé côté serveur et journalisé —
le branchement réel PayDunya est contractualisé hors MVP, après
confirmation écrite du prestataire et avis juridique UEMOA (CDC §14).
"""

import os

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


def _reference_litige(litige):
    """Référence lisible et unique : LIT-20261204-00001 (date + pk)."""
    return f"LIT-{litige.created_at:%Y%m%d}-{litige.pk:05d}"


def _reference_remboursement(remboursement):
    """Référence du remboursement : REMB-20261204-00001."""
    return f"REMB-{remboursement.created_at:%Y%m%d}-{remboursement.pk:05d}"


def _nom_fichier_sain(nom):
    """Basalise le nom d'origine d'une pièce : aucun chemin, aucun « .. ».

    Défense en profondeur anti path traversal (CDC §14) : le FileField de
    Django gère déjà l'upload_to fixe, on ne conserve le nom original
    qu'à l'affichage — nettoyé et borné.
    """
    base = os.path.basename(str(nom or "").replace("\\", "/")).strip()
    base = base.replace("..", "").replace("/", "").replace("\\", "")
    return base[:150]


class Litige(TimeStampedModel):
    """Litige d'une commande (CDC §12 : Dispute) — UN par commande au MVP.

    Ouvert par l'ACHETEUR pendant la fenêtre d'inspection (ou, pour le
    motif « produit non reçu », tant que le colis voyage) : RG-05 impose
    l'ouverture DANS LES DÉLAIS pour bloquer le reversement.
    Le vendeur répond avec ses preuves ; l'ADMIN tranche avec une
    décision motivée (RG-10) et l'effet financier suit (remboursement ou
    reversement) — idempotent (RG-06).
    """

    class Motif(models.TextChoices):
        """Motifs distingués (CDC §5.3) — leurs conséquences diffèrent."""

        PRODUIT_NON_RECU = "produit_non_recu", "Produit non reçu"
        COLIS_ENDOMMAGE = "colis_endommage", "Colis endommagé"
        PRODUIT_DIFFERENT = "produit_different", "Produit différent de l'annonce"
        QUANTITE_MANQUANTE = "quantite_manquante", "Quantité manquante"
        DEFAUT_NON_ANNONCE = "defaut_non_annonce", "Défaut non annoncé"
        CHANGEMENT_DAVIS = "changement_davis", "Simple changement d'avis"

    class Statut(models.TextChoices):
        """Statuts recommandés (CDC §11), inchangés."""

        OUVERT = "ouvert", "Ouvert — vendeur notifié"
        PREUVES_ATTENDUES = "preuves_attendues", "Preuves attendues"
        EN_EXAMEN = "en_examen", "En examen par le support"
        DECISION_PRISE = "decision_prise", "Décision prise"
        RETOUR_EN_COURS = "retour_en_cours", "Retour colis en cours"
        REMBOURSE = "rembourse", "Remboursé"
        CLOS = "clos", "Clos"

    class Issue(models.TextChoices):
        """Deux issues possibles (CDC §5.3 : retours, remboursement partiel
        ou total, libération des fonds)."""

        REMBOURSEMENT_ACHETEUR = "remboursement_acheteur", "Remboursement de l'acheteur"
        REVERSEMENT_VENDEUR = "reversement_vendeur", "Reversement au vendeur"

    commande = models.OneToOneField(
        "orders.Order",
        on_delete=models.PROTECT,
        related_name="litige",
        verbose_name="Commande",
    )
    reference = models.CharField(
        "Référence", max_length=30, unique=True, blank=True, db_index=True
    )
    ouvert_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="litiges_ouverts",
        verbose_name="Ouvert par (acheteur)",
    )
    vendeur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="litiges_vendeur",
        verbose_name="Vendeur concerné",
    )
    motif = models.CharField("Motif", max_length=30, choices=Motif.choices)
    description = models.TextField("Description de l'acheteur")
    statut = models.CharField(
        "Statut", max_length=25, choices=Statut.choices, default=Statut.OUVERT
    )

    # Décision motivée (CDC §9) — remplie uniquement par un admin (RG-10).
    decision = models.TextField("Décision motivée (admin)", blank=True, default="")
    issue = models.CharField(
        "Issue", max_length=30, choices=Issue.choices, blank=True, default=""
    )
    tranche_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="litiges_tranches",
        verbose_name="Tranché par (admin)",
        null=True,
        blank=True,
    )
    tranche_le = models.DateTimeField("Tranché le", null=True, blank=True)

    # Délai VISIBLE (CDC §17 : « centre de résolution avec délais visibles »)
    delai_reponse_heures = models.PositiveIntegerField(
        "Délai de réponse vendeur (heures)", default=48
    )

    class Meta:
        verbose_name = "Litige"
        verbose_name_plural = "Litiges"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.reference or '?'} — {self.get_statut_display()} ({self.commande.reference})"

    @property
    def est_actif(self):
        """Un litige ACTIF bloque le reversement (RG-05) : ouvert, preuves
        attendues, en examen, décision prise ou retour en cours — plus
        rien une fois remboursé ou clos."""
        return self.statut not in (
            self.Statut.REMBOURSE,
            self.Statut.CLOS,
        )


class PieceJointe(TimeStampedModel):
    """Preuve déposée sur un litige (CDC §6 : « dépôt de preuves
    (photos, vidéos, texte) » ; CDC §12 : traces du Dispute).

    Validation STRICTE côté backend (CDC §14) : extensions listées,
    taille plafonnée, signature binaire vérifiée (magic bytes) et
    décodage réel des images — un .exe renommé .jpg est refusé. La
    légende est nettoyée (anti-XSS stocké, même pattern que les notes).
    """

    class TypeMedia(models.TextChoices):
        IMAGE = "image", "Image"
        VIDEO = "video", "Vidéo"

    class RoleDepot(models.TextChoices):
        ACHETEUR = "acheteur", "Déposée par l'acheteur"
        VENDEUR = "vendeur", "Déposée par le vendeur"

    litige = models.ForeignKey(
        Litige,
        on_delete=models.CASCADE,
        related_name="pieces",
        verbose_name="Litige",
    )
    depot_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="pieces_litige",
        verbose_name="Déposée par",
    )
    depot_role = models.CharField(
        "Déposée par (rôle)", max_length=10, choices=RoleDepot.choices
    )
    fichier = models.FileField(upload_to="litiges/%Y/%m/")
    nom_original = models.CharField("Nom d'origine (nettoyé)", max_length=150)
    media_type = models.CharField(
        "Type", max_length=10, choices=TypeMedia.choices, default=TypeMedia.IMAGE
    )
    taille_octets = models.PositiveIntegerField("Taille (octets)", default=0)
    legende = models.CharField("Légende", max_length=200, blank=True, default="")
    # RG-06 : une même pièce ne s'écrit qu'une fois par litige — les
    # rejeux (double-clic, replay) sont refusés sans créer de doublon.
    empreinte = models.CharField(
        "Empreinte SHA-256 du contenu", max_length=64, db_index=True
    )

    class Meta:
        verbose_name = "Pièce jointe de litige"
        verbose_name_plural = "Pièces jointes de litige"
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=("litige", "empreinte"),
                name="litige_piece_unique",
            ),
        ]

    def __str__(self):
        return f"{self.litige.reference} · {self.nom_original} ({self.get_depot_role_display()})"


class EvenementLitige(TimeStampedModel):
    """Journal immuable du litige (CDC §8-§9 : date, heure, acteur, preuve).

    RG-06 : une même empreinte ne s'écrit qu'une fois par litige — les
    rejeux (double-clic sur « répondre », replay réseau) sont ignorés
    sans créer de double état.
    """

    class Type(models.TextChoices):
        OUVERTURE = "ouverture", "Litige ouvert (acheteur)"
        PIECE = "piece_ajoutee", "Pièce ajoutée"
        REPONSE = "reponse_vendeur", "Réponse du vendeur"
        EXAMEN = "passage_examen", "Passage en examen (support)"
        DECISION = "decision", "Décision motivée (support)"
        RETOUR = "retour_en_cours", "Retour colis en cours"
        REMBOURSEMENT = "remboursement_confirme", "Remboursement confirmé"
        CLOTURE = "clos", "Litige clos"

    litige = models.ForeignKey(
        Litige,
        on_delete=models.CASCADE,
        related_name="evenements",
        verbose_name="Litige",
    )
    type = models.CharField("Type", max_length=30, choices=Type.choices)
    acteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="evenements_litige",
        verbose_name="Acteur",
        null=True,
        blank=True,
    )
    empreinte = models.CharField(
        "Empreinte (déduplication)", max_length=64, blank=True, db_index=True
    )
    detail = models.JSONField("Détail", default=dict, blank=True)

    class Meta:
        verbose_name = "Événement de litige"
        verbose_name_plural = "Événements de litige"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=("litige", "empreinte"),
                name="litige_evenement_unique",
            ),
        ]

    def __str__(self):
        return f"{self.litige.reference} · {self.get_type_display()} @ {self.created_at:%d/%m/%Y %H:%M}"


class Remboursement(TimeStampedModel):
    """Remboursement des fonds protégés à l'ACHETEUR (CDC §12 : Refund).

    Décidé par un admin lors du tranchement d'un litige (RG-10), créé
    DEMANDÉ puis CONFIRMÉ à la réception du retour par le vendeur — au
    MVP en mode « simulation » (aucun transfert réel, même contrat que
    le reversement du lot 9). Le montant vient TOUJOURS de
    commande.total relu en base (RG-01) ; la référence du paiement
    d'origine est conservée pour le rapprochement prestataire (RG-06).
    Idempotent : un remboursement confirmé n'est jamais retraité.
    """

    class Statut(models.TextChoices):
        DEMANDE = "demande", "Demandé au prestataire"
        CONFIRME = "confirme", "Confirmé — acheteur remboursé"
        ECHOUÉE = "echouee", "Échec du transfert"
        ANNULEE = "annulee", "Annulé"

    litige = models.OneToOneField(
        Litige,
        on_delete=models.PROTECT,
        related_name="remboursement",
        verbose_name="Litige",
    )
    reference = models.CharField(
        "Référence", max_length=30, unique=True, blank=True, db_index=True
    )
    montant = models.DecimalField("Montant (FCFA)", max_digits=12, decimal_places=2)
    devise = models.CharField("Devise", max_length=3, default="XOF")
    paiement_reference = models.CharField(
        "Paiement d'origine (rapprochement)", max_length=30, blank=True, default=""
    )
    prestataire = models.CharField("Prestataire", max_length=30, default="paydunya")
    mode = models.CharField("Mode prestataire", max_length=12, default="simulation")
    statut = models.CharField(
        "Statut", max_length=20, choices=Statut.choices, default=Statut.DEMANDE
    )
    statut_prestataire = models.CharField(
        "Statut brut du prestataire", max_length=30, blank=True, default=""
    )

    class Meta:
        verbose_name = "Remboursement"
        verbose_name_plural = "Remboursements"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.reference} — {self.get_statut_display()} ({self.montant} FCFA)"


class EvenementRemboursement(TimeStampedModel):
    """Journal immuable du remboursement (RG-06, même pattern que les
    reversements du lot 9 et les paiements du lot 8)."""

    class Type(models.TextChoices):
        DEMANDE = "demande", "Remboursement demandé"
        CONFIRMATION = "confirmation", "Confirmé prestataire (simulation)"
        MONTANT_ECART = "montant_ecart", "Montant divergent (rejeté)"
        ECHEC = "echec", "Échec du transfert"

    remboursement = models.ForeignKey(
        Remboursement,
        on_delete=models.CASCADE,
        related_name="evenements",
        verbose_name="Remboursement",
    )
    type = models.CharField("Type", max_length=30, choices=Type.choices)
    empreinte = models.CharField(
        "Empreinte (déduplication)", max_length=64, blank=True, db_index=True
    )
    detail = models.JSONField("Détail", default=dict, blank=True)

    class Meta:
        verbose_name = "Événement de remboursement"
        verbose_name_plural = "Événements de remboursement"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=("remboursement", "empreinte"),
                name="remboursement_evenement_unique",
            ),
        ]

    def __str__(self):
        return f"{self.remboursement.reference} · {self.get_type_display()}"
