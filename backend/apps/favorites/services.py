"""Règles métier des favoris — les vues ne décident rien.

Conventions du lot :
  F-2  pas d'auto-admiration (vendeur ≠ favori de son produit, ≠
       abonné de sa boutique) ;
  F-3  idempotence : get_or_create, jamais de doublon ;
  F-4  la bascule renvoie l'ÉTAT FINAL (True = favori présent) ;
  N-2  (notifications) la prévention des abonnés est « best effort » :
      une notification qui échoue ne fait JAMAIS échouer la publication
      d'un produit.
"""

from django.core.exceptions import ValidationError

from .models import Abonnement, Favori


def basculer_favori(utilisateur, produit):
    """Ajoute le produit aux favoris ; le retire s'il y est déjà.

    Retourne l'ÉTAT FINAL : True = le produit est maintenant favori,
    False = il en a été retiré. La vue traduit ça en 200 sans jamais
    avoir à décider elle-même.
    """
    if produit.store.seller_id == utilisateur.id:
        raise ValidationError(
            "Un vendeur ne peut pas mettre son propre produit en favori."
        )
    favori, cree = Favori.objects.get_or_create(
        utilisateur=utilisateur, produit=produit
    )
    if not cree:
        favori.delete()
    return cree


def basculer_abonnement(utilisateur, boutique):
    """S'abonne à une boutique ; se désabonne si déjà abonné.

    Même contrat que basculer_favori : True = maintenant abonné.
    """
    if boutique.seller_id == utilisateur.id:
        raise ValidationError(
            "Un vendeur ne peut pas s'abonner à sa propre boutique."
        )
    abonnement, cree = Abonnement.objects.get_or_create(
        utilisateur=utilisateur, boutique=boutique
    )
    if not cree:
        abonnement.delete()
    return cree


def ids_favoris(utilisateur):
    """Les identifiants produits favoris — un seul appel léger pour
    colorer les cœurs de toutes les cartes d'une page."""
    return list(
        Favori.objects.filter(utilisateur=utilisateur).values_list(
            "produit_id", flat=True
        )
    )


def ids_abonnements(utilisateur):
    """Les identifiants boutiques suivies (même usage que ids_favoris)."""
    return list(
        Abonnement.objects.filter(utilisateur=utilisateur).values_list(
            "boutique_id", flat=True
        )
    )


def prevenir_abonnes(produit):
    """Alerte nouveautés : un produit vient d'être PUBLIÉ.

    Appelé par catalog.views.ProduitDetailView.perform_update quand le
    statut passe à « publie » (brouillon → publie ou archive → publie).
    Best effort (N-2) : notifier() n'est jamais censé lever.
    """
    from apps.notifications.services import notifier

    boutique = produit.store
    for abonnement in boutique.abonnements.select_related("utilisateur"):
        notifier(
            abonnement.utilisateur,
            "nouveau_produit",
            f"Nouveauté chez {boutique.name}",
            f"« {produit.title} » vient d'être mis en vente.",
            f"/produit/{produit.pk}",
        )