"""Vues API de l'app payments — routes fines, décisions dans services.py.

Trois familles de routes, trois niveaux de confiance :
  - /initier/ et /<id>/          : comptes connectés (JWT), propriétaires
    uniquement ;
  - /ipn/                        : callback du prestataire — SANS
    authentification (le prestataire n'a pas de compte), protégé par le
    hash master key + relecture serveur-à-serveur (RG-02) + throttling
    dédié (CDC §14) ;
  - /<id>/simulation/            : sandbox local, verrouillé sur le mode
    « simulation » et sur le propriétaire de la commande.
"""

from django.core.exceptions import ValidationError
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .. import services
from ..models import Paiement
from ..serializers import (
    InitierPaiementSerializer,
    PaiementSerializer,
    ResultatSimulationSerializer,
)


class PaiementInitierView(APIView):
    """POST /api/v1/payments/initier/ — crée (ou reprend) le paiement.

    Corps : {commande: <id>, canal: "wave"|"orange_money"|"auto"}.
    Réponse : PaiementSerializer (url_facture à ouvrir par le front).
    """

    permission_classes = [IsAuthenticated]
    throttle_scope = "paiement"

    def post(self, request):
        serializer = InitierPaiementSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            paiement = services.initier_paiement(
                request.user,
                commande_id=serializer.validated_data["commande"],
                canal=serializer.validated_data["canal"],
            )
        except ValidationError as erreur:
            return Response({"detail": "; ".join(erreur.messages)}, status=400)
        return Response(PaiementSerializer(paiement).data, status=201)


class PaiementDetailView(APIView):
    """GET /api/v1/payments/<id>/ — statut d'UN paiement du propriétaire.

    Pendant que le paiement n'est pas terminal et que le prestataire est
    réel, le backend RELECT la facture serveur-à-serveur : le front
    n'a qu'à re-interroger cette route, la vérité reste côté serveur (RG-02).
    """

    permission_classes = [IsAuthenticated]
    throttle_scope = "paiement"

    def get(self, request, pk):
        paiement = (
            Paiement.objects.filter(pk=pk, acheteur=request.user)
            .select_related("commande", "acheteur")
            .first()
        )
        if paiement is None:
            return Response(
                {"detail": "Paiement introuvable."},
                status=status.HTTP_404_NOT_FOUND,
            )
        services.relire_prestataire(paiement.pk)
        paiement.refresh_from_db()
        return Response(PaiementSerializer(paiement).data)


class PaiementIPNView(APIView):
    """POST /api/v1/payments/ipn/ — callback PayDunya (CDC §13.1).

    - AllowAny + authentication_classes = [] : le prestataire n'envoie
      pas de JWT ; DRF n'applique pas CSRF hors authentification session ;
    - le corps est lu SANS confiance : token + hash vérifiés dans
      services.traiter_ipn, relecture serveur-à-serveur obligatoire ;
    - throttle_scope « ipn » : les attaques par répétition sont écrêtées ;
    - réponse volontairement minimale (pas d'information exploitable).
    """

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "ipn"

    def post(self, request):
        token = str(request.data.get("token") or "").strip()
        hash_recu = str(request.data.get("hash") or "").strip()
        if not token:
            return Response({"detail": "Paramètres manquants."}, status=400)
        _, code, message = services.traiter_ipn(
            token=token,
            hash_recu=hash_recu,
            payload={"token": token},
        )
        if code == "token_inconnu":
            # 400 : rien n'est attachable — sans révéler si un token existe.
            return Response({"detail": message}, status=400)
        if code != "traite" and code != "deja_traite":
            # 403 volontaire : PayDunya rejoue l'IPN tant qu'il n'a pas un
            # 2xx — utile en cas de panne temporaire de notre côté ; un
            # IPN forgé est rejoué pour rien.
            return Response({"detail": message}, status=403)
        return Response({"detail": message})


class PaiementSimulationView(APIView):
    """POST /api/v1/payments/<id>/simulation/ — sandbox local UNIQUEMENT.

    Verrouillé : settings.PAYDUNYA["MODE"] == "simulation" (sinon 400) +
    propriétaire du paiement. Body : {resultat: "succes"|"echec"}.
    """

    permission_classes = [IsAuthenticated]
    throttle_scope = "paiement"

    def post(self, request, pk):
        serializer = ResultatSimulationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            paiement = services.confirmer_simulation(
                pk,
                request.user,
                resultat=serializer.validated_data["resultat"],
            )
        except ValidationError as erreur:
            return Response({"detail": "; ".join(erreur.messages)}, status=400)
        return Response(PaiementSerializer(paiement).data)
