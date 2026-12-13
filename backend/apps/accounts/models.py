from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Utilisateur Hoolaare (CDC §12 : identité, téléphone, email, statut, rôles)."""

    class Role(models.TextChoices):
        ACHETEUR = "acheteur", "Acheteur"
        VENDEUR = "vendeur", "Vendeur"
        ADMIN = "admin", "Admin"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.ACHETEUR)
    phone = models.CharField("Téléphone", max_length=20, blank=True)
    is_phone_verified = models.BooleanField("Téléphone vérifié", default=False)

    # OTP — inscription / connexion par téléphone (CDC §8)
    otp_code = models.CharField("Code OTP", max_length=6, blank=True, default="")
    otp_expires_at = models.DateTimeField("Expiration OTP", null=True, blank=True)

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"


class SellerProfile(models.Model):
    """Profil vendeur : informations professionnelles et statut de vérification (CDC §12).

    Badge de vérification à plusieurs niveaux (CDC §14) :
      - téléphone vérifié   -> User.is_phone_verified
      - identité vérifiée   -> SellerProfile.is_identity_verified
      - boutique contrôlée  -> SellerProfile.is_store_checked
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="seller_profile",
        limit_choices_to={"role": "vendeur"},
    )
    id_type = models.CharField(
        "Type de pièce", max_length=30, blank=True, default=""
    )  # CNI, passeport…
    id_document = models.FileField(
        "Pièce d'identité", upload_to="vendeurs/documents/", blank=True, null=True
    )
    is_identity_verified = models.BooleanField("Identité vérifiée", default=False)
    is_store_checked = models.BooleanField("Boutique contrôlée", default=False)

    # --- Lot 34 : demande de vérification vendeur (CDC §14) -------------------
    class StatutDemande(models.TextChoices):
        AUCUNE = "aucune", "Aucune demande"
        EN_ATTENTE = "en_attente", "En attente de validation"
        ACCEPTEE = "acceptee", "Acceptée"
        REJETEE = "rejetee", "Rejetée"

    statut_demande = models.CharField(
        "Statut de la demande",
        max_length=20,
        choices=StatutDemande.choices,
        default=StatutDemande.AUCUNE,
    )
    motif_rejet = models.TextField("Motif du rejet", blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Profil vendeur"
        verbose_name_plural = "Profils vendeurs"

    def __str__(self):
        return f"Vendeur : {self.user.username}"


# --- Lot 31 : adresses de livraison (CDC §6) --------------------------------

class Adresse(models.Model):
    """Adresse de livraison / point de retrait d'un utilisateur (CDC §6)."""

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="adresses",
    )
    libelle = models.CharField("Libellé", max_length=60)  # Maison, Atelier, Dépôt…
    destinataire = models.CharField("Destinataire", max_length=80)
    telephone = models.CharField("Téléphone", max_length=20)
    ville = models.CharField("Ville", max_length=60)
    quartier = models.CharField("Quartier / rue", max_length=160)
    principale = models.BooleanField("Adresse principale", default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-principale", "-updated_at")
        verbose_name = "Adresse"
        verbose_name_plural = "Adresses"

    def __str__(self):
        return f"{self.libelle} — {self.ville} ({self.utilisateur.username})"
