"""Stockage S3-compatible pour les médias produits et les pièces jointes.

Pourquoi : le disque du conteneur Render (plan gratuit) est ÉPHÉMÈRE.
Chaque redéploiement (ou redémarrage après mise en veille) efface tout
ce qui a été écrit dans MEDIA_ROOT — les photos et vidéos publiées par
les vendeurs disparaîtraient. On délègue donc le stockage à un bucket
S3-compatible persistant :

  - Backblaze B2  : https://s3.<region>.backblazeb2.com
  - Cloudflare R2 : https://<account_id>.r2.cloudflarestorage.com
  - AWS S3        : https://s3.<region>.amazonaws.com

Le basculement est contrôlé par MEDIA_BACKEND=s3 dans prod.py ; sans
cette variable, Django écrit sur le disque local (dev, docker-compose).

Deux modes de LECTURE (S3_SIGNED_URLS) :
  - "false" (défaut) : bucket PUBLIC, URL fixes via le domaine public
    (S3_PUBLIC_DOMAIN, ex. pub-xxxx.r2.dev ou f000.../file/bucket).
  - "true"  : bucket PRIVÉ, chaque URL est SIGNÉE (S3 SigV4) avec une
    validité de 6 jours (le maximum autorisé est 7). C'est la voie sans
    carte bancaire chez Backblaze : seuls les buckets publics exigent un
    historique de paiement ou un dépôt unique de 1 $. Les URL signées
    sont régénérées à chaque réponse de l'API, donc toujours fraîches.

Variables d'environnement attendues (configurées dans le dashboard Render) :
  S3_BUCKET_NAME       nom du bucket (ex. hoolaare-medias)
  S3_ENDPOINT_URL      endpoint S3 du fournisseur (ex. https://s3.eu-central-003.backblazeb2.com)
  S3_ACCESS_KEY_ID     clé générée côté fournisseur
  S3_SECRET_ACCESS_KEY secret généré côté fournisseur
  S3_REGION            région du bucket (ex. eu-central-003) — OBLIGATOIRE
                       pour B2, la signature S3 vérifie la région
  S3_SIGNED_URLS       "true" pour un bucket privé (B2 sans carte)
  S3_PUBLIC_DOMAIN     domaine public en lecture (mode public uniquement,
                       ex. pub-xxxx.r2.dev ou f000.backblazeb2.com/file/hoolaare-medias)
"""

import os

from storages.backends.s3boto3 import S3Boto3Storage


class S3MediaStorage(S3Boto3Storage):
    """Bucket S3-compatible en lecture. file.url renvoie soit une URL
    publique fixe, soit une URL signée selon S3_SIGNED_URLS."""

    access_key = os.environ.get("S3_ACCESS_KEY_ID", "")
    secret_key = os.environ.get("S3_SECRET_ACCESS_KEY", "")
    bucket_name = os.environ.get("S3_BUCKET_NAME", "")
    endpoint_url = os.environ.get("S3_ENDPOINT_URL", "")
    region_name = os.environ.get("S3_REGION", "auto")
    addressing_style = "path"

    _mode_signe = os.environ.get("S3_SIGNED_URLS", "") == "true"

    # En mode signé le host utilisé est celui de l'endpoint (bucket dans
    # le chemin) : la signature est calculée sur ce host précis.
    custom_domain = None if _mode_signe else (
        os.environ.get("S3_PUBLIC_DOMAIN", "") or None
    )
    # Jamais d'écrasement silencieux : en cas de collision de nom,
    # django-storages ajoute un suffixe aléatoire au fichier.
    file_overwrite = False
    # R2 et B2 ne gèrent pas les ACL S3 : ne rien envoyer.
    default_acl = None
    # Bucket public : URL non signées. Bucket privé : URL signées.
    querystring_auth = _mode_signe
    # 6 jours = marge sous le maximum de 7 jours autorisé par S3 SigV4.
    querystring_expire = 60 * 60 * 24 * 6
