"""Configuration de l'app adminconsole (lot 15, CDC §9)."""

from django.apps import AppConfig


class AdminconsoleConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.adminconsole"
    verbose_name = "Administration Hoolaare"
