"""
Settings de développement Hoolaare Shop.

- Charge automatiquement backend/.env s'il existe : plus besoin de retaper
  `export DATABASE_URL=...` à chaque session.
- PostgreSQL Docker par défaut sur localhost:5433 (le 5432 natif de Windows
  est déjà occupé par l'installation locale de PostgreSQL).
"""
import os
from pathlib import Path

import dj_database_url

from .base import *  # noqa: F401,F403

DEBUG = True

ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

# --- 1. Chargement de backend/.env (sans dépendance externe) ---
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent  # backend/
ENV_FILE = BACKEND_DIR / ".env"
if ENV_FILE.exists():
    for _ligne in ENV_FILE.read_text(encoding="utf-8").splitlines():
        _ligne = _ligne.strip()
        if not _ligne or _ligne.startswith("#") or "=" not in _ligne:
            continue
        _cle, _, _valeur = _ligne.partition("=")
        os.environ.setdefault(_cle.strip(), _valeur.strip().strip('"').strip("'"))

# --- 2. Base de données : PostgreSQL (Docker, port 5433) ---
DATABASES = {
    "default": dj_database_url.parse(
        os.environ.get(
            "DATABASE_URL",
            "postgresql://hoolaare:hoolaare_dev_password@localhost:5433/hoolaare",
        ),
        conn_max_age=600,
    )
}

# --- 3. CORS : autoriser le frontend Next.js ---
CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]


# --- Médias : photos/vidéos produits et boutiques (ajouté par lot2_api.py) ---
MEDIA_URL = "media/"
MEDIA_ROOT = BACKEND_DIR / "media"

from datetime import timedelta

# Dev : access plus long pour le confort local, MAIS on garde rotation +
# blacklist (SEC-006) — le comportement doit être identique à la prod.
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=60),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}
