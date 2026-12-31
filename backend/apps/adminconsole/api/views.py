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

from decimal import Decimal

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


# --- Transporteurs (feuille de route 3.5) : gestion des zones/relais -------

def _est_admin(user):
    return bool(
        user
        and user.is_authenticated
        and (user.is_staff or user.role == "admin")
    )


class ZonesAdminView(APIView):
    """POST /api/v1/admin/zones/ — crée une zone tarifaire (admin).

    Le corps attendu : nom, cout, delai_indicatif?, point_retrait?
    {nom, adresse, contact?} en une seule passe (créer la zone ET son
    premier relais), ou sans relais.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        from apps.core.validation import nettoyer_texte
        from apps.orders.models import PointRetrait, ZoneLivraison

        if not _est_admin(request.user):
            return Response(
                {"detail": "Réservé aux administrateurs (RG-10)."},
                status=status.HTTP_403_FORBIDDEN,
            )
        nom = nettoyer_texte(request.data.get("nom", ""), longueur_max=100)
        cout = request.data.get("cout")
        try:
            cout = Decimal(str(cout))
        except Exception:
            return Response(
                {"detail": "Indique un coût de livraison valide."}, status=400
            )
        if not nom or cout < 0:
            return Response(
                {"detail": "Nom de zone et coût valide requis."}, status=400
            )
        if ZoneLivraison.objects.filter(nom=nom).exists():
            return Response({"detail": "Cette zone existe déjà."}, status=400)
        zone = ZoneLivraison.objects.create(
            nom=nom,
            cout=cout.quantize(Decimal("0.01")),
            delai_indicatif=nettoyer_texte(
                request.data.get("delai_indicatif", ""), longueur_max=60
            ),
        )
        relais = request.data.get("point_retrait")
        point = None
        if isinstance(relais, dict) and relais.get("nom"):
            point = PointRetrait.objects.create(
                zone=zone,
                nom=nettoyer_texte(relais["nom"], longueur_max=100),
                adresse=nettoyer_texte(
                    relais.get("adresse", ""), longueur_max=500
                ),
                contact=nettoyer_texte(
                    relais.get("contact", ""), longueur_max=30
                ),
            )
        return Response(
            {
                "id": zone.pk,
                "nom": zone.nom,
                "cout": str(zone.cout),
                "delai_indicatif": zone.delai_indicatif,
                "point_cree": point.nom if point else None,
            },
            status=status.HTTP_201_CREATED,
        )


class PointsRetraitAdminView(APIView):
    """POST /api/v1/admin/zones/<id>/points/ — ajoute un relais à une zone."""

    permission_classes = [IsAuthenticated]

    def post(self, request, zone_id):
        from apps.core.validation import nettoyer_texte
        from apps.orders.models import PointRetrait, ZoneLivraison

        if not _est_admin(request.user):
            return Response(
                {"detail": "Réservé aux administrateurs (RG-10)."},
                status=status.HTTP_403_FORBIDDEN,
            )
        zone = ZoneLivraison.objects.filter(pk=zone_id).first()
        if zone is None:
            return Response({"detail": "Zone inconnue."}, status=404)
        nom = nettoyer_texte(request.data.get("nom", ""), longueur_max=100)
        if not nom:
            return Response({"detail": "Nom du relais requis."}, status=400)
        if PointRetrait.objects.filter(zone=zone, nom=nom).exists():
            return Response(
                {"detail": "Ce relais existe déjà dans cette zone."}, status=400
            )
        point = PointRetrait.objects.create(
            zone=zone,
            nom=nom,
            adresse=nettoyer_texte(
                request.data.get("adresse", ""), longueur_max=500
            ),
            contact=nettoyer_texte(
                request.data.get("contact", ""), longueur_max=30
            ),
        )
        return Response(
            {"id": point.pk, "nom": point.nom, "zone": zone.nom},
            status=status.HTTP_201_CREATED,
        )


class DesactiverZoneAdminView(APIView):
    """POST /api/v1/admin/zones/<id>/desactiver/ — retire une zone
    (idempotent). Les commandes passées gardent leurs instantanés."""

    permission_classes = [IsAuthenticated]

    def post(self, request, zone_id):
        from apps.orders.models import ZoneLivraison

        if not _est_admin(request.user):
            return Response(
                {"detail": "Réservé aux administrateurs (RG-10)."},
                status=status.HTTP_403_FORBIDDEN,
            )
        zone = ZoneLivraison.objects.filter(pk=zone_id).first()
        if zone is None:
            return Response({"detail": "Zone inconnue."}, status=404)
        zone.is_active = False
        zone.save(update_fields=["is_active", "updated_at"])
        return Response({"id": zone.pk, "is_active": zone.is_active})
