from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import Http404
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import EstVendeur
from apps.core.pagination import HoolaarePagination

from ..models import Store
from ..serializers import BoutiquePubliqueSerializer, BoutiqueSerializer
from ..services import creer_boutique, tableau_de_bord


class BoutiqueListCreateView(generics.ListCreateAPIView):
    """GET public : liste des boutiques actives · POST : création (vendeur).

    SEC-008 (audit 2026-12) : la liste publique ne montre QUE les statuts
    visibles (vérifiées / en attente), comme l'annuaire — les boutiques
    rejetées ou suspendues ne sont plus exposées, même via ?statut=.
    """

    queryset = Store.objects.filter(
        is_active=True,
        statut__in=(Store.Statut.VERIFIEE, Store.Statut.EN_ATTENTE),
    ).select_related("seller")
    serializer_class = BoutiqueSerializer
    permission_classes = [AllowAny]
    pagination_class = HoolaarePagination

    def get_permissions(self):
        if self.request.method == "POST":
            return [EstVendeur()]
        return [AllowAny()]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            boutique = creer_boutique(request.user, **serializer.validated_data)
        except ValidationError as erreur:
            return Response({"detail": "; ".join(erreur.messages)}, status=400)
        sortie = BoutiqueSerializer(boutique, context=self.get_serializer_context())
        return Response(sortie.data, status=201)


class MaBoutiqueView(generics.RetrieveUpdateAPIView):
    """GET/PATCH /api/v1/stores/mine/ — la boutique du vendeur connecté."""

    serializer_class = BoutiqueSerializer
    permission_classes = [EstVendeur]

    def get_object(self):
        boutique = getattr(self.request.user, "store", None)
        if boutique is None:
            raise Http404("Vous n'avez pas encore de boutique — créez-en une d'abord.")
        return boutique


class TableauDeBordView(APIView):
    """GET /api/v1/stores/tableau-bord/ — tableau de bord vendeur.

    CDC §7 : « Tableau de bord : commandes, chiffre d'affaires, produits
    actifs, taux d'annulation, litiges et évaluations » ; « Suivi des
    paiements : en attente, protégé, en litige, libéré, remboursé ».
    Réservé au vendeur connecté ; 404 tant qu'aucune boutique n'existe
    (le front n'affiche le panneau qu'après MaBoutiqueView).
    """

    permission_classes = [EstVendeur]

    def get(self, request):
        if getattr(request.user, "store", None) is None:
            return Response(
                {"detail": "Vous n'avez pas encore de boutique — créez-en une d'abord."},
                status=404,
            )
        return Response(tableau_de_bord(request.user))


class BoutiqueDetailView(generics.RetrieveAPIView):
    """GET public : page boutique par slug (CDC §10)."""

    queryset = Store.objects.filter(is_active=True).select_related("seller")
    serializer_class = BoutiqueSerializer
    permission_classes = [AllowAny]
    lookup_field = "slug"


# Lot 17 — pages publiques (CDC §15). Sont visibles dans l'annuaire
# les boutiques vérifiées ET en attente : le badge affiche le statut
# réel (CDC §10 « statut de vérification »), les boutiques rejetées
# ou suspendues restent masquées.
STATUTS_VISIBLES = (Store.Statut.VERIFIEE, Store.Statut.EN_ATTENTE)


class BoutiqueAnnuaireView(generics.ListAPIView):
    """GET /api/v1/stores/annuaire/ — annuaire public.

    Recherche par nom ou localisation (?search=), paginée. Aucune
    donnée privée n'est exposée (BoutiquePubliqueSerializer)."""

    serializer_class = BoutiquePubliqueSerializer
    permission_classes = [AllowAny]
    pagination_class = HoolaarePagination

    def get_queryset(self):
        requete = (self.request.query_params.get("search") or "").strip()
        qs = (
            Store.objects.filter(
                is_active=True, statut__in=STATUTS_VISIBLES
            )
            .select_related("seller")
            .order_by("-created_at")
        )
        if requete:
            qs = qs.filter(
                Q(name__icontains=requete) | Q(location__icontains=requete)
            )
        return qs


class BoutiquePubliqueDetailView(generics.RetrieveAPIView):
    """GET /api/v1/stores/publiques/<slug>/ — profil vendeur public
    (CDC §10 : identité, description, catalogue, ancienneté, statut)."""

    serializer_class = BoutiquePubliqueSerializer
    permission_classes = [AllowAny]
    lookup_field = "slug"

    def get_queryset(self):
        return Store.objects.filter(
            is_active=True, statut__in=STATUTS_VISIBLES
        ).select_related("seller")
