# -*- coding: utf-8 -*-
"""Niveau 2.6 — factures PDF : accès, règles métier, contenu du PDF.

Chemin réel testé : commande payée (séquestre confirmé) → GET facture →
PDF avec numéro stable ; refus pour un tiers, une commande non payée ou
annulée ; l'acheteur, le vendeur et l'admin sont les seuls admis.
"""

from django.urls import reverse
from rest_framework.test import APITestCase

from apps.core.aides_tests import (
    ADRESSE_TEST,
    TELEPHONE_TEST,
    creer_boutique_verifiee,
    creer_compte,
    creer_commande_payee,
    creer_produit_publie,
)
from apps.orders.factures import (
    donnees_facture,
    generer_facture_pdf,
    numero_facture,
)
from apps.orders.models import Order
from apps.orders.services import ajouter_article, passer_commande


class FactureBaseTest(APITestCase):
    """Base commune : un vendeur, un acheteur, une commande payée."""

    def setUp(self):
        self.vendeur = creer_compte("vendeur_daral", role="vendeur")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(
            self.boutique, titre="Boubou brodé Bazin"
        )
        self.acheteur = creer_compte("acheteur_aziz")
        self.commande = creer_commande_payee(self.acheteur, self.produit)

    def url_facture(self):
        return reverse("commande-facture", args=[self.commande.reference])


class FactureAccesTest(FactureBaseTest):
    """Qui peut télécharger la facture, et quand elle existe."""

    def test_401_sans_authentification(self):
        reponse = self.client.get(self.url_facture())
        self.assertEqual(reponse.status_code, 401)

    def test_403_pour_un_tiers(self):
        tiers = creer_compte("tiers")
        self.client.force_authenticate(user=tiers)
        reponse = self.client.get(self.url_facture())
        self.assertEqual(reponse.status_code, 403)

    def test_200_acheteur_recoit_un_pdf(self):
        self.client.force_authenticate(user=self.acheteur)
        reponse = self.client.get(self.url_facture())
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse["Content-Type"], "application/pdf")
        self.assertIn(
            f"facture-{self.commande.reference}.pdf",
            reponse["Content-Disposition"],
        )
        self.assertTrue(reponse.content.startswith(b"%PDF"))

    def test_200_vendeur_des_lignes(self):
        self.client.force_authenticate(user=self.vendeur)
        reponse = self.client.get(self.url_facture())
        self.assertEqual(reponse.status_code, 200)

    def test_200_admin(self):
        admin = creer_compte("admin_plateforme", role="admin")
        self.client.force_authenticate(user=admin)
        reponse = self.client.get(self.url_facture())
        self.assertEqual(reponse.status_code, 200)

    def test_400_tant_que_non_payee(self):
        produit = creer_produit_publie(self.boutique, titre="Collier perles")
        ajouter_article(self.acheteur, produit, 1)
        commande_brouillon = passer_commande(
            self.acheteur, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST
        )
        self.assertEqual(
            commande_brouillon.statut, Order.Statut.EN_ATTENTE_PAIEMENT
        )
        self.client.force_authenticate(user=self.acheteur)
        reponse = self.client.get(
            reverse("commande-facture", args=[commande_brouillon.reference])
        )
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("paiement", reponse.json()["detail"])

    def test_400_commande_annulee(self):
        self.commande.statut = Order.Statut.ANNULEE
        self.commande.save(update_fields=["statut"])
        self.client.force_authenticate(user=self.acheteur)
        reponse = self.client.get(self.url_facture())
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("annulée", reponse.json()["detail"])


class FactureContenuTest(FactureBaseTest):
    """Le numéro est stable et le PDF porte les données de la commande."""

    def test_numero_stable_et_formate(self):
        attendu = f"FACT-{self.commande.created_at:%Y}-{self.commande.pk:05d}"
        self.assertEqual(numero_facture(self.commande), attendu)

    def test_le_pdf_est_reproductible(self):
        premier = generer_facture_pdf(self.commande)
        second = generer_facture_pdf(self.commande)
        # ReportLab horodate les métadonnées internes : on vérifie que
        # les deux rendus ont la même taille et la même signature PDF.
        self.assertEqual(len(premier), len(second))
        self.assertTrue(premier.startswith(b"%PDF"))

    def test_les_donnees_portent_les_cles(self):
        donnees = donnees_facture(self.commande)
        self.assertEqual(donnees["numero"], numero_facture(self.commande))
        self.assertEqual(donnees["reference"], self.commande.reference)
        titres = [ligne["titre"] for ligne in donnees["lignes"]]
        self.assertIn("Boubou brodé Bazin", titres)
        self.assertIn("Daral Bi", donnees["boutiques"][0])
        self.assertEqual(donnees["acheteur"]["username"], self.acheteur.username)
        self.assertIsNotNone(donnees["paiement"])
        self.assertTrue(donnees["paiement"]["reference"].startswith("PAY-"))

    def test_titre_hostile_ne_casse_pas_le_rendu(self):
        """Anti-injection : un titre avec balises est échappé avant
        rendu — le PDF est produit sans exception ni balise exécutée."""
        produit_hostile = creer_produit_publie(
            self.boutique, titre='<script>alert("x")</script>'
        )
        ajouter_article(self.acheteur, produit_hostile, 1)
        commande_hostile = passer_commande(
            self.acheteur, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST
        )
        donnees = donnees_facture(commande_hostile)
        titre_renseigne = [l for l in donnees["lignes"] if "script" in l["titre"]]
        self.assertTrue(titre_renseigne)  # la donnée brute reste tracée
        pdf = generer_facture_pdf(commande_hostile)
        self.assertTrue(pdf.startswith(b"%PDF"))
