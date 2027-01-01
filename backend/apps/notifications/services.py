"""Règles métier des notifications — les vues ne décident rien.

Conventions du lot :
  N-1  une notification n'appartient qu'à son propriétaire — un
       identifiant d'autrui (ou inconnu) reçoit le 404 générique
       (CDC §14 : rien ne fuit) ;
  N-2  la création est « best effort » : l'appelant (chat du lot 12,
       plus tard commandes et litiges) ne doit JAMAIS échouer parce
       que la notification a échoué.
"""

from django.core.exceptions import ValidationError

from .models import Notification

PLAFOND_LISTE = 50  # la cloche n'affiche que les 50 dernières


def _erreur(message, statut=400):
    """ValidationError avec le statut HTTP attendu par la vue (lot 12)."""
    erreur = ValidationError(message)
    erreur.statut_http = statut
    return erreur


def notifier(user, type_notification, titre, corps="", url=""):
    """N-2 : crée la notification sans jamais remonter l'erreur.

    Feuille de route 3.2 : les types du cycle de vie d'une commande
    partent AUSSI sur WhatsApp (si l'utilisateur a un téléphone vérifié
    et que le canal est activé) — même discipline best effort.
    """
    try:
        notification = Notification.objects.create(
            user=user,
            type_notification=type_notification,
            titre=titre[:200],
            corps=corps,
            url=url[:300],
        )
    except Exception:  # noqa: BLE001 — volontairement large (N-2)
        return None
    if type_notification in ("maj_commande", "nouveau_litige"):
        try:
            from apps.whatsapp.services import notifier_whatsapp_si_pertinent

            notifier_whatsapp_si_pertinent(
                user, type_notification, titre, corps
            )
        except Exception:  # noqa: BLE001 — le relais n'est jamais fatal
            pass
    return notification


def liste_de(user):
    """Les 50 dernières notifications du compte (ordre décroissant)."""
    return list(Notification.objects.filter(user=user)[:PLAFOND_LISTE])


def marquer_lue(user, notification_id):
    """N-1 : 404 générique pour un identifiant d'autrui ou inconnu."""
    notification = Notification.objects.filter(pk=notification_id).first()
    if notification is None or notification.user_id != user.id:
        raise _erreur("Introuvable ou non autorisée.", 404)
    if not notification.lu:
        notification.lu = True
        notification.save(update_fields=["lu"])
    return notification


def tout_marquer_lu(user):
    """Rend tout lu ; renvoie le nombre de notifications touchées."""
    return Notification.objects.filter(user=user, lu=False).update(lu=True)
