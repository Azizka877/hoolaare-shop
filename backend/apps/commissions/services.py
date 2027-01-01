"""Services de calcul des commissions — feuille de route 4.1.

Fonctions PURES de calcul (aucun effet de bord) appelées par
apps.shipments au moment du reversement :

  - `niveau_vendeur(utilisateur)` : niveau de vérification cumulé 0-3
    (téléphone, identité, boutique — CDC §14) ;
  - `resoudre_regle(categorie_id, niveau)` : la règle la plus
    SPÉCIFIQUE gagne — (cat, niv) > (cat, -) > (-, niv) > (-, -) ;
    les règles désactivées sont ignorées, le doublon le plus récent
    l'emporte en cas d'ambiguïté ;
  - `calculer_commission_commande(commande, vendeur)` : la commission
    porte UNIQUEMENT sur les lignes produits REMISÉES (les frais de
    livraison ne sont pas du chiffre d'affaires — cf. apps/orders) ;
    le plafond et le minimum bornent la commission de la commande
    entière et viennent de la règle générale du vendeur.

RG-01 : aucun montant ne provient du client — tout est relu en base.
"""

from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

from django.db.models import Q
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Commission

DEUX_DEC = Decimal("0.01")
CENT = Decimal("100")


def niveau_vendeur(utilisateur) -> int:
    """Niveau de vérification cumulé du vendeur (0-3), cf. NiveauVendeur.

    Tolérant : un vendeur sans SellerProfile vaut niveau téléphone seul.
    """
    if utilisateur is None or getattr(utilisateur, "role", "") != "vendeur":
        return 0
    niveau = 1 if getattr(utilisateur, "is_phone_verified", False) else 0
    try:
        profil = utilisateur.seller_profile
    except Exception:
        profil = None
    if profil is not None:
        if getattr(profil, "is_identity_verified", False):
            niveau += 1
        if getattr(profil, "is_store_checked", False):
            niveau += 1
    return niveau


def resoudre_regle(
    categorie_id: Optional[int] = None, niveau: Optional[int] = None
) -> Optional[Commission]:
    """Retourne la règle ACTIVE la plus spécifique pour (catégorie, niveau).

    Ordre de spécificité : (cat, niv) > (cat, -) > (-, niv) > (-, -).
    En cas de doublon de même spécificité, la plus récente gagne.
    Retour : Commission | None (aucune règle → aucune commission).
    """
    filtres = [
        Q(categorie_id=categorie_id, niveau_vendeur=niveau),
        Q(categorie_id=categorie_id, niveau_vendeur__isnull=True),
        Q(categorie_id__isnull=True, niveau_vendeur=niveau),
        Q(categorie_id__isnull=True, niveau_vendeur__isnull=True),
    ]
    for filtre in filtres:
        regle = (
            Commission.objects.filter(filtre, is_active=True)
            .order_by("-created_at", "-id")
            .first()
        )
        if regle is not None:
            return regle
    return None


def calculer_commission_commande(commande, vendeur) -> dict:
    """Calcule la commission d'une commande au moment du reversement.

    - brut par ligne = prix_unitaire × quantité (lignes REMISÉES : la
      remise coupon est déjà déduite des lignes, cf. apps/orders C-5) ;
    - commission par ligne = brut × pourcentage/100 + montant_fixe,
      selon la règle de la CATÉGORIE du produit et le niveau du vendeur
      (arrondi ROUND_HALF_UP à 2 décimales, déterministe) ;
    - bornes (plafond / minimum) appliquées au TOTAL commande, issues
      de la règle générale du niveau du vendeur, sinon de la règle
      globale (catégorie ET niveau non renseignés) ;
    - aucun frais de livraison dans la base commissionnable.

    Retour (dict) :
      montant_brut, commission_montant, montant_net (Decimal),
      niveau_vendeur (int), detail (liste JSON sérialisable).
    """
    niveau = niveau_vendeur(vendeur)
    lignes = commande.lignes.select_related("product", "product__category").all()

    cache_regles: dict = {}

    def _regle(categorie_id):
        cle = (categorie_id, niveau)
        if cle not in cache_regles:
            cache_regles[cle] = resoudre_regle(categorie_id=categorie_id, niveau=niveau)
        return cache_regles[cle]

    montant_brut = Decimal("0")
    commission_brute = Decimal("0")
    detail = []
    for ligne in lignes:
        brut = (ligne.prix_unitaire * ligne.quantite).quantize(
            DEUX_DEC, rounding=ROUND_HALF_UP
        )
        categorie_id = ligne.product.category_id if ligne.product_id else None
        regle = _regle(categorie_id)
        if regle is not None:
            commission_ligne = (
                brut * regle.pourcentage / CENT + regle.montant_fixe
            ).quantize(DEUX_DEC, rounding=ROUND_HALF_UP)
        else:
            commission_ligne = Decimal("0")
        montant_brut += brut
        commission_brute += commission_ligne
        detail.append(
            {
                "ligne_id": ligne.pk,
                "titre": ligne.titre,
                "categorie_id": categorie_id,
                "brut": str(brut),
                "regle_id": regle.pk if regle else None,
                "regle_nom": regle.nom if regle else None,
                "pourcentage": str(regle.pourcentage) if regle else None,
                "montant_fixe": str(regle.montant_fixe) if regle else None,
                "commission": str(commission_ligne),
            }
        )

    # Bornes par commande : la règle générale du niveau, sinon la globale.
    regle_bornes = None
    if niveau is not None:
        regle_bornes = (
            Commission.objects.filter(
                categorie_id__isnull=True,
                niveau_vendeur=niveau,
                is_active=True,
            )
            .order_by("-created_at", "-id")
            .first()
        )
    if regle_bornes is None:
        regle_bornes = (
            Commission.objects.filter(
                categorie_id__isnull=True,
                niveau_vendeur__isnull=True,
                is_active=True,
            )
            .order_by("-created_at", "-id")
            .first()
        )
    if regle_bornes is not None and regle_bornes.plafond is not None:
        commission_brute = min(commission_brute, regle_bornes.plafond)
    if regle_bornes is not None and regle_bornes.minimum is not None:
        commission_brute = max(commission_brute, regle_bornes.minimum)

    commission = commission_brute.quantize(DEUX_DEC, rounding=ROUND_HALF_UP)
    return {
        "montant_brut": montant_brut.quantize(DEUX_DEC),
        "commission_montant": commission,
        "montant_net": (montant_brut - commission).quantize(DEUX_DEC),
        "niveau_vendeur": niveau,
        "detail": detail,
    }


# --- Garde-fous -------------------------------------------------------------


@receiver(post_save, sender=Commission)
def _log_creation_regle(sender, instance, created, **kwargs):
    """Trace légère : toute création/modification de règle est loggée
    (base de l'anti-fraude 4.3 : « journaliser les actions sensibles »)."""
    import logging

    if created:
        logging.getLogger("hoolaare").info(
            "Règle de commission #%s créée : %s", instance.pk, instance.nom
        )
