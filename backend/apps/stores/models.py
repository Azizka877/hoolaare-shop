from django.db import models


class Store(models.Model):
    """Boutique d'un vendeur (CDC §12 : nom, slug, description, logo, bannière, localisation, statut)."""

    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente de vérification"
        VERIFIEE = "verifiee", "Vérifiée"
        REJETEE = "rejetee", "Rejetée"
        SUSPENDUE = "suspendue", "Suspendue"

    seller = models.OneToOneField(
        "accounts.User",
        on_delete=models.CASCADE,
        related_name="store",
        limit_choices_to={"role": "vendeur"},
    )
    name = models.CharField("Nom de la boutique", max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    description = models.TextField(blank=True)
    phone = models.CharField("Téléphone de la boutique", max_length=20, blank=True)
    location = models.CharField("Localisation", max_length=120, blank=True)
    logo = models.ImageField(upload_to="stores/logos/", blank=True, null=True)
    banner = models.ImageField(upload_to="stores/bannieres/", blank=True, null=True)
    statut = models.CharField(
        "Statut de vérification",
        max_length=20,
        choices=Statut.choices,
        default=Statut.EN_ATTENTE,
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Boutique"
        verbose_name_plural = "Boutiques"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.seller.username})"
