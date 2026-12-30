# -*- coding: utf-8 -*-
"""Tests des analytics vendeur (fonctionnalité n°5 — CDC §7).

Lancement : python manage.py test apps.stores.test_analytics
             --settings=config.settings.test

Vérifie le calcul SQL (RG-01 : le front ne calcule rien) et
l'ISOLEMENT multi-boutiques : une commande qui mélange deux boutiques
ne doit compter que pour les lignes du vendeur observé.
"""

from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from datetime import timedelta

from apps.core.aides_tests import (
    creer_boutique_verifiee,
    creer_commande_payee,
    creer_compte,
    creer_produit_publie,
)

from .services import tableau_de_bord


class AnalyticsVendeurTests(TestCase):
    def setUp(self):
        self.vendeur = creer_compte("modou", role="vendeur")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(
            self.boutique, titre="Bazin riche", prix="10000.00", stock=10
        )
        self.produit2 = creer_produit_publie(
            self.boutique, titre="Boubou brodé", prix="20000.00", stock=10
        )
        # Vues (fonctionnalité n°4) : le top produit les expose.
        self.produit.nb_vues = 120
        self.produit.save(update_fields=["nb_vues"])
        self.produit2.nb_vues = 30
        self.produit2.save(update_fields=["nb_vues"])

    def test_panier_moyen_et_taux_litiges(self):
        # Deux commandes payées : 1×10 000 et 2×20 000 = CA 50 000.
        creer_commande_payee(creer_compte("awa", phone="+221770000010"), self.produit, quantite=1)
        creer_commande_payee(creer_compte("bineta", phone="+221770000011"), self.produit2, quantite=2)

        bord = tableau_de_bord(self.vendeur)
        self.assertEqual(bord["kpi"]["nb_commandes"], 2)
        self.assertEqual(bord["kpi"]["chiffre_affaires"], "50000.00")
        # Panier moyen = 50 000 / 2 commandes = 25 000.
        self.assertEqual(bord["analytics"]["panier_moyen"], "25000.00")
        # Aucun litige : 0 %.
        self.assertEqual(bord["analytics"]["taux_litiges"], 0.0)

    def test_taux_litiges_sur_toutes_les_commandes(self):
        from apps.disputes.models import Litige
        from apps.orders.models import Order

        creer_commande_payee(creer_compte("awa", phone="+221770000012"), self.produit, quantite=1)
        creer_commande_payee(creer_compte("bineta", phone="+221770000013"), self.produit, quantite=1)
        # Un litige clos sur l'une des deux commandes.
        commande = Order.objects.filter(buyer__username="awa").latest("created_at")
        Litige.objects.create(
            commande=commande,
            ouvert_par=commande.buyer,
            vendeur=self.vendeur,
            motif=Litige.Motif.DEFAUT_NON_ANNONCE,
            description="Défaut non annoncé à la livraison.",
            statut=Litige.Statut.CLOS,
        )
        bord = tableau_de_bord(self.vendeur)
        # 1 litige / 2 commandes = 50 % (les litiges CLOS comptent au
        # taux — seuls les ouverts sont dans nb_litiges_ouverts).
        self.assertEqual(bord["analytics"]["taux_litiges"], 50.0)
        self.assertEqual(bord["kpi"]["nb_litiges_ouverts"], 0)

    def test_ventes_14_jours_jours_vides_inclus(self):
        from apps.orders.models import Order

        acheteur = creer_compte("awa", phone="+221770000014")
        creer_commande_payee(acheteur, self.produit, quantite=1)  # aujourd'hui
        # Hier : on force la date de création d'une seconde commande
        # (auto_now_add se contourne par un update direct).
        creer_commande_payee(acheteur, self.produit2, quantite=1)
        commande_hier = (timezone.now() - timedelta(days=1)).replace(
            microsecond=0
        )
        premiere = Order.objects.filter(buyer=acheteur).earliest("created_at")
        Order.objects.filter(pk=premiere.pk).update(created_at=commande_hier)

        serie = tableau_de_bord(self.vendeur)["analytics"]["ventes_14_jours"]
        self.assertEqual(len(serie), 14)
        # Les jours sans vente sont là, à 0.
        self.assertEqual(serie[0]["total"], "0.00")
        self.assertEqual(serie[0]["commandes"], 0)
        # Hier : la première commande (10 000, bazin). Aujourd'hui :
        # la seconde (20 000, boubou) — restée à la date de création.
        self.assertEqual(serie[-1]["date"], timezone.localdate().isoformat())
        self.assertEqual(serie[-1]["total"], "20000.00")
        self.assertEqual(serie[-1]["commandes"], 1)
        self.assertEqual(serie[-2]["total"], "10000.00")
        self.assertEqual(serie[-2]["commandes"], 1)

    def test_top_produits_par_chiffre_d_affaires(self):
        creer_commande_payee(creer_compte("awa", phone="+221770000015"), self.produit2, quantite=2)  # 40 000
        creer_commande_payee(creer_compte("bineta", phone="+221770000016"), self.produit, quantite=1)  # 10 000

        top = tableau_de_bord(self.vendeur)["analytics"]["top_produits"]
        self.assertEqual(len(top), 2)
        self.assertEqual(top[0]["titre"], "Boubou brodé")  # 40 000 > 10 000
        self.assertEqual(top[0]["total"], "40000.00")
        self.assertEqual(top[0]["quantite"], 2)
        self.assertEqual(top[0]["vues"], 30)
        self.assertEqual(top[1]["titre"], "Bazin riche")

    def test_isolation_multi_boutiques(self):
        """Une commande mixte ne compte QUE les lignes du vendeur observé."""
        autre_vendeur = creer_compte("cheikh", role="vendeur", phone="+221770000020")
        autre_boutique = creer_boutique_verifiee(autre_vendeur, name="Chez Cheikh")
        produit_autre = creer_produit_publie(
            autre_boutique, titre="Tissu wax", prix="5000.00", stock=10
        )
        acheteur = creer_compte("awa", phone="+221770000021")
        creer_commande_payee(acheteur, self.produit, quantite=1)
        creer_commande_payee(acheteur, produit_autre, quantite=4)

        bord_modou = tableau_de_bord(self.vendeur)
        bord_cheikh = tableau_de_bord(autre_vendeur)
        self.assertEqual(bord_modou["kpi"]["chiffre_affaires"], "10000.00")
        self.assertEqual(bord_cheikh["kpi"]["chiffre_affaires"], "20000.00")
        self.assertEqual(len(bord_cheikh["analytics"]["top_produits"]), 1)
        self.assertEqual(bord_cheikh["analytics"]["top_produits"][0]["titre"], "Tissu wax")

    def test_vendeur_sans_ventes(self):
        """Séries vides mais bien formées : 14 jours à 0, top vide,
        panier moyen 0,00 — pas de division par zéro."""
        bord = tableau_de_bord(self.vendeur)
        self.assertEqual(bord["analytics"]["panier_moyen"], "0.00")
        self.assertEqual(bord["analytics"]["taux_litiges"], 0.0)
        self.assertEqual(bord["analytics"]["ventes_14_jours"][13]["total"], "0.00")
        self.assertEqual(bord["analytics"]["top_produits"], [])
        self.assertEqual(bord["analytics"]["total_vues"], 150)
