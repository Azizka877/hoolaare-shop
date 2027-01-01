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


# --- Commissions de la plateforme (feuille de route 4.1) ---------------------
# RG-10 : chaque route recontrôle le rôle admin. Aucun état métier n'est
# modifié ici (les règles de tarification ne sont pas des états RG-08) —
# le CALCUL reste dans apps.commissions.services et l'ÉCRITURE dans
# apps.shipments.Reversement : une seule implémentation, pas de
# duplication du modèle financier.


def _regle_json(regle):
    """Représentation JSON d'une règle de commission (liste admin)."""
    return {
        "id": regle.pk,
        "nom": regle.nom,
        "categorie_id": regle.categorie_id,
        "categorie_nom": regle.categorie.nom if regle.categorie else None,
        "niveau_vendeur": regle.niveau_vendeur,
        "pourcentage": str(regle.pourcentage),
        "montant_fixe": str(regle.montant_fixe),
        "plafond": str(regle.plafond) if regle.plafond is not None else None,
        "minimum": str(regle.minimum) if regle.minimum is not None else None,
        "is_active": regle.is_active,
        "note": regle.note,
        "created_at": regle.created_at,
    }


class CommissionsAdminView(APIView):
    """GET /api/v1/admin/commissions/ — liste des règles de commission
    (dont les désactivées, pour l'historique des tarifs).
    POST — crée une règle : {nom, pourcentage?, montant_fixe?,
    categorie_id?, niveau_vendeur?, plafond?, minimum?, note?}.
    La validation sert du model.full_clean (bornes 0-100, >= 0)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        from apps.commissions.models import Commission

        if not _est_admin(request.user):
            return Response(
                {"detail": "Réservé aux administrateurs (RG-10)."},
                status=status.HTTP_403_FORBIDDEN,
            )
        regles = Commission.objects.select_related("categorie").order_by(
            "-created_at"
        )
        return Response([_regle_json(r) for r in regles])

    def post(self, request):
        from django.core.exceptions import ValidationError

        from apps.commissions.models import Commission
        from apps.core.validation import nettoyer_texte

        if not _est_admin(request.user):
            return Response(
                {"detail": "Réservé aux administrateurs (RG-10)."},
                status=status.HTTP_403_FORBIDDEN,
            )
        nom = nettoyer_texte(request.data.get("nom", ""), longueur_max=120)
        if not nom:
            return Response(
                {"detail": "Le nom de la règle est requis."}, status=400
            )

        def _decimal(champ, defaut=None):
            brut = request.data.get(champ, None)
            if brut in (None, ""):
                return defaut
            try:
                return Decimal(str(brut)).quantize(Decimal("0.01"))
            except Exception:
                return None

        pourcentage = _decimal("pourcentage", Decimal("0"))
        montant_fixe = _decimal("montant_fixe", Decimal("0"))
        plafond = _decimal("plafond")
        minimum = _decimal("minimum")
        if pourcentage is None or montant_fixe is None:
            return Response(
                {"detail": "Pourcentage ou montant fixe invalide."}, status=400
            )
        niveau = request.data.get("niveau_vendeur", None)
        if niveau in (None, ""):
            niveau = None
        else:
            try:
                niveau = int(niveau)
                if not 0 <= niveau <= 3:
                    raise ValueError
            except (TypeError, ValueError):
                return Response(
                    {"detail": "Niveau de vendeur : entier de 0 à 3."}, status=400
                )
        categorie_id = request.data.get("categorie_id", None)
        categorie = None
        if categorie_id not in (None, ""):
            from apps.catalog.models import Category

            categorie = Category.objects.filter(pk=categorie_id).first()
            if categorie is None:
                return Response({"detail": "Catégorie inconnue."}, status=400)
        regle = Commission(
            nom=nom,
            categorie=categorie,
            niveau_vendeur=niveau,
            pourcentage=pourcentage,
            montant_fixe=montant_fixe,
            plafond=plafond,
            minimum=minimum,
            note=nettoyer_texte(request.data.get("note", ""), longueur_max=300),
        )
        try:
            regle.full_clean()
        except ValidationError as erreur:
            detail = "; ".join(
                f"{champ} : {' '.join(msgs)}" for champ, msgs in erreur.message_dict.items()
            )
            return Response({"detail": detail}, status=400)
        regle.save()
        return Response(_regle_json(regle), status=status.HTTP_201_CREATED)


class CommissionEtatAdminView(APIView):
    """POST /api/v1/admin/commissions/<id>/etat/ — active ou désactive
    une règle (body {is_active: bool}, idempotent). Une règle
    désactivée n'est plus retenue pour les NOUVEAUX reversements — les
    reversements déjà écrits gardent leurs montants figés (RG-03/06)."""

    permission_classes = [IsAuthenticated]

    def post(self, request, regle_id):
        from apps.commissions.models import Commission

        if not _est_admin(request.user):
            return Response(
                {"detail": "Réservé aux administrateurs (RG-10)."},
                status=status.HTTP_403_FORBIDDEN,
            )
        regle = Commission.objects.filter(pk=regle_id).first()
        if regle is None:
            return Response({"detail": "Règle inconnue."}, status=404)
        regle.is_active = bool(request.data.get("is_active", not regle.is_active))
        regle.save(update_fields=["is_active", "updated_at"])
        return Response({"id": regle.pk, "is_active": regle.is_active})


class RevenusAdminView(APIView):
    """GET /api/v1/admin/commissions/revenus/ — revenus de la plateforme.

    Base : les reversements CONFIRMÉS uniquement (fonds réellement
    libérés). Séparation claire des revenus (4.1) :
      - gmv : total encaissé (commande.total, frais de livraison inclus) ;
      - brut : lignes produits remisées (base commissionnable) ;
      - commission : revenu plateforme ;
      - net : revenu vendeur.
    Série mensuelle sur les 12 derniers mois (TruncMonth, SQL pur)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        from django.db.models.functions import TruncMonth

        from apps.shipments.models import Reversement

        if not _est_admin(request.user):
            return Response(
                {"detail": "Réservé aux administrateurs (RG-10)."},
                status=status.HTTP_403_FORBIDDEN,
            )
        confirmes = Reversement.objects.filter(
            statut=Reversement.Statut.CONFIRME
        )
        totaux = confirmes.aggregate(
            nombre=Count("id"),
            gmv=Sum("montant"),
            brut=Sum("montant_brut"),
            commission=Sum("commission_montant"),
            net=Sum("montant_net"),
        )
        par_mois = (
            confirmes.annotate(mois=TruncMonth("created_at"))
            .values("mois")
            .annotate(
                nombre=Count("id"),
                commission=Sum("commission_montant"),
                net=Sum("montant_net"),
                brut=Sum("montant_brut"),
            )
            .order_by("mois")[:12]
        )
        def _f(valeur):
            return float(valeur) if valeur is not None else 0.0

        return Response(
            {
                "totaux": {
                    "nombre": totaux["nombre"] or 0,
                    "gmv": _f(totaux["gmv"]),
                    "brut": _f(totaux["brut"]),
                    "commission": _f(totaux["commission"]),
                    "net": _f(totaux["net"]),
                },
                "par_mois": [
                    {
                        "mois": ligne["mois"].strftime("%Y-%m"),
                        "nombre": ligne["nombre"],
                        "brut": _f(ligne["brut"]),
                        "commission": _f(ligne["commission"]),
                        "net": _f(ligne["net"]),
                    }
                    for ligne in par_mois
                ],
            }
        )


# --- Gamification (feuille de route 3.7) : réglage + paliers + top mois ----


def _entier_positif(valeur):
    """Entier >= 0 depuis le JSON client, sinon None (invalide)."""
    if valeur in (None, ""):
        return None
    try:
        resultat = int(valeur)
    except (TypeError, ValueError):
        return None
    return resultat if resultat >= 0 else None


def _regle_gamification_json(regle):
    return {
        "id": regle.pk,
        "is_active": regle.is_active,
        "points_par_1000_fcfa": regle.points_par_1000_fcfa,
        "valeur_point_fcfa": regle.valeur_point_fcfa,
        "points_parrainage_parrain": regle.points_parrainage_parrain,
        "points_parrainage_filleul": regle.points_parrainage_filleul,
        "seuil_reponse_minutes": regle.seuil_reponse_minutes,
        "nb_achats_mois_regulier": regle.nb_achats_mois_regulier,
        "points_regulier_mois": regle.points_regulier_mois,
        "updated_at": regle.updated_at.isoformat(),
    }


class RegleGamificationAdminView(APIView):
    """GET /api/v1/admin/gamification/regle/ — le réglage global du
    programme de fidélité (créé paresseusement avec ses défauts).
    POST — met à jour les champs fournis (réguliers >= 0, validations
    model.full_clean : cohérence seuil/bonus mensuel)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        from apps.gamification.services import regle_active

        if not _est_admin(request.user):
            return Response(
                {"detail": "Réservé aux administrateurs (RG-10)."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return Response(_regle_gamification_json(regle_active()))

    def post(self, request):
        from django.core.exceptions import ValidationError

        from apps.gamification.services import regle_active

        if not _est_admin(request.user):
            return Response(
                {"detail": "Réservé aux administrateurs (RG-10)."},
                status=status.HTTP_403_FORBIDDEN,
            )
        regle = regle_active()
        champs = (
            "is_active",
            "points_par_1000_fcfa",
            "valeur_point_fcfa",
            "points_parrainage_parrain",
            "points_parrainage_filleul",
            "seuil_reponse_minutes",
            "nb_achats_mois_regulier",
            "points_regulier_mois",
        )
        for champ in champs:
            if champ not in request.data:
                continue
            if champ == "is_active":
                regle.is_active = bool(request.data.get(champ))
                continue
            valeur = _entier_positif(request.data.get(champ))
            if valeur is None:
                return Response(
                    {"detail": f"{champ} : entier positif attendu."}, status=400
                )
            setattr(regle, champ, valeur)
        try:
            regle.full_clean()
        except ValidationError as erreur:
            detail = "; ".join(
                f"{c} : {' '.join(m)}" for c, m in erreur.message_dict.items()
            )
            return Response({"detail": detail}, status=400)
        regle.save()
        return Response(_regle_gamification_json(regle))


class PaliersAdminView(APIView):
    """GET /api/v1/admin/gamification/paliers/ — tous les paliers de
    fidélité (dont désactivés). POST — crée {nb_achats, points_bonus} :
    le N-ième achat terminé débloque le bonus (unique : un seul palier
    par rang)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        from apps.gamification.models import PalierFidelite

        if not _est_admin(request.user):
            return Response(
                {"detail": "Réservé aux administrateurs (RG-10)."},
                status=status.HTTP_403_FORBIDDEN,
            )
        paliers = PalierFidelite.objects.all().order_by("nb_achats")
        return Response(
            [
                {
                    "id": p.pk,
                    "nb_achats": p.nb_achats,
                    "points_bonus": p.points_bonus,
                    "is_active": p.is_active,
                }
                for p in paliers
            ]
        )

    def post(self, request):
        from django.core.exceptions import ValidationError

        from apps.gamification.models import PalierFidelite

        if not _est_admin(request.user):
            return Response(
                {"detail": "Réservé aux administrateurs (RG-10)."},
                status=status.HTTP_403_FORBIDDEN,
            )
        nb = _entier_positif(request.data.get("nb_achats"))
        bonus = _entier_positif(request.data.get("points_bonus"))
        if nb is None or nb == 0 or bonus is None or bonus == 0:
            return Response(
                {"detail": "nb_achats et points_bonus : entiers > 0 requis."},
                status=400,
            )
        if PalierFidelite.objects.filter(nb_achats=nb).exists():
            return Response(
                {"detail": f"Un palier existe déjà pour le {nb}ᵉ achat."},
                status=400,
            )
        palier = PalierFidelite(nb_achats=nb, points_bonus=bonus)
        try:
            palier.full_clean()
        except ValidationError as erreur:
            detail = "; ".join(
                f"{c} : {' '.join(m)}" for c, m in erreur.message_dict.items()
            )
            return Response({"detail": detail}, status=400)
        palier.save()
        return Response(
            {
                "id": palier.pk,
                "nb_achats": palier.nb_achats,
                "points_bonus": palier.points_bonus,
                "is_active": palier.is_active,
            },
            status=status.HTTP_201_CREATED,
        )


class PalierEtatAdminView(APIView):
    """POST /api/v1/admin/gamification/paliers/<id>/etat/ — active ou
    désactive un palier (body {is_active}, idempotent). Les bonus déjà
    gagnés restent dans le ledger (RG-03)."""

    permission_classes = [IsAuthenticated]

    def post(self, request, palier_id):
        from apps.gamification.models import PalierFidelite

        if not _est_admin(request.user):
            return Response(
                {"detail": "Réservé aux administrateurs (RG-10)."},
                status=status.HTTP_403_FORBIDDEN,
            )
        palier = PalierFidelite.objects.filter(pk=palier_id).first()
        if palier is None:
            return Response({"detail": "Palier inconnu."}, status=404)
        palier.is_active = bool(request.data.get("is_active", not palier.is_active))
        palier.save(update_fields=["is_active", "updated_at"])
        return Response({"id": palier.pk, "is_active": palier.is_active})


class TopVendeursAdminView(APIView):
    """GET /api/v1/admin/gamification/top-vendeurs/ — classement du
    MOIS CIVIL PRÉCÉDENT (livraisons confirmées OTP, journal RG-06) :
    le détail qui porte le badge « Top vendeur du mois »."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        from apps.gamification.services import top_vendeurs_mois

        if not _est_admin(request.user):
            return Response(
                {"detail": "Réservé aux administrateurs (RG-10)."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return Response(top_vendeurs_mois())


# --- Console enrichie (feuille de route 4.2) --------------------------------
#
# Statistiques globales (GMV, séries quotidiennes, actifs, taux de
# litiges) + suivi des boutiques (suspension / réactivation). La file
# de vérification des vendeurs vit déjà dans apps.accounts
# (AdminDemandesVerificationView) : le front y branche directement,
# aucun point d'entrée dupliqué ici.


class StatistiquesAdminView(APIView):
    """GET /api/v1/admin/statistiques/ — indicateurs globaux (4.2).

    Séries quotidiennes (30 jours), GMV, panier moyen, vendeurs /
    acheteurs ACTIFS (fenêtre glissante 30 jours) et taux de litiges.
    Tout est calculé en base (RG-10) : le front n'applique aucune
    règle métier. Une commande « payée » = un paiement confirmé
    (fonds protégés, RG-02) ; une vente du jour J est comptée à la
    CRÉATION de sa commande — en simulation, paiement et commande
    sont quasi simultanés.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        from datetime import timedelta

        from django.db.models import Exists, OuterRef
        from django.db.models.functions import TruncDate

        if not _est_admin(request.user):
            return Response(
                {"detail": "Réservé aux administrateurs (RG-10)."},
                status=status.HTTP_403_FORBIDDEN,
            )

        jours = 30
        debut_fenetre = (
            (timezone.now() - timedelta(days=jours - 1))
            .replace(hour=0, minute=0, second=0, microsecond=0)
        )
        # « Payée » = un paiement confirmé existe (RG-02), sans jointure
        # dupliquée : Exists, pas de filter(paiements__statut=…).
        paiement_confirme = Paiement.objects.filter(
            commande=OuterRef("pk"), statut=Paiement.Statut.CONFIRMEE
        )
        payees = Order.objects.annotate(
            paye=Exists(paiement_confirme)
        ).filter(paye=True)

        # --- Séries quotidiennes : commandes (toutes) + ventes (payées) ---
        def _par_jour(queryset):
            return {
                str(ligne["jour"]): ligne
                for ligne in queryset.filter(created_at__gte=debut_fenetre)
                .values(jour=TruncDate("created_at"))
                .annotate(nb=Count("id"), montant=Sum("total"))
            }

        commandes_par_jour = _par_jour(Order.objects.all())
        ventes_par_jour = _par_jour(payees)

        series = []
        curseur = debut_fenetre.date()
        aujourdhui = timezone.localdate()
        while curseur <= aujourdhui:
            cle = curseur.isoformat()
            journee = commandes_par_jour.get(cle, {"nb": 0, "montant": 0})
            vendue = ventes_par_jour.get(cle, {"nb": 0, "montant": 0})
            series.append(
                {
                    "date": cle,
                    "commandes": journee["nb"],
                    "commandes_payees": vendue["nb"],
                    "ventes_fcfa": float(vendue["montant"] or 0),
                }
            )
            curseur += timedelta(days=1)

        # --- GMV + panier moyen (payées uniquement : argent réellement
        #     encaissé — même source que « total_encaisse » du tableau). ---
        gmv_total = payees.aggregate(montant=Sum("total"))["montant"] or Decimal("0")
        payees_30j = payees.filter(created_at__gte=debut_fenetre)
        gmv_30j = payees_30j.aggregate(montant=Sum("total"))["montant"] or Decimal("0")
        nb_payees_30j = payees_30j.count()
        panier_moyen_30j = (
            (gmv_30j / nb_payees_30j).quantize(Decimal("0.01"))
            if nb_payees_30j
            else Decimal("0")
        )

        # --- Actifs : au moins une commande (reçue ou passée) sur 30 j ---
        commandes_30j = Order.objects.filter(created_at__gte=debut_fenetre)
        acheteurs_actifs = (
            commandes_30j.values("buyer_id").distinct().count()
        )
        vendeurs_actifs = (
            commandes_30j.filter(
                lignes__product__store__seller_id__isnull=False
            )
            .values_list("lignes__product__store__seller_id", flat=True)
            .distinct()
            .count()
        )

        # --- Taux de litiges (deux fenêtres : 30 j et historique) ------
        litiges_30j = Litige.objects.filter(created_at__gte=debut_fenetre).count()
        nb_commandes_30j = commandes_30j.count()
        total_litiges = Litige.objects.count()
        total_commandes = Order.objects.count()

        def _taux(numerateur, denominateur):
            if not denominateur:
                return 0.0
            return round(float(numerateur) / float(denominateur) * 100, 2)

        return Response(
            {
                "generes_le": timezone.now().isoformat(),
                "periode": {"jours": jours, "depuis": debut_fenetre.date().isoformat()},
                "series": series,
                "gmv": {
                    "total": float(gmv_total),
                    "trente_jours": float(gmv_30j),
                },
                "panier_moyen_30j": float(panier_moyen_30j),
                "commandes_payees_30j": nb_payees_30j,
                "actifs": {
                    "vendeurs_30j": vendeurs_actifs,
                    "acheteurs_30j": acheteurs_actifs,
                },
                "litiges": {
                    "taux_30j": _taux(litiges_30j, nb_commandes_30j),
                    "taux_global": _taux(total_litiges, total_commandes),
                    "ouverts_30j": litiges_30j,
                    "total": total_litiges,
                },
            }
        )


class BoutiquesAdminView(APIView):
    """GET /api/v1/admin/boutiques/ — suivi des boutiques (4.2).

    Liste complète avec vendeur, statut public et nombre de produits
    publiés. Le filtre ?statut= (en_attente / verifiee / rejetee /
    suspendue) restreint la liste.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        from django.db.models import Q

        if not _est_admin(request.user):
            return Response(
                {"detail": "Réservé aux administrateurs (RG-10)."},
                status=status.HTTP_403_FORBIDDEN,
            )
        boutiques = Store.objects.select_related("seller").annotate(
            produits_publies=Count(
                "products",
                filter=Q(
                    products__statut="publie", products__is_available=True
                ),
            )
        ).order_by("-created_at")
        statut_demande = (request.query_params.get("statut") or "").strip()
        if statut_demande:
            boutiques = boutiques.filter(statut=statut_demande)
        return Response(
            [
                {
                    "id": boutique.pk,
                    "slug": boutique.slug,
                    "nom": boutique.name,
                    "statut": boutique.statut,
                    "vendeur": boutique.seller.username,
                    "telephone_verifie": boutique.seller.is_phone_verified,
                    "produits_publies": boutique.produits_publies,
                    "cree_le": boutique.created_at.date().isoformat(),
                }
                for boutique in boutiques
            ]
        )


class StatutBoutiqueAdminView(APIView):
    """POST /api/v1/admin/boutiques/<id>/statut/ — suspendre / réactiver.

    Suspendre masque la boutique et ses produits des LISTINGS publics
    (le catalogue n'expose que les produits des boutiques vérifiées) ;
    les commandes passées restent intactes (RG-03). Réactiver remet la
    boutique « vérifiée » (elle l'était pour vendre). Idempotent :
    suspendre une boutique déjà suspendue (ou réactiver une boutique
    non suspendue) est un no-op propre (RG-06).
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, boutique_id):
        from django.shortcuts import get_object_or_404

        from apps.notifications.services import notifier

        if not _est_admin(request.user):
            return Response(
                {"detail": "Réservé aux administrateurs (RG-10)."},
                status=status.HTTP_403_FORBIDDEN,
            )
        action = (request.data.get("action") or "").strip()
        if action not in ("suspendre", "reactiver"):
            return Response(
                {"detail": "Action inconnue : suspendre ou reactiver."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        boutique = get_object_or_404(Store, pk=boutique_id)
        if action == "suspendre":
            if boutique.statut != Store.Statut.SUSPENDUE:
                boutique.statut = Store.Statut.SUSPENDUE
                boutique.save(update_fields=["statut", "updated_at"])
                notifier(
                    boutique.seller,
                    "maj_boutique",
                    "Boutique suspendue",
                    "Ta boutique est suspendue par l'administration : elle "
                    "n'apparaît plus dans le catalogue. Tes commandes en "
                    "cours ne sont pas affectées. Contacte le support.",
                    "/vendeur",
                )
            return Response(
                {
                    "detail": "Boutique suspendue.",
                    "id": boutique.pk,
                    "statut": boutique.statut,
                }
            )
        # réactiver : seul retour possible — elle devait être vérifiée
        # pour vendre, on la retrouve au même niveau.
        if boutique.statut != Store.Statut.SUSPENDUE:
            return Response(
                {
                    "detail": "Cette boutique n'est pas suspendue.",
                    "id": boutique.pk,
                    "statut": boutique.statut,
                }
            )
        boutique.statut = Store.Statut.VERIFIEE
        boutique.save(update_fields=["statut", "updated_at"])
        notifier(
            boutique.seller,
            "maj_boutique",
            "Boutique réactivée",
            "Ta boutique est de nouveau visible dans le catalogue — "
            "bonne vente !",
            "/vendeur",
        )
        return Response(
            {
                "detail": "Boutique réactivée.",
                "id": boutique.pk,
                "statut": boutique.statut,
            }
        )
