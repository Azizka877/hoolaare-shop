"""Production : tout vient des variables d'environnement.

Lot 8 (CDC §14) : durcissement TLS et cookies — tout ce qui est
descriptif ici doit rester actif une fois le site en ligne.
"""
import os

import dj_database_url

from .base import *  # noqa: F401,F403

DEBUG = False
SECRET_KEY = os.environ["SECRET_KEY"]
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "").split(",")
DATABASES = {"default": dj_database_url.config(env="DATABASE_URL", conn_max_age=600)}

# --- TLS de bout en bout (CDC §14 : « Chiffrement TLS en transit ») ---
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30       # 30 jours, à monter ensuite
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
# Les cookies de session ne sont pas lisibles par du JavaScript.
SESSION_COOKIE_HTTPONLY = True
# Redirection explicite https derrière un proxy (Vercel/Nginx : CDC §13).
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# --- CORS et CSRF : origines du frontend en production (Lot 37) -------------
# Le navigateur bloque tout appel API depuis un domaine non autorisé.
# On liste les origines du frontend, séparées par des virgules, sans / final :
#   CORS_ALLOWED_ORIGINS="https://hoolaare.com,https://www.hoolaare.com"
from pathlib import Path  # noqa: E402

_origines_front = [
    _o.strip()
    for _o in os.environ.get("CORS_ALLOWED_ORIGINS", "").split(",")
    if _o.strip()
]
if _origines_front:
    CORS_ALLOWED_ORIGINS = _origines_front
    CSRF_TRUSTED_ORIGINS = _origines_front

# --- Médias et fichiers statiques (Lot 37) ----------------------------------
# En dev ces réglages vivent dans dev.py. En production :
#   - MEDIA_ROOT doit pointer vers un dossier PERSISTANT (volume) : c'est là
#     que Django enregistre les photos produits et les pièces KYC (lot 35) ;
#   - STATIC_ROOT est rempli par `python manage.py collectstatic` ;
#   - ces deux dossiers sont servis par le serveur web (Nginx) ou la plate-
#     forme, pas par Gunicorn.
MEDIA_URL = os.environ.get("MEDIA_URL", "media/")
MEDIA_ROOT = Path(os.environ.get("MEDIA_ROOT", str(BASE_DIR / "media")))
STATIC_ROOT = Path(os.environ.get("STATIC_ROOT", str(BASE_DIR / "staticfiles")))

# --- Médias persistants : bucket S3-compatible (R2 / B2) ---------------------
# Le disque du conteneur est éphémère sur Render : sans bucket, les fichiers
# téléversés par les vendeurs disparaissent au premier redéploiement.
# MEDIA_BACKEND=s3 active le bucket ; sinon on reste sur le disque local.
# Deux modes de lecture (voir config/storages.py) :
#   S3_SIGNED_URLS=true  → bucket PRIVÉ + URL signées (B2 sans carte)
#   sinon                → bucket PUBLIC + domaine public (S3_PUBLIC_DOMAIN)
if os.environ.get("MEDIA_BACKEND", "") == "s3":
    _signe = os.environ.get("S3_SIGNED_URLS", "") == "true"
    _domaine = os.environ.get("S3_PUBLIC_DOMAIN", "").strip()
    if not _signe and not _domaine:
        raise RuntimeError(
            "MEDIA_BACKEND=s3 exige soit S3_SIGNED_URLS=true (bucket privé), "
            "soit S3_PUBLIC_DOMAIN (ex. pub-xxxx.r2.dev) pour un bucket public."
        )
    STORAGES = {
        "default": {"BACKEND": "config.storages.S3MediaStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    }
    if not _signe:
        # Les URL absolues des médias (https://domaine/produits/…) viennent
        # du storage ; MEDIA_URL n'est utile qu'aux chemins relatifs.
        MEDIA_URL = "https://" + _domaine + "/"

# --- Paiement : le mode simulation est INTERDIT en production ---------------
# SEC-010 (audit 2026-12) : en mode « simulation », l'endpoint
# /payments/<id>/simulation/ permet à tout acheteur de « payer » une
# commande sans argent réel. Un refus explicite au démarrage vaut mieux
# qu'une ouverture accidentelle au public.
if (
    os.environ.get("PAYDUNYA_MODE", "simulation") == "simulation"
    and os.environ.get("AUTORISER_PAIEMENT_SIMULATION", "") != "true"
):
    raise RuntimeError(
        "PAYDUNYA_MODE=simulation est interdit en production "
        "(tout acheteur pourrait « payer » gratuitement). "
        "Utilisez PAYDUNYA_MODE=test (sandbox) ou live, "
        "ou définissez AUTORISER_PAIEMENT_SIMULATION=true explicitement "
        "pour un environnement de démonstration assumé."
    )
