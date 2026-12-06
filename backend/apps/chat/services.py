"""Règles métier du chat (C-1..C-6) — les vues ne décident rien.

Deux défenses en profondeur héritées du CDC §14 :
  - le texte passe par nettoyer_texte() (anti-XSS stocké, borné) ;
  - les vocaux sont validés au binaire près : extension connue, taille
    plafonnée, SIGNATURE du conteneur (EBML WebM, OggS, ftyp MP4, MPEG
    audio) — un .txt renommé .webm est refusé.
Toutes les erreurs sont des ValidationError : la vue les traduit en
400/403/404 avec le statut prévu (un tiers reçoit toujours le 404
générique — l'existence d'une conversation d'autrui ne fuit pas).
"""

import os

from django.core.exceptions import ValidationError
from django.db.models import Q

from apps.core.validation import nettoyer_texte

from .models import Message

TEXTE_MAX = 2000                       # borne du nettoyeur (C-3)
VOCAL_TAILLE_MAX = 5 * 1024 * 1024     # 5 Mo — aligné sur FILE_UPLOAD_MAX_MEMORY_SIZE
VOCAL_DUREE_MAX = 300                  # 5 min côté serveur (le front coupe à 120 s)

EXTENSIONS_VOCAL = (".webm", ".ogg", ".oga", ".m4a", ".mp4", ".mp3")

# Signature binaire par extension : un contenu qui ne colle pas est refusé.
def _signature_valide(ext, tete):
    if ext in (".webm",):
        return tete[:4] == b"\x1a\x45\xdf\xa3"          # EBML (conteneur WebM)
    if ext in (".ogg", ".oga"):
        return tete[:4] == b"OggS"                      # conteneur Ogg
    if ext in (".m4a", ".mp4"):
        return len(tete) >= 8 and tete[4:8] == b"ftyp"  # conteneur MP4
    if ext == ".mp3":
        return tete[:3] == b"ID3" or (
            len(tete) >= 2 and tete[0] == 0xFF and (tete[1] & 0xE0) == 0xE0
        )
    return False


def _erreur(message, statut=400):
    """ValidationError avec le statut HTTP attendu par la vue."""
    erreur = ValidationError(message)
    erreur.statut_http = statut
    return erreur


def produit_publie(produit_id):
    """Le produit doit exister et être publié (on ne discute pas un brouillon)."""
    from apps.catalog.models import Product

    try:
        produit = Product.objects.get(pk=int(produit_id))
    except (Product.DoesNotExist, TypeError, ValueError):
        raise _erreur("Produit introuvable.", 404)
    if produit.statut != "publie":
        raise _erreur("Produit introuvable.", 404)
    return produit


def _valider_vocal(audio, duree):
    """Extension + taille + signature binaire + durée (C-3)."""
    if audio is None:
        return
    if audio.size > VOCAL_TAILLE_MAX:
        raise _erreur("Vocal trop volumineux (5 Mo maximum).")
    ext = os.path.splitext(audio.name or "")[1].lower()
    if ext not in EXTENSIONS_VOCAL:
        raise _erreur(
            "Format vocal non accepté (webm, ogg, m4a, mp4 ou mp3 attendus)."
        )
    tete = audio.read(16)
    audio.seek(0)
    if not _signature_valide(ext, tete):
        raise _erreur(
            "Le contenu du fichier ne correspond pas à un vocal valide."
        )
    if duree is not None and not (1 <= int(duree) <= VOCAL_DUREE_MAX):
        raise _erreur("Durée du vocal invalide (1 à 300 secondes).")


def _notifier_destinataire(message):
    """Lot 13 — prévient le destinataire via l'app notifications.

    Import paresseux à l'intérieur de la fonction : aucun cycle
    possible (notifications ne connaît pas chat) et chat reste
    montable même si l'app notifications était retirée. La création
    est best effort (N-2) : un échec de notification n'annule
    jamais le message.
    """
    try:
        from apps.notifications.services import notifier
    except Exception:  # noqa: BLE001
        return
    extrait = (message.content or "")[:140]
    notifier(
        message.receiver,
        "nouveau_message",
        titre="Nouveau message de "
        + (message.sender.username or message.sender.email),
        corps=extrait or "Message vocal",
        url="/produit/" + str(message.produit_id)
        + "?chat=1&avec=" + str(message.sender_id),
    )


def envoyer_message(user, produit_id, content, audio=None, duree=None):
    """POST — acheteur (ou visiteur connecté) → vendeur du produit (C-1/C-2)."""
    produit = produit_publie(produit_id)
    vendeur = produit.store.seller
    if user.id == vendeur.id:
        raise _erreur(
            "Vous êtes le vendeur de ce produit — retrouvez vos acheteurs "
            "dans « Messages »."
        )
    texte = nettoyer_texte(content, longueur_max=TEXTE_MAX)
    if not texte and audio is None:
        raise _erreur("Message vide : écrivez un texte ou enregistrez un vocal.")
    if texte and audio is not None:
        raise _erreur(
            "Un message est soit du texte, soit un vocal — pas les deux."
        )
    _valider_vocal(audio, duree)
    message = Message.objects.create(
        produit=produit,
        sender=user,
        receiver=vendeur,
        content=texte,
        audio=audio,
        duree=duree,
    )
    _notifier_destinataire(message)
    return message


def message_du_participant(user, message_id):
    """Charge un message si l'utilisateur est sender OU receiver (C-4)."""
    try:
        message = Message.objects.select_related(
            "produit", "produit__store__seller", "sender", "receiver"
        ).get(pk=int(message_id))
    except (Message.DoesNotExist, TypeError, ValueError):
        raise _erreur("Message introuvable.", 404)
    if message.sender_id != user.id and message.receiver_id != user.id:
        raise _erreur("Message introuvable.", 404)  # 404 générique : rien ne fuit
    return message


def modifier_message(user, message_id, content):
    """PATCH — l'expéditeur corrige son TEXTE (les vocaux ne se modifient pas)."""
    message = message_du_participant(user, message_id)
    if message.sender_id != user.id:
        raise _erreur("Seul l'expéditeur peut modifier son message.", 403)
    if message.audio:
        raise _erreur("Un vocal ne peut pas être modifié — supprimez-le et renvoyez-en un.")
    texte = nettoyer_texte(content, longueur_max=TEXTE_MAX)
    if not texte:
        raise _erreur("Le message ne peut pas être vide.")
    message.content = texte
    message.est_modifie = True
    message.save()
    return message


def supprimer_message(user, message_id):
    """DELETE — l'expéditeur retire son message (texte ou vocal) de la discussion."""
    message = message_du_participant(user, message_id)
    if message.sender_id != user.id:
        raise _erreur("Seul l'expéditeur peut supprimer son message.", 403)
    message.delete()


def _id_ou_erreur(valeur):
    """Parse un identifiant de query string ; invalide = 404 générique.

    Un ?avec= forgé (« abc », négatif…) ne doit jamais lever un
    ValueError 500 : l'erreur reste une 404 sans information (CDC §14).
    """
    try:
        identifiant = int(valeur)
    except (TypeError, ValueError):
        raise _erreur("Conversation introuvable.", 404)
    if identifiant < 1:
        raise _erreur("Conversation introuvable.", 404)
    return identifiant


def conversation_de(user, produit_id, avec_id=None):
    """GET — les messages d'UNE conversation (produit, user, avec).

    C-1 : l'un des deux participants doit être le vendeur du produit.
    L'acheteur n'a pas à fournir `avec` (c'est le vendeur) ; le vendeur
    choisit l'acheteur avec qui lire (`avec` requis). Un `avec` fourni
    par l'acheteur qui désigne le vendeur est accepté (lien /messages).
    Au passage, les messages reçus sont marqués lus (C-6).
    """
    produit = produit_publie(produit_id)
    vendeur = produit.store.seller

    avec_num = None
    if avec_id not in (None, ""):
        avec_num = _id_ou_erreur(avec_id)

    if user.id == vendeur.id:
        # Le vendeur lit une conversation : il choisit l'acheteur.
        if avec_num is None:
            raise _erreur(
                "Indiquez l'acheteur avec qui ouvrir la conversation (?avec=<id>)."
            )
        if avec_num == user.id:
            raise _erreur("Conversation introuvable.", 404)
        messages = Message.objects.filter(
            produit=produit, sender_id=avec_num, receiver=user
        ).order_by("created_at")
        avec_effectif = avec_num
    elif avec_num is None or avec_num == vendeur.id:
        # L'acheteur lit sa discussion avec le vendeur (avec implicite,
        # ou explicite via le deep-link de la page /messages).
        messages = Message.objects.filter(
            produit=produit, sender=user, receiver=vendeur
        ).order_by("created_at")
        avec_effectif = vendeur.id
    else:
        # Deux non-vendeurs : pas une conversation de chat (C-1) — 404.
        raise _erreur("Conversation introuvable.", 404)

    # C-6 : le destinataire qui charge la conversation a « lu ».
    messages.filter(receiver=user, is_read=False).update(is_read=True)
    return produit, avec_effectif, list(messages)


def conversations_de(user):
    """GET — toutes les conversations de l'utilisateur, la plus récente d'abord.

    Pour chaque (produit, interlocuteur) : titre du produit, boutique,
    interlocuteur, extrait du dernier message, compteur de non-lus.
    Volumes MVP : le regroupement se fait en mémoire sur les messages de
    l'utilisateur (index Meta sur produit/sender/receiver).
    """
    messages = (
        Message.objects.filter(Q(sender=user) | Q(receiver=user))
        .select_related("produit", "sender", "receiver", "produit__store")
        .order_by("created_at", "id")
    )
    groupes = {}
    for message in messages:
        interlocuteur = (
            message.receiver if message.sender_id == user.id else message.sender
        )
        cle = (message.produit_id, interlocuteur.id)
        groupe = groupes.get(cle)
        if groupe is None:
            groupe = {
                "produit_id": message.produit_id,
                "produit_titre": message.produit.title,
                "boutique": message.produit.store.name,
                "interlocuteur_id": interlocuteur.id,
                "interlocuteur_nom": interlocuteur.username,
                "dernier_extrait": message.content,
                "dernier_vocal": bool(message.audio),
                "dernier_mien": message.sender_id == user.id,
                "non_lus": 0,
                "dernier_le": message.created_at.isoformat(),
            }
            groupes[cle] = groupe
        else:
            groupe["dernier_extrait"] = message.content
            groupe["dernier_vocal"] = bool(message.audio)
            groupe["dernier_mien"] = message.sender_id == user.id
            groupe["dernier_le"] = message.created_at.isoformat()
        if message.receiver_id == user.id and not message.is_read:
            groupe["non_lus"] += 1
    return sorted(groupes.values(), key=lambda g: g["dernier_le"], reverse=True)
