"""Tâche d'expiration des fenêtres d'inspection (CDC §5.1, RG-05, RG-06).

Au MVP, sans Celery/Redis (CDC §13 : « phase adaptée »), la tâche est
une commande de gestion appelée périodiquement :

    python manage.py expirer_inspections

En production elle sera branchée sur Celery Beat — la logique vit dans
apps.shipments.services.expirer_fenetres (idempotente : relancer ne
change rien, RG-06). Les commandes EN_LITIGE voient leur reversement
bloqué (RG-05) ; le lot litiges débloquera selon la décision.
"""

from django.core.management.base import BaseCommand

from apps.shipments.services import expirer_fenetres


class Command(BaseCommand):
    help = (
        "Ferme les fenêtres d'inspection expirées et demande le reversement "
        "aux vendeurs (hors litige — RG-05). Idempotent (RG-06)."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--silencieux",
            action="store_true",
            help="N'affiche rien (utile pour un cron).",
        )

    def handle(self, *args, **options):
        traitees = expirer_fenetres()
        if options["silencieux"]:
            return
        if not traitees:
            self.stdout.write("Aucune fenêtre d'inspection à fermer.")
            return
        self.stdout.write(
            f"{len(traitees)} livraison(s) traitée(s) : {', '.join(traitees)}"
        )
