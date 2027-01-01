"""Vues API gamification — acheteur, vendeur et vitrine (feuille 3.7).

Conventions reprises des lots précédents :
  - « vues minces » : toute règle vit dans services.py ;
  - les identifiants d'autrui reçoivent le 404 générique (CDC §14) ;
  - les montants / soldes sont relus du ledger (RG-01 : jamais d'un
    champ client) ;
  - le lien de parrainage est une écriture VOLONTAIRE et unique : un
    compte déjà lié refuse le changement (RG-03 : le premier lien
    fait foi — aucune ré-affectation de parrain).
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.validation import nettoyer_texte
from apps.stores.models import Store

from ..models import MouvementPoints, Parrainage
from ..services import (
    badges_publics_boutique,
    badges_vendeur,
    code_ami,
    regle_active,
    solde_points,
)

PLAFOND_MOUVEMENTS = 30  # l'historique affiché reste borné (cloche = 50)


def _erreur(message, statut=400):
    erreur = ValidationError(message)
    erreur.statut_http = statut
    return erreur


class MesPointsView(APIView):
    """GET /api/v1/gamification/points/ — solde, valeur, historique et
    progression vers le prochain palier de l'acheteur connecté."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        regle = regle_active()
        mouvements = MouvementPoints.objects.filter(user=request.user)[:PLAFOND_MOUVEMENTS]
        return Response(
            {
                "programme_actif": regle.is_active,
                "solde": solde_points(request.user),
                "valeur_point_fcfa": regle.valeur_point_fcfa,
                "points_par_1000_fcfa": regle.points_par_1000_fcfa,
                "mouvements": [
                    {
                        "id": m.pk,
                        "type": m.type,
                        "type_affiche": m.get_type_display(),
                        "points": m.points,
                        "note": m.note,
                        "commande_reference": m.commande.reference if m.commande_id else None,
                        "created_at": m.created_at.isoformat(),
                    }
                    for m in mouvements
                ],
            }
        )


class MonParrainageView(APIView):
    """GET /api/v1/gamification/parrainage/ — code ami, statut du lien
    de parrainage et filleuls récompensés (masqués par prénom d'usage :
    seul le username est déjà public)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        regle = regle_active()
        mon_lien = Parrainage.objects.filter(filleul=request.user).first()
        parrain = mon_lien.parrain.username if mon_lien else None
        filleuls = Parrainage.objects.filter(parrain=request.user).select_related("filleul")
        return Response(
            {
                "code_ami": code_ami(request.user).code,
                "parrain": parrain,
                "statut_parrainage": mon_lien.statut if mon_lien else None,
                "points_parrainage_parrain": regle.points_parrainage_parrain,
                "points_parrainage_filleul": regle.points_parrainage_filleul,
                "filleuls": [
                    {
                        "filleul": p.filleul.username,
                        "statut": p.statut,
                        "points_parrain": p.points_parrain,
                        "created_at": p.created_at.isoformat(),
                    }
                    for p in filleuls
                ],
            }
        )


class LierParrainageView(APIView):
    """POST /api/v1/gamification/parrainage/lier/ — {code_ami} saisi par
    l'utilisateur connecté. Une seule fois (RG-03) : un compte déjà
    lié (parrain OU filleul) refuse ; le code ami est nettoyé et
    normalisé en MAJUSCULES."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        brut = nettoyer_texte(request.data.get("code_ami", ""), longueur_max=20)
        code = brut.strip().upper()
        if not code:
            return Response({"detail": "Le code ami est requis."}, status=400)

        if (
            Parrainage.objects.filter(filleul=request.user).exists()
            or Parrainage.objects.filter(parrain=request.user).exists()
        ):
            return Response(
                {"detail": "Ce compte est déjà lié à un parrainage."},
                status=400,
            )

        from ..models import CodeParrainage

        code_parrain = CodeParrainage.objects.filter(code=code).select_related("user").first()
        if code_parrain is None:
            return Response({"detail": "Code ami inconnu."}, status=404)
        if code_parrain.user_id == request.user.pk:
            return Response(
                {"detail": "Vous ne pouvez pas utiliser votre propre code."},
                status=400,
            )

        regle = regle_active()
        with transaction.atomic():
            parrainage = Parrainage(
                parrain=code_parrain.user,
                filleul=request.user,
                points_filleul=regle.points_parrainage_filleul if regle.is_active else 0,
                points_parrain=regle.points_parrainage_parrain if regle.is_active else 0,
            )
            parrainage.full_clean()
            parrainage.save()
        from apps.notifications.services import notifier

        notifier(
            request.user,
            "points",
            "Code ami activé",
            "Votre première commande terminée débloquera vos points de "
            "parrainage pour vous et votre ami.",
            "/points",
        )
        notifier(
            code_parrain.user,
            "points",
            "Nouveau filleul",
            f"{request.user.username} a saisi votre code ami — sa première "
            "commande terminée vous rapportera des points.",
            "/points",
        )
        return Response(
            {"parrain": code_parrain.user.username, "statut": parrainage.statut},
            status=201,
        )


class MesBadgesView(APIView):
    """GET /api/v1/gamification/badges/ — badges du VENDEUR connecté,
    progression complète (ventes, réponse rapide, top du mois) + les
    trois niveaux de vérification portés par commissions.services."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(badges_vendeur(request.user))


class BadgesBoutiqueView(APIView):
    """GET /api/v1/gamification/boutiques/<slug>/badges/ — PUBLIC : les
    badges mérités d'une boutique pour la vitrine (P-3)."""

    permission_classes = []

    def get(self, request, slug):
        store = (
            Store.objects.filter(slug=slug, is_active=True)
            .select_related("seller")
            .first()
        )
        if store is None:
            return Response({"detail": "Boutique inconnue."}, status=404)
        donnees = badges_publics_boutique(store)
        return Response(
            {
                "boutique": store.name,
                "niveau_verification": donnees["niveau_verification"],
                "badges": donnees["badges"],
            }
        )
