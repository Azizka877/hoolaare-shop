"""Settings par défaut : dev (runserver, shell, makemigrations au quotidien).

Important : Python importe TOUJOURS ce __init__ avant le module de settings
visé — `--settings=config.settings.test` exécute d'abord ce fichier. On ne
charge donc dev que si c'est LUI (ou le défaut) qui est demandé ; sinon on
ne fait rien, pour ne pas planter sur un DATABASE_URL qui traînerait dans
l'environnement ni recharger deux fois les mêmes réglages.
"""
import os

if os.environ.get("DJANGO_SETTINGS_MODULE", "config.settings") == "config.settings":
    from .dev import *  # noqa: F401,F403