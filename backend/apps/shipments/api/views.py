"""Vues API de l'app shipments — routes fines, décisions dans services.py.

Trois acteurs, trois périmètres stricts (aucun débordement) :
  - ACHETEUR : voir sa livraison, (re)générer son code de remise,
    confirmer la conformité pendant la fenêtre d'inspection ;
  - VENDEUR (propriétaire des boutiques de la commande) : expédier,
    faire avancer la livraison, VÉRIFIER le code de remise donné par
    l'acheteur — et jamais l'inverse ;
  - toute autre personne : 404/403, sans information exploitable.

Le code de remise n'est renvoyé QU'UNE FOIS, dans la réponse de
(re)génération — comme un SMS ; aucune route ne le relit ensuite.
La vérification OTP est écrêtée par un throttle dédié « otp_remise »
(10/min) en plus des écrans globaux (anti brute force, CDC §14).
"""

from django.core.exceptions import ValidationError
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .. import services
from ..models import Livraison
from ..serializers import (
    CommandeAExpedierSerializer,
    LivraisonSerializer,
    TransitionLivraisonSerializer,
    VerifierOtpSerializer,
)


def _reponse_validation(erreur):
    return Response({"detail": "; ".join(erreur.messages)}, status=400)


class _LivraisonBase(APIView):
    """Récupère la commande par référence + le rôle du demandeur.

    Un 404 volontairement générique (« Commande introuvable ») pour tout
    ce qui n'appartient pas au demandeur : l'existence d'une commande
    d'autrui ne fuit pas (CDC §14)."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "livraison"

    def _contexte(self, request, reference):
        est_acheteur = services.commande_de_lacheteur(
            request.user, reference
        ) is not None
        est_vendeur = services.commande_du_vendeur(
            request.user, reference
        ) is not None
        return est_acheteur, est_vendeur

    def _livraison(self, reference):
        livraison = (
            Livraison.objects.filter(commande__reference=reference)
            .select_related("commande", "vendeur", "commande__buyer")
            .first()
        )
        if livraison is None:
            raise ValidationError("Aucune livraison pour cette commande.")
        return livraison


class LivraisonDetailView(_LivraisonBase):
    """GET /api/v1/shipments/commande/<reference>/ — acheteur OU vendeur."""

    def get(self, request, reference):
        est_acheteur, est_vendeur = self._contexte(request, reference)
        if not (est_acheteur or est_vendeur):
            return Response(
                {"detail": "Commande introuvable."},
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            livraison = self._livraison(reference)
        except ValidationError as erreur:
            return _reponse_validation(erreur)
        return Response(LivraisonSerializer(livraison).data)


class LivraisonVendeurListView(_LivraisonBase):
    """GET /api/v1/shipments/vendeur/ — les livraisons portées par ce vendeur."""

    def get(self, request):
        livraisons = (
            Livraison.objects.filter(vendeur=request.user)
            .select_related("commande", "vendeur")
            .order_by("-created_at")[:100]
        )
        return Response(LivraisonSerializer(livraisons, many=True).data)


class AExpedierListView(_LivraisonBase):
    """GET /api/v1/shipments/a-expedier/ — commandes payées du vendeur,
    pas encore expédiées (file de travail de l'espace vendeur).

    Le queryset ne renvoie QUE les commandes contenant un produit des
    boutiques du vendeur : l'adresse de remise ne fuite jamais."""

    def get(self, request):
        commandes = services.commandes_a_expedier(request.user)
        return Response(CommandeAExpedierSerializer(commandes, many=True).data)


class ExpedierView(_LivraisonBase):
    """POST /api/v1/shipments/commande/<reference>/expedier/ — VENDEUR.

    Crée la livraison (idempotent), passe la commande à « expédiée » et
    émet le premier code de remise — visible par l'ACHETEUR seul."""

    def post(self, request, reference):
        _, est_vendeur = self._contexte(request, reference)
        if not est_vendeur:
            return Response(
                {"detail": "Seul le vendeur de la commande peut l'expédier."},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            livraison = services.expedier(request.user, reference)
        except ValidationError as erreur:
            return _reponse_validation(erreur)
        return Response(LivraisonSerializer(livraison).data, status=201)


class TransitionView(_LivraisonBase):
    """POST /api/v1/shipments/commande/<reference>/transition/ — VENDEUR.

    Body : {statut: "en_transit"|"arrivee"|"presentee"|"echec"|
    "refusee"|"retour_expediteur"}. « Livrée » est refusée ici : elle
    exige la preuve OTP (RG-07, CDC §8)."""

    def post(self, request, reference):
        _, est_vendeur = self._contexte(request, reference)
        if not est_vendeur:
            return Response(
                {"detail": "Seul le vendeur peut faire avancer la livraison."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = TransitionLivraisonSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            livraison = services.transition(
                request.user, reference, serializer.validated_data["statut"]
            )
        except ValidationError as erreur:
            return _reponse_validation(erreur)
        return Response(LivraisonSerializer(livraison).data)


class VerifierOtpView(_LivraisonBase):
    """POST /api/v1/shipments/commande/<reference>/otp/verifier/ — VENDEUR.

    Body : {code: "6 chiffres"} communiqué par l'acheteur à la remise.
    Throttle « otp_remise » + compteur/verrou en base (anti brute force)."""

    throttle_scope = "otp_remise"

    def post(self, request, reference):
        _, est_vendeur = self._contexte(request, reference)
        if not est_vendeur:
            return Response(
                {"detail": "Seul le vendeur peut saisir le code de remise."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = VerifierOtpSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            livraison = services.livrer_avec_otp(
                request.user, reference, serializer.validated_data["code"]
            )
        except ValidationError as erreur:
            return _reponse_validation(erreur)
        return Response(LivraisonSerializer(livraison).data)


class RegenererOtpView(_LivraisonBase):
    """POST /api/v1/shipments/commande/<reference>/otp/regenerer/ — ACHETEUR.

    Génère un nouveau code de remise et le renvoie EN CLAIR (affichage
    unique, comme un SMS). L'ancien code est invalidé, le verrou
    d'anti brute force est levé (l'acheteur légitime ne reste pas bloqué
    par un attaquant)."""

    throttle_scope = "otp_remise"

    def post(self, request, reference):
        est_acheteur, _ = self._contexte(request, reference)
        if not est_acheteur:
            return Response(
                {"detail": "Seul l'acheteur peut régénérer son code."},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            code = services.regenerer_otp_acheteur(request.user, reference)
            livraison = self._livraison(reference)
        except ValidationError as erreur:
            return _reponse_validation(erreur)
        return Response(
            {
                "reference": livraison.reference,
                "code": code,
                "expire_le": livraison.otp_expire_le,
            }
        )


class InspectionConfirmerView(_LivraisonBase):
    """POST /api/v1/shipments/commande/<reference>/inspection/confirmer/
    — ACHETEUR : confirme la conformité pendant la fenêtre → reversement."""

    def post(self, request, reference):
        est_acheteur, _ = self._contexte(request, reference)
        if not est_acheteur:
            return Response(
                {"detail": "Seul l'acheteur peut confirmer la conformité."},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            livraison = services.confirmer_inspection(request.user, reference)
        except ValidationError as erreur:
            return _reponse_validation(erreur)
        return Response(LivraisonSerializer(livraison).data)
