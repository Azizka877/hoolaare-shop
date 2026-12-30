# -*- coding: utf-8 -*-
"""Vues des coupons — trois points d'entrée.

  POST /api/v1/coupons/verifier/   l'acheteur teste un code sur SON
                                   panier (aperçu de la remise) ;
  GET/POST /api/v1/coupons/        le vendeur liste/crée les codes de
                                   SA boutique (un admin peut créer un
                                   code global : boutique vide) ;
  POST /api/v1/coupons/<id>/desactiver/  stoppe un code (idempotent).

Aucune règle métier ici : valider_coupon/consommer (services) restent
la seule source de vérité, revalidés à la commande.
"""

from django.core.exceptions import ValidationError
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import EstVendeur
from apps.catalog.services import prix_effectif
from apps.orders.models import OrderItem
from apps.orders.services import obtenir_panier
from apps.stores.models import Store

from ..models import Coupon
from ..serializers import (
    CouponCreationSerializer,
    CouponSerializer,
    VerificationCouponSerializer,
)
from ..services import valider_coupon


class VerifierCouponView(APIView):
    """POST {code} — aperçu de la remise sur le panier actuel.

    Throttle dédié (deviner les codes à l'aveugle doit coûter cher).
    La réponse est un APERÇU : la commande revalide tout (RG-01).
    """

    permission_classes = [IsAuthenticated]
    throttle_scope = "coupons"

    def post(self, request):
        entree = VerificationCouponSerializer(data=request.data)
        entree.is_valid(raise_exception=True)
        code = entree.validated_data["code"].strip().upper()

        coupon = Coupon.objects.filter(code=code).first()
        if coupon is None:
            return Response(
                {"detail": "Ce code n'existe pas."}, status=404
            )

        panier = obtenir_panier(request.user)
        articles = list(
            panier.articles.select_related("product", "product__store")
        )
        # Aperçu avec les mêmes prix que la commande facturera.
        lignes = [
            OrderItem(
                product=a.product,
                prix_unitaire=prix_effectif(a.product),
                quantite=a.quantite,
            )
            for a in articles
        ]
        try:
            remise = valider_coupon(request.user, coupon, lignes)
        except ValidationError as erreur:
            return Response(
                {"detail": "; ".join(erreur.messages)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        sous_total = sum(
            (l.prix_unitaire * l.quantite for l in lignes)
        )
        return Response(
            {
                "code": coupon.code,
                "boutique": coupon.boutique.name if coupon.boutique else None,
                "remise_percent": coupon.remise_percent,
                "remise": str(remise),
                "sous_total": str(sous_total),
                "total_apres": str(sous_total - remise),
            }
        )


class CouponsVendeurView(APIView):
    """GET : mes codes. POST : crée un code pour MA boutique."""

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated()]
        return [EstVendeur()]

    def get(self, request):
        coupons = Coupon.objects.filter(boutique__seller=request.user)
        serializer = CouponSerializer(coupons, many=True)
        return Response(serializer.data)

    def post(self, request):
        entree = CouponCreationSerializer(data=request.data)
        entree.is_valid(raise_exception=True)
        donnees = entree.validated_data

        if request.user.role == "admin" or request.user.is_staff:
            # Un admin peut créer un code global (boutique vide) ou en
            # choisir une explicitement.
            boutique_id = donnees.pop("boutique", None)
            if boutique_id is not None:
                boutique = Store.objects.filter(pk=boutique_id).first()
                if boutique is None:
                    return Response(
                        {"detail": "Boutique inconnue."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                donnees["boutique"] = boutique
        else:
            # Vendeur : SA boutique, jamais une autre (jamais confiance
            # au client).
            donnees.pop("boutique", None)
            boutique = Store.objects.filter(seller=request.user).first()
            if boutique is None:
                return Response(
                    {"detail": "Ouvre d'abord ta boutique."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            donnees["boutique"] = boutique

        if Coupon.objects.filter(code=donnees["code"]).exists():
            return Response(
                {"detail": "Ce code existe déjà."}, status=status.HTTP_400_BAD_REQUEST
            )
        coupon = Coupon.objects.create(**donnees)
        return Response(CouponSerializer(coupon).data, status=status.HTTP_201_CREATED)


class DesactiverCouponView(APIView):
    """POST /<id>/desactiver/ — stoppe un code (le vendeur émetteur ou
    un admin). Idempotent : désactiver deux fois ne change rien."""

    def post(self, request, coupon_id):
        coupon = Coupon.objects.filter(pk=coupon_id).first()
        if coupon is None:
            return Response({"detail": "Introuvable."}, status=404)
        est_admin = request.user.is_authenticated and (
            request.user.role == "admin" or request.user.is_staff
        )
        est_proprietaire = (
            request.user.is_authenticated
            and coupon.boutique_id
            and coupon.boutique.seller_id == request.user.id
        )
        if not (est_admin or est_proprietaire):
            return Response(
                {"detail": "Réservé au vendeur émetteur ou à un admin."},
                status=status.HTTP_403_FORBIDDEN,
            )
        coupon.is_active = False
        coupon.save(update_fields=["is_active", "updated_at"])
        return Response(CouponSerializer(coupon).data)
