"""
Settings pour le seed de démonstration Hoolaare Shop.

Hérite de dev (charge backend/.env : base Neon + éventuelles variables S3_*),
puis bascule les MÉDIAS vers le bucket S3-compatible (Backblaze B2 / R2)
uniquement si les identifiants du bucket sont présents dans .env. Sans
identifiants, les images restent sur le disque local (backend/media/).

Usage :
    python manage.py seed_demo --settings=config.settings.seed
"""
import os

from .dev import *  # noqa: F401,F403

if os.environ.get("S3_BUCKET_NAME", "") and os.environ.get("S3_ACCESS_KEY_ID", ""):
    STORAGES = {
        "default": {"BACKEND": "config.storages.S3MediaStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    }