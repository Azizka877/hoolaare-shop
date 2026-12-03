"""Client HTTP PayDunya — PAR/Checkout API (stdlib uniquement).

Pourquoi un client maison plutôt que le SDK pip « paydunya » : le projet
n'ajoute pas de dépendance non auditable pour une intégration qui tient
en deux appels (création de facture, confirmation de facture). Les
endpoints et les entêtes suivent la documentation officielle :
  https://developers.paydunya.com/doc/EN/

Modes (settings.PAYDUNYA["MODE"]) :
  - "test"       : sandbox app.paydunya.com/sandbox-api/v1/… (clés test)
  - "live"       : production app.paydunya.com/api/v1/… (clés live)
  - "simulation" : AUCUN appel réseau — flux interne de démonstration
                   (QA locale sans compte PayDunya).

Sécurité (CDC §13.1) :
  - les clés vivent uniquement dans les variables d'environnement ;
  - les numéros de téléphone / identifiants de portefeuille ne transitent
    JAMAIS par nos serveurs : l'acheteur paie sur la page hébergée par le
    prestataire (url_facture), nous ne recevons que le token ;
  - le montant envoyé au prestataire est relu de la commande (RG-01).
"""

import hashlib
import json
import urllib.error
import urllib.request
from decimal import Decimal

from django.conf import settings

# Endpoints documentés (PAR = « Payment With Redistribution » = checkout).
_CHEMIN_CREATION = "{base}{racine}/setup-payment"
_CHEMIN_CONFIRMATION = "{base}{racine}/checkout/invoice/{token}"
_RACINES = {"test": "/sandbox-api/v1", "live": "/api/v1"}


class ErreurPrestataire(Exception):
    """Le prestataire n'a pas répondu comme attendu (réseau, 4xx/5xx)."""


def _configuration():
    return settings.PAYDUNYA


def _entetes():
    conf = _configuration()
    return {
        "Content-Type": "application/json",
        "PAYDUNYA-MASTER-KEY": conf["MASTER_KEY"],
        "PAYDUNYA-PRIVATE-KEY": conf["PRIVATE_KEY"],
        "PAYDUNYA-TOKEN": conf["TOKEN"],
    }


def _requete(method, url, corps=None):
    """POST/GET JSON avec timeout court — aucune exception ne fuite."""
    donnees = json.dumps(corps).encode("utf-8") if corps is not None else None
    requete = urllib.request.Request(
        url, data=donnees, headers=_entetes(), method=method
    )
    try:
        with urllib.request.urlopen(requete, timeout=_configuration()["TIMEOUT"]) as reponse:
            return json.loads(reponse.read().decode("utf-8"))
    except urllib.error.HTTPError as erreur:
        try:
            detail = erreur.read().decode("utf-8", "replace")[:300]
        except Exception:
            detail = ""
        raise ErreurPrestataire(f"HTTP {erreur.code} — {detail}") from erreur
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as erreur:
        raise ErreurPrestataire(f"Prestataire injoignable : {erreur}") from erreur


def _verifier_mode():
    mode = _configuration()["MODE"]
    if mode == "simulation":
        raise ErreurPrestataire("Appel réseau interdit en mode simulation.")
    if mode not in _RACINES:
        raise ErreurPrestataire(f"Mode prestataire inconnu : {mode!r}")
    return mode


def creer_facture(commande, lignes, *, url_retour, url_annulation, url_callback):
    """Crée la facture PayDunya d'une commande (RG-01 : instantanés).

    lignes : OrderItem de la commande — titre/prix/quantité viennent des
    colonnes figées RG-01, jamais de la fiche produit actuelle.
    Retour : (token, url_facture).
    """
    mode = _verifier_mode()
    conf = _configuration()
    url = _CHEMIN_CREATION.format(base=conf["API_BASE"], racine=_RACINES[mode])
    articles = [
        {
            "name": ligne.titre[:120],
            "quantity": ligne.quantite,
            "unit_price": str(ligne.prix_unitaire.quantize(Decimal("1"))),
            "total_price": str((ligne.prix_unitaire * ligne.quantite).quantize(Decimal("1"))),
        }
        for ligne in lignes
    ]
    corps = {
        "invoice": {
            "items": articles,
            "total_amount": str(commande.total.quantize(Decimal("1"))),
            "description": f"Commande {commande.reference} — Hoolaare Shop (fonds protégés)",
        },
        "store": {"name": conf["STORE_NAME"]},
        "custom_data": {"commande": commande.reference, "canal": commande.pk},
        "actions": {
            "cancel_url": url_annulation,
            "return_url": url_retour,
            "callback_url": url_callback,
        },
    }
    reponse = _requete("POST", url, corps)
    token = reponse.get("token")
    url_facture = reponse.get("response_text")  # URL de la page de paiement
    if reponse.get("response_code") != "00" or not token or not url_facture:
        raise ErreurPrestataire(
            f"Création refusée : {reponse.get('description') or reponse}"
        )
    return token, url_facture


def confirmer_facture(token):
    """Relecture serveur-à-serveur d'une facture (RG-02, source de vérité).

    Retour : dict {statut, total_amount, receipt_url} ou None si la
    facture est introuvable côté prestataire.
    """
    mode = _verifier_mode()
    conf = _configuration()
    url = _CHEMIN_CONFIRMATION.format(
        base=conf["API_BASE"], racine=_RACINES[mode], token=token
    )
    try:
        reponse = _requete("GET", url)
    except ErreurPrestataire as erreur:
        if "HTTP 404" in str(erreur):
            return None
        raise
    return {
        "statut": str(reponse.get("status") or "").lower(),  # completed/pending/cancelled
        "total_amount": reponse.get("total_amount"),
        "receipt_url": reponse.get("receipt_url") or "",
    }


def verifier_hash(hash_recu, token):
    """Vérifie la signature du callback IPN.

    PayDunya envoie dans l'IPN un « hash » calculé côté prestataire à
    partir de la master key du marchand. Selon les versions des clients
    officiels, l'algorithme est MD5(master_key + token) ou
    SHA-256(master_key + token) : on accepte l'un OU l'autre, et la
    décision finale reste la relecture serveur-à-serveur (RG-02) — un
    callback forgé ne peut jamais payer une commande.
    """
    master = _configuration()["MASTER_KEY"]
    matiere = f"{master}{token}".encode("utf-8")
    candidats = (
        hashlib.md5(matiere).hexdigest(),
        hashlib.sha256(matiere).hexdigest(),
    )
    if not hash_recu:
        return False
    recu = str(hash_recu).strip().lower()
    return recu in (c.lower() for c in candidats)
