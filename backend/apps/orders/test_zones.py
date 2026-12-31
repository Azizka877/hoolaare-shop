# -*- coding: utf-8 -*-
"""Tests transporteurs — zones tarifaires + points de retrait (3.5).

Le total devient lignes − remise + frais : le PAIEMENT facture tout
(l'acheteur paie la livraison), les reversements attendus suivent
commande.total, les analytics vendeur restent basés lignes.
"""

from decimal import Decimal

from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.core.aides_tests import (
    ADRESSE_TEST,
    TELEPHONE_TEST,
    ajouter_article,
    creer_boutique_verifiee,
    creer_compte,
    creer_produit_publie,
    passer_commande,
)

from .models import PointRetrait, ZoneLivraison


def _zone(nom="Dakar centre", cout="1000"):
    return ZoneLivraison.objects.create(nom=nom, cout=Decimal(cout))


class CommandeAvecZoneTests(TestCase):
    def setUp(self):
        self.acheteur = creer_compte("awa", phone="+221770000110")
        self.vendeur = creer_compte("modou", role="vendeur", phone="+221770000111")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(
            self.boutique, titre="Bazin riche", prix="10000.00"
        )
        ajouter_article(self.acheteur, self.produit, 2)  # 20 000

    def test_sans_zone_comportement_inchange(self):
        commande = passer_commande(
            self.acheteur, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST
        )
        self.assertEqual(commande.total, Decimal("20000.00"))
        self.assertEqual(commande.frais_livraison, 0)

    def test_la_zone_ajoute_les_frais_au_total(self):
        zone = _zone()
        commande = passer_commande(
            self.acheteur,
            adresse=ADRESSE_TEST,
            telephone=TELEPHONE_TEST,
            zone_id=zone.pk,
        )
        self.assertEqual(commande.total, Decimal("21000.00"))  # 20 000 + 1 000
        self.assertEqual(commande.frais_livraison, Decimal("1000.00"))
        self.assertEqual(commande.zone_nom, "Dakar centre")
        # RG-03 : le prix de la zone est FIGÉ — la zone change ensuite.
        zone.cout = Decimal("3000.00")
        zone.save(update_fields=["cout"])
        commande.refresh_from_db()
        self.assertEqual(commande.frais_livraison, Decimal("1000.00"))

    def test_le_paiement_facture_le_total_avec_frais(self):
        """RG-01 : le montant PayDunya = commande.total, frais compris
        — c'est l'acheteur qui paie la livraison."""
        from apps.payments.services import initier_paiement, confirmer_simulation

        zone = _zone(cout="2000")
        commande = passer_commande(
            self.acheteur,
            adresse=ADRESSE_TEST,
            telephone=TELEPHONE_TEST,
            zone_id=zone.pk,
        )
        paiement = initier_paiement(self.acheteur, commande_id=commande.pk)
        self.assertEqual(paiement.montant, Decimal("22000.00"))

    def test_zone_desactivee_refusee(self):
        zone = _zone()
        zone.is_active = False
        zone.save(update_fields=["is_active"])
        with self.assertRaises(Exception) as capture:
            passer_commande(
                self.acheteur,
                adresse=ADRESSE_TEST,
                telephone=TELEPHONE_TEST,
                zone_id=zone.pk,
            )
        self.assertIn("n'est plus disponible", str(capture.exception))

    def test_point_de_retrait_impose_sa_zone(self):
        """Le relais décide de la zone tarifaire — l'acheteur ne
        choisit pas le tarif d'un relais d'une autre zone, et
        l'adresse de livraison devient celle DU RELAIS."""
        cherie = _zone(nom="Dakar centre", cout="1000")
        banlieue = _zone(nom="Pikine", cout="2500")
        relais = PointRetrait.objects.create(
            zone=banlieue,
            nom="Kiosque Château",
            adresse="Carrefour Château d'eau, Pikine",
        )
        commande = passer_commande(
            self.acheteur,
            adresse=ADRESSE_TEST,
            telephone=TELEPHONE_TEST,
            point_retrait_id=relais.pk,
        )
        self.assertEqual(commande.frais_livraison, Decimal("2500.00"))  # PAS 1 000
        self.assertEqual(commande.total, Decimal("22500.00"))
        self.assertEqual(commande.point_retrait_nom, "Kiosque Château")
        self.assertIn("Kiosque Château", commande.adresse)

    def test_zone_coupee_avec_coupon(self):
        """L'invariant complet : total = lignes − remise + frais."""
        from datetime import timedelta

        from django.utils import timezone

        from apps.coupons.models import Coupon

        zone = _zone(cout="1500")
        Coupon.objects.create(
            boutique=self.boutique,
            code="LIVRAISON10",
            remise_percent=10,
            expire_le=timezone.now() + timedelta(days=1),
        )
        commande = passer_commande(
            self.acheteur,
            adresse=ADRESSE_TEST,
            telephone=TELEPHONE_TEST,
            code_coupon="LIVRAISON10",
            zone_id=zone.pk,
        )
        # 20 000 − 2 000 (coupon) + 1 500 (zone) = 19 500
        self.assertEqual(commande.total, Decimal("19500.00"))


class ZonesApiTests(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = creer_compte("admin", role="admin", phone="+221770000120")
        zone = _zone()
        PointRetrait.objects.create(
            zone=zone, nom="Relais Fann", adresse="Point E, Dakar"
        )
        _zone(nom="Thiès", cout="3000")  # inactif ? non — juste une 2e zone
        ZoneLivraison.objects.create(
            nom="Ziguinchor", cout="5000", is_active=False
        )

    def test_liste_publique_zones_actives(self):
        reponse = self.client.get("/api/v1/orders/zones/")
        self.assertEqual(reponse.status_code, 200)
        noms = [z["nom"] for z in reponse.data]
        self.assertIn("Dakar centre", noms)
        self.assertIn("Thiès", noms)
        self.assertNotIn("Ziguinchor", noms)  # inactive : invisible
        dakar = next(z for z in reponse.data if z["nom"] == "Dakar centre")
        self.assertEqual(dakar["cout"], "1000.00")
        self.assertEqual(len(dakar["points_retrait"]), 1)
        self.assertEqual(dakar["points_retrait"][0]["nom"], "Relais Fann")

    def test_commande_api_avec_zone_et_affichage(self):
        acheteur = creer_compte("awa", phone="+221770000121")
        vendeur = creer_compte("modou", role="vendeur", phone="+221770000122")
        boutique = creer_boutique_verifiee(vendeur)
        produit = creer_produit_publie(boutique, titre="Boubou", prix="5000.00")
        zone = ZoneLivraison.objects.get(nom="Dakar centre")
        self.client.force_authenticate(acheteur)
        self.client.post(
            "/api/v1/orders/panier/articles/",
            {"produit_id": produit.pk, "quantite": 1},
            format="json",
        )
        reponse = self.client.post(
            "/api/v1/orders/commandes/",
            {
                "adresse": ADRESSE_TEST,
                "telephone": TELEPHONE_TEST,
                "zone_id": zone.pk,
            },
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data["total"], "6000.00")
        self.assertEqual(reponse.data["zone_nom"], "Dakar centre")
        self.assertEqual(reponse.data["frais_livraison"], Decimal("1000.00"))

    def test_admin_cree_zone_avec_relais(self):
        self.client.force_authenticate(self.admin)
        reponse = self.client.post(
            "/api/v1/admin/zones/",
            {
                "nom": "Mbour",
                "cout": "2000",
                "delai_indicatif": "48 h",
                "point_retrait": {
                    "nom": "Relais Sérère",
                    "adresse": "Marché central, Mbour",
                },
            },
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data["point_cree"], "Relais Sérère")
        self.assertEqual(
            PointRetrait.objects.get(nom="Relais Sérère").zone.nom, "Mbour"
        )

    def test_non_admin_refuse(self):
        acheteur = creer_compte("awa", phone="+221770000123")
        self.client.force_authenticate(acheteur)
        reponse = self.client.post(
            "/api/v1/admin/zones/", {"nom": "X", "cout": "100"}, format="json"
        )
        self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)
