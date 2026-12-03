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
