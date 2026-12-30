"""Vue d'ensemble de la plateforme — tableau de bord global (CDC §9).

Le MVP du CDC §16 se clôt avec la « décision admin » : ce lot expose le
tableau de bord global RG-10 (utilisateurs, boutiques, commandes,
montants en attente, reversements, remboursements et litiges). La
gestion fine des litiges (centre de résolution : liste, examen,
tranchement motivé) reste dans apps.disputes — une seule implémentation,
pas de duplication des règles RG-05/06/10.

Sécurité :
  - authentification obligatoire + rôle « admin » ou is_staff via
    disputes.services.est_admin (source unique du contrôle RG-10) ;
  - READ-ONLY : aucun état métier n'est modifié ici ;
  - les montants sont des agrégats SQL (RG-01 : jamais recalculés côté
    front), rendus en float pour le JSON ;
  - RG-08 : les statuts commande / paiement / livraison / reversement
    restent DISTINCTS — chaque montant est dérivé d'un champ source et
    d'un seul.
"""

from django.contrib.auth import get_user_model
from django.db.models import Count, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.disputes.models import Litige, Remboursement
from apps.disputes.services import est_admin  # source unique du rôle RG-10
from apps.orders.models import Order
from apps.payments.models import Paiement
from apps.reports.models import Signalement
from apps.shipments.models import Livraison
from apps.stores.models import Store


def _somme(queryset, champ):
    """Somme SQL d'un montant en float (0.0 si aucun enregistrement)."""
    total = queryset.aggregate(total=Sum(champ))["total"]
    return float(total) if total is not None else 0.0


def _compter_par(queryset, champ):
    """Compteurs {valeur: nombre} d'un champ — dictionnaire stable."""
    lignes = queryset.values(champ).annotate(total=Count("id")).order_by(champ)
    return {ligne[champ]: ligne["total"] for ligne in lignes}


class VueEnsembleAdminView(APIView):
    """GET /api/v1/admin/overview/ — compteurs du tableau de bord (RG-10)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not est_admin(request.user):
            return Response(
                {"detail": "Réservé aux administrateurs (RG-10)."},
                status=status.HTTP_403_FORBIDDEN,
            )

        utilisateur = get_user_model()

        roles = _compter_par(utilisateur.objects.all(), "role")
        boutiques = _compter_par(Store.objects.all(), "statut")
        commandes = _compter_par(Order.objects.all(), "statut")
        litiges = _compter_par(Litige.objects.all(), "statut")
        remboursements = _compter_par(Remboursement.objects.all(), "statut")
        reversements = _compter_par(Livraison.objects.all(), "statut_reversement")
        signalements = _compter_par(Signalement.objects.all(), "statut")

        # Montants — un champ source et un seul par montant (RG-08).
        # Encaissé = paiements confirmés (fonds protégés, RG-02).
        total_encaisse = _somme(
            Paiement.objects.filter(statut=Paiement.Statut.CONFIRMEE),
            "montant",
        )
        # En attente de reversement = fenêtre d'inspection en cours
        # (« aucun ») ou demande envoyée au prestataire (« demande »).
        en_attente_reversement = _somme(
            Livraison.objects.filter(
                statut_reversement__in=(
                    Livraison.StatutReversement.AUCUN,
                    Livraison.StatutReversement.DEMANDE,
                )
            ),
            "commande__total",
        )
        # Bloqués par un litige (RG-05) puis reversés au vendeur (RG-04).
        bloques_litige = _somme(
            Livraison.objects.filter(
                statut_reversement=Livraison.StatutReversement.BLOQUE_LITIGE
            ),
            "commande__total",
        )
        total_reverses = _somme(
            Livraison.objects.filter(
                statut_reversement=Livraison.StatutReversement.CONFIRME
            ),
            "commande__total",
        )
        # Remboursements (demandés + confirmés) — idempotence RG-06.
        total_remboursements = _somme(Remboursement.objects.all(), "montant")

        litiges_clos = litiges.get("rembourse", 0) + litiges.get("clos", 0)

        return Response(
            {
                "generes_le": timezone.now().isoformat(),
                "utilisateurs": {
                    "total": utilisateur.objects.count(),
                    "acheteurs": roles.get("acheteur", 0),
                    "vendeurs": roles.get("vendeur", 0),
                    "admins": roles.get("admin", 0),
                },
                "boutiques": {
                    "total": Store.objects.count(),
                    "en_attente": boutiques.get("en_attente", 0),
                    "verifiees": boutiques.get("verifiee", 0),
                    "rejetees": boutiques.get("rejetee", 0),
                    "suspendues": boutiques.get("suspendue", 0),
                },
                "commandes": {
                    "total": Order.objects.count(),
                    "par_statut": commandes,
                },
                "montants": {
                    "total_encaisse": total_encaisse,
                    "en_attente_reversement": en_attente_reversement,
                    "bloques_litige": bloques_litige,
                    "total_reverses": total_reverses,
                    "total_remboursements": total_remboursements,
                },
                "litiges": {
                    "total": Litige.objects.count(),
                    "actifs": Litige.objects.count() - litiges_clos,
                    "par_statut": litiges,
                },
                # Fonctionnalité n°2 : file de modération (CDC §9).
                "signalements": {
                    "total": Signalement.objects.count(),
                    "en_attente": signalements.get("en_attente", 0),
                    "traites": signalements.get("traite", 0),
                    "rejetes": signalements.get("rejete", 0),
                },
                "remboursements": {
                    "total": Remboursement.objects.count(),
                    "par_statut": remboursements,
                },
                "reversements": {
                    "par_statut": reversements,
                },
            }
        )
