"""Modèles de l'app chat — échanges internes acheteur ↔ vendeur (CDC §12).

CDC §12 (modèle de données) : « Notification / Message — Notifications et,
si retenu, échanges internes ». Retenu au lot 12 : la conversation se noue
AUTOUR D'UN PRODUIT — le visiteur pose ses questions avant d'acheter, le
vendeur répond, l'historique reste rattaché à l'annonce (traçabilité
CDC §2.1 « Manque de traçabilité des échanges »).

Règles propres au chat (conventions internes C-1..C-6, hors liste RG du
CDC qui reste inchangée) :
  C-1  une conversation = (produit, acheteur, vendeur) — l'un des deux
       participants est TOUJOURS le vendeur du produit ;
  C-2  le destinataire est DÉRIVÉ côté serveur (le vendeur propriétaire
       du produit) : personne ne peut initier un échange avec un
       utilisateur arbitraire — le `receiver` du client Wuro Am est
       volontairement abandonné ;
  C-3  un message est du texte OU un vocal (au moins l'un des deux) ;
  C-4  seuls les participants lisent une conversation — un tiers reçoit
       le 404 générique (CDC §14 : rien ne fuit) ;
  C-5  l'expéditeur peut modifier son message texte, supprimer son
       message (texte ou vocal) ;
  C-6  `is_read` passe à vrai quand le destinataire charge la
       conversation (lecture implicite, comportement MVP).
"""

import os

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


def _nom_vocal_sain(nom):
    """Basalise le nom d'origine d'un vocal : aucun chemin, aucun « .. ».

    Défense en profondeur anti path traversal (CDC §14) : le FileField de
    Django gère déjà l'upload_to fixe ; le nom d'origine n'est conservé
    nulle part ici — Django génère un nom sûr sous chat/vocaux/.
    """
    base = os.path.basename(str(nom or "").replace("\\", "/")).strip()
    base = base.replace("..", "").replace("/", "").replace("\\", "")
    return base[:150]


class Message(TimeStampedModel):
    """Un échange autour d'un produit : texte ou vocal (jamais les deux).

    Le receiver est posé par le SERVICE (le vendeur du produit), jamais
    par le client (C-2). Les vocaux passent la validation profondeur :
    extension connue + taille plafonnée + SIGNATURE BINAIRE du conteneur
    (EBML/WebM, OggS, ftyp, MPEG audio) — un fichier renommé ne passe pas.
    """

    produit = models.ForeignKey(
        "catalog.Product",
        on_delete=models.PROTECT,
        related_name="messages",
        verbose_name="Produit concerné",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="messages_envoyes",
        verbose_name="Expéditeur",
    )
    receiver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="messages_recus",
        verbose_name="Destinataire (vendeur du produit)",
    )
    content = models.TextField("Texte", blank=True, default="")
    audio = models.FileField(
        "Message vocal", upload_to="chat/vocaux/%Y/%m/", blank=True, null=True
    )
    duree = models.PositiveIntegerField("Durée du vocal (s)", null=True, blank=True)
    is_read = models.BooleanField("Lu", default=False)
    est_modifie = models.BooleanField("Modifié", default=False)

    class Meta:
        verbose_name = "Message de chat"
        verbose_name_plural = "Messages de chat"
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["produit", "sender", "receiver"]),
            models.Index(fields=["receiver", "is_read"]),
        ]

    def __str__(self):
        extrait = "vocal" if self.audio else (self.content[:30] or "—")
        return f"[P{self.produit_id}] {self.sender} → {self.receiver} : {extrait}"
