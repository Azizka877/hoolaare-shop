"""Tests de la gamification — feuille de route 3.7.

Ce que ces tests garantissent (le risque métier : des points créés de
nulle part, crédités deux fois, ou des badges mensongers) :

  - les points d'achat sont crédités au SEUL reversement confirmé, sur
    les LIGNES produits (frais de livraison exclus, cohérence 4.1) ;
  - l'idempotence RG-06 : rejouer le reversement ne crédite jamais deux
    fois (ledger + UniqueConstraint) ;
  - le programme inactif coupe tout ; le calcul est déterministe
    (floor par tranche de 1 000 FCFA) ;
  - paliers de fidélité (N-ième achat), bonus client régulier du mois,
    récompense de parrainage à la première commande terminée du filleul ;
  - badges vendeurs calculés : ventes évolutives (bronze/argent/or),
    « Réponse rapide » mesuré sur le chat, « Top vendeur du mois » sur
    le journal des livraisons confirmées du mois précédent ;
  - vitrine publique : seuls les badges MÉRITÉS sont exposés ;
  - console admin (RG-10) : réglage global, paliers, top du mois.

Lancement : python manage.py test apps.gamification --settings=config.settings.test
"""

from datetime import datetime, timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase

from apps.core.aides_tests import (
    creer_boutique_verifiee,
    creer_commande_payee,
    creer_compte,
    creer_produit_publie,
)
from apps.gamification.models import (
    CodeParrainage,
    MouvementPoints,
    PalierFidelite,
    Parrainage,
    RegleGamification,
)
from apps.gamification.services import (
    badges_publics_boutique,
    badges_vendeur,
    niveau_ventes,
    points_par_base,
    regle_active,
    solde_points,
    temps_reponse_vendeur,
    top_vendeurs_mois,
)
from apps.notifications.models import Notification
from apps.shipments.models import EvenementSuivi
from apps.shipments.services import (
    confirmer_inspection,
    expedier,
    livrer_avec_otp,
    regenerer_otp_acheteur,
)


def _livrer_et_reverser(vendeur, acheteur, commande):
    """Chemin complet jusqu'au reversement confirmé (commande terminée)."""
    expedier(vendeur, commande.reference)
    code = regenerer_otp_acheteur(acheteur, commande.reference)
    livrer_avec_otp(vendeur, commande.reference, code)
    confirmer_inspection(acheteur, commande.reference)
    commande.refresh_from_db()
    return commande


class RegleActiveTests(TestCase):
    """Le réglage global : création paresseuse + coupe-circuit."""

    def test_regle_creee_paresseusement_une_seule_ligne(self):
        self.assertFalse(RegleGamification.objects.exists())
        regle = regle_active()
        self.assertEqual(regle.pk, 1)
        regle2 = regle_active()
        self.assertEqual(regle.pk, regle2.pk)
        self.assertEqual(RegleGamification.objects.count(), 1)

    def test_points_par_base_floor_par_tranche(self):
        regle = regle_active()  # défaut : 10 pts / 1 000 FCFA
        self.assertEqual(points_par_base(Decimal("0"), regle), 0)
        self.assertEqual(points_par_base(Decimal("999"), regle), 0)
        self.assertEqual(points_par_base(Decimal("1000"), regle), 10)
        self.assertEqual(points_par_base(Decimal("2050"), regle), 20)  # floor
        self.assertEqual(points_par_base(Decimal("500000"), regle), 5000)


class PointsAchatTests(TestCase):
    """Points d'achat : au reversement, sur les lignes, une seule fois."""

    def setUp(self):
        self.vendeur = creer_compte("vend_pts", role="vendeur")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(self.boutique, prix="100000.00")
        self.acheteur = creer_compte("cli_pts")

    def test_points_credites_au_reversement_sur_lignes(self):
        # 2 × 100 000 FCFA de lignes = 200 000 → 2 000 points
        # (les frais de livraison ne sont JAMAIS crédités).
        commande = creer_commande_payee(self.acheteur, self.produit, quantite=2)
        _livrer_et_reverser(self.vendeur, self.acheteur, commande)
        mouvement = MouvementPoints.objects.filter(
            user=self.acheteur, type=MouvementPoints.Type.ACHAT
        ).first()
        self.assertIsNotNone(mouvement)
        self.assertEqual(mouvement.points, 2000)
        self.assertEqual(mouvement.commande_id, commande.pk)
        self.assertEqual(solde_points(self.acheteur), 2000)
        self.assertTrue(
            Notification.objects.filter(
                user=self.acheteur, type_notification="points"
            ).exists()
        )

    def test_reversement_rejoue_ne_credite_pas_deux_fois(self):
        commande = creer_commande_payee(self.acheteur, self.produit, quantite=1)
        _livrer_et_reverser(self.vendeur, self.acheteur, commande)
        # Rejeu du hook (simulateur d'erreur / double appel — RG-06).
        from apps.gamification.services import attribuer_points_commande

        self.assertIsNone(attribuer_points_commande(commande))
        self.assertEqual(
            MouvementPoints.objects.filter(
                user=self.acheteur, type=MouvementPoints.Type.ACHAT
            ).count(),
            1,
        )

    def test_commande_non_terminee_aucun_point(self):
        # Payée mais jamais livrée : aucun droit (G-1).
        creer_commande_payee(self.acheteur, self.produit, quantite=1)
        self.assertEqual(MouvementPoints.objects.count(), 0)

    def test_programme_inactif_aucun_point(self):
        regle = regle_active()
        regle.is_active = False
        regle.save()
        commande = creer_commande_payee(self.acheteur, self.produit, quantite=1)
        _livrer_et_reverser(self.vendeur, self.acheteur, commande)
        self.assertEqual(MouvementPoints.objects.count(), 0)

    def test_vendeur_ne_recoit_jamais_de_points(self):
        # Le vendeur ne reçoit JAMAIS de points de fidélité (acheteur seul).
        commande = creer_commande_payee(self.acheteur, self.produit, quantite=1)
        _livrer_et_reverser(self.vendeur, self.acheteur, commande)
        self.assertFalse(
            MouvementPoints.objects.filter(user=self.vendeur).exists()
        )


class PaliersTests(TestCase):
    """Récompenses après plusieurs achats (N-ième achat terminé)."""

    def setUp(self):
        self.vendeur = creer_compte("vend_pal", role="vendeur")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(self.boutique, prix="1000.00")
        self.acheteur = creer_compte("cli_pal")
        self.palier = PalierFidelite.objects.create(nb_achats=1, points_bonus=100)

    def test_bonus_premier_achat_puis_rien_apres(self):
        c1 = creer_commande_payee(self.acheteur, self.produit, quantite=1)
        _livrer_et_reverser(self.vendeur, self.acheteur, c1)
        types = set(
            MouvementPoints.objects.filter(user=self.acheteur).values_list(
                "type", flat=True
            )
        )
        self.assertIn("palier", types)
        # 1 achat (10 pts) + palier (100 pts) = 110.
        self.assertEqual(solde_points(self.acheteur), 110)
        # Deuxième commande : aucun palier configuré à 2.
        c2 = creer_commande_payee(self.acheteur, self.produit, quantite=1)
        _livrer_et_reverser(self.vendeur, self.acheteur, c2)
        self.assertEqual(solde_points(self.acheteur), 120)  # +10 seulement

    def test_palier_desactive_aucun_bonus(self):
        self.palier.is_active = False
        self.palier.save(update_fields=["is_active"])
        c1 = creer_commande_payee(self.acheteur, self.produit, quantite=1)
        _livrer_et_reverser(self.vendeur, self.acheteur, c1)
        self.assertFalse(
            MouvementPoints.objects.filter(
                user=self.acheteur, type=MouvementPoints.Type.PALIER
            ).exists()
        )


class ClientRegulierTests(TestCase):
    """Bonus du N-ième achat terminé dans le MOIS civil (exact)."""

    def setUp(self):
        self.vendeur = creer_compte("vend_reg", role="vendeur")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(self.boutique, prix="1000.00")
        self.acheteur = creer_compte("cli_reg")
        regle = regle_active()
        regle.nb_achats_mois_regulier = 2
        regle.points_regulier_mois = 150
        regle.save()

    def test_bonus_exactement_au_seuil_du_mois(self):
        c1 = creer_commande_payee(self.acheteur, self.produit, quantite=1)
        _livrer_et_reverser(self.vendeur, self.acheteur, c1)
        self.assertFalse(
            MouvementPoints.objects.filter(
                user=self.acheteur, type=MouvementPoints.Type.REGULIER
            ).exists()
        )
        c2 = creer_commande_payee(self.acheteur, self.produit, quantite=1)
        _livrer_et_reverser(self.vendeur, self.acheteur, c2)
        regulier = MouvementPoints.objects.filter(
            user=self.acheteur, type=MouvementPoints.Type.REGULIER
        ).first()
        self.assertIsNotNone(regulier)
        self.assertEqual(regulier.points, 150)
        # La 3e commande ne re-déclenche PAS le bonus (== seuil exact).
        c3 = creer_commande_payee(self.acheteur, self.produit, quantite=1)
        _livrer_et_reverser(self.vendeur, self.acheteur, c3)
        self.assertEqual(
            MouvementPoints.objects.filter(
                user=self.acheteur, type=MouvementPoints.Type.REGULIER
            ).count(),
            1,
        )


class ParrainageTests(TestCase):
    """Code ami : liaison volontaire, récompense au 1er achat terminé."""

    def setUp(self):
        self.parrain = creer_compte("par_parrain")
        self.filleul = creer_compte("par_filleul")
        self.code = CodeParrainage.objects.create(
            user=self.parrain, code="HOOL-TEST01"
        )
        self.vendeur = creer_compte("vend_parr", role="vendeur")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(self.boutique, prix="100000.00")

    def test_liaison_api_puis_recompense_premier_achat(self):
        client = APIClient()
        client.force_authenticate(self.filleul)
        reponse = client.post(
            "/api/v1/gamification/parrainage/lier/",
            {"code_ami": " hool-test01 "},
            format="json",
        )
        self.assertEqual(reponse.status_code, 201, reponse.data)
        lien = Parrainage.objects.get(filleul=self.filleul)
        self.assertEqual(lien.statut, Parrainage.Statut.LIE)
        self.assertEqual(lien.parrain_id, self.parrain.pk)

        # Première commande terminée du filleul → les DEUX comptes gagnent.
        commande = creer_commande_payee(self.filleul, self.produit, quantite=1)
        _livrer_et_reverser(self.vendeur, self.filleul, commande)
        lien.refresh_from_db()
        self.assertEqual(lien.statut, Parrainage.Statut.RECOMPENSE)
        self.assertEqual(lien.points_filleul, 100)
        self.assertEqual(lien.points_parrain, 200)
        self.assertEqual(
            MouvementPoints.objects.filter(
                user=self.filleul, type=MouvementPoints.Type.PARRAINAGE_FILLEUL
            ).count(),
            1,
        )
        self.assertEqual(
            MouvementPoints.objects.filter(
                user=self.parrain, type=MouvementPoints.Type.PARRAINAGE_PARRAIN
            ).count(),
            1,
        )
        # Rejeu (recomposition du service) : le parrainage n'est pas
        # re-récompensé (statut passe, ledger inchangé — RG-06).
        from apps.gamification.services import attribuer_points_commande

        attribuer_points_commande(commande)
        self.assertEqual(
            MouvementPoints.objects.filter(
                user=self.parrain, type=MouvementPoints.Type.PARRAINAGE_PARRAIN
            ).count(),
            1,
        )

    def test_code_ami_inconnu_et_double_liaison_refuses(self):
        client = APIClient()
        client.force_authenticate(self.filleul)
        self.assertEqual(
            client.post(
                "/api/v1/gamification/parrainage/lier/",
                {"code_ami": "HOOL-INCONNU"},
                format="json",
            ).status_code,
            404,
        )
        self.assertEqual(
            client.post(
                "/api/v1/gamification/parrainage/lier/",
                {"code_ami": "HOOL-TEST01"},
                format="json",
            ).status_code,
            201,
        )
        # Deuxième saisie (même ou autre code) : refus.
        self.assertEqual(
            client.post(
                "/api/v1/gamification/parrainage/lier/",
                {"code_ami": "HOOL-TEST01"},
                format="json",
            ).status_code,
            400,
        )

    def test_auto_parrainage_impossible(self):
        client = APIClient()
        client.force_authenticate(self.parrain)
        reponse = client.post(
            "/api/v1/gamification/parrainage/lier/",
            {"code_ami": self.code.code},
            format="json",
        )
        self.assertEqual(reponse.status_code, 400)

    def test_code_ami_generes_uniques(self):
        c1 = creer_compte("par_code1")
        c2 = creer_compte("par_code2")
        from apps.gamification.services import code_ami

        code1 = code_ami(c1)
        code2 = code_ami(c2)
        self.assertTrue(code1.code.startswith("HOOL-"))
        self.assertNotEqual(code1.code, code2.code)
        self.assertEqual(code_ami(c1).code, code1.code)  # stable


class PointsApiTests(APITestCase):
    """GET /gamification/points/ et /parrainage/ — compte connecté (N-1)."""

    def setUp(self):
        self.utilisateur = creer_compte("api_pts")
        MouvementPoints.objects.create(
            user=self.utilisateur,
            type=MouvementPoints.Type.ACHAT,
            points=250,
            note="test",
        )

    def test_points_necessite_authentification(self):
        self.assertEqual(
            self.client.get("/api/v1/gamification/points/").status_code, 401
        )

    def test_solde_et_mouvements_relus_du_ledger(self):
        self.client.force_authenticate(self.utilisateur)
        reponse = self.client.get("/api/v1/gamification/points/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.data["solde"], 250)
        self.assertEqual(len(reponse.data["mouvements"]), 1)
        self.assertEqual(
            reponse.data["mouvements"][0]["type_affiche"],
            "Points d'achat (commande terminée)",
        )

    def test_parrainage_vue_code_filleuls(self):
        filleul = creer_compte("api_filleul")
        Parrainage.objects.create(
            parrain=self.utilisateur,
            filleul=filleul,
            statut=Parrainage.Statut.RECOMPENSE,
            points_parrain=200,
        )
        self.client.force_authenticate(self.utilisateur)
        reponse = self.client.get("/api/v1/gamification/parrainage/")
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(reponse.data["code_ami"].startswith("HOOL-"))
        self.assertEqual(reponse.data["filleuls"][0]["filleul"], filleul.username)
        self.assertEqual(reponse.data["filleuls"][0]["points_parrain"], 200)


class BadgesVendeurTests(TestCase):
    """Badges calculés : ventes, réponse rapide, top du mois."""

    def setUp(self):
        self.vendeur = creer_compte("vend_badge", role="vendeur")
        self.boutique = creer_boutique_verifiee(self.vendeur)
        self.produit = creer_produit_publie(self.boutique, prix="1000.00")
        self.acheteur = creer_compte("cli_badge")

    def _vendre(self):
        commande = creer_commande_payee(self.acheteur, self.produit, quantite=1)
        return _livrer_et_reverser(self.vendeur, self.acheteur, commande)

    def test_niveau_ventes_pur(self):
        self.assertEqual(niveau_ventes(0), ("aucun", "Aucune vente confirmée", 10))
        self.assertEqual(niveau_ventes(9)[0], "aucun")
        self.assertEqual(niveau_ventes(10)[0], "bronze")
        self.assertEqual(niveau_ventes(50)[0], "argent")
        self.assertEqual(niveau_ventes(100)[0], "or")
        self.assertIsNone(niveau_ventes(150)[2])  # plus de palier

    def test_badges_ventes_apres_une_livraison_confirmee(self):
        self._vendre()
        donnees = badges_vendeur(self.vendeur)
        badge = next(b for b in donnees["badges"] if b["code"] == "ventes")
        self.assertEqual(badge["progression"]["ventes"], 1)
        self.assertFalse(badge["obtenu"])  # 1 < 10 : badge non mérité
        self.assertEqual(badge["progression"]["prochain_palier"], 10)

    def test_badge_reponse_rapide_apres_trois_reponses_courtes(self):
        from apps.chat.models import Message

        # 3 conversations : chaque demande est suivie d'une réponse 30 s
        # après. Les created_at sont posés EXPLICITEMENT via update()
        # (update contourne auto_now_add) : ordonner 6 messages créés à
        # la milliseconde via l'horloge casse sur des machines à
        # granularité grossière (Windows) — vu le 2027-01-01 avec
        # nb_reponses 2 != 3.
        base = timezone.now() - timedelta(hours=1)
        for i in range(3):
            demande = Message.objects.create(
                produit=self.produit,
                sender=self.acheteur,
                receiver=self.vendeur,
                content=f"Bonjour, dispo ? ({i})",
            )
            reponse = Message.objects.create(
                produit=self.produit,
                sender=self.vendeur,
                receiver=self.acheteur,
                content=f"Oui, dispo ! ({i})",
            )
            Message.objects.filter(pk=demande.pk).update(
                created_at=base + timedelta(seconds=90 * i)
            )
            Message.objects.filter(pk=reponse.pk).update(
                created_at=base + timedelta(seconds=90 * i + 30)
            )
        temps = temps_reponse_vendeur(self.vendeur)
        self.assertEqual(temps["nb_reponses"], 3)
        self.assertEqual(temps["delai_moyen_minutes"], 0)
        badge = next(
            b for b in badges_vendeur(self.vendeur)["badges"]
            if b["code"] == "reponse_rapide"
        )
        self.assertTrue(badge["obtenu"])

    def test_badge_reponse_rapide_exige_trois_reponses(self):
        from apps.chat.models import Message

        Message.objects.create(
            produit=self.produit,
            sender=self.acheteur,
            receiver=self.vendeur,
            content="Bonjour",
        )
        Message.objects.create(
            produit=self.produit,
            sender=self.vendeur,
            receiver=self.acheteur,
            content="Oui",
        )
        badge = next(
            b for b in badges_vendeur(self.vendeur)["badges"]
            if b["code"] == "reponse_rapide"
        )
        self.assertFalse(badge["obtenu"])  # 1 réponse < MIN_REPONSES_RAPIDE

    def test_top_vendeur_du_mois_journal_livraisons(self):
        # Une livraison confirmée PUIS datée au 15 du mois précédent
        # (robuste quelle que soit la date d'exécution du test). Le
        # datetime est rendu AWARE : une date naïve passée au champ
        # déclenchait un RuntimeWarning Django à chaque exécution.
        self._vendre()
        livraison = self._vendre().livraison
        fin_mois_passe = timezone.localdate().replace(day=1) - timedelta(days=1)
        quinze_mois_passe = timezone.make_aware(
            datetime.combine(fin_mois_passe.replace(day=15), datetime.min.time())
        )
        EvenementSuivi.objects.filter(
            livraison=livraison, type=EvenementSuivi.Type.LIVREE
        ).update(created_at=quinze_mois_passe)
        top = top_vendeurs_mois()
        self.assertEqual(top["gagnant_id"], self.vendeur.pk)
        self.assertEqual(top["classement"][0]["ventes"], 1)
        badge = next(
            b for b in badges_vendeur(self.vendeur)["badges"]
            if b["code"] == "top_mois"
        )
        self.assertTrue(badge["obtenu"])

    def test_vitrine_publique_badges_merites_seulement(self):
        # Aucune vente : « ventes » non mérité → invisible en vitrine.
        resultats = badges_publics_boutique(self.boutique)
        codes = [b["code"] for b in resultats["badges"]]
        self.assertNotIn("ventes", codes)
        self.assertNotIn("top_mois", codes)
        self.assertEqual(resultats["niveau_verification"], 0)
        # Une vente confirmée → niveau 1 (téléphone), badge toujours non mérité.
        self._vendre()
        self.vendeur.is_phone_verified = True
        self.vendeur.save(update_fields=["is_phone_verified"])
        resultats = badges_publics_boutique(self.boutique)
        self.assertEqual(resultats["niveau_verification"], 1)


class AdminGamificationTests(APITestCase):
    """Console admin (RG-10) : réglage, paliers, top du mois."""

    def setUp(self):
        self.admin = creer_compte("admin_gam", role="admin")
        self.admin.is_staff = True
        self.admin.save(update_fields=["is_staff"])
        self.client.force_authenticate(self.admin)

    def test_regle_get_cree_defauts_et_post_maj(self):
        reponse = self.client.get("/api/v1/admin/gamification/regle/")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.data["points_par_1000_fcfa"], 10)
        reponse = self.client.post(
            "/api/v1/admin/gamification/regle/",
            {
                "points_par_1000_fcfa": 20,
                "nb_achats_mois_regulier": 0,
                "points_regulier_mois": 0,
            },
            format="json",
        )
        self.assertEqual(reponse.status_code, 200)
        regle = RegleGamification.objects.get(pk=1)
        self.assertEqual(regle.points_par_1000_fcfa, 20)
        self.assertEqual(regle.nb_achats_mois_regulier, 0)

    def test_regle_post_invalide_refuse(self):
        reponse = self.client.post(
            "/api/v1/admin/gamification/regle/",
            {"points_par_1000_fcfa": -5},
            format="json",
        )
        self.assertEqual(reponse.status_code, 400)

    def test_paliers_creation_et_bascule(self):
        reponse = self.client.post(
            "/api/v1/admin/gamification/paliers/",
            {"nb_achats": 3, "points_bonus": 100},
            format="json",
        )
        self.assertEqual(reponse.status_code, 201)
        palier_id = reponse.data["id"]
        # Doublon refusé.
        reponse = self.client.post(
            "/api/v1/admin/gamification/paliers/",
            {"nb_achats": 3, "points_bonus": 50},
            format="json",
        )
        self.assertEqual(reponse.status_code, 400)
        # Bascule idempotente.
        reponse = self.client.post(
            f"/api/v1/admin/gamification/paliers/{palier_id}/etat/",
            {"is_active": False},
            format="json",
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(reponse.data["is_active"])

    def test_rg10_routes_admin_reservees(self):
        simple = creer_compte("gam_simple")
        client = APIClient()
        client.force_authenticate(simple)
        for chemin in (
            "/api/v1/admin/gamification/regle/",
            "/api/v1/admin/gamification/paliers/",
            "/api/v1/admin/gamification/top-vendeurs/",
        ):
            self.assertEqual(client.get(chemin).status_code, 403, chemin)
        # Les deux routes d'écriture refusent aussi en POST (RG-10).
        self.assertEqual(
            client.post(
                "/api/v1/admin/gamification/regle/", {}, format="json"
            ).status_code,
            403,
        )
        self.assertEqual(
            client.post(
                "/api/v1/admin/gamification/paliers/", {}, format="json"
            ).status_code,
            403,
        )

    def test_top_vendeurs_structure(self):
        reponse = self.client.get("/api/v1/admin/gamification/top-vendeurs/")
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("annee", reponse.data)
        self.assertIn("mois", reponse.data)
        self.assertIn("classement", reponse.data)
