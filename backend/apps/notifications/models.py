"""Modèle Notification (lot 13, CDC §12 : « Notification / Message »).

Adapté de Wuro Am : chaque utilisateur possède une file d'alertes en
base. Aucun email : aucun serveur SMTP n'est configuré côté Hoolaare
(et le cahier des charges n'en demande pas) — la cloche de l'en-tête
suffit au MVP. Une notification est un pointeur vers une page du front
(`url` relative, ex : /produit/12?chat=1&avec=3) : la file survit aux
rechargements et le front décide de la route au clic.
"""

from django.conf import settings
from django.db import models


class Notification(models.Model):
    """Une alerte d'un utilisateur : titre, corps, lien relatif, « lu »."""

    class Type(models.TextChoices):
        NOUVEAU_MESSAGE = "nouveau_message", "Nouveau message"
        MAJ_COMMANDE = "maj_commande", "Mise à jour de commande"
        NOUVEAU_LITIGE = "nouveau_litige", "Litige ouvert"
        NOUVEAU_PRODUIT = "nouveau_produit", "Nouveauté boutique"
        # Fonctionnalité n°3 : alerte rupture au vendeur.
        RUPTURE_STOCK = "rupture_stock", "Rupture de stock"
        # Niveau 3.1 : négociation (barga).
        NOUVELLE_OFFRE = "nouvelle_offre", "Nouvelle offre"
        REPONSE_OFFRE = "reponse_offre", "Réponse à une offre"
        # Niveau 3.7 : gamification (points de fidélité, badges vendeur).
        POINTS = "points", "Points de fidélité"
        BADGE = "badge", "Badge vendeur"
        # Niveau 4.2 : console admin — suivi des boutiques (suspension…).
        MAJ_BOUTIQUE = "maj_boutique", "Suivi de boutique"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        verbose_name="Utilisateur notifié",
    )
    type_notification = models.CharField(
        "Type",
        max_length=30,
        choices=Type.choices,
        default=Type.NOUVEAU_MESSAGE,
    )
    titre = models.CharField("Titre", max_length=200)
    corps = models.TextField("Corps", blank=True)
    url = models.CharField(
        "Lien relatif",
        max_length=300,
        blank=True,
        help_text="Chemin relatif du front (ex : /produit/12?chat=1&avec=3).",
    )
    lu = models.BooleanField("Lue", default=False)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-cree_le"]
        indexes = [models.Index(fields=["user", "lu"])]
        verbose_name = "Notification"
        verbose_name_plural = "Notifications"

    def __str__(self):
        prefixe = "lu" if self.lu else "non lu"
        return prefixe + " — " + str(self.user_id) + " : " + self.titre
