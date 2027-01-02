# -*- coding: utf-8 -*-
"""Canal WhatsApp Business Cloud API — feuille de route 3.2.

« WhatsApp étant un canal de communication majeur au Sénégal » : les
notifications clés du cycle de vie d'une commande partent AUSSI sur
WhatsApp, en plus de la cloche in-app (feuille de route 2.3 : les types
« paiement confirmé », « commande expédiée », « livraison effectuée »,
« litige ouvert ou résolu » — complétés par ce lot).

W-1  PILOTÉ PAR L'ENVIRONNEMENT : rien n'est envoyé tant que
     WHATSAPP_ACTIF n'est pas vrai (et le token / l'ID de numéro
     renseignés). L'intégration est PRÊTE : la mise en service est une
     variable d'environnement, pas un déploiement ;
W-2  BEST EFFORT (même discipline que notifier(), N-2) : un échec
     d'envoi — token invalide, quota Meta, réseau — ne fait JAMAIS
     échouer l'action métier qui l'a déclenché. Tout est journalisé ;
W-3  MESSAGES TEMPLATES uniquement : Meta n'autorise une entreprise à
     INITIER une conversation que via un template approuvé (les
     réponses libres sont réservées à la fenêtre de service de 24 h).
     Deux templates à créer dans le tableau de bord Meta (texte exact
     dans docs/WHATSAPP.md) : maj_commande, litige — l'éditeur Meta
     n'accepte plus que des variables NOMMÉES ({{titre}}, {{detail}}),
     jamais en tête ni en fin de modèle ; l'envoi porte donc un
     parameter_name par valeur (doc Meta « named parameters ») ;
W-4  DESTINATAIRE : uniquement un utilisateur dont le téléphone est
     RENSEIGNÉ et VÉRIFIÉ (is_phone_verified) — pas de message sur un
     numéro non confirmé (anti-spam / anti-usurpation). Les comptes
     invités (3.3) sont vérifiés par construction : ils reçoivent le
     suivi de leur commande sur WhatsApp, leur seul canal ;
W-5  un SEUL point de sortie HTTP (envoyer_message_template) : le jour
     où Meta change de version d'API, c'est ici et seulement ici.
"""

import json
import logging
import re
import urllib.error
import urllib.request

from django.conf import settings

LOGGER = logging.getLogger("hoolaare.whatsapp")


def _numero_whatsapp(brut):
    """Le numéro au format Meta : chiffres uniquement, indicatif inclus
    (+221 77 123 45 67 → 221771234567). '' si trop court."""
    chiffres = re.sub(r"\D", "", str(brut or ""))
    return chiffres if len(chiffres) >= 8 else ""


def _parametres(type_notification, titre, corps):
    """Les paramètres NOMMÉS du template pour ce type — ou None si ce
    type ne part pas sur WhatsApp (W-3 : la liste est volontairement
    courte, chaque message initiateur est facturé par Meta).

    Retour : [(nom_de_variable, valeur), ...] — les noms correspondent
    aux variables du template Meta ({{titre}}, {{detail}}) ; le corps
    contient déjà référence + statut, formaté par l'émetteur."""
    if type_notification in ("maj_commande", "nouveau_litige"):
        return [("titre", titre[:60]), ("detail", (corps or "")[:600])]
    return None


def envoyer_message_template(numero, slug, parametres):
    """POST Graph API → messages (template). Best effort (W-2, W-5).

    Retour True/False — jamais d'exception vers l'appelant.
    """
    conf = getattr(settings, "WHATSAPP", {})
    if not conf.get("ACTIF"):
        return False
    if not conf.get("TOKEN") or not conf.get("PHONE_NUMBER_ID"):
        LOGGER.warning("WhatsApp inactif : token ou ID de numéro manquant.")
        return False
    destinataire = _numero_whatsapp(numero)
    if not destinataire:
        return False
    # urllib (stdlib), même discipline que apps.payments.paydunya :
    # le projet n'ajoute AUCUNE dépendance pour ce canal.
    requete = urllib.request.Request(
        f"{conf['API_BASE']}/{conf['VERSION']}/{conf['PHONE_NUMBER_ID']}/messages",
        data=json.dumps(
            {
                "messaging_product": "whatsapp",
                "to": destinataire,
                "type": "template",
                "template": {
                    "name": slug,
                    "language": {"code": "fr"},
                    "components": [
                        {
                            "type": "body",
                            # Variables nommées : chaque valeur porte le
                            # nom de la variable du template Meta
                            # ({{titre}}, {{detail}}) — le positionnel
                            # pur n'est plus accepté par l'éditeur.
                            "parameters": [
                                {
                                    "type": "text",
                                    "parameter_name": nom,
                                    "text": str(valeur),
                                }
                                for nom, valeur in parametres
                            ],
                        }
                    ],
                },
            }
        ).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + conf["TOKEN"],
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(requete, timeout=15) as reponse:
            reponse.read()
        return True
    except urllib.error.HTTPError as erreur:
        detail = ""
        try:
            detail = erreur.read().decode("utf-8", "replace")[:200]
        except Exception:  # noqa: BLE001
            pass
        LOGGER.warning(
            "WhatsApp : échec d'envoi (HTTP %s) — %s", erreur.code, detail
        )
        return False
    except Exception:  # noqa: BLE001 — W-2 : best effort
        LOGGER.exception("WhatsApp : envoi impossible (réseau ?).")
        return False


def notifier_whatsapp_si_pertinent(user, type_notification, titre, corps):
    """Le relais WhatsApp d'une notification in-app — appelé par
    apps.notifications.services.notifier (W-4 sur le destinataire)."""
    try:
        if user is None or user.is_anonymous:
            return False
        if not getattr(user, "phone", ""):
            return False
        if not getattr(user, "is_phone_verified", False):
            return False  # W-4
        parametres = _parametres(type_notification, titre, corps)
        if parametres is None:
            return False  # ce type ne part pas sur WhatsApp (W-3)
        return envoyer_message_template(
            user.phone,
            "maj_commande" if type_notification == "maj_commande" else "litige",
            parametres,
        )
    except Exception:  # noqa: BLE001 — W-2
        LOGGER.exception("WhatsApp : relais de notification impossible.")
        return False
