# -*- coding: utf-8 -*-
"""Tests de l'app reports — signalements (fonctionnalité n°2, CDC §9).

Lancement : python manage.py test apps.reports
             --settings=config.settings.test

Chaque règle S-1 → S-5 est couverte au moins une fois ; la file et la
décision (RG-10) sont testées côté rôle (non-admin 403) et côté règles
idempotence (rejeu identique silencieux, action contraire refusée).
"""

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.core.aides_tests import (
    creer_boutique_verifiee,
    creer_commande_payee,
    creer_compte,
    creer_produit_publie,
)
from apps.reviews.services import publier_avis

from .models import Signalement


def _avis_sur(acheteur, produit, note=5):
    """Un avis réel, par le chemin complet RG-09 : panier → commande
    payée → livrée → publication (les tests de RG-09 vivent dans
    apps.reviews ; ici l'avis sert de cible de signalement)."""
    commande = creer_commande_payee(acheteur, produit)
    commande.statut = "livree"
    commande.save(update_fields=["statut"])
    return publier_avis(acheteur, produit, commande.reference, note)


class DepotSignalementTests(APITestCase):
    """POST /api/v1/reports/ — S-1, S-2, S-3 + sanitisation."""

    def setUp(self):
        self.client = APIClient()
        self.vendeur = creer_compte("modou", role="vendeur")
        self.acheteur = creer_compte("awa", phone="+221770000002")
        self.tiers = creer_compte("bineta", phone="+221770000003")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(self.boutique)
        self.url = reverse("creer-signalement")

    def test_signaler_produit(self):
        self.client.force_authenticate(self.acheteur)
        reponse = self.client.post(
            self.url,
            {
                "cible": "produit",
                "cible_id": self.produit.pk,
                "motif": "arnaque",
                "details": "Prix affiché non conforme à la description.",
            },
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data["cible"], "produit")
        self.assertEqual(reponse.data["cible_libelle"], self.produit.title)
        self.assertEqual(reponse.data["statut"], "en_attente")
        self.assertEqual(Signalement.objects.count(), 1)

    def test_signaler_boutique(self):
        self.client.force_authenticate(self.acheteur)
        reponse = self.client.post(
            self.url,
            {"cible": "boutique", "cible_id": self.boutique.pk, "motif": "spam"},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data["cible"], "boutique")

    def test_signaler_avis(self):
        avis = _avis_sur(self.tiers, self.produit)
        self.client.force_authenticate(self.acheteur)
        reponse = self.client.post(
            self.url,
            {"cible": "avis", "cible_id": avis.pk, "motif": "spam"},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data["cible"], "avis")

    def test_s2_pas_d_auto_signalement_produit(self):
        self.client.force_authenticate(self.vendeur)
        reponse = self.client.post(
            self.url,
            {"cible": "produit", "cible_id": self.produit.pk, "motif": "arnaque"},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("propre produit", reponse.data["detail"])
        self.assertEqual(Signalement.objects.count(), 0)

    def test_s2_pas_d_auto_signalement_boutique(self):
        self.client.force_authenticate(self.vendeur)
        reponse = self.client.post(
            self.url,
            {"cible": "boutique", "cible_id": self.boutique.pk, "motif": "spam"},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_s2_pas_d_auto_signalement_avis(self):
        avis = _avis_sur(self.acheteur, self.produit)
        self.client.force_authenticate(self.acheteur)
        reponse = self.client.post(
            self.url,
            {"cible": "avis", "cible_id": avis.pk, "motif": "spam"},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("propre avis", reponse.data["detail"])

    def test_s1_doublon_actif_refuse(self):
        """Un seul signalement EN ATTENTE par (utilisateur, cible) ; une
        fois tranché, un nouveau signalement redevient possible."""
        self.client.force_authenticate(self.acheteur)
        corps = {
            "cible": "produit",
            "cible_id": self.produit.pk,
            "motif": "arnaque",
        }
        premiere = self.client.post(self.url, corps, format="json")
        self.assertEqual(premiere.status_code, status.HTTP_201_CREATED)

        doublon = self.client.post(self.url, corps, format="json")
        self.assertEqual(doublon.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("en attente", doublon.data["detail"])
        self.assertEqual(Signalement.objects.count(), 1)

        # La décision rendue, le contenu peut être signalé à nouveau (S-1).
        signalement = Signalement.objects.get()
        signalement.statut = Signalement.Statut.REJETE
        signalement.save(update_fields=["statut"])
        apres = self.client.post(self.url, corps, format="json")
        self.assertEqual(apres.status_code, status.HTTP_201_CREATED)

    def test_cible_inconnue_404_generique(self):
        self.client.force_authenticate(self.acheteur)
        reponse = self.client.post(
            self.url,
            {"cible": "produit", "cible_id": 999999, "motif": "arnaque"},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_404_NOT_FOUND)

    def test_motif_inconnu_400(self):
        self.client.force_authenticate(self.acheteur)
        reponse = self.client.post(
            self.url,
            {"cible": "produit", "cible_id": self.produit.pk, "motif": "inconnu"},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_visiteur_refuse(self):
        reponse = self.client.post(
            self.url,
            {"cible": "produit", "cible_id": self.produit.pk, "motif": "arnaque"},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_details_nettoyes_anti_xss(self):
        """CDC §14 : tout texte libre passe par nettoyer_texte (SEC-002)."""
        self.client.force_authenticate(self.acheteur)
        reponse = self.client.post(
            self.url,
            {
                "cible": "produit",
                "cible_id": self.produit.pk,
                "motif": "autre",
                "details": "<img src=x onerror=alert(1)> Photo volée",
            },
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertNotIn("<img", reponse.data["details"])


class MesSignalementsTests(APITestCase):
    """GET /api/v1/reports/mes/ — S-5 : l'historique est personnel."""

    def setUp(self):
        self.client = APIClient()
        self.vendeur = creer_compte("cheikh", role="vendeur")
        self.acheteur = creer_compte("leila", phone="+221770000012")
        self.autre = creer_compte("fatou", phone="+221770000013")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(self.boutique)

    def test_historique_personnel_seulement(self):
        Signalement.objects.create(
            signaleur=self.acheteur,
            produit=self.produit,
            motif=Signalement.Motif.ARNAQUE,
        )
        Signalement.objects.create(
            signaleur=self.autre,
            produit=self.produit,
            motif=Signalement.Motif.SPAM,
        )
        self.client.force_authenticate(self.acheteur)
        reponse = self.client.get(reverse("mes-signalements"))
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        resultats = reponse.data["results"]
        self.assertEqual(len(resultats), 1)
        self.assertEqual(resultats[0]["motif"], "arnaque")
        self.assertIn("statut", resultats[0])

    def test_historique_vide(self):
        self.client.force_authenticate(self.acheteur)
        reponse = self.client.get(reverse("mes-signalements"))
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data["results"], [])


class FileModerationTests(APITestCase):
    """GET /api/v1/reports/file/ — RG-10 : réservé aux admins."""

    def setUp(self):
        self.client = APIClient()
        self.admin = creer_compte("admin", role="admin", phone="+221770000020")
        self.acheteur = creer_compte("awa", phone="+221770000021")
        self.vendeur = creer_compte("modou", role="vendeur", phone="+221770000022")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(self.boutique)
        self.url = reverse("file-signalements")
        Signalement.objects.create(
            signaleur=self.acheteur,
            produit=self.produit,
            motif=Signalement.Motif.ARNAQUE,
        )

    def test_non_admin_refuse(self):
        self.client.force_authenticate(self.acheteur)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_voit_la_file(self):
        self.client.force_authenticate(self.admin)
        reponse = self.client.get(self.url)
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        lignes = reponse.data["results"]
        self.assertEqual(len(lignes), 1)
        self.assertEqual(lignes[0]["signaleur"], "awa")
        self.assertEqual(lignes[0]["cible_resume"]["titre"], self.produit.title)

    def test_filtre_statut(self):
        # S-1 : la deuxième cible est la BOUTIQUE (un second signalement
        # « en attente » du même acheteur sur le même produit est refusé
        # par la contrainte base — c'est justement la règle testée plus haut).
        Signalement.objects.create(
            signaleur=self.acheteur,
            boutique=self.boutique,
            motif=Signalement.Motif.SPAM,
        )
        Signalement.objects.create(
            signaleur=self.acheteur,
            produit=self.produit,
            motif=Signalement.Motif.CONTENU_INTERDIT,
            statut=Signalement.Statut.TRAITE,
        )
        self.client.force_authenticate(self.admin)
        actifs = self.client.get(self.url, {"statut": "en_attente"})
        self.assertEqual(len(actifs.data["results"]), 2)
        tous = self.client.get(self.url, {"statut": "tous"})
        self.assertEqual(len(tous.data["results"]), 3)

    def test_statut_inconnu_400(self):
        self.client.force_authenticate(self.admin)
        reponse = self.client.get(self.url, {"statut": "nimporte"})
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)


class DecisionSignalementTests(APITestCase):
    """POST /api/v1/reports/<id>/decision/ — S-4 / RG-10."""

    def setUp(self):
        self.client = APIClient()
        self.admin = creer_compte("admin", role="admin", phone="+221770000030")
        self.acheteur = creer_compte("awa", phone="+221770000031")
        self.vendeur = creer_compte("modou", role="vendeur", phone="+221770000032")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(self.boutique)
        self.signalement = Signalement.objects.create(
            signaleur=self.acheteur,
            produit=self.produit,
            motif=Signalement.Motif.ARNAQUE,
            details="Prix trompeur.",
        )
        self.url = reverse(
            "decision-signalement", args=[self.signalement.pk]
        )

    def test_non_admin_refuse(self):
        self.client.force_authenticate(self.acheteur)
        reponse = self.client.post(
            self.url, {"action": "traiter", "decision_motif": "x"}, format="json"
        )
        self.assertEqual(reponse.status_code, status.HTTP_403_FORBIDDEN)

    def test_decision_sans_motif_refusee(self):
        """RG-10 : toute décision est MOTIVÉE."""
        self.client.force_authenticate(self.admin)
        reponse = self.client.post(
            self.url, {"action": "traiter", "decision_motif": "   "}, format="json"
        )
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_traiter_trace_la_decision(self):
        self.client.force_authenticate(self.admin)
        reponse = self.client.post(
            self.url,
            {"action": "traiter", "decision_motif": "Produit retiré de la vente."},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.signalement.refresh_from_db()
        self.assertEqual(self.signalement.statut, Signalement.Statut.TRAITE)
        self.assertEqual(self.signalement.decide_par, self.admin)
        self.assertIsNotNone(self.signalement.date_decision)

    def test_rejeu_idempotent(self):
        """RG-06 : rejouer la MÊME décision ne change rien (200)."""
        self.client.force_authenticate(self.admin)
        corps = {"action": "rejeter", "decision_motif": "Faux positif."}
        premiere = self.client.post(self.url, corps, format="json")
        self.assertEqual(premiere.status_code, status.HTTP_200_OK)
        self.signalement.refresh_from_db()
        decision_initiale = self.signalement.decision_motif
        seconde = self.client.post(self.url, corps, format="json")
        self.assertEqual(seconde.status_code, status.HTTP_200_OK)
        self.signalement.refresh_from_db()
        self.assertEqual(self.signalement.decision_motif, decision_initiale)
        self.assertEqual(self.signalement.statut, Signalement.Statut.REJETE)

    def test_action_contraire_refusee(self):
        """La trace reste immuable : pas de revirement après décision."""
        self.client.force_authenticate(self.admin)
        self.client.post(
            self.url, {"action": "traiter", "decision_motif": "Retiré."}, format="json"
        )
        reponse = self.client.post(
            self.url, {"action": "rejeter", "decision_motif": "Faux."}, format="json"
        )
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("déjà été tranché", reponse.data["detail"])

    def test_action_inconnue_400(self):
        self.client.force_authenticate(self.admin)
        reponse = self.client.post(
            self.url, {"action": "archiver", "decision_motif": "?"}, format="json"
        )
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_signalement_inconnu_404(self):
        self.client.force_authenticate(self.admin)
        reponse = self.client.post(
            reverse("decision-signalement", args=[999999]),
            {"action": "traiter", "decision_motif": "x"},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_404_NOT_FOUND)
