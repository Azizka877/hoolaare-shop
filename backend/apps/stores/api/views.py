from django.core.exceptions import ValidationError
from django.http import Http404
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.accounts.permissions import EstVendeur
from apps.core.pagination import HoolaarePagination

from ..models import Store
from ..serializers import BoutiqueSerializer
from ..services import creer_boutique


class BoutiqueListCreateView(generics.ListCreateAPIView):
    """GET public : liste des boutiques actives · POST : création (vendeur)."""

    queryset = Store.objects.filter(is_active=True).select_related("seller")
    serializer_class = BoutiqueSerializer
    permission_classes = [AllowAny]
    pagination_class = HoolaarePagination
    filterset_fields = ["statut"]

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


class BoutiqueDetailView(generics.RetrieveAPIView):
    """GET public : page boutique par slug (CDC §10)."""

    queryset = Store.objects.filter(is_active=True).select_related("seller")
    serializer_class = BoutiqueSerializer
    permission_classes = [AllowAny]
    lookup_field = "slug"
