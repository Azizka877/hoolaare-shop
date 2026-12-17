"""
Settings de TEST — base SQLite en mémoire, zéro réseau, zéro .env.

Pourquoi ce fichier existe (constat du run du 17/12) :
  - `python manage.py test apps` héritait de dev.py, qui lit DATABASE_URL
    dans backend/.env → Django créait puis détruisait une base
    « test_… » sur le serveur distant (Neon) : 64 tests = 13 minutes
    de latence réseau (821 s).
  - Ici : SQLite en mémoire → la suite complète tourne en quelques
    secondes, sur n'importe quelle machine (et dans la CI GitHub
    Actions), sans jamais toucher aux vraies données.

Commande à utiliser à partir de maintenant :
    python manage.py test apps --settings=config.settings.test

NB : on hérite de base.py, PAS de dev.py — un test ne doit jamais
dépendre du .env du développeur ni d'un quelconque serveur.
"""
import os
import tempfile

# --- 0. Anti-piège : DATABASE_URL qui traîne dans l'environnement -----------
# Si une variable de ce nom existe déjà (terminal, CI, machine), on la
# neutralise AVANT tout import pour que rien ne la lise par accident.
os.environ["DATABASE_URL"] = "sqlite://"

from .base import *  # noqa: F401,F403

# --- 1. Base jetable en mémoire ---------------------------------------------
# Cette définition ÉCRASE tout : aucun .env, aucun serveur distant.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

# --- 2. Vitesse : hachage minimal -------------------------------------------
# PBKDF2 (~700 000 itérations) coûte ~0,4 s par utilisateur créé ; les
# tests en créent des dizaines. MD5 est instantané et n'est utilisé QUE
# pendant les tests — la vraie application garde les hashers par défaut.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# --- 3. Throttling : plafonds levés ------------------------------------------
# Le cache des écrêts (locmem) n'est pas vidé entre deux tests : en série,
# les plafonds « 60/min » finissent par faire échouer des tests qui n'ont
# aucun rapport. On conserve les classes (on teste le code réel) mais on
# lève tous les plafonds.
REST_FRAMEWORK = {**REST_FRAMEWORK}
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {
    _scope: "100000/min" for _scope in REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]
}

# --- 4. Médias : dossier temporaire jetable ----------------------------------
# Les tests qui téléversent des images écrivent ici ; le dossier disparaît
# avec la machine, rien ne touche backend/media ni le bucket B2.
MEDIA_URL = "media/"
MEDIA_ROOT = Path(tempfile.gettempdir()) / "hoolaare_media_tests"

# --- 5. TLS : sans objet en test ---------------------------------------------
# Les tests ne doivent jamais exiger https (le client de test parle en
# http sur l'hôte « testserver »).
SECURE_SSL_REDIRECT = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False