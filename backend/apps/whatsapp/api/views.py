# -*- coding: utf-8 -*-
"""Webhook WhatsApp Cloud API (feuille de route 3.2).

Meta POSTE ici les événements (statuts de message, messages entrants).
Deux routes, appelées par Meta SANS session :

  GET  /api/v1/whatsapp/webhook/  — poignée de main de configuration :
       Meta envoie hub.mode=subscribe + hub.verify_token ; si le token
       est celui de l'environnement, on renvoie hub.challenge TEL QUEL
       (texte brut — c'est ce que Meta exige) ;
  POST /api/v1/whatsapp/webhook/  — réception des événements. V1 : tout
       est journalisé puis accusé (200 rapide, Meta rediffuse sinon).
       La V2 (relayer un message entrant vers le chat produit) se
       branchera sur le même endroit, sans toucher au reste.

Aucune règle métier ici : le webhook ne modifie JAMAIS une commande sur
la seule foi d'un POST — les confirmations de paiement passent par
PayDunya (RG-02), jamais par ce canal.
"""

import logging

from django.conf import settings
from django.http import HttpResponse
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

LOGGER = logging.getLogger("hoolaare.whatsapp")


class WebhookWhatsAppView(APIView):
    """Poignée de main + réception des événements Meta."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []  # Meta rediffuse massivement : jamais bloquer

    def get(self, request):
        # Poignée de main de configuration (docs Meta « How to configure
        # Webhooks ») : renvoyer hub.challenge TEL QUEL, texte brut —
        # Meta compare l'octet pour l'octet (pas de JSON, pas de quotes).
        mode = request.query_params.get("hub.mode", "")
        token = request.query_params.get("hub.verify_token", "")
        challenge = request.query_params.get("hub.challenge", "")
        attendu = getattr(settings, "WHATSAPP", {}).get("VERIFY_TOKEN", "")
        if mode == "subscribe" and attendu and token == attendu:
            return HttpResponse(challenge, content_type="text/plain")
        # Token absent/incorrect : refus franc (ce n'est pas nous qui
        # parlons à Meta ici, c'est Meta qui doit se prouver).
        return Response(
            {"detail": "Token de vérification invalide."},
            status=status.HTTP_403_FORBIDDEN,
        )

    def post(self, request):
        """Accusé de réception rapide + journal (V1 : observation)."""
        entree = request.data
        statuts = 0
        messages = 0
        try:
            for element in entree.get("entry", []):
                for changement in element.get("changes", []):
                    valeur = changement.get("value", {})
                    statuts += len(valeur.get("statuses", []))
                    messages += len(valeur.get("messages", []))
        except Exception:  # noqa: BLE001 — un webhook malformé n'est pas notre erreur
            LOGGER.warning("Webhook WhatsApp : payload inattendu — ignoré.")
        LOGGER.info(
            "Webhook WhatsApp : %s statut(s), %s message(s) entrant(s).",
            statuts,
            messages,
        )
        return Response({"recu": True}, status=status.HTTP_200_OK)
