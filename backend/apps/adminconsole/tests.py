"""Tests de la console admin enrichie — feuille de route 4.2.

Ce que ces tests garantissent (le risque métier : l'admin pilote à
l'aveugle, ou la suspension casse des boutiques saines) :

  - les statistiques globales sont calculées en base : séries
    quotidiennes (30 jours), GMV des commandes PAYÉES uniquement
    (RG-02 : pas de commande impayée dans le volume), panier moyen,
    vendeurs / acheteurs ACTIFS, taux de litiges ;
  - une commande impayée compte dans « commandes » mais JAMAIS dans
    « ventes » (RG-08 : chaque montant vient d'un statut distinct) ;
  - la liste des boutiques expose vendeur, statut et produits
    publiés, avec filtre par statut ;
  - suspendre masque la boutique et ses produits des LISTINGS publics
    sans toucher aux commandes passées (RG-03), notifie le vendeur,
    et est idempotent (RG-06) ; réactiver remet « vérifiée » ;
  - la file de vérification vendeurs (apps.accounts) répond bien —
    le front s'y branche sans nouveau point d'entrée.

Lancement :
    python manage.py test apps.adminconsole --settings=config.settings.test
"""

from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import SellerProfile
from apps.core.aides_tests import (
    creer_boutique_verifiee,
    creer_commande_payee,
    creer_compte,
    creer_produit_publie,
)
from apps.disputes.models import Litige
from apps.notifications.models import Notification
from apps.orders.services import passer_commande


def _aujourdhui():
    return timezone.localdate().isoformat()


class StatistiquesAdminTests(APITestCase):
    """GET /api/v1/admin/statistiques/ — séries, GMV, actifs, litiges."""

    def setUp(self):
        self.admin = creer_compte("admin_stats", role="admin")
        self.vendeur = creer_compte("vendeur_stats", role="vendeur")
        self.acheteur = creer_compte("acheteur_stats")
        self.url = "/api/v1/admin/statistiques/"

    def test_non_admin_refuse(self):
        self.client.force_authenticate(self.acheteur)
        self.assertEqual(
            self.client.get(self.url).status_code, status.HTTP_403_FORBIDDEN
        )

    def test_anonyme_refuse(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_series_trente_jours_sans_activite(self):
        self.client.force_authenticate(self.admin)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, 200)
        corps = reponse.json()
        series = corps["series"]
        self.assertEqual(len(series), 30)
        self.assertEqual(series[-1]["date"], _aujourdhui())
        self.assertTrue(
            all(j["commandes"] == 0 and j["ventes_fcfa"] == 0 for j in series)
        )
        self.assertEqual(corps["gmv"]["total"], 0.0)
        self.assertEqual(corps["panier_moyen_30j"], 0.0)
        self.assertEqual(corps["litiges"]["taux_global"], 0.0)

    def test_commande_payee_et_impayee_dans_les_series(self):
        from apps.orders.services import ajouter_article

        boutique = creer_boutique_verifiee(self.vendeur)
        produit = creer_produit_publie(boutique, prix="10000.00")
        creer_commande_payee(self.acheteur, produit, quantite=1)
        # Une commande impayée : créée, jamais payée.
        ajouter_article(self.acheteur, produit, quantite=1)
        passer_commande(
            self.acheteur,
            adresse="Quartier test, Dakar",
            telephone="770000001",
        )

        self.client.force_authenticate(self.admin)
        corps = self.client.get(self.url).json()
        jour = next(j for j in corps["series"] if j["date"] == _aujourdhui())
        self.assertEqual(jour["commandes"], 2)  # les deux existent
        self.assertEqual(jour["commandes_payees"], 1)  # une seule payée
        self.assertEqual(jour["ventes_fcfa"], 10000.0)  # jamais l'impayée

    def test_gmv_panier_moyen_et_actifs(self):
        boutique = creer_boutique_verifiee(self.vendeur)
        produit = creer_produit_publie(boutique, prix="10000.00")
        acheteur2 = creer_compte("acheteur_stats_2")
        creer_commande_payee(self.acheteur, produit, quantite=1)  # 10 000
        creer_commande_payee(acheteur2, produit, quantite=2)  # 20 000

        self.client.force_authenticate(self.admin)
        corps = self.client.get(self.url).json()
        self.assertEqual(corps["gmv"]["total"], 30000.0)
        self.assertEqual(corps["gmv"]["trente_jours"], 30000.0)
        self.assertEqual(corps["commandes_payees_30j"], 2)
        self.assertEqual(corps["panier_moyen_30j"], 15000.0)
        # Deux acheteurs distincts, UN vendeur derrière les deux lignes.
        self.assertEqual(corps["actifs"]["acheteurs_30j"], 2)
        self.assertEqual(corps["actifs"]["vendeurs_30j"], 1)

    def test_taux_litiges(self):
        boutique = creer_boutique_verifiee(self.vendeur)
        produit = creer_produit_publie(boutique, prix="10000.00")
        commande = creer_commande_payee(self.acheteur, produit, quantite=1)
        Litige.objects.create(
            commande=commande,
            ouvert_par=self.acheteur,
            vendeur=self.vendeur,
            motif=Litige.Motif.DEFAUT_NON_ANNONCE,
            description="Défaut de test pour le taux de litiges.",
        )

        self.client.force_authenticate(self.admin)
        corps = self.client.get(self.url).json()
        self.assertEqual(corps["litiges"]["total"], 1)
        self.assertEqual(corps["litiges"]["taux_30j"], 100.0)  # 1 litige / 1 commande
        self.assertEqual(corps["litiges"]["taux_global"], 100.0)


class BoutiquesAdminTests(APITestCase):
    """GET /admin/boutiques/ + POST /admin/boutiques/<id>/statut/."""

    def setUp(self):
        self.admin = creer_compte("admin_boutiques", role="admin")
        self.vendeur = creer_compte("vendeur_boutiques", role="vendeur")
        self.acheteur = creer_compte("acheteur_boutiques")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.url = "/api/v1/admin/boutiques/"

    def test_non_admin_refuse(self):
        self.client.force_authenticate(self.acheteur)
        self.assertEqual(
            self.client.get(self.url).status_code, status.HTTP_403_FORBIDDEN
        )
        self.assertEqual(
            self.client.post(
                self.url + f"{self.boutique.pk}/statut/", {"action": "suspendre"}
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_liste_avec_produits_publies(self):
        creer_produit_publie(self.boutique, titre="Publié", prix="5000.00")
        creer_produit_publie(self.boutique, titre="Brouillon", prix="5000.00")
        # le second produit passe en brouillon : il ne doit plus compter.
        dernier = self.boutique.products.order_by("-pk").first()
        dernier.statut = "brouillon"
        dernier.save(update_fields=["statut"])

        self.client.force_authenticate(self.admin)
        corps = self.client.get(self.url).json()
        ligne = next(b for b in corps if b["id"] == self.boutique.pk)
        self.assertEqual(ligne["statut"], "verifiee")
        self.assertEqual(ligne["vendeur"], self.vendeur.username)
        self.assertEqual(ligne["produits_publies"], 1)

    def test_filtre_statut(self):
        self.client.force_authenticate(self.admin)
        corps = self.client.get(self.url, {"statut": "suspendue"}).json()
        self.assertEqual(corps, [])
        corps = self.client.get(self.url, {"statut": "verifiee"}).json()
        self.assertTrue(any(b["id"] == self.boutique.pk for b in corps))

    def test_suspendre_masque_du_catalogue_et_notifie(self):
        produit = creer_produit_publie(self.boutique, prix="5000.00")
        creer_commande_payee(self.acheteur, produit, quantite=1)  # RG-03

        catalogue = self.client.get("/api/v1/catalog/products/").json()
        ids_avant = [p["id"] for p in catalogue["results"]]

        self.client.force_authenticate(self.admin)
        reponse = self.client.post(
            self.url + f"{self.boutique.pk}/statut/", {"action": "suspendre"}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.json()["statut"], "suspendue")

        catalogue = self.client.get("/api/v1/catalog/products/").json()
        ids_apres = [p["id"] for p in catalogue["results"]]
        self.assertIn(produit.pk, ids_avant)
        self.assertNotIn(produit.pk, ids_apres)  # masqué des listings
        self.assertEqual(ids_apres, [i for i in ids_avant if i != produit.pk])

        # Le vendeur est prévenu (4.2 : type maj_boutique).
        self.assertTrue(
            Notification.objects.filter(
                user=self.vendeur, type_notification="maj_boutique"
            ).exists()
        )
        # La commande passée reste intacte (RG-03).
        self.assertEqual(self.acheteur.commandes.count(), 1)

    def test_suspendre_idempotent(self):
        self.client.force_authenticate(self.admin)
        for _ in range(2):
            reponse = self.client.post(
                self.url + f"{self.boutique.pk}/statut/", {"action": "suspendre"}
            )
            self.assertEqual(reponse.status_code, 200)
            self.assertEqual(reponse.json()["statut"], "suspendue")
        self.assertEqual(
            Notification.objects.filter(
                user=self.vendeur, type_notification="maj_boutique"
            ).count(),
            1,  # pas de spam de notification (RG-06)
        )

    def test_reactiver_puis_no_op(self):
        self.client.force_authenticate(self.admin)
        self.client.post(self.url + f"{self.boutique.pk}/statut/", {"action": "suspendre"})
        reponse = self.client.post(
            self.url + f"{self.boutique.pk}/statut/", {"action": "reactiver"}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.json()["statut"], "verifiee")
        # Réactiver une boutique non suspendue : refus propre, pas d'état caché.
        reponse = self.client.post(
            self.url + f"{self.boutique.pk}/statut/", {"action": "reactiver"}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.json()["statut"], "verifiee")
        self.assertIn("pas suspendue", reponse.json()["detail"])

    def test_action_inconnue(self):
        self.client.force_authenticate(self.admin)
        reponse = self.client.post(
            self.url + f"{self.boutique.pk}/statut/", {"action": "supprimer"}
        )
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)


class FileVerificationTests(APITestCase):
    """La file de vérification vendeurs vit dans apps.accounts : on
    garantit qu'elle répond — le front de la console s'y branche."""

    def setUp(self):
        self.admin = creer_compte("admin_file", role="admin")

    def test_file_repond_pour_ladmin(self):
        self.client.force_authenticate(self.admin)
        reponse = self.client.get("/api/v1/auth/admin/demandes-verification/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.json(), {"demandes": []})

    def test_demande_en_attente_visible(self):
        vendeur = creer_compte("vendeur_file", role="vendeur")
        # Une demande EN ATTENTE : le vendeur a demandé la vérification.
        SellerProfile.objects.create(
            user=vendeur,
            statut_demande=SellerProfile.StatutDemande.EN_ATTENTE,
        )
        self.client.force_authenticate(self.admin)
        reponse = self.client.get("/api/v1/auth/admin/demandes-verification/")
        self.assertEqual(reponse.status_code, 200)
        demandes = reponse.json()["demandes"]
        self.assertEqual(len(demandes), 1)
        self.assertEqual(demandes[0]["vendeur_id"], vendeur.pk)


class NotificationTypeBoutiqueTests(TestCase):
    """Le type maj_boutique existe côté modèle (migration 0006)."""

    def test_type_present_dans_les_choix(self):
        self.assertIn(
            "maj_boutique", dict(Notification.Type.choices)
        )
