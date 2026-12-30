"""App favorites — favoris et abonnements boutique (lot 40, extension hors CDC).

Fonctionnalité n°1 de la feuille de route : « Favoris / Wishlist +
suivi de boutique (alerte nouveautés) ». Deux modèles, quatre règles :

  F-1  un favori est PERSONNEL : on ne voit jamais les favoris ni les
       abonnements d'un autre compte (CDC §14 : rien ne fuit) — chaque
       queryset est filtré sur request.user ;
  F-2  pas d'auto-admiration : un vendeur ne met pas en favori son
       propre produit et ne s'abonne pas à sa propre boutique ;
  F-3  tout est idempotent (philosophie RG-06 du projet) : le couple
       (utilisateur, produit) / (utilisateur, boutique) est unique en
       base — un double-clic, un rejeu réseau ou deux onglets ne
       créent jamais de doublon ;
  F-4  la bascule est ATOMIQUE côté service : get_or_create puis
       suppression — deux appels consécutifs reviennent toujours à
       l'état initial (comportement attendu d'un cœur).
"""

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


class Favori(TimeStampedModel):
    """Un produit gardé de côté par un acheteur (wishlist).

    Le produit est conservé même s'il est ensuite archivé ou épuisé :
    la liste affiche alors l'état réel (is_available, statut) et le
    front grise la carte — retirer la ligne automatiquement ferait
    « disparaître » un produit que l'utilisateur avait choisi.
    """

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="favoris",
        verbose_name="Utilisateur",
    )
    produit = models.ForeignKey(
        "catalog.Product",
        on_delete=models.CASCADE,
        related_name="favoris",
        verbose_name="Produit",
    )

    class Meta:
        verbose_name = "Favori"
        verbose_name_plural = "Favoris"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=("utilisateur", "produit"),
                name="favori_unique_par_utilisateur_produit",
            ),
        ]

    def __str__(self):
        return f"{self.utilisateur.username} ♥ {self.produit.title}"


class Abonnement(TimeStampedModel):
    """Suivi d'une boutique : l'abonné veut être alerté des nouveautés.

    L'alerte est créée dans services.prevenir_abonnes au moment où le
    vendeur PUBLIE un produit (brouillon → publie) — jamais à la
    création du brouillon (le client ne doit pas être notifié pour un
    produit qui n'est pas encore visible).
    """

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="abonnements",
        verbose_name="Abonné",
    )
    boutique = models.ForeignKey(
        "stores.Store",
        on_delete=models.CASCADE,
        related_name="abonnements",
        verbose_name="Boutique suivie",
    )

    class Meta:
        verbose_name = "Abonnement boutique"
        verbose_name_plural = "Abonnements boutiques"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=("utilisateur", "boutique"),
                name="abonnement_unique_par_utilisateur_boutique",
            ),
        ]

    def __str__(self):
        return f"{self.utilisateur.username} suit {self.boutique.name}"