"""Paramètres communs à tous les environnements Hoolaare Shop."""
import os
from datetime import timedelta
from pathlib import Path

# backend/ — trois niveaux au-dessus (config/settings/base.py)
BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = os.environ.get(
    "SECRET_KEY",
    "django-insecure-hoolaare-dev-only-change-me",
)

DEBUG = False
ALLOWED_HOSTS = []


_REDIS_URL = os.environ.get("REDIS_URL", "").strip()
CACHES = {
    "default": (
        {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": _REDIS_URL,
        }
        if _REDIS_URL
        else {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "hoolaare-default",
        }
    )
}

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    # Correction lot 8 : « messages » était absent (MessageMiddleware et
    # le contexte admin l'utilisent) → admin.E406 bloquait manage.py.
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Tiers
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",  # SEC-006 : révocation des sessions
    "corsheaders",
    "django_filters",
    "drf_spectacular",
    # Apps métier (1 app = 1 domaine, cf. docs/)
    "apps.core",
    "apps.accounts",
    "apps.stores",
    "apps.catalog",
    "apps.orders",
    "apps.payments",
    "apps.shipments",
    "apps.disputes",
    "apps.notifications",
    "apps.whatsapp",
    "apps.chat",
    "apps.adminconsole",
   
    "apps.reviews",
    "apps.favorites",
    "apps.reports",
    "apps.coupons",  # Niveau 2 : coupons & ventes flash
    "apps.barga",  # Niveau 3 : négociation de prix
    "apps.commissions",  # Niveau 4 : commissions de la plateforme
    "apps.gamification",  # Niveau 3.7 : points, paliers, parrainage, badges
    "apps.guest",  # Niveau 3.3 : achat sans compte avec OTP SMS
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    }
]

WSGI_APPLICATION = "config.wsgi.application"

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    # CDC §14 : « contrôle d'accès par rôle » — par défaut tout est
    # fermé ; chaque vue publique déclare explicitement AllowAny.
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_FILTER_BACKENDS": ("django_filters.rest_framework.DjangoFilterBackend",),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # CDC §14 : « limitation des tentatives, protection contre les abus ».
    # Deux écrêts globaux (par IP anonyme, par utilisateur connecté) et un
    # écran par périmètre (throttle_scope) pour les routes sensibles.
    "DEFAULT_THROTTLE_CLASSES": (
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.ScopedRateThrottle",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "anon": "60/min",        # visiteurs : écran global anti-scraping
        "user": "120/min",       # comptes connectés : confort normal
        "connexion": "8/min",    # brute force sur /auth/token/
        "otp": "5/min",          # émission + vérification OTP
        "inscription": "10/min", # création de comptes en série
        "paiement": "20/min",    # initiation + polling de paiement
        "ipn": "60/min",         # callbacks du prestataire
        "livraison": "60/min",   # consultation + transitions de livraison
        "otp_remise": "10/min",  # vérification + régénération du code de remise
        "litiges": "30/min",     # ouverture, réponses et preuves de litige
        "chat": "120/min",       # polling 10 s + envois (lot 12)
        "signalements": "10/min",  # dépôt de signalements (anti-spam)
        "coupons": "10/min",  # essais de codes promo (anti-énumération)
        "offres": "10/min",  # négociation (anti-spam d'offres)
    },
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Hoolaare Shop API",
    "DESCRIPTION": "Marketplace de confiance au Sénégal — API v1",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# --- JWT (SEC-006, audit 2026-12) --------------------------------------------
# Rotation + blacklist : un refresh token n'est utilisable qu'UNE fois, et
# tout refresh peut être révoqué serveur (changement de mot de passe,
# suppression de compte). L'access token reste court.
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Africa/Dakar"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Sécurité transversale (lot 8, CDC §13.1 + §14) -------------------------

# Les réponses API n'ont rien à faire dans une iframe ni un cadre tiers.
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
# Les fichiers uploadés ne doivent pas être interprétés comme scripts.
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024          # 5 Mo par fichier
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024         # 10 Mo par requête

# Catalogue (feuille de route 2.7 — vidéos produits) : limites d'upload
# PAR TYPE de média. Une vidéo courte de présentation dépasse vite le
# plafond image de 5 Mo — sans limite dédiée, le formulaire vendeur
# annonçait « 50 Mo » et l'API refusait à 5 Mo après l'upload complet.
# Au-delà de FILE_UPLOAD_MAX_MEMORY_SIZE, Django spouole sur un fichier
# temporaire : une vidéo de 50 Mo ne transite jamais par la RAM.
CATALOG = {
    "IMAGE_TAILLE_MAX_MO": 5,
    "VIDEO_TAILLE_MAX_MO": 50,
}
# Empêcher le téléchargement de secrets par un identifiant forgé : les
# erreurs serveur ne renvoient jamais la stack en production.
APPEND_SLASH = True

# --- Paiement (lot 8) — PayDunya, CDC §13.1 -------------------------------
# Tout vient de variables d'environnement : AUCUNE clé dans le code.
# MODE :
#   "simulation" → sandbox local sans compte PayDunya (QA),
#   "test"       → sandbox PayDunya (clés test, https://paydunya.com),
#   "live"       → production (clés live, à activer après validation CDC §14).
PAYDUNYA = {
    "MODE": os.environ.get("PAYDUNYA_MODE", "simulation"),
    "MASTER_KEY": os.environ.get("PAYDUNYA_MASTER_KEY", ""),
    "PRIVATE_KEY": os.environ.get("PAYDUNYA_PRIVATE_KEY", ""),
    "PUBLIC_KEY": os.environ.get("PAYDUNYA_PUBLIC_KEY", ""),
    "TOKEN": os.environ.get("PAYDUNYA_TOKEN", ""),
    "API_BASE": os.environ.get("PAYDUNYA_API_BASE", "https://app.paydunya.com"),
    "STORE_NAME": os.environ.get("PAYDUNYA_STORE_NAME", "Hoolaare Shop"),
    "TIMEOUT": int(os.environ.get("PAYDUNYA_TIMEOUT", "15")),
}

# URL publique du frontend : utilisée pour les URLs de retour/annulation
# du prestataire (le retour navigateur N'A JAMAIS autorité sur le statut,
# RG-02 — il ne fait qu'afficher).
SITE_URL = os.environ.get("SITE_URL", "http://localhost:3000")

# URL publique du backend : utilisée pour l'endpoint IPN transmis au
# prestataire. En développement, un tunnel (ngrok…) peut la remplacer.
API_PUBLIQUE = os.environ.get("API_PUBLIQUE", "http://localhost:8000/api/v1")

# --- WhatsApp Business Cloud API (feuille de route 3.2) --------------------
# Canal de notification du cycle de vie des commandes (3.2). Tant que
# WHATSAPP_ACTIF n'est pas vrai, RIEN n'est envoyé : la mise en service
# se fait par variables d'environnement, sans déploiement (W-1).
#   TOKEN           : token permanent de l'application Meta (système
#                    utilisateur du compte Business) ;
#   PHONE_NUMBER_ID : l'ID du numéro enregistré (PAS le numéro lui-même) ;
#   VERIFY_TOKEN    : le token choisi pour la poignée de main du webhook.
WHATSAPP = {
    "ACTIF": os.environ.get("WHATSAPP_ACTIF", "").lower()
    in ("1", "true", "vrai", "oui"),
    "TOKEN": os.environ.get("WHATSAPP_TOKEN", ""),
    "PHONE_NUMBER_ID": os.environ.get("WHATSAPP_PHONE_NUMBER_ID", ""),
    "VERIFY_TOKEN": os.environ.get("WHATSAPP_VERIFY_TOKEN", ""),
    "API_BASE": "https://graph.facebook.com",
    "VERSION": os.environ.get("WHATSAPP_API_VERSION", "v21.0"),
}

# --- Livraison (lot 9) — OTP de remise, fenêtre d'inspection, CDC §8 ------
# Réglages de sécurité surchargeables par variables d'environnement.
# OTP_TENTATIVES_MAX + OTP_VERROU_MINUTES : anti brute force — au-delà
# de N codes erronés, la vérification est bloquée N minutes (compteur
# en base, journalisé dans EvenementSuivi : une attaque laisse une trace).
LIVRAISONS = {
    "FENETRE_INSPECTION_HEURES": int(
        os.environ.get("LIVRAISONS_FENETRE_HEURES", "48")
    ),
    "OTP_TENTATIVES_MAX": int(os.environ.get("LIVRAISONS_OTP_TENTATIVES", "5")),
    "OTP_VERROU_MINUTES": int(os.environ.get("LIVRAISONS_OTP_VERROU_MINUTES", "15")),
    "OTP_VALIDITE_HEURES": int(os.environ.get("LIVRAISONS_OTP_VALIDITE_HEURES", "24")),
}

# Litiges (lot 10) — délais et validation des preuves (CDC §9, §14).
LITIGES = {
    "DELAI_REPONSE_VENDEUR_HEURES": int(
        os.environ.get("LITIGES_REPONSE_HEURES", "48")
    ),
    "DESCRIPTION_MIN": 15,
    "DECISION_MIN": 20,
    "PIECE_TAILLE_MAX_MO": 5,
    "VIDEO_TAILLE_MAX_MO": 20,
}

# Chat (lot 12) — échanges internes (CDC §12 : « Notification / Message »).
# Les bornes vivent aussi dans services.py ; ici l'écrêtage du périmètre.
CHAT = {
    "THROTTLE": "120/min",  # polling 10 s du front + envois, écrêtage abus
}
