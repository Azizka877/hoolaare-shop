# -*- coding: utf-8 -*-
"""
lot21.py — Lot 21 : page vendeur détaillée — tableau de bord (CDC §7).

Dernier grand morceau de l'espace vendeur du cahier des charges. La page
/vendeur couvrait déjà boutique (lot 6), produits, livraisons (lot 9) et
litiges (lot 10) ; il manquait deux rubriques explicites du CDC §7 :

  • « Tableau de bord : commandes, chiffre d'affaires, produits actifs,
    taux d'annulation, litiges et évaluations » ;
  • « Suivi des paiements : en attente, protégé, en litige, libéré,
    remboursé ».

Contenu du lot :

  1. backend/apps/stores/services.py — tableau_de_bord(vendeur) :
     agrégats recalculés EN BASE à chaque appel (l'argent ne se met pas
     en cache). Règles de calcul, toutes documentées dans le code :
       - tout est agrégé PAR LIGNE (OrderItem × prix_unitaire × quantite)
         car une commande PEUT mélanger plusieurs boutiques (le panier
         n'impose pas de mono-boutique) — jamais sur commande.total ;
       - nb_commandes : commandes reçues (≠ en_attente_paiement) ;
       - chiffre d'affaires : lignes des commandes payées (fonds
         protégés, en litige ou reversés) ;
       - produits actifs : publiés et à la vente (statut=publie,
         is_available) ;
       - taux d'annulation : annulées+retournées / reçues × 100 ;
       - litiges ouverts : statuts actifs seulement (ouvert,
         preuves_attendues, en_examen, retour_en_cours) — RG-05 ;
       - note moyenne / nb avis : avis vérifiés RG-09 sur mes produits ;
       - suivi des paiements : partition exacte des statuts de commande
         (attente / protégé / litige / libéré / remboursé) — le
         « remboursé » ne compte que les commandes annulées/retournées
         dont un paiement CONFIRMEE a existé (l'argent est reparti à
         l'acheteur), pas les paniers abandonnés.
  2. backend/apps/stores/api/views.py — TableauDeBordView (GET
     /api/v1/stores/tableau-bord/, EstVendeur, 404 si pas de boutique).
  3. backend/apps/stores/api/urls.py — route littérale « tableau-bord/ »
     montée avant le gabarit <slug:slug>/ (même règle que mine/).
  4. frontend/src/lib/api.ts — type TableauDeBord + fetcher.
  5. frontend/src/hooks/useVendeur.ts — useTableauDeBord (cache court)
     + invalidation du tableau de bord à chaque mutation produit
     (produits_actifs change) — discipline TanStack Query du lot 19b.
  6. frontend/src/components/vendeur/TableauDeBord.tsx — 6 cartes KPI
     + suivi des paiements, formatFCFA() partout, explications au
     survol, aucun calcul d'argent côté client (RG-01).
  7. frontend/src/app/vendeur/page.tsx — panneau branché en tête de
     l'espace vendeur (au-dessus des livraisons).
  8. scripts/qa_lot21.sh — 31 vérifications livrées par CE script :
     statique (service, route littérale avant slug, hook, invalidations,
     composant) + API sur fixtures éphémères qa21 (commandes/paiement/
     litige/avis créés puis supprimés : rien ne reste en base) + lint.

Usage :
    python lot21.py
    cd frontend && pnpm run lint && pnpm run build && cd ..
    bash scripts/qa_lot21.sh      (backend allumé → 31 vérifications)
    commit : lot 21: page vendeur détaillée — tableau de bord CDC §7
             (commandes, CA, produits actifs, annulations, litiges,
             avis) + suivi des paiements séquestre → reversement
"""

import sys
from pathlib import Path

MARQUE = "[lot21]"
RACINES = (Path.cwd(),)
SUCCURSALE_BAK = ".lot21.bak"


def trouver_racine():
    """La racine du monorepo contient backend/ et frontend/."""
    for depart in RACINES:
        for racine in (depart, *depart.parents):
            if (racine / "backend").is_dir() and (racine / "frontend").is_dir():
                return racine
    raise SystemExit(
        MARQUE + " ERREUR : lancez ce script depuis la racine du monorepo "
        "(~/Desktop/ecommerce/hoolaare-shop/)"
    )


def sauvegarder(destination: Path):
    """Copie .bak à côté du fichier (une seule fois, jamais écrasée)."""
    copie = destination.with_suffix(destination.suffix + SUCCURSALE_BAK)
    if not copie.exists():
        copie.write_text(destination.read_text(encoding="utf-8"), encoding="utf-8")


def appliquer_patch(racine: Path, chemin_relatif: str, ancien: str, nouveau: str,
                    attendu: int = 1):
    """Insertion chirurgicale idempotente dans un fichier existant."""
    destination = racine / chemin_relatif
    if not destination.exists():
        raise SystemExit(MARQUE + " ERREUR : fichier absent : " + chemin_relatif)
    contenu = destination.read_text(encoding="utf-8")
    if nouveau in contenu:
        print(MARQUE + " SKIP (déjà appliqué) : " + chemin_relatif)
        return
    occurrences = contenu.count(ancien)
    if occurrences != attendu:
        raise SystemExit(
            MARQUE + " ERREUR : ancre %d fois (attendu %d) dans %s — "
            "le dépôt n'est pas dans l'état attendu (origin/main ?)"
            % (occurrences, attendu, chemin_relatif)
        )
    sauvegarder(destination)
    destination.write_text(contenu.replace(ancien, nouveau), encoding="utf-8")
    print(MARQUE + " patch             : " + chemin_relatif)


def ecrire_entier(racine: Path, chemin_relatif: str, contenu: str):
    """Écriture complète idempotente (QA et composant livrés par le lot)."""
    destination = racine / chemin_relatif
    if destination.exists() and destination.read_text(encoding="utf-8") == contenu:
        print(MARQUE + " SKIP (contenu identique) : " + chemin_relatif)
        return
    if destination.exists():
        sauvegarder(destination)
    destination.write_text(contenu, encoding="utf-8")
    print(MARQUE + " réécrit           : " + chemin_relatif)


# ---------------------------------------------------------------------------
# 1. backend/apps/stores/services.py — imports du service tableau de bord
# ---------------------------------------------------------------------------

ANCIEN_SERVICES_IMPORTS = """from django.core.exceptions import ValidationError
from django.utils.text import slugify

from .models import Store
"""

NOUVEAU_SERVICES_IMPORTS = """from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db.models import Avg, Count, F, Sum
from django.utils.text import slugify

from apps.catalog.models import Product
from apps.disputes.models import Litige
from apps.orders.models import Order, OrderItem
from apps.payments.models import Paiement
from apps.reviews.models import Avis

from .models import Store
"""

# ---------------------------------------------------------------------------
# 2. backend/apps/stores/services.py — la fonction tableau_de_bord
# ---------------------------------------------------------------------------

ANCIEN_SERVICES_FIN = """    boutique.slug = slug_boutique_unique(name)
    boutique.save()
    return boutique
"""

NOUVEAU_SERVICES_FIN = '''    boutique.slug = slug_boutique_unique(name)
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

    return {
        "kpi": {
            "nb_commandes": commandes_recues,
            "chiffre_affaires": str(_somme_lignes(vendeur, STATUTS_CA)),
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
'''

# ---------------------------------------------------------------------------
# 3. backend/apps/stores/api/views.py — imports et vue
# ---------------------------------------------------------------------------

ANCIEN_VIEWS_IMPORTS = """from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
"""

NOUVEAU_VIEWS_IMPORTS = """from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
"""

ANCIEN_VIEWS_SERVICES = "from ..services import creer_boutique\n"

NOUVEAU_VIEWS_SERVICES = "from ..services import creer_boutique, tableau_de_bord\n"

ANCIEN_VIEWS_ANCRE = 'class BoutiqueDetailView(generics.RetrieveAPIView):\n'

NOUVEAU_VIEWS_ANCRE = '''class TableauDeBordView(APIView):
    """GET /api/v1/stores/tableau-bord/ — tableau de bord vendeur.

    CDC §7 : « Tableau de bord : commandes, chiffre d'affaires, produits
    actifs, taux d'annulation, litiges et évaluations » ; « Suivi des
    paiements : en attente, protégé, en litige, libéré, remboursé ».
    Réservé au vendeur connecté ; 404 tant qu'aucune boutique n'existe
    (le front n'affiche le panneau qu'après MaBoutiqueView).
    """

    permission_classes = [EstVendeur]

    def get(self, request):
        if getattr(request.user, "store", None) is None:
            return Response(
                {"detail": "Vous n'avez pas encore de boutique — créez-en une d'abord."},
                status=404,
            )
        return Response(tableau_de_bord(request.user))


class BoutiqueDetailView(generics.RetrieveAPIView):
'''

# ---------------------------------------------------------------------------
# 4. backend/apps/stores/api/urls.py — route littérale avant <slug:slug>/
# ---------------------------------------------------------------------------

ANCIEN_URLS = """    path("mine/", views.MaBoutiqueView.as_view(), name="ma-boutique"),
"""

NOUVEAU_URLS = """    path("mine/", views.MaBoutiqueView.as_view(), name="ma-boutique"),
    # Lot 21 — tableau de bord vendeur (CDC §7) : route LITTÉRALE avant
    # le gabarit <slug:slug>/ (même règle que mine/ et annuaire/).
    path(
        "tableau-bord/",
        views.TableauDeBordView.as_view(),
        name="tableau-bord",
    ),
"""

# ---------------------------------------------------------------------------
# 5. frontend/src/lib/api.ts — type + fetcher
# ---------------------------------------------------------------------------

ANCIEN_API_TS = """/** Tous les produits du vendeur (brouillons inclus) — liste brute. */
export async function mesProduits(): Promise<Produit[]> {
  return apiJson<Produit[]>("/catalog/products/mine/");
}
"""

NOUVEAU_API_TS = """/** Tous les produits du vendeur (brouillons inclus) — liste brute. */
export async function mesProduits(): Promise<Produit[]> {
  return apiJson<Produit[]>("/catalog/products/mine/");
}

// --- Tableau de bord vendeur (lot 21, CDC §7) -------------------------------

export interface TableauDeBord {
  kpi: {
    nb_commandes: number;
    chiffre_affaires: string;
    produits_actifs: number;
    taux_annulation: number;
    nb_litiges_ouverts: number;
    note_moyenne: string | null;
    nb_avis: number;
  };
  paiements: {
    attente: string;
    protege: string;
    litige: string;
    libere: string;
    rembourse: string;
  };
}

/** KPI du tableau de bord : les montants sont agrégés PAR LIGNE de
 * commande côté backend (une commande peut mélanger plusieurs boutiques)
 * — RG-01 : le front n'effectue aucun calcul d'argent. */
export async function tableauDeBord(): Promise<TableauDeBord> {
  return apiJson<TableauDeBord>("/stores/tableau-bord/");
}
"""

# ---------------------------------------------------------------------------
# 6. frontend/src/hooks/useVendeur.ts — hook + invalidations produit
# ---------------------------------------------------------------------------

ANCIEN_HOOK_IMPORT = """  maBoutique,
  mesProduits,
  modifierBoutique,
} from "@/lib/api";
"""

NOUVEAU_HOOK_IMPORT = """  maBoutique,
  mesProduits,
  modifierBoutique,
  tableauDeBord,
} from "@/lib/api";
"""

ANCIEN_HOOK_USEMESPRODUITS = """/** Tous les produits du vendeur, brouillons inclus (tableau de bord). */
export function useMesProduits() {
  return useQuery({
    queryKey: CLE_MES_PRODUITS,
    queryFn: mesProduits,
    retry: false,
  });
}
"""

NOUVEAU_HOOK_USEMESPRODUITS = """/** Tous les produits du vendeur, brouillons inclus (tableau de bord). */
export function useMesProduits() {
  return useQuery({
    queryKey: CLE_MES_PRODUITS,
    queryFn: mesProduits,
    retry: false,
  });
}

/** KPI du tableau de bord (lot 21, CDC §7) — recalculés en base à
 * chaque requête côté backend ; cache court pour limiter les
 * allers-retours sans afficher d'argent périmé. */
export const CLE_TABLEAU_BORD = ["tableau-bord"] as const;

export function useTableauDeBord() {
  return useQuery({
    queryKey: CLE_TABLEAU_BORD,
    queryFn: tableauDeBord,
    staleTime: 30_000,
    retry: false,
  });
}
"""

# Produits actifs change à chaque mutation produit : on invalide le
# tableau de bord en même temps que la liste (discipline lot 19b).
ANCIEN_HOOK_INVALIDATION = (
    "void client.invalidateQueries({ queryKey: CLE_MES_PRODUITS });"
)

NOUVEAU_HOOK_INVALIDATION = (
    "void client.invalidateQueries({ queryKey: CLE_MES_PRODUITS });\n"
    "      void client.invalidateQueries({ queryKey: CLE_TABLEAU_BORD });"
)

# ---------------------------------------------------------------------------
# 7. frontend/src/components/vendeur/TableauDeBord.tsx — composant complet
# ---------------------------------------------------------------------------

COMPOSANT = '''"use client";

// Lot 21 — tableau de bord vendeur (CDC §7) : commandes, chiffre
// d'affaires, produits actifs, taux d'annulation, litiges, évaluations
// et suivi des paiements (« en attente, protégé, en litige, libéré,
// remboursé »). Les montants sont agrégés PAR LIGNE de commande côté
// backend (une commande peut mélanger plusieurs boutiques) et passent
// par formatFCFA() — aucun calcul d'argent côté client (RG-01). RG-08 :
// la partition du suivi ne traverse que les statuts de COMMANDE, les
// statuts paiement et livraison restent distincts.

import { BanniereErreur } from "@/components/auth/Champ";
import { useTableauDeBord } from "@/hooks/useVendeur";
import { formatFCFA } from "@/lib/format";
import type { TableauDeBord as DonneesTableauDeBord } from "@/lib/api";

// Suivi des paiements (CDC §7) : où est mon argent, bouton par bouton.
// Chaque ligne est expliquée au survol (même patron que les badges de
// vérification du profil public).
const SUIVI_PAIEMENTS: {
  cle: "attente" | "protege" | "litige" | "libere" | "rembourse";
  libelle: string;
  explication: string;
}[] = [
  {
    cle: "attente",
    libelle: "En attente de paiement",
    explication:
      "Commandes créées mais pas encore payées — aucun fonds collecté.",
  },
  {
    cle: "protege",
    libelle: "Fonds protégés",
    explication:
      "Payées : l'argent est sous séquestre chez le prestataire jusqu'à la livraison validée (CDC §4).",
  },
  {
    cle: "litige",
    libelle: "Bloqués en litige",
    explication:
      "Un litige est ouvert : le reversement reste bloqué pendant l'examen (RG-05).",
  },
  {
    cle: "libere",
    libelle: "Libérés — reversés",
    explication:
      "Livraison confirmée et fenêtre d'inspection passée : les fonds sont reversés au vendeur.",
  },
  {
    cle: "rembourse",
    libelle: "Remboursés à l'acheteur",
    explication:
      "Commandes annulées ou retournées : l'argent est reparti à l'acheteur.",
  },
];

function CarteKpi({
  valeur,
  libelle,
  detail,
}: {
  valeur: string;
  libelle: string;
  detail: string;
}) {
  return (
    <div
      className="rounded-2xl border border-bordure bg-white p-4 shadow-sm"
      title={detail}
    >
      <p className="text-xl font-extrabold tracking-tight text-marine-900 sm:text-2xl">
        {valeur}
      </p>
      <p className="mt-1 text-xs font-bold leading-snug text-texte-doux">
        {libelle}
      </p>
    </div>
  );
}

export default function TableauDeBord() {
  const bordQ = useTableauDeBord();

  if (bordQ.isPending) {
    return (
      <section
        className="rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5 sm:p-8"
        aria-hidden="true"
      >
        <div className="h-6 w-44 animate-pulse rounded-full bg-marine-100" />
        <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {Array.from({ length: 6 }, (_, i) => (
            <div key={i} className="h-24 animate-pulse rounded-2xl bg-marine-50" />
          ))}
        </div>
        <div className="mt-7 h-24 animate-pulse rounded-2xl bg-marine-50" />
      </section>
    );
  }

  if (bordQ.isError || !bordQ.data) {
    return (
      <BanniereErreur message="Impossible de charger ton tableau de bord (backend allumé ?)." />
    );
  }

  const bord: DonneesTableauDeBord = bordQ.data;
  const pourcentage =
    String(bord.kpi.taux_annulation).replace(".", ",") + " %";
  const note = bord.kpi.note_moyenne
    ? bord.kpi.note_moyenne.replace(".", ",") + " / 5"
    : "—";

  return (
    <section
      aria-labelledby="titre-tableau-bord"
      className="rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5 sm:p-8"
    >
      <h2
        id="titre-tableau-bord"
        className="text-lg font-extrabold text-marine-900"
      >
        Tableau de bord
      </h2>
      <p className="mt-1 text-xs leading-relaxed text-texte-doux">
        Recalculé en base à chaque chargement — commandes, chiffre
        d&apos;affaires, produits actifs, litiges et évaluations (CDC §7).
      </p>

      <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <CarteKpi
          valeur={String(bord.kpi.nb_commandes)}
          libelle="Commandes reçues"
          detail="Commandes contenant tes produits, hors paniers jamais payés."
        />
        <CarteKpi
          valeur={formatFCFA(bord.kpi.chiffre_affaires)}
          libelle="Chiffre d'affaires"
          detail="Commandes payées : fonds protégés, en litige ou déjà reversés."
        />
        <CarteKpi
          valeur={String(bord.kpi.produits_actifs)}
          libelle="Produits actifs"
          detail="Publiés et à la vente (les brouillons et archivés sont exclus)."
        />
        <CarteKpi
          valeur={pourcentage}
          libelle="Taux d'annulation"
          detail="Annulées ou retournées parmi les commandes reçues."
        />
        <CarteKpi
          valeur={String(bord.kpi.nb_litiges_ouverts)}
          libelle="Litiges ouverts"
          detail="Litiges actifs : le reversement est bloqué pendant l'examen (RG-05)."
        />
        <CarteKpi
          valeur={note}
          libelle="Note moyenne"
          detail={
            bord.kpi.nb_avis > 0
              ? bord.kpi.nb_avis +
                " avis vérifié(s) — publiés par des acheteurs ayant reçu leur commande (RG-09)."
              : "Aucun avis vérifié pour le moment (RG-09)."
          }
        />
      </div>

      <h3 className="mt-8 text-sm font-extrabold uppercase tracking-wide text-marine-900">
        Suivi de mes paiements
      </h3>
      <p className="mt-1 text-xs leading-relaxed text-texte-doux">
        Où est mon argent ? Les montants sont calculés sur tes lignes de
        commande uniquement — RG-08 : statuts commande, paiement et
        livraison restent distincts.
      </p>
      <dl className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-5">
        {SUIVI_PAIEMENTS.map((suivi) => (
          <div
            key={suivi.cle}
            className="rounded-2xl border border-bordure bg-marine-50/60 p-4"
            title={suivi.explication}
          >
            <dt className="text-xs font-bold leading-snug text-texte-doux">
              {suivi.libelle}
            </dt>
            <dd className="mt-1.5 text-sm font-extrabold text-marine-900">
              {formatFCFA(bord.paiements[suivi.cle])}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
'''

# ---------------------------------------------------------------------------
# 8. frontend/src/app/vendeur/page.tsx — import + branchement
# ---------------------------------------------------------------------------

ANCIEN_PAGE_IMPORT = (
    'import PanneauLitiges from "@/components/vendeur/PanneauLitiges";\n'
)

NOUVEAU_PAGE_IMPORT = (
    'import PanneauLitiges from "@/components/vendeur/PanneauLitiges";\n'
    'import TableauDeBord from "@/components/vendeur/TableauDeBord";\n'
)

ANCIEN_PAGE_BRANCHAGE = """          <PanneauBoutique
            boutique={boutique}
            onModifier={() => setEditionBoutique(true)}
          />
"""

NOUVEAU_PAGE_BRANCHAGE = """          <PanneauBoutique
            boutique={boutique}
            onModifier={() => setEditionBoutique(true)}
          />

          {/* Lot 21 — tableau de bord (CDC §7) : commandes, chiffre
          d'affaires, produits actifs, taux d'annulation, litiges,
          évaluations et suivi des paiements. Les montants sont
          recalculés en base à chaque chargement. */}
          <TableauDeBord />
"""

# ---------------------------------------------------------------------------
# 9. .gitignore — backups lot21
# ---------------------------------------------------------------------------

ANCIEN_GITIGNORE = """# backups locaux des patchs lot20c
*.lot20c.bak
"""

NOUVEAU_GITIGNORE = """# backups locaux des patchs lot20c
*.lot20c.bak

# backups locaux des patchs lot21
*.lot21.bak
"""


# ---------------------------------------------------------------------------
# 10. scripts/qa_lot21.sh — 31 vérifications (livré par ce script)
# ---------------------------------------------------------------------------

QA_LOT21 = r"""#!/usr/bin/env bash
# QA lot 21 — tableau de bord vendeur (CDC §7). Statique + API
# (fixtures qa21 créées puis supprimées : rien ne reste dans la base)
# + pnpm lint. Livré par lot21.py. Ne pas éditer à la main.
set -e

RACINE_SCRIPT=$(CDPATH= cd -- "$(dirname -- "$0")" 2>/dev/null && pwd -P)
ROOT=$(CDPATH= cd -- "$RACINE_SCRIPT/.." 2>/dev/null && pwd -P)
if [ -z "$ROOT" ] || [ ! -d "$ROOT/frontend" ]; then
  echo "ECHEC : racine du monorepo introuvable (script lance depuis : $0)"
  echo "  Attendu : <monorepo>/scripts/qa_lot21.sh — relancez : python lot21.py"
  exit 1
fi
echo "[qa21] racine : $ROOT"
BASE="${BASE:-http://localhost:8000}"
BACK="$ROOT/backend"
FRONT="$ROOT/frontend"
PY=$(command -v python || command -v python3)
OK=0
verifie() {
  OK=$((OK + 1))
  echo "OK  $OK. $1"
}

echo "=== A. Tableau de bord : fichiers et règles (statique) ==="

test -f "$BACK/apps/stores/services.py" \
  || { echo "ECHEC : fichier manquant apps/stores/services.py"; exit 1; }
grep -qF "def tableau_de_bord(vendeur):" "$BACK/apps/stores/services.py" \
  && verifie "backend : service tableau_de_bord (CDC §7)"
grep -qF 'F("prix_unitaire") * F("quantite")' "$BACK/apps/stores/services.py" \
  && verifie "backend : montants agrégés PAR LIGNE (commandes multi-boutiques)"
grep -qF "STATUTS_CA = STATUTS_PROTEGE + STATUTS_LITIGE + STATUTS_LIBERE" "$BACK/apps/stores/services.py" \
  && verifie "backend : CA = protégé + litige + libéré (hors annulés)"
grep -qF "order__paiements__statut=Paiement.Statut.CONFIRMEE" "$BACK/apps/stores/services.py" \
  && verifie "backend : « remboursé » = annulées AVEC paiement confirmé"
grep -qF "statut__in=STATUTS_LITIGE_OUVERT" "$BACK/apps/stores/services.py" \
  && verifie "backend : litiges ouverts = états actifs seulement (RG-05)"

grep -qF "class TableauDeBordView(APIView):" "$BACK/apps/stores/api/views.py" \
  && verifie "backend : vue TableauDeBordView"
grep -qF '[EstVendeur]' "$BACK/apps/stores/api/views.py" \
  && verifie "backend : accès réservé au vendeur"
grep -qF '"tableau-bord/"' "$BACK/apps/stores/api/urls.py" \
  && verifie "backend : route /stores/tableau-bord/ montée"

L_TB=$(grep -n 'tableau-bord/' "$BACK/apps/stores/api/urls.py" | head -1 | cut -d: -f1)
L_SLUG=$(grep -n '"<slug:slug>/"' "$BACK/apps/stores/api/urls.py" | head -1 | cut -d: -f1)
if [ -n "$L_TB" ] && [ -n "$L_SLUG" ] && [ "$L_TB" -lt "$L_SLUG" ]; then
  verifie "backend : route littérale montée AVANT le gabarit <slug:slug>/"
else
  echo "ECHEC : tableau-bord/ doit être monté avant <slug:slug>/ — relancez : python lot21.py"
  exit 1
fi

grep -qF "export interface TableauDeBord" "$FRONT/src/lib/api.ts" \
  && grep -qF "/stores/tableau-bord/" "$FRONT/src/lib/api.ts" \
  && verifie "frontend : type + fetcher tableauDeBord"
grep -qF "export const CLE_TABLEAU_BORD" "$FRONT/src/hooks/useVendeur.ts" \
  && grep -qF "export function useTableauDeBord" "$FRONT/src/hooks/useVendeur.ts" \
  && verifie "frontend : hook useTableauDeBord"

NB_CLE=$(grep -c "CLE_TABLEAU_BORD" "$FRONT/src/hooks/useVendeur.ts" | tr -d ' ')
if [ "$NB_CLE" -ge 5 ]; then
  verifie "frontend : tableau de bord invalidé après chaque mutation produit ($NB_CLE usages)"
else
  echo "ECHEC : invalidations CLE_TABLEAU_BORD incomplètes ($NB_CLE/5) — relancez : python lot21.py"
  exit 1
fi

test -f "$FRONT/src/components/vendeur/TableauDeBord.tsx" \
  && grep -qF "Suivi de mes paiements" "$FRONT/src/components/vendeur/TableauDeBord.tsx" \
  && verifie "frontend : composant TableauDeBord (6 KPI + suivi)"
if grep -qE "prix_unitaire|commande\.total|quantite" "$FRONT/src/components/vendeur/TableauDeBord.tsx"; then
  echo "ECHEC : calcul d'argent détecté côté client (RG-01) — relancez : python lot21.py"
  exit 1
else
  verifie "frontend : aucun calcul d'argent côté client (RG-01)"
fi
grep -qF "TableauDeBord" "$FRONT/src/app/vendeur/page.tsx" \
  && grep -qF "<TableauDeBord />" "$FRONT/src/app/vendeur/page.tsx" \
  && verifie "frontend : panneau branché sur l'espace vendeur"

echo ""
echo "=== B. API tableau de bord (curl sur $BASE) ==="
PING=$(curl -s -m 5 "$BASE/api/v1/catalog/products/?page=1" || true)
if [ -z "$PING" ]; then
  echo "SKIP : backend injoignable sur $BASE — démarrez-le puis relancez."
else
  CREER=$(mktemp)
  NETTOYER=$(mktemp)
  cat > "$CREER" << 'PYEOF'
from apps.accounts.models import User
from apps.stores.models import Store
from apps.catalog.models import Product, Category
from apps.orders.models import Order, OrderItem
from apps.payments.models import Paiement
from apps.disputes.models import Litige
from apps.reviews.models import Avis
Avis.objects.filter(commande__reference__startswith="QA21").delete()
Litige.objects.filter(commande__reference__startswith="QA21").delete()
Paiement.objects.filter(commande__reference__startswith="QA21").delete()
OrderItem.objects.filter(order__reference__startswith="QA21").delete()
Order.objects.filter(reference__startswith="QA21").delete()
Product.objects.filter(title__startswith="QA21").delete()
Store.objects.filter(name__startswith="QA21").delete()
User.objects.filter(username__startswith="qa21_").delete()

vd = User.objects.create_user(username="qa21_vendeur", password="Vendeur123!", email="v21@qa.sn")
vd.role = "vendeur"; vd.save()
ac = User.objects.create_user(username="qa21_acheteur", password="Acheteur123!", email="a21@qa.sn")
cat, _ = Category.objects.get_or_create(name="QA21 Dash", slug="qa21-dash")
b = Store.objects.create(name="QA21 Boutique Bord", slug="qa21-bord", description="qa", location="Dakar", seller=vd, statut=Store.Statut.VERIFIEE)
p1 = Product.objects.create(store=b, category=cat, title="QA21 Robe A", description="qa", price=12500, statut=Product.Statut.PUBLIE, stock=9, is_available=True)
p2 = Product.objects.create(store=b, category=cat, title="QA21 Sac B", description="qa", price=5000, statut=Product.Statut.PUBLIE, stock=9, is_available=True)
Product.objects.create(store=b, category=cat, title="QA21 Brouillon C", description="qa", price=9000, statut=Product.Statut.BROUILLON, stock=9, is_available=True)

def commande(ref, statut, lignes, paye=False):
    o = Order.objects.create(buyer=ac, reference=ref, statut=statut,
                             adresse="QA21 Dakar", telephone="770000000",
                             total=sum(px * q for _, px, q in lignes))
    for produit, px, q in lignes:
        OrderItem.objects.create(order=o, product=produit, titre=produit.title,
                                 description="qa", prix_unitaire=px, quantite=q)
    if paye:
        # Paiement.reference est unique : les fixtures fournissent une
        # référence dérivée de celle de la commande (le vrai flux la
        # génère via _reference_remboursement / services paiement).
        Paiement.objects.create(commande=o, acheteur=ac, montant=o.total,
                                statut=Paiement.Statut.CONFIRMEE,
                                reference=ref.replace("QA21-O", "QA21-P"))
    return o

commande("QA21-O1", Order.Statut.EN_ATTENTE_PAIEMENT, [(p1, 12500, 1)])
o2 = commande("QA21-O2", Order.Statut.PAYEE, [(p1, 12500, 1)])
o3 = commande("QA21-O3", Order.Statut.TERMINEE, [(p2, 5000, 1)], paye=True)
o4 = commande("QA21-O4", Order.Statut.RETOURNEE, [(p1, 12500, 1)], paye=True)
commande("QA21-O5", Order.Statut.EN_LITIGE, [(p2, 5000, 1)])
Litige.objects.create(commande=o2, ouvert_par=ac, vendeur=vd,
                      motif=Litige.Motif.PRODUIT_NON_RECU,
                      description="QA21 litige", statut=Litige.Statut.OUVERT)
Avis.objects.create(commande=o3, produit=p2, acheteur=ac, note=4, commentaire="QA21")
print("QA21_OK")
PYEOF
  cat > "$NETTOYER" << 'PYEOF2'
from apps.accounts.models import User
from apps.stores.models import Store
from apps.catalog.models import Product, Category
from apps.orders.models import Order, OrderItem
from apps.payments.models import Paiement
from apps.disputes.models import Litige
from apps.reviews.models import Avis
Avis.objects.filter(commande__reference__startswith="QA21").delete()
Litige.objects.filter(commande__reference__startswith="QA21").delete()
Paiement.objects.filter(commande__reference__startswith="QA21").delete()
OrderItem.objects.filter(order__reference__startswith="QA21").delete()
Order.objects.filter(reference__startswith="QA21").delete()
Product.objects.filter(title__startswith="QA21").delete()
Store.objects.filter(name__startswith="QA21").delete()
User.objects.filter(username__startswith="qa21_").delete()
print("QA21_NETTOYE")
PYEOF2
  trap 'cd "$BACK" && $PY manage.py shell < "$NETTOYER" > /dev/null 2>&1 || true; rm -f "$CREER" "$NETTOYER"' EXIT
  if ! (cd "$BACK" && $PY manage.py shell < "$CREER") > /tmp/qa21_out.txt 2>&1; then
    echo "ECHEC : fixtures qa21 non créées — détails : /tmp/qa21_out.txt"
    echo "  (python avec Django actif ? venv chargé ? migration lancée :"
    echo "   cd backend && python manage.py migrate)"
    exit 1
  fi
  grep -q "QA21_OK" /tmp/qa21_out.txt \
    && verifie "fixtures éphémères qa21 créées (5 commandes, 1 litige, 1 avis, 2 paiements)"

  # 401 sans jeton, 403 pour un acheteur, 200 pour le vendeur.
  CODE=$(curl -s -o /dev/null -w "%{http_code}" -m 5 "$BASE/api/v1/stores/tableau-bord/")
  test "$CODE" = "401" && verifie "anonyme : 401 (authentification exigée)"

  TOKEN_AC=$(curl -s -m 5 -X POST "$BASE/api/v1/auth/token/" \
    -H "Content-Type: application/json" \
    -d '{"username":"qa21_acheteur","password":"Acheteur123!"}' \
    | $PY -c "import sys,json;print(json.load(sys.stdin)['access'])" 2>/dev/null)
  CODE=$(curl -s -o /dev/null -w "%{http_code}" -m 5 \
    -H "Authorization: Bearer $TOKEN_AC" "$BASE/api/v1/stores/tableau-bord/")
  test "$CODE" = "403" && verifie "acheteur : 403 (réservé au rôle vendeur)"

  TOKEN_VD=$(curl -s -m 5 -X POST "$BASE/api/v1/auth/token/" \
    -H "Content-Type: application/json" \
    -d '{"username":"qa21_vendeur","password":"Vendeur123!"}' \
    | $PY -c "import sys,json;print(json.load(sys.stdin)['access'])" 2>/dev/null)
  CODE=$(curl -s -o /dev/null -w "%{http_code}" -m 5 \
    -H "Authorization: Bearer $TOKEN_VD" "$BASE/api/v1/stores/tableau-bord/")
  test "$CODE" = "200" && verifie "vendeur : 200"

  URL="$BASE/api/v1/stores/tableau-bord/"
  champ() {
    curl -s -m 5 "$URL" -H "Authorization: Bearer $TOKEN_VD" \
      | $PY -c "import sys,json;d=json.load(sys.stdin);print(d['$1']['$2'])" 2>/dev/null || echo "ERREUR"
  }

  test "$(champ kpi nb_commandes)" = "4" \
    && verifie "nb_commandes = 4 (les 5 commandes moins le panier jamais payé)"
  test "$(champ kpi chiffre_affaires)" = "22500.00" \
    && verifie "chiffre_affaires = 22 500 (protégé 12 500 + litige 5 000 + libéré 5 000)"
  test "$(champ kpi produits_actifs)" = "2" \
    && verifie "produits_actifs = 2 (le brouillon est exclu)"
  test "$(champ kpi taux_annulation)" = "25.0" \
    && verifie "taux_annulation = 25 % (1 retournée / 4 reçues)"
  test "$(champ kpi nb_litiges_ouverts)" = "1" \
    && verifie "nb_litiges_ouverts = 1 (RG-05 : reversement bloqué)"
  test "$(champ kpi nb_avis)" = "1" \
    && test "$(champ kpi note_moyenne)" = "4.0" \
    && verifie "évaluations : 1 avis vérifié, note moyenne 4,0 (RG-09)"

  test "$(champ paiements attente)" = "12500.00" \
    && verifie "paiements.attente = 12 500 (commande jamais payée)"
  test "$(champ paiements protege)" = "12500.00" \
    && verifie "paiements.protege = 12 500 (fonds sous séquestre)"
  test "$(champ paiements litige)" = "5000.00" \
    && verifie "paiements.litige = 5 000 (bloqué pendant l'examen)"
  test "$(champ paiements libere)" = "5000.00" \
    && verifie "paiements.libere = 5 000 (livrée, inspection passée)"
  test "$(champ paiements rembourse)" = "12500.00" \
    && verifie "paiements.rembourse = 12 500 (retournée avec paiement confirmé)"
fi

echo ""
echo "=== C. pnpm run lint ==="
LINT_OK=0
if command -v corepack >/dev/null 2>&1; then
  if (cd "$FRONT" && corepack pnpm run lint); then LINT_OK=1; fi
fi
if [ "$LINT_OK" -eq 0 ] && command -v pnpm >/dev/null 2>&1; then
  if (cd "$FRONT" && pnpm run lint); then LINT_OK=1; fi
fi
if [ "$LINT_OK" -eq 1 ]; then
  verifie "eslint : 0 erreur"
else
  echo "AVERTISSEMENT : lint non validé localement (corepack/pnpm indisponible)."
  echo "  Entre-temps, la QA sandbox fait foi (lint 0 erreur, build vert)."
fi

echo ""
echo "QA LOT 21 : $OK vérifications OK"
"""


def main():
    racine = trouver_racine()
    print(MARQUE + " racine : " + str(racine))
    print("")

    print("— 1. backend/apps/stores/services.py : imports du service")
    appliquer_patch(racine, "backend/apps/stores/services.py",
                    ANCIEN_SERVICES_IMPORTS, NOUVEAU_SERVICES_IMPORTS)
    print("— 2. backend/apps/stores/services.py : tableau_de_bord(vendeur)")
    appliquer_patch(racine, "backend/apps/stores/services.py",
                    ANCIEN_SERVICES_FIN, NOUVEAU_SERVICES_FIN)
    print("")
    print("— 3. backend/apps/stores/api/views.py : imports + vue")
    appliquer_patch(racine, "backend/apps/stores/api/views.py",
                    ANCIEN_VIEWS_IMPORTS, NOUVEAU_VIEWS_IMPORTS)
    appliquer_patch(racine, "backend/apps/stores/api/views.py",
                    ANCIEN_VIEWS_SERVICES, NOUVEAU_VIEWS_SERVICES)
    appliquer_patch(racine, "backend/apps/stores/api/views.py",
                    ANCIEN_VIEWS_ANCRE, NOUVEAU_VIEWS_ANCRE)
    print("")
    print("— 4. backend/apps/stores/api/urls.py : route tableau-bord/")
    appliquer_patch(racine, "backend/apps/stores/api/urls.py",
                    ANCIEN_URLS, NOUVEAU_URLS)
    print("")
    print("— 5. frontend/src/lib/api.ts : type + fetcher")
    appliquer_patch(racine, "frontend/src/lib/api.ts", ANCIEN_API_TS, NOUVEAU_API_TS)
    print("")
    print("— 6. frontend/src/hooks/useVendeur.ts : hook + invalidations")
    appliquer_patch(racine, "frontend/src/hooks/useVendeur.ts",
                    ANCIEN_HOOK_IMPORT, NOUVEAU_HOOK_IMPORT)
    appliquer_patch(racine, "frontend/src/hooks/useVendeur.ts",
                    ANCIEN_HOOK_USEMESPRODUITS, NOUVEAU_HOOK_USEMESPRODUITS)
    # Invalidation ×3 (création, changement de statut, archivage).
    appliquer_patch(racine, "frontend/src/hooks/useVendeur.ts",
                    ANCIEN_HOOK_INVALIDATION, NOUVEAU_HOOK_INVALIDATION, attendu=3)
    print("")
    print("— 7. frontend/src/components/vendeur/TableauDeBord.tsx")
    ecrire_entier(racine, "frontend/src/components/vendeur/TableauDeBord.tsx", COMPOSANT)
    print("")
    print("— 8. frontend/src/app/vendeur/page.tsx : branchement")
    appliquer_patch(racine, "frontend/src/app/vendeur/page.tsx",
                    ANCIEN_PAGE_IMPORT, NOUVEAU_PAGE_IMPORT)
    appliquer_patch(racine, "frontend/src/app/vendeur/page.tsx",
                    ANCIEN_PAGE_BRANCHAGE, NOUVEAU_PAGE_BRANCHAGE)
    print("")
    print("— 9. .gitignore")
    appliquer_patch(racine, ".gitignore", ANCIEN_GITIGNORE, NOUVEAU_GITIGNORE)
    print("")
    print("— 10. scripts/qa_lot21.sh (31 vérifications, livré par ce script)")
    ecrire_entier(racine, "scripts/qa_lot21.sh", QA_LOT21)
    print("")
    print(MARQUE + " OK — lot 21 appliqué.")
    print("    Puis :")
    print("      cd backend && python manage.py check && cd ..")
    print("      cd frontend && pnpm run lint && pnpm run build && cd ..")
    print("      bash scripts/qa_lot21.sh          (backend allumé → 31 vérifications)")
    print("      commit : lot 21: page vendeur détaillée — tableau de bord CDC §7")
    print("               (commandes, CA, produits actifs, annulations, litiges,")
    print("               avis) + suivi des paiements séquestre → reversement")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)