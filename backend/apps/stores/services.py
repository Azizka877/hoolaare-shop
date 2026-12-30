from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db.models import Avg, Count, F, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone
from django.utils.text import slugify
from datetime import timedelta

from apps.catalog.models import Product
from apps.disputes.models import Litige
from apps.orders.models import Order, OrderItem
from apps.payments.models import Paiement
from apps.reviews.models import Avis

from .models import Store


def slug_boutique_unique(nom):
    """Slug lisible et unique : chez-fatou, chez-fatou-2…"""
    base = slugify(nom) or "boutique"
    candidat, numero = base, 2
    while Store.objects.filter(slug=candidat).exists():
        candidat = f"{base}-{numero}"
        numero += 1
    return candidat


def creer_boutique(vendeur, *, name, description="", phone="", location="",
                   logo=None, banner=None):
    """Un vendeur ne possède qu'UNE boutique (OneToOne, CDC §12)."""
    if hasattr(vendeur, "store"):
        raise ValidationError("Vous possédez déjà une boutique.")
    boutique = Store(
        seller=vendeur,
        name=name,
        description=description,
        phone=phone,
        location=location,
        logo=logo,
        banner=banner,
    )
    boutique.slug = slug_boutique_unique(name)
    boutique.save()
    return boutique


# --- Lot 21 : tableau de bord vendeur (CDC §7) ------------------------------
# « Tableau de bord : commandes, chiffre d'affaires, produits actifs, taux
# d'annulation, litiges et évaluations » ; « Suivi des paiements : en
# attente, protégé, en litige, libéré, remboursé ».
#
# Une commande PEUT mélanger plusieurs boutiques (le panier n'impose pas
# de mono-boutique) : chaque montant est donc calculé PAR LIGNE
# (OrderItem × prix_unitaire × quantite), JAMAIS sur commande.total.
# RG-08 : statuts commande / paiement / livraison restent DISTINCTS —
# la partition ci-dessous ne traverse que les statuts de commande.

STATUTS_PROTEGE = (
    Order.Statut.PAYEE,
    Order.Statut.ACCEPTEE,
    Order.Statut.EN_PREPARATION,
    Order.Statut.EXPEDIEE,
    Order.Statut.LIVREE,
)
STATUTS_LITIGE = (Order.Statut.EN_LITIGE,)
STATUTS_LIBERE = (Order.Statut.TERMINEE,)
# Annulée / retournée : l'argent est reparti à l'acheteur (RG-05/RG-06 :
# remboursement tranché par le support ou annulation).
STATUTS_REMBOURSE = (Order.Statut.ANNULEE, Order.Statut.RETOURNEE)
# Chiffre d'affaires : commandes PAYÉES — fonds sous séquestre, en
# litige ou déjà reversés. Hors attente (jamais payé) et hors
# annulées/retournées (l'argent est reparti).
STATUTS_CA = STATUTS_PROTEGE + STATUTS_LITIGE + STATUTS_LIBERE

# Litige « ouvert » = états actifs seulement ; décision prise,
# remboursé et clos sont des litiges réglés (CDC §11).
STATUTS_LITIGE_OUVERT = (
    Litige.Statut.OUVERT,
    Litige.Statut.PREUVES_ATTENDUES,
    Litige.Statut.EN_EXAMEN,
    Litige.Statut.RETOUR_EN_COURS,
)


def _somme_lignes(vendeur, statuts, **filtres):
    """Somme prix_unitaire × quantite des MES lignes aux statuts donnés
    (Decimal quantisé à 0,01 — même précision que la base)."""
    total = (
        OrderItem.objects.filter(
            product__store__seller=vendeur,
            order__statut__in=statuts,
            **filtres,
        ).aggregate(total=Sum(F("prix_unitaire") * F("quantite")))["total"]
    )
    return Decimal(str(total or "0")).quantize(Decimal("0.01"))


def tableau_de_bord(vendeur):
    """Agrégats du tableau de bord vendeur (CDC §7), recalculés en base
    à chaque appel — l'argent ne se met jamais en cache."""
    lignes = OrderItem.objects.filter(product__store__seller=vendeur)

    # Commandes reçues : au moins une de mes lignes, hors paniers jamais
    # payés (en_attente_paiement = intention d'achat, pas de vente).
    commandes_recues = (
        lignes.exclude(order__statut=Order.Statut.EN_ATTENTE_PAIEMENT)
        .values("order_id")
        .distinct()
        .count()
    )
    commandes_perdues = (
        lignes.filter(order__statut__in=STATUTS_REMBOURSE)
        .values("order_id")
        .distinct()
        .count()
    )
    taux_annulation = (
        round(commandes_perdues * 100 / commandes_recues, 1)
        if commandes_recues
        else 0.0
    )

    # Évaluations : avis vérifiés RG-09 sur les produits du vendeur.
    avis = Avis.objects.filter(produit__store__seller=vendeur).aggregate(
        moyenne=Avg("note"), total=Count("id")
    )
    moyenne = avis["moyenne"]
    note_moyenne = (
        str(Decimal(str(moyenne)).quantize(Decimal("0.1"))) if moyenne else None
    )

    # Remboursé : annulée/retournée MAIS l'argent a réellement existé
    # (un paiement CONFIRMEE sur la commande) — les paniers abandonnés
    # ne sont pas des remboursements.
    rembourse = _somme_lignes(
        vendeur,
        STATUTS_REMBOURSE,
        order__paiements__statut=Paiement.Statut.CONFIRMEE,
    )

    chiffre_affaires = _somme_lignes(vendeur, STATUTS_CA)
    panier_moyen = (
        (chiffre_affaires / commandes_recues).quantize(Decimal("0.01"))
        if commandes_recues
        else Decimal("0.00")
    )
    litiges_total = Litige.objects.filter(vendeur=vendeur).count()
    taux_litiges = (
        round(litiges_total * 100 / commandes_recues, 1)
        if commandes_recues
        else 0.0
    )

    return {
        "kpi": {
            "nb_commandes": commandes_recues,
            "chiffre_affaires": str(chiffre_affaires),
            "produits_actifs": Product.objects.filter(
                store__seller=vendeur,
                statut=Product.Statut.PUBLIE,
                is_available=True,
            ).count(),
            "taux_annulation": taux_annulation,
            "nb_litiges_ouverts": Litige.objects.filter(
                vendeur=vendeur, statut__in=STATUTS_LITIGE_OUVERT
            ).count(),
            "note_moyenne": note_moyenne,
            "nb_avis": avis["total"] or 0,
        },
        # Fonctionnalité n°5 — analytics vendeur (CDC §7) : panier
        # moyen, ventes des 14 derniers jours, top produits, taux de
        # litiges. Mêmes règles d'argent que le reste : agrégats SQL sur
        # MES lignes uniquement, jamais recalculés côté front (RG-01).
        "analytics": {
            "panier_moyen": str(panier_moyen),
            "taux_litiges": taux_litiges,
            "ventes_14_jours": _ventes_par_jour(vendeur),
            "top_produits": _top_produits(vendeur),
            "total_vues": Product.objects.filter(
                store__seller=vendeur, statut=Product.Statut.PUBLIE
            ).aggregate(total=Sum("nb_vues"))["total"]
            or 0,
        },
        "paiements": {
            "attente": str(
                _somme_lignes(vendeur, (Order.Statut.EN_ATTENTE_PAIEMENT,))
            ),
            "protege": str(_somme_lignes(vendeur, STATUTS_PROTEGE)),
            "litige": str(_somme_lignes(vendeur, STATUTS_LITIGE)),
            "libere": str(_somme_lignes(vendeur, STATUTS_LIBERE)),
            "rembourse": str(rembourse),
        },
    }


def _ventes_par_jour(vendeur, jours=14):
    """Ventes des N derniers jours, une ligne par jour écoulé.

    Une « vente » = une ligne de commande au statut CA (payée ou mieux).
    Les jours sans vente apparaissent avec total 0 — la courbe ne
    « disparait » pas, le vendeur voit les trous (c'est tout l'intérêt).
    """
    aujourdhui = timezone.localdate()
    debut = aujourdhui - timedelta(days=jours - 1)
    lignes = {
        ligne["jour"]: ligne
        for ligne in OrderItem.objects.filter(
            product__store__seller=vendeur,
            order__statut__in=STATUTS_CA,
            order__created_at__date__gte=debut,
        )
        .annotate(jour=TruncDate("order__created_at"))
        .values("jour")
        .annotate(
            total=Sum(F("prix_unitaire") * F("quantite")),
            commandes=Count("order_id", distinct=True),
        )
    }
    serie = []
    for decalage in range(jours):
        jour = debut + timedelta(days=decalage)
        ligne = lignes.get(jour)
        serie.append(
            {
                "date": jour.isoformat(),
                "total": str(
                    Decimal(str(ligne["total"] or 0)).quantize(Decimal("0.01"))
                )
                if ligne
                else "0.00",
                "commandes": ligne["commandes"] if ligne else 0,
            }
        )
    return serie


def _top_produits(vendeur, limite=5):
    """Top produits par chiffre d'affaires — la fiche qui travaille.

    Les vues viennent du compteur (fonctionnalité n°4) : côté vendeur,
    comparer vues et ventes révèle les fiches qui attirent mais ne
    convainquent pas (prix, photos, description).
    """
    lignes = (
        OrderItem.objects.filter(
            product__store__seller=vendeur,
            order__statut__in=STATUTS_CA,
        )
        .values(
            "product_id",
            "product__title",
            "product__nb_vues",
            "product__statut",
        )
        .annotate(
            # total AVANT quantite_vendue : F("quantite") doit résoudre
            # le champ réel, pas une annotation agrégat du même nom.
            total=Sum(F("prix_unitaire") * F("quantite")),
            quantite_vendue=Sum("quantite"),
        )
        .order_by("-total")[:limite]
    )
    return [
        {
            "id": ligne["product_id"],
            "titre": ligne["product__title"],
            "statut": ligne["product__statut"],
            "vues": ligne["product__nb_vues"],
            "quantite": ligne["quantite_vendue"],
            "total": str(
                Decimal(str(ligne["total"] or 0)).quantize(Decimal("0.01"))
            ),
        }
        for ligne in lignes
    ]
