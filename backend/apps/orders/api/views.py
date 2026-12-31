"""Vues API de l'app orders — routes fines, décisions dans services.py.

Toutes les vues exigent un compte connecté (JWT). Le panier est celui
du demandeur, les commandes celles de l'acheteur : aucune route ne
 laisse filtrer un identifiant étranger.
"""

from django.core.exceptions import ValidationError
from django.db.models import Prefetch
from django.http import HttpResponse
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Product

from .. import factures, services
from ..models import Order
from ..serializers import (
    CommandeSerializer,
    PanierSerializer,
    PasserCommandeSerializer,
)


def _reponse_panier(utilisateur, detail=None, statut=status.HTTP_200_OK):
    # Variantes (Niveau 2) : une seule requête pour toutes les lignes.
    """Le panier à jour après chaque opération — le front remplace tout
    le cache ['panier'] avec cette réponse, aucune requête de plus."""
    panier = services.obtenir_panier(utilisateur)
    corps = PanierSerializer(panier).data
    if detail:
        corps["detail"] = detail
    return Response(corps, status=statut)


class PanierView(APIView):
    """GET /api/v1/orders/panier/ — le panier du compte connecté."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return _reponse_panier(request.user)


class ArticlesPanierView(APIView):
    """POST /api/v1/orders/panier/articles/ — ajoute (ou cumule) un
    produit, ou l'une de ses déclinaisons (variante, Niveau 2)."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        produit_id = request.data.get("produit_id")
        variante_id = request.data.get("variante")
        quantite = request.data.get("quantite", 1)
        try:
            produit = Product.objects.get(pk=produit_id)
        except (Product.DoesNotExist, ValueError, TypeError):
            return Response(
                {"detail": "Produit introuvable."}, status=status.HTTP_404_NOT_FOUND
            )
        variante = None
        if variante_id:
            from apps.catalog.models import ProductVariante

            try:
                variante = ProductVariante.objects.get(pk=variante_id)
            except (ProductVariante.DoesNotExist, ValueError, TypeError):
                return Response(
                    {"detail": "Déclinaison introuvable."},
                    status=status.HTTP_404_NOT_FOUND,
                )
        try:
            services.ajouter_article(
                request.user, produit, quantite=quantite, variante=variante
            )
        except ValidationError as erreur:
            return Response({"detail": "; ".join(erreur.messages)}, status=400)
        return _reponse_panier(
            request.user,
            "Produit ajouté au panier.",
            statut=status.HTTP_201_CREATED,
        )


class ArticlePanierDetailView(APIView):
    """PATCH /api/v1/orders/panier/articles/<id>/ — change la quantité.
    DELETE /api/v1/orders/panier/articles/<id>/ — retire la ligne."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        try:
            quantite = int(request.data.get("quantite"))
        except (TypeError, ValueError):
            return Response(
                {"detail": "Quantité invalide."}, status=status.HTTP_400_BAD_REQUEST
            )
        try:
            services.modifier_quantite(request.user, pk, quantite)
        except ValidationError as erreur:
            return Response({"detail": "; ".join(erreur.messages)}, status=400)
        return _reponse_panier(request.user)

    def delete(self, request, pk):
        services.supprimer_article(request.user, pk)
        return _reponse_panier(request.user)


class CommandeListCreateView(generics.ListCreateAPIView):
    """GET /api/v1/orders/commandes/ — mes commandes, la plus récente d'abord.
    POST /api/v1/orders/commandes/ — transforme le panier en commande."""

    serializer_class = CommandeSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (
            Order.objects.filter(buyer=self.request.user)
            .prefetch_related("lignes")
            .order_by("-created_at")
        )

    def get_serializer_class(self):
        if self.request.method == "POST":
            return PasserCommandeSerializer
        return CommandeSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            commande = services.passer_commande(
                request.user, **serializer.validated_data
            )
        except ValidationError as erreur:
            return Response({"detail": "; ".join(erreur.messages)}, status=400)
        sortie = CommandeSerializer(commande, context=self.get_serializer_context())
        return Response(sortie.data, status=status.HTTP_201_CREATED)


class CommandeDetailView(generics.RetrieveAPIView):
    """GET /api/v1/orders/commandes/<id>/ — le détail d'UNE de mes commandes."""

    serializer_class = CommandeSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Order.objects.filter(buyer=self.request.user).prefetch_related(
            "lignes"
        )


class CommandeParReferenceView(generics.RetrieveAPIView):
    """GET /api/v1/orders/commandes/reference/<ref>/ — UNE de MES commandes.

    Lot 8 : la page /paiement/<reference> du front charge la commande
    par référence (lisible dans l'URL) — l'accès reste strictement
    personnel (buyer=self.request.user), jamais public.
    """

    serializer_class = CommandeSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = "reference"
    lookup_url_kwarg = "reference"

    def get_queryset(self):
        return Order.objects.filter(buyer=self.request.user).prefetch_related(
            "lignes"
        )


class FactureCommandeView(APIView):
    """GET /api/v1/orders/commandes/reference/<ref>/facture/ — le PDF.

    Niveau 2.6 : facture téléchargeable d'une commande PAYÉE. Accès :
    l'acheteur, le(s) vendeur(s) des articles commandés, ou un admin —
    jamais un tiers (une facture expose adresse et téléphone). Le PDF
    est régénéré à chaque appel depuis les instantanés figés de la
    commande (RG-01/RG-03) : toujours exact, rien à stocker.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, reference: str):
        commande = generics.get_object_or_404(Order, reference=reference)

        utilisateur = request.user
        est_acheteur = commande.buyer_id == utilisateur.pk
        est_vendeur = commande.lignes.filter(
            product__store__seller=utilisateur
        ).exists()
        if not (est_acheteur or est_vendeur or utilisateur.role == "admin"):
            return Response(
                {"detail": "Cette facture ne vous concerne pas."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if commande.statut == Order.Statut.ANNULEE:
            return Response(
                {"detail": "Commande annulée — aucune facture n'est émise."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if commande.statut not in factures.STATUTS_FACTURABLES:
            return Response(
                {
                    "detail": (
                        "La facture sera disponible dès que le paiement "
                        "sera confirmé (fonds sous séquestre)."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        pdf = factures.generer_facture_pdf(commande)
        reponse = HttpResponse(
            pdf, content_type="application/pdf"
        )
        reponse["Content-Disposition"] = (
            f'attachment; filename="facture-{commande.reference}.pdf"'
        )
        return reponse


class ZonesLivraisonView(APIView):
    """GET /api/v1/orders/zones/ — les zones ACTIVES et leurs relais.

    Lecture publique : l'acheteur choisit sa zone (et son relais
    éventuel) au moment de commander — le front n'invente jamais un
    tarif, il affiche exactement ceci (RG-01).
    """

    permission_classes = [AllowAny]

    def get(self, request):
        from ..models import PointRetrait, ZoneLivraison

        zones = (
            ZoneLivraison.objects.filter(is_active=True)
            .prefetch_related(
                Prefetch(
                    "points_retrait",
                    queryset=PointRetrait.objects.filter(is_active=True),
                    to_attr="relais_actifs",
                )
            )
            .order_by("cout", "nom")
        )
        return Response(
            [
                {
                    "id": zone.pk,
                    "nom": zone.nom,
                    "cout": str(zone.cout),
                    "delai_indicatif": zone.delai_indicatif,
                    "points_retrait": [
                        {
                            "id": point.pk,
                            "nom": point.nom,
                            "adresse": point.adresse,
                            "contact": point.contact,
                        }
                        for point in zone.relais_actifs
                    ],
                }
                for zone in zones
            ]
        )
