"""Aides partagées aux tests métier (flux d'argent — CDC §13).

Ce module n'est PAS découvert comme suite de tests (nom `aides_tests.py`,
hors motif `test*.py`) : il fournit des fixtures lisibles réutilisées par
apps.orders / apps.payments / apps.shipments.

Chemin réel testé : panier → commande (stock décrémenté) → paiement
simulé confirmé serveur → commande « payée — fonds protégés ».
"""

from decimal import Decimal

from django.contrib.auth import get_user_model

from apps.catalog.models import Category
from apps.catalog.services import creer_produit
from apps.orders.services import ajouter_article, passer_commande
from apps.payments.services import confirmer_simulation, initier_paiement
from apps.stores.services import creer_boutique

User = get_user_model()

ADRESSE_TEST = "Sacré-Cœur 3, Villa 42, Dakar"
TELEPHONE_TEST = "+221770000001"


def creer_compte(username, *, role="acheteur", phone="+221770000000"):
    """Compte prêt à l'emploi avec le rôle demandé."""
    return User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password="MotDePasse123!",
        phone=phone,
        role=role,
    )


def creer_boutique_verifiee(vendeur, name="Daral Bi"):
    """Boutique du vendeur, déjà vérifiée (file de travail expédition)."""
    boutique = creer_boutique(vendeur, name=name, location="Thiès")
    boutique.statut = boutique.Statut.VERIFIEE
    boutique.save(update_fields=["statut"])
    return boutique


def creer_produit_publie(
    boutique, *, titre="Mouton Ladoum adulte", prix="200000.00", stock=10
):
    """Produit publié et disponible, dans la catégorie du CDC."""
    categorie, _ = Category.objects.get_or_create(
        name="Bétail & Élevage", defaults={"slug": "betail-elevage"}
    )
    return creer_produit(
        boutique,
        category=categorie,
        title=titre,
        price=Decimal(prix),
        stock=stock,
        statut="publie",
    )


def creer_commande_payee(acheteur, produit, *, quantite=2):
    """Le chemin complet jusqu'au séquestre : panier → commande →
    paiement simulé confirmé. Retourne la commande « payée — fonds
    protégés » prête pour l'expédition."""
    ajouter_article(acheteur, produit, quantite)
    commande = passer_commande(
        acheteur, adresse=ADRESSE_TEST, telephone=TELEPHONE_TEST
    )
    paiement = initier_paiement(acheteur, commande_id=commande.pk)
    confirmer_simulation(paiement.pk, acheteur, resultat="succes")
    commande.refresh_from_db()
    return commande