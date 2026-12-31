# Hoolaare Shop — API Django (production, Northflank)
# Build context : /backend
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# SEC-011 (audit 2026-12) : settings explicites — sans cette variable, le
# défaut (config.settings) charge les réglages de DÉVELOPPEMENT (DEBUG=True).
ENV DJANGO_SETTINGS_MODULE=config.settings.prod

# psycopg[binary], Pillow et reportlab fournissent des wheels
# pré-compilées : aucun compilateur ni paquet système nécessaire,
# build rapide et léger (Niveau 2.6 : factures PDF sans dépendance native).
COPY requirements/base.txt requirements/
RUN pip install --no-cache-dir -r requirements/base.txt

COPY . .

# gunicorn écoutera sur ce port — à reporter dans Northflank (Ports)
ENV PORT=8000
EXPOSE 8000

# Au démarrage : statiques + migrations + superuser, puis le serveur.
# Les variables d'environnement ne sont injectées qu'au démarrage,
# donc ces étapes ne peuvent pas tourner au build.
CMD ["sh", "-c", "python manage.py collectstatic --noinput && python manage.py migrate --noinput && (python manage.py createsuperuser --noinput || true) && exec gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers ${WEB_CONCURRENCY:-1} --timeout 60"]