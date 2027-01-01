"""Modèle de règles de commission — feuille de route 4.1.

CDC §12 (Payout) + RG-01 : toute écriture financière reste dans
apps.shipments.Reversement ; cette app définit UNIQUEMENT les règles de
tarification et le calcul, pur et sans effets de bord.

Une règle `Commission` porte :
  - un pourcentage du montant brut des lignes produits (optionnel) ;
  - un montant fixe par ligne vendue (optionnel) ;
  - un périmètre d'application : catégorie de produit et/ou niveau de
    vérification du vendeur (0-3, cf. SellerProfile) ;
  - des bornes par COMMANDE : plafond (max) et minimum.

Spécificité résolue par le service `resoudre_regle` :
  (catégorie, niveau) > (catégorie, -) > (-, niveau) > (-, -).
En cas de doublon de même spécificité, la règle la plus récente gagne.
"""

from django.core.exceptions import ValidationError
from django.db import models

from apps.core.models import TimeStampedModel


class NiveauVendeur(models.IntegerChoices):
    """Niveau de vérification CUMULÉ du vendeur (CDC §14 + SellerProfile) :

      0 = sans vérification ;
      1 = téléphone vérifié (User.is_phone_verified) ;
      2 = + identité vérifiée (SellerProfile.is_identity_verified) ;
      3 = + boutique contrôlée (SellerProfile.is_store_checked).
    """

    AUCUNE = 0, "Sans vérification"
    TELEPHONE = 1, "Téléphone vérifié"
    IDENTITE = 2, "Identité vérifiée"
    BOUTIQUE = 3, "Boutique contrôlée"


class Commission(TimeStampedModel):
    """Règle de commission de la plateforme (feuille de route 4.1).

    Le pourcentage s'applique aux LIGNES produits remisées (les frais de
    livraison ne sont PAS du chiffre d'affaires — cf. apps/orders/models
    : « les reversements attendus restent basés lignes »). Le montant
    fixe, s'il est renseigné, s'ajoute PAR LIGNE vendue. Le plafond et
    le minimum bornent la commission de la COMMANDE entière.
    """

    nom = models.CharField("Nom de la règle", max_length=120)
    # SET_NULL : supprimer une catégorie ne supprime PAS l'historique
    # financier (RG-03) — la règle devient générale jusqu'à retrait.
    categorie = models.ForeignKey(
        "catalog.Category",
        on_delete=models.SET_NULL,
        related_name="commissions",
        verbose_name="Catégorie (vide = toutes)",
        null=True,
        blank=True,
    )
    niveau_vendeur = models.PositiveSmallIntegerField(
        "Niveau du vendeur (vide = tous)",
        choices=NiveauVendeur.choices,
        null=True,
        blank=True,
    )
    pourcentage = models.DecimalField(
        "Pourcentage du brut (%)", max_digits=5, decimal_places=2, default=0
    )
    montant_fixe = models.DecimalField(
        "Montant fixe par ligne (FCFA)", max_digits=12, decimal_places=2, default=0
    )
    # Bornes appliquées à la COMMANDE entière (jamais négatives) :
    plafond = models.DecimalField(
        "Plafond de commission par commande (FCFA)",
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    minimum = models.DecimalField(
        "Minimum de commission par commande (FCFA)",
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    is_active = models.BooleanField("Active", default=True)
    note = models.CharField("Note interne", max_length=300, blank=True, default="")

    class Meta:
        verbose_name = "Règle de commission"
        verbose_name_plural = "Règles de commission"
        ordering = ["-created_at"]

    def __str__(self):
        perimetre = []
        if self.categorie_id:
            perimetre.append(f"catégorie « {self.categorie.nom} »")
        if self.niveau_vendeur is not None:
            perimetre.append(f"niveau {self.niveau_vendeur}")
        return f"{self.nom} ({self.pourcentage} % {' + ' + str(self.montant_fixe) + ' FCFA/ligne' if self.montant_fixe else ''} — {'/'.join(perimetre) or 'global'})"

    def clean(self):
        erreurs = {}
        if self.pourcentage < 0 or self.pourcentage > 100:
            erreurs["pourcentage"] = "Le pourcentage doit être compris entre 0 et 100."
        if self.montant_fixe < 0:
            erreurs["montant_fixe"] = "Le montant fixe ne peut pas être négatif."
        if self.plafond is not None and self.plafond < 0:
            erreurs["plafond"] = "Le plafond ne peut pas être négatif."
        if self.minimum is not None and self.minimum < 0:
            erreurs["minimum"] = "Le minimum ne peut pas être négatif."
        if (
            self.plafond is not None
            and self.minimum is not None
            and self.minimum > self.plafond
        ):
            erreurs["minimum"] = "Le minimum dépasse le plafond."
        if erreurs:
            raise ValidationError(erreurs)

    def save(self, *args, **kwargs):
        # Garantie même hors formulaires (appels directs du service admin).
        self.full_clean(exclude=None)
        return super().save(*args, **kwargs)
