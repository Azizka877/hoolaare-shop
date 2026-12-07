# -*- coding: utf-8 -*-
"""
lot17.py — Lot 17 : pages publiques (CDC §15) — annuaire des boutiques,
profil vendeur public et page « Comment ça marche ».

Base : origin/main ef6baab (lot 16 + lot16b). ZÉRO migration : uniquement
des vues/sérialiseurs/routes publics côté stores et des pages Next.js.

Backend (apps/stores) :
  - BoutiquePubliqueSerializer : vue VISITEUR — indicateurs de confiance
    (téléphone vérifié, identité vérifiée, boutique contrôlée — CDC §17),
    nb_produits publiés, ancienneté ; NI téléphone NI e-mail (vie privée).
  - GET /api/v1/stores/annuaire/ : boutiques actives visibles (vérifiées +
    en attente — le badge affiche le statut réel, CDC §10 ; suspendues et
    rejetées masquées), recherche nom/localisation, paginé (RG-01 : les
    compteurs viennent du backend).
  - GET /api/v1/stores/publiques/<slug>/ : profil vendeur public détaillé.

Frontend :
  - /boutiques            : annuaire (recherche temporisée 350 ms, cartes,
                            pagination, états vides).
  - /boutiques/[slug]     : profil public (bannière, logo, badges 3 niveaux,
                            ancienneté) + catalogue publié de la boutique.
  - /comment-ca-marche    : étapes d'achat protégé (section accueil
                            réutilisée) + garanties détaillées + FAQ
                            (accordéons natifs) — rendu serveur (SEO).
  - En-tête + pied de page : liens publics « Boutiques » et
    « Comment ça marche » (menu public du CDC §15).

Les AVIS VÉRIFIÉS (RG-09) sont le LOT 18 : aucun modèle, endpoint ni UI
d'avis dans ce lot — les évaluations de la page boutique viendront ensuite.

QA
  scripts/qa_lot17.sh : statique + API publique (curl, backend local
  démarré) + pnpm lint.

À placer À LA RACINE du monorepo (~/Desktop/ecommerce/hoolaare-shop/)
puis :
    python lot17.py
    cd frontend && pnpm run lint && pnpm run build && cd ..
    bash scripts/qa_lot17.sh
    commit : lot 17: pages publiques — annuaire boutiques, profil vendeur,
             comment ça marche (CDC §15)
"""

import sys
from pathlib import Path

MARQUE = "[lot17]"
RACINES = (Path.cwd(),)
SUCCURSALE_BAK = ".lot17.bak"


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


def appliquer_patch(racine: Path, chemin_relatif: str, ancien: str, nouveau: str):
    """Insertion chirurgicale idempotente dans un fichier existant."""
    destination = racine / chemin_relatif
    if not destination.exists():
        raise SystemExit(MARQUE + " ERREUR : fichier absent : " + chemin_relatif)
    contenu = destination.read_text(encoding="utf-8")
    if nouveau in contenu:
        print(MARQUE + " SKIP (déjà appliqué) : " + chemin_relatif)
        return
    occurrences = contenu.count(ancien)
    if occurrences != 1:
        raise SystemExit(
            MARQUE + " ERREUR : ancre %d fois (attendu 1) dans %s — "
            "le dépôt n'est pas dans l'état attendu (origin/main ?)"
            % (occurrences, chemin_relatif)
        )
    sauvegarder(destination)
    destination.write_text(contenu.replace(ancien, nouveau, 1), encoding="utf-8")
    print(MARQUE + " patch             : " + chemin_relatif)


def ecrire_nouveau(racine: Path, chemin_relatif: str, contenu: str):
    """Création idempotente d'un nouveau fichier (SKIP si déjà là)."""
    destination = racine / chemin_relatif
    if destination.exists():
        if "Lot 17" in destination.read_text(encoding="utf-8"):
            print(MARQUE + " SKIP (déjà appliqué) : " + chemin_relatif)
            return
        raise SystemExit(
            MARQUE + " ERREUR : le fichier existe déjà sans trace du lot 17 : "
            + chemin_relatif
        )
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(contenu, encoding="utf-8")
    print(MARQUE + " fichier nouveau   : " + chemin_relatif)


def ignorer_bak(racine: Path):
    """S'assure que `*.lot17.bak` est ignoré par git (append idempotent)."""
    gitignore = racine / ".gitignore"
    ligne = "*.lot17.bak\n"
    if gitignore.exists():
        texte = gitignore.read_text(encoding="utf-8")
        if "*.lot17.bak" in texte:
            print(MARQUE + " SKIP (déjà appliqué) : .gitignore")
            return
        if not texte.endswith("\n"):
            texte += "\n"
        gitignore.write_text(
            texte + "\n# backups locaux des patchs lot17\n" + ligne,
            encoding="utf-8",
        )
    else:
        gitignore.write_text(
            "\n# backups locaux des patchs lot17\n" + ligne, encoding="utf-8"
        )
    print(MARQUE + " patch             : .gitignore (*.lot17.bak)")


# --------------------------------------------------------------------------- #
# PATCHS ANCRÉS — fichiers existants
# --------------------------------------------------------------------------- #

PATCHS = (
    # ------------------------------------------------------------------ #
    # 1. Serializer public (append à la fin de stores/serializers.py)
    {
        "chemin": "backend/apps/stores/serializers.py",
        "ancien": (
            "        read_only_fields = (\"id\", \"slug\", \"statut\", \"is_active\", "
            "\"vendeur\", \"created_at\")\n"
        ),
        "nouveau": (
            "        read_only_fields = (\"id\", \"slug\", \"statut\", \"is_active\", "
            "\"vendeur\", \"created_at\")\n"
            "\n"
            "\n"
            "class BoutiquePubliqueSerializer(serializers.ModelSerializer):\n"
            "    \"\"\"Boutique vue par les VISITEURS (lot 17 — CDC §15 : annuaire,\n"
            "    profils vendeurs et indicateurs de confiance ; §17 : badges à\n"
            "    plusieurs niveaux).\n"
            "\n"
            "    Vie privée : ni téléphone ni e-mail du vendeur. Les indicateurs\n"
            "    sont calculés côté backend (RG-01) — le front n'en déduit jamais\n"
            "    un nombre lui-même.\"\"\"\n"
            "\n"
            "    vendeur = serializers.CharField(source=\"seller.username\", read_only=True)\n"
            "    telephone_verifie = serializers.BooleanField(\n"
            "        source=\"seller.is_phone_verified\", read_only=True\n"
            "    )\n"
            "    identite_verifiee = serializers.SerializerMethodField()\n"
            "    boutique_controlee = serializers.SerializerMethodField()\n"
            "    nb_produits = serializers.SerializerMethodField()\n"
            "\n"
            "    class Meta:\n"
            "        model = Store\n"
            "        fields = (\n"
            "            \"id\", \"name\", \"slug\", \"description\", \"location\",\n"
            "            \"logo\", \"banner\", \"statut\", \"vendeur\", \"created_at\",\n"
            "            \"telephone_verifie\", \"identite_verifiee\",\n"
            "            \"boutique_controlee\", \"nb_produits\",\n"
            "        )\n"
            "\n"
            "    def _profil_vendeur(self, boutique):\n"
            "        \"\"\"Le SellerProfile peut ne pas exister encore — jamais 500.\"\"\"\n"
            "        return getattr(boutique.seller, \"seller_profile\", None)\n"
            "\n"
            "    def get_identite_verifiee(self, boutique) -> bool:\n"
            "        profil = self._profil_vendeur(boutique)\n"
            "        return bool(profil and profil.is_identity_verified)\n"
            "\n"
            "    def get_boutique_controlee(self, boutique) -> bool:\n"
            "        profil = self._profil_vendeur(boutique)\n"
            "        return bool(profil and profil.is_store_checked)\n"
            "\n"
            "    def get_nb_produits(self, boutique) -> int:\n"
            "        \"\"\"Annonces visibles du catalogue public (catalog.Product.\n"
            "        Statut.PUBLIE + disponibles).\"\"\"\n"
            "        return boutique.products.filter(\n"
            "            statut=\"publie\", is_available=True\n"
            "        ).count()\n"
        ),
    },
    # ------------------------------------------------------------------ #
    # 2. Import Q dans stores/api/views.py
    {
        "chemin": "backend/apps/stores/api/views.py",
        "ancien": (
            "from django.core.exceptions import ValidationError\n"
            "from django.http import Http404\n"
        ),
        "nouveau": (
            "from django.core.exceptions import ValidationError\n"
            "from django.db.models import Q\n"
            "from django.http import Http404\n"
        ),
    },
    # ------------------------------------------------------------------ #
    # 3. Import du serializer public
    {
        "chemin": "backend/apps/stores/api/views.py",
        "ancien": "from ..serializers import BoutiqueSerializer\n",
        "nouveau": (
            "from ..serializers import BoutiquePubliqueSerializer, BoutiqueSerializer\n"
        ),
    },
    # ------------------------------------------------------------------ #
    # 4. Les deux vues publiques (append à la fin de views.py)
    {
        "chemin": "backend/apps/stores/api/views.py",
        "ancien": (
            "class BoutiqueDetailView(generics.RetrieveAPIView):\n"
            "    \"\"\"GET public : page boutique par slug (CDC §10).\"\"\"\n"
            "\n"
            "    queryset = Store.objects.filter(is_active=True).select_related(\"seller\")\n"
            "    serializer_class = BoutiqueSerializer\n"
            "    permission_classes = [AllowAny]\n"
            "    lookup_field = \"slug\"\n"
        ),
        "nouveau": (
            "class BoutiqueDetailView(generics.RetrieveAPIView):\n"
            "    \"\"\"GET public : page boutique par slug (CDC §10).\"\"\"\n"
            "\n"
            "    queryset = Store.objects.filter(is_active=True).select_related(\"seller\")\n"
            "    serializer_class = BoutiqueSerializer\n"
            "    permission_classes = [AllowAny]\n"
            "    lookup_field = \"slug\"\n"
            "\n"
            "\n"
            "# Lot 17 — pages publiques (CDC §15). Sont visibles dans l'annuaire\n"
            "# les boutiques vérifiées ET en attente : le badge affiche le statut\n"
            "# réel (CDC §10 « statut de vérification »), les boutiques rejetées\n"
            "# ou suspendues restent masquées.\n"
            "STATUTS_VISIBLES = (Store.Statut.VERIFIEE, Store.Statut.EN_ATTENTE)\n"
            "\n"
            "\n"
            "class BoutiqueAnnuaireView(generics.ListAPIView):\n"
            "    \"\"\"GET /api/v1/stores/annuaire/ — annuaire public.\n"
            "\n"
            "    Recherche par nom ou localisation (?search=), paginée. Aucune\n"
            "    donnée privée n'est exposée (BoutiquePubliqueSerializer).\"\"\"\n"
            "\n"
            "    serializer_class = BoutiquePubliqueSerializer\n"
            "    permission_classes = [AllowAny]\n"
            "    pagination_class = HoolaarePagination\n"
            "\n"
            "    def get_queryset(self):\n"
            "        requete = (self.request.query_params.get(\"search\") or \"\").strip()\n"
            "        qs = (\n"
            "            Store.objects.filter(\n"
            "                is_active=True, statut__in=STATUTS_VISIBLES\n"
            "            )\n"
            "            .select_related(\"seller\")\n"
            "            .order_by(\"-created_at\")\n"
            "        )\n"
            "        if requete:\n"
            "            qs = qs.filter(\n"
            "                Q(name__icontains=requete) | Q(location__icontains=requete)\n"
            "            )\n"
            "        return qs\n"
            "\n"
            "\n"
            "class BoutiquePubliqueDetailView(generics.RetrieveAPIView):\n"
            "    \"\"\"GET /api/v1/stores/publiques/<slug>/ — profil vendeur public\n"
            "    (CDC §10 : identité, description, catalogue, ancienneté, statut).\"\"\"\n"
            "\n"
            "    serializer_class = BoutiquePubliqueSerializer\n"
            "    permission_classes = [AllowAny]\n"
            "    lookup_field = \"slug\"\n"
            "\n"
            "    def get_queryset(self):\n"
            "        return Store.objects.filter(\n"
            "            is_active=True, statut__in=STATUTS_VISIBLES\n"
            "        ).select_related(\"seller\")\n"
        ),
    },
    # ------------------------------------------------------------------ #
    # 5. Routes — les deux nouvelles AVANT le gabarit <slug:slug>/
    {
        "chemin": "backend/apps/stores/api/urls.py",
        "ancien": (
            "urlpatterns = [\n"
            "    path(\"\", views.BoutiqueListCreateView.as_view(), name=\"boutique-liste\"),\n"
            "    path(\"mine/\", views.MaBoutiqueView.as_view(), name=\"ma-boutique\"),\n"
            "    path(\"<slug:slug>/\", views.BoutiqueDetailView.as_view(), name=\"boutique-detail\"),\n"
            "]\n"
        ),
        "nouveau": (
            "urlpatterns = [\n"
            "    path(\"\", views.BoutiqueListCreateView.as_view(), name=\"boutique-liste\"),\n"
            "    path(\"mine/\", views.MaBoutiqueView.as_view(), name=\"ma-boutique\"),\n"
            "    # Lot 17 — pages publiques (CDC §15) : routes LITTÉRALES avant le\n"
            "    # gabarit <slug:slug>/ sans quoi « annuaire » serait un slug.\n"
            "    path(\"annuaire/\", views.BoutiqueAnnuaireView.as_view(), name=\"boutique-annuaire\"),\n"
            "    path(\n"
            "        \"publiques/<slug:slug>/\",\n"
            "        views.BoutiquePubliqueDetailView.as_view(),\n"
            "        name=\"boutique-publique\",\n"
            "    ),\n"
            "    path(\"<slug:slug>/\", views.BoutiqueDetailView.as_view(), name=\"boutique-detail\"),\n"
            "]\n"
        ),
    },
    # ------------------------------------------------------------------ #
    # 6. Types partagés (append à la fin de types/index.ts)
    {
        "chemin": "frontend/src/types/index.ts",
        "ancien": (
            "export interface NotificationItem {\n"
            "  id: number;\n"
            "  type_notification: string;\n"
            "  titre: string;\n"
            "  corps: string;\n"
            "  url: string;\n"
            "  lu: boolean;\n"
            "  cree_le: string;\n"
            "}\n"
        ),
        "nouveau": (
            "export interface NotificationItem {\n"
            "  id: number;\n"
            "  type_notification: string;\n"
            "  titre: string;\n"
            "  corps: string;\n"
            "  url: string;\n"
            "  lu: boolean;\n"
            "  cree_le: string;\n"
            "}\n"
            "\n"
            "// --- Pages publiques (lot 17, CDC §15 : annuaire + profil vendeur) ------\n"
            "\n"
            "/** Boutique telle que la voit un VISITEUR : indicateurs de confiance\n"
            " * (badges à plusieurs niveaux, CDC §17) et nb_produits publiés —\n"
            " * calculés côté backend (RG-01). Sans téléphone ni e-mail (vie\n"
            " * privée) ; les avis vérifiés (RG-09) arriveront avec le lot 18. */\n"
            "export interface BoutiquePublique {\n"
            "  id: number;\n"
            "  name: string;\n"
            "  slug: string;\n"
            "  description: string;\n"
            "  location: string;\n"
            "  logo: string | null;\n"
            "  banner: string | null;\n"
            "  statut: string;\n"
            "  vendeur: string;\n"
            "  created_at: string;\n"
            "  telephone_verifie: boolean;\n"
            "  identite_verifiee: boolean;\n"
            "  boutique_controlee: boolean;\n"
            "  nb_produits: number;\n"
            "}\n"
            "\n"
            "export interface ResultatBoutiques {\n"
            "  count: number;\n"
            "  next: string | null;\n"
            "  previous: string | null;\n"
            "  results: BoutiquePublique[];\n"
            "}\n"
        ),
    },
    # ------------------------------------------------------------------ #
    # 7. api.ts — import du type BoutiquePublique
    {
        "chemin": "frontend/src/lib/api.ts",
        "ancien": "import type {\n  Boutique,\n  Categorie,\n",
        "nouveau": "import type {\n  Boutique,\n  BoutiquePublique,\n  Categorie,\n",
    },
    # ------------------------------------------------------------------ #
    # 8. api.ts — import du type ResultatBoutiques
    {
        "chemin": "frontend/src/lib/api.ts",
        "ancien": (
            "  Produit,\n"
            "  ResultatProduits,\n"
            "  Utilisateur,\n"
            "  VueEnsembleAdmin,\n"
            "} from \"@/types\";\n"
        ),
        "nouveau": (
            "  Produit,\n"
            "  ResultatBoutiques,\n"
            "  ResultatProduits,\n"
            "  Utilisateur,\n"
            "  VueEnsembleAdmin,\n"
            "} from \"@/types\";\n"
        ),
    },
    # ------------------------------------------------------------------ #
    # 9. api.ts — fonctions publiques (insertion après listerProduits)
    {
        "chemin": "frontend/src/lib/api.ts",
        "ancien": (
            "  const suffixe = params.toString() ? \"?\" + params.toString() : \"\";\n"
            "  return apiJson<ResultatProduits>(\"/catalog/products/\" + suffixe);\n"
            "}\n"
            "\n"
            "// --- Espace vendeur (lot 6) -----------------------------------------------\n"
        ),
        "nouveau": (
            "  const suffixe = params.toString() ? \"?\" + params.toString() : \"\";\n"
            "  return apiJson<ResultatProduits>(\"/catalog/products/\" + suffixe);\n"
            "}\n"
            "\n"
            "// --- Pages publiques (lot 17) : annuaire + profil boutique (CDC §15) ------\n"
            "\n"
            "export interface FiltresAnnuaire {\n"
            "  recherche?: string;\n"
            "  page?: number;\n"
            "}\n"
            "\n"
            "/** Annuaire public des boutiques visibles (vérifiées + en attente). */\n"
            "export async function annuaireBoutiques(\n"
            "  filtres: FiltresAnnuaire = {}\n"
            "): Promise<ResultatBoutiques> {\n"
            "  const params = new URLSearchParams();\n"
            "  if (filtres.recherche) params.set(\"search\", filtres.recherche);\n"
            "  if (filtres.page && filtres.page > 1) params.set(\"page\", String(filtres.page));\n"
            "  const suffixe = params.toString() ? \"?\" + params.toString() : \"\";\n"
            "  return apiJson<ResultatBoutiques>(\"/stores/annuaire/\" + suffixe);\n"
            "}\n"
            "\n"
            "/** Profil vendeur public par slug ; null si la boutique est inconnue\n"
            " * ou fermée (404) — une panne réseau reste une erreur. */\n"
            "export async function boutiquePublique(\n"
            "  slug: string\n"
            "): Promise<BoutiquePublique | null> {\n"
            "  try {\n"
            "    return await apiJson<BoutiquePublique>(\"/stores/publiques/\" + slug + \"/\");\n"
            "  } catch (erreur) {\n"
            "    if (erreur instanceof ErreurApi && erreur.statut === 404) return null;\n"
            "    throw erreur;\n"
            "  }\n"
            "}\n"
            "\n"
            "/** Catalogue PUBLIÉ d'une boutique (filtre `store` = slug du catalogue\n"
            " * DRF) — le prix vient toujours du backend (RG-01). */\n"
            "export async function produitsBoutique(\n"
            "  slug: string,\n"
            "  page = 1\n"
            "): Promise<ResultatProduits> {\n"
            "  const params = new URLSearchParams({ store: slug });\n"
            "  if (page > 1) params.set(\"page\", String(page));\n"
            "  return apiJson<ResultatProduits>(\"/catalog/products/?\" + params.toString());\n"
            "}\n"
            "\n"
            "// --- Espace vendeur (lot 6) -----------------------------------------------\n"
        ),
    },
    # ------------------------------------------------------------------ #
    # 10. EnTête — liens publics du menu (CDC §15)
    {
        "chemin": "frontend/src/components/layout/EnTete.tsx",
        "ancien": (
            "  const liens: { href: string; libelle: string }[] = [\n"
            "    { href: \"/\", libelle: \"Catalogue\" },\n"
            "  ];\n"
        ),
        "nouveau": (
            "  // Lot 17 — pages publiques (CDC §15) : l'annuaire des boutiques et\n"
            "  // « Comment ça marche » sont visibles des visiteurs comme des\n"
            "  // connectés, en tête de liste.\n"
            "  const liens: { href: string; libelle: string }[] = [\n"
            "    { href: \"/\", libelle: \"Catalogue\" },\n"
            "    { href: \"/boutiques\", libelle: \"Boutiques\" },\n"
            "    { href: \"/comment-ca-marche\", libelle: \"Comment ça marche\" },\n"
            "  ];\n"
        ),
    },
    # ------------------------------------------------------------------ #
    # 11. Pied de page — navigation publique
    {
        "chemin": "frontend/src/components/layout/PiedDePage.tsx",
        "ancien": (
            "const LIENS_NAVIGATION = [\n"
            "  { href: \"/\", libelle: \"Catalogue\" },\n"
            "  { href: \"/inscription\", libelle: \"Créer un compte\" },\n"
            "  { href: \"/connexion\", libelle: \"Se connecter\" },\n"
            "  { href: \"/vendeur\", libelle: \"Espace vendeur\" },\n"
            "];\n"
        ),
        "nouveau": (
            "const LIENS_NAVIGATION = [\n"
            "  { href: \"/\", libelle: \"Catalogue\" },\n"
            "  { href: \"/boutiques\", libelle: \"Boutiques\" },\n"
            "  { href: \"/comment-ca-marche\", libelle: \"Comment ça marche\" },\n"
            "  { href: \"/inscription\", libelle: \"Créer un compte\" },\n"
            "  { href: \"/connexion\", libelle: \"Se connecter\" },\n"
            "  { href: \"/vendeur\", libelle: \"Espace vendeur\" },\n"
            "];\n"
        ),
    },
)

# --------------------------------------------------------------------------- #
# NOUVEAUX FICHIERS — contenu intégral (frontend)
# --------------------------------------------------------------------------- #

CONTENU_HOOK = """\"use client\";

// Lot 17 — pages publiques : annuaire des boutiques + profil vendeur
// public (CDC §15). Conventions TanStack du dépôt : une clé de cache
// stable par (filtres, page) et keepPreviousData pour que la pagination
// ne clignote pas pendant le chargement suivant.

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { annuaireBoutiques, boutiquePublique, produitsBoutique } from "@/lib/api";

/** Clé de cache de l'annuaire — une entrée par (recherche, page). */
export const CLE_ANNUAIRE = (recherche: string, page: number) =>
  ["boutiques", "annuaire", recherche, page] as const;

export function useAnnuaireBoutiques(recherche: string, page: number) {
  return useQuery({
    queryKey: CLE_ANNUAIRE(recherche, page),
    queryFn: () => annuaireBoutiques({ recherche, page }),
    placeholderData: keepPreviousData,
  });
}

/** Clé de cache du profil public d'une boutique. */
export const CLE_BOUTIQUE_PUBLIQUE = (slug: string) =>
  ["boutique", slug] as const;

export function useBoutiquePublique(slug: string) {
  return useQuery({
    queryKey: CLE_BOUTIQUE_PUBLIQUE(slug),
    queryFn: () => boutiquePublique(slug),
    enabled: slug !== "",
    staleTime: 60_000,
  });
}

/** Clé de cache du catalogue publié d'une boutique (filtre `store`). */
export const CLE_PRODUITS_BOUTIQUE = (slug: string, page: number) =>
  ["produits-boutique", slug, page] as const;

export function useProduitsBoutique(slug: string, page: number) {
  return useQuery({
    queryKey: CLE_PRODUITS_BOUTIQUE(slug, page),
    queryFn: () => produitsBoutique(slug, page),
    placeholderData: keepPreviousData,
    enabled: slug !== "",
  });
}
"""

CONTENU_CARTE = """\"use client\";

// Lot 17 — carte d'une boutique dans l'annuaire public (CDC §15 :
// « Annuaire, profils vendeurs et indicateurs de confiance »). Toute la
// carte est cliquable vers le profil public ; les indicateurs viennent
// du backend (RG-01) — le composant n'en déduit aucun.

import Link from "next/link";
import { urlMedia } from "@/lib/api";
import { formatDateFR } from "@/lib/format";
import type { BoutiquePublique } from "@/types";

export const LIBELLES_STATUT_BOUTIQUE: Record<string, string> = {
  verifiee: "Vérifiée",
  en_attente: "Vérification en cours",
};

function BadgeConfiance({ titre, explication }: { titre: string; explication: string }) {
  return (
    <span
      className="flex items-center gap-1 rounded-full bg-sarcelle-50 px-2 py-0.5 text-[10px] font-bold text-sarcelle-700"
      title={explication}
    >
      <svg
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth={2.5}
        strokeLinecap="round"
        strokeLinejoin="round"
        className="h-3 w-3"
        aria-hidden="true"
      >
        <path d="M4.5 12.75l6 6 9-13.5" />
      </svg>
      {titre}
    </span>
  );
}

export default function CarteBoutique({
  boutique,
}: {
  boutique: BoutiquePublique;
}) {
  const logo = urlMedia(boutique.logo);
  const initiales = boutique.name.trim().slice(0, 2).toUpperCase() || "H";

  return (
    <Link
      href={"/boutiques/" + boutique.slug}
      className="group flex h-full flex-col overflow-hidden rounded-2xl border border-bordure bg-white shadow-sm transition hover:-translate-y-1 hover:shadow-lg hover:shadow-marine-900/5"
    >
      {/* Bandeau logo / initiales */}
      <div className="flex h-24 items-center justify-center bg-gradient-to-br from-marine-800 via-marine-700 to-sarcelle-700">
        {logo ? (
          // eslint-disable-next-line @next/next/no-img-element -- média servi par le backend (même patron que les produits)
          <img
            src={logo}
            alt={"Logo de " + boutique.name}
            className="h-full w-full object-contain p-3"
          />
        ) : (
          <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-white/15 text-xl font-extrabold text-white">
            {initiales}
          </span>
        )}
      </div>

      <div className="flex flex-1 flex-col gap-2 p-4">
        <div className="flex items-start justify-between gap-2">
          <h3 className="text-sm font-extrabold text-marine-900 group-hover:text-sarcelle-700">
            {boutique.name}
          </h3>
          <span
            className={
              "shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold " +
              (boutique.statut === "verifiee"
                ? "bg-sarcelle-50 text-sarcelle-700"
                : "bg-marine-50 text-marine-700")
            }
          >
            {LIBELLES_STATUT_BOUTIQUE[boutique.statut] ?? boutique.statut}
          </span>
        </div>

        <p className="text-xs text-texte-doux">Par {boutique.vendeur}</p>

        {boutique.location ? (
          <p className="flex items-center gap-1.5 text-xs font-semibold text-texte">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={1.8}
              strokeLinecap="round"
              strokeLinejoin="round"
              className="h-3.5 w-3.5 shrink-0 text-sarcelle-600"
              aria-hidden="true"
            >
              <path d="M15 10.5a3 3 0 11-6 0 3 3 0 016 0z" />
              <path d="M19.5 10.5c0 7.142-7.5 11.25-7.5 11.25S4.5 17.642 4.5 10.5a7.5 7.5 0 1115 0z" />
            </svg>
            {boutique.location}
          </p>
        ) : null}

        {boutique.description ? (
          <p className="line-clamp-2 text-xs leading-relaxed text-texte-doux">
            {boutique.description}
          </p>
        ) : null}

        {/* Indicateurs de confiance — badges à plusieurs niveaux (CDC §17). */}
        <div className="mt-1 flex flex-wrap gap-1.5">
          {boutique.telephone_verifie ? (
            <BadgeConfiance
              titre="Téléphone"
              explication="Le numéro du vendeur a été confirmé par code OTP."
            />
          ) : null}
          {boutique.identite_verifiee ? (
            <BadgeConfiance
              titre="Identité"
              explication="La pièce d'identité du vendeur a été contrôlée par l'équipe."
            />
          ) : null}
          {boutique.boutique_controlee ? (
            <BadgeConfiance
              titre="Boutique"
              explication="La boutique a été inspectée par l'équipe Hoolaare."
            />
          ) : null}
        </div>

        <div className="mt-auto flex items-center justify-between border-t border-bordure pt-2.5 text-[11px] font-semibold text-texte-doux">
          <span>
            {boutique.nb_produits} produit{boutique.nb_produits > 1 ? "s" : ""}
          </span>
          <span>Membre depuis le {formatDateFR(boutique.created_at)}</span>
        </div>
      </div>
    </Link>
  );
}
"""

CONTENU_ANNUAIRE = """\"use client\";

// Lot 17 — annuaire public des boutiques (CDC §15 : « Annuaire, profils
// vendeurs et indicateurs de confiance »). Recherche temporisée 350 ms
// (même patron que le catalogue), pagination, états vides explicites.
// Tous les compteurs viennent du backend (RG-01).

import Link from "next/link";
import { useEffect, useState } from "react";
import CarteBoutique from "@/components/public/CarteBoutique";
import { useAnnuaireBoutiques } from "@/hooks/useBoutiques";

const DELAI_FRAPPE_MS = 350;
const BOUTIQUES_PAR_PAGE = 20;

const SOUS_TITRE =
  "Chaque boutique affiche ses indicateurs de confiance : badge de " +
  "vérification, ancienneté et catalogue réel. Le paiement reste " +
  "protégé jusqu'à la livraison.";

const MESSAGE_ERREUR_CHARGEMENT =
  "Impossible de charger l'annuaire (backend allumé ?).";

function SqueletteCarteBoutique() {
  return (
    <div className="animate-pulse overflow-hidden rounded-2xl border border-bordure bg-white shadow-sm">
      <div className="h-24 w-full bg-marine-50" />
      <div className="space-y-2.5 p-4">
        <div className="h-3.5 w-2/3 rounded-full bg-marine-100" />
        <div className="h-3 w-1/3 rounded-full bg-marine-50" />
        <div className="h-3 w-full rounded-full bg-marine-50" />
        <div className="h-3 w-1/2 rounded-full bg-marine-50" />
      </div>
    </div>
  );
}

export default function PageAnnuaireBoutiques() {
  const [saisie, setSaisie] = useState("");
  const [recherche, setRecherche] = useState("");
  const [page, setPage] = useState(1);

  // Recherche temporisée : 350 ms de pause avant de requêter ; tout
  // changement de recherche ramène à la page 1.
  useEffect(() => {
    const minuteur = setTimeout(() => {
      const valeur = saisie.trim();
      if (valeur !== recherche) {
        setRecherche(valeur);
        setPage(1);
      }
    }, DELAI_FRAPPE_MS);
    return () => clearTimeout(minuteur);
  }, [saisie, recherche]);

  const annuaireQ = useAnnuaireBoutiques(recherche, page);
  const boutiques = annuaireQ.data?.results ?? [];
  const total = annuaireQ.data?.count ?? 0;
  const pagesTotales = Math.max(1, Math.ceil(total / BOUTIQUES_PAR_PAGE));

  function changerPage(nouvelle: number) {
    setPage(nouvelle);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  return (
    <main className="mx-auto w-full max-w-6xl px-4 py-10 sm:px-6">
      <header className="text-center">
        <p className="text-xs font-bold uppercase tracking-widest text-sarcelle-600">
          Découvrir
        </p>
        <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-marine-900 sm:text-3xl">
          Les boutiques de la communauté
        </h1>
        <p className="mx-auto mt-3 max-w-2xl text-sm leading-relaxed text-texte-doux">
          {SOUS_TITRE}
        </p>
        <div className="mx-auto mt-6 flex max-w-xl items-center gap-2 rounded-xl border border-bordure bg-white px-4 py-2.5 shadow-sm focus-within:border-sarcelle-600 focus-within:ring-2 focus-within:ring-sarcelle-600/25">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth={1.8}
            strokeLinecap="round"
            strokeLinejoin="round"
            className="h-4 w-4 shrink-0 text-texte-doux"
            aria-hidden="true"
          >
            <path d="M21 21l-5.197-5.197m0 0A7.5 7.5 0 105.196 5.196a7.5 7.5 0 0010.607 10.607z" />
          </svg>
          <input
            type="search"
            value={saisie}
            onChange={(evenement) => setSaisie(evenement.target.value)}
            placeholder="Rechercher une boutique, une localité…"
            className="w-full bg-transparent text-sm text-texte outline-none placeholder:text-texte-doux/70"
            aria-label="Rechercher une boutique"
          />
        </div>
      </header>

      {annuaireQ.isPending ? (
        <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }, (_, i) => (
            <SqueletteCarteBoutique key={i} />
          ))}
        </div>
      ) : annuaireQ.isError ? (
        <div className="mt-10 rounded-2xl border border-bordure bg-white p-8 text-center">
          <p className="text-sm font-bold text-marine-900">
            {MESSAGE_ERREUR_CHARGEMENT}
          </p>
          <Link
            href="/"
            className="mt-3 inline-block text-sm font-bold text-sarcelle-700 underline"
          >
            Retour au catalogue
          </Link>
        </div>
      ) : boutiques.length === 0 ? (
        <div className="mt-10 rounded-2xl border border-bordure bg-white p-8 text-center">
          <p className="text-sm font-bold text-marine-900">
            {recherche
              ? "Aucune boutique ne correspond à cette recherche."
              : "Aucune boutique visible pour le moment."}
          </p>
          <p className="mt-2 text-sm text-texte-doux">
            Les vendeurs apparaissent ici dès la création de leur boutique.
          </p>
          <Link
            href="/inscription"
            className="mt-4 inline-block rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
          >
            Devenir vendeur
          </Link>
        </div>
      ) : (
        <>
          <p className="mt-8 text-xs font-bold uppercase tracking-wide text-texte-doux">
            {total} boutique{total > 1 ? "s" : ""}
          </p>
          <div className="mt-4 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {boutiques.map((boutique) => (
              <CarteBoutique key={boutique.id} boutique={boutique} />
            ))}
          </div>
          {pagesTotales > 1 ? (
            <div className="mt-8 flex items-center justify-center gap-4">
              <button
                type="button"
                onClick={() => changerPage(page - 1)}
                disabled={page <= 1}
                className="rounded-lg border border-bordure bg-white px-4 py-2 text-sm font-bold text-marine-700 transition hover:bg-marine-50 disabled:opacity-40"
              >
                Précédent
              </button>
              <span className="text-sm font-semibold text-texte-doux">
                Page {page} sur {pagesTotales}
              </span>
              <button
                type="button"
                onClick={() => changerPage(page + 1)}
                disabled={page >= pagesTotales}
                className="rounded-lg border border-bordure bg-white px-4 py-2 text-sm font-bold text-marine-700 transition hover:bg-marine-50 disabled:opacity-40"
              >
                Suivant
              </button>
            </div>
          ) : null}
        </>
      )}
    </main>
  );
}
"""

CONTENU_PROFIL = """\"use client\";

// Lot 17 — profil vendeur public (CDC §10 : identité, description,
// catalogue, ancienneté et statut de vérification ; §17 : badges à
// plusieurs niveaux, chacun expliqué au survol). Le catalogue vient du
// filtre `store` du catalogue DRF. Les évaluations (RG-09) arrivent au
// lot 18 — aucune zone d'avis factice dans cette page.

import Link from "next/link";
import { useParams } from "next/navigation";
import { Suspense } from "react";
import { BanniereErreur } from "@/components/auth/Champ";
import CarteProduit from "@/components/produits/CarteProduit";
import { LIBELLES_STATUT_BOUTIQUE } from "@/components/public/CarteBoutique";
import { urlMedia } from "@/lib/api";
import { formatDateFR } from "@/lib/format";
import { useBoutiquePublique, useProduitsBoutique } from "@/hooks/useBoutiques";
import type { BoutiquePublique } from "@/types";

const NIVEAUX_CONFIANCE: {
  actif: (boutique: BoutiquePublique) => boolean;
  titre: string;
  explication: string;
}[] = [
  {
    actif: (boutique) => boutique.telephone_verifie,
    titre: "Téléphone vérifié",
    explication: "Le numéro du vendeur a été confirmé par code OTP.",
  },
  {
    actif: (boutique) => boutique.identite_verifiee,
    titre: "Identité vérifiée",
    explication: "La pièce d'identité du vendeur a été contrôlée par l'équipe.",
  },
  {
    actif: (boutique) => boutique.boutique_controlee,
    titre: "Boutique contrôlée",
    explication: "La boutique a été inspectée par l'équipe Hoolaare.",
  },
];

function BadgeNiveau({
  actif,
  titre,
  explication,
}: {
  actif: boolean;
  titre: string;
  explication: string;
}) {
  return (
    <span
      className={
        "flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-bold " +
        (actif ? "bg-sarcelle-50 text-sarcelle-700" : "bg-marine-50 text-texte-doux")
      }
      title={explication}
    >
      {actif ? (
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={2.5}
          strokeLinecap="round"
          strokeLinejoin="round"
          className="h-3.5 w-3.5"
          aria-hidden="true"
        >
          <path d="M4.5 12.75l6 6 9-13.5" />
        </svg>
      ) : (
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={2.5}
          strokeLinecap="round"
          className="h-3.5 w-3.5"
          aria-hidden="true"
        >
          <path d="M5 12h14" />
        </svg>
      )}
      {titre}
    </span>
  );
}

function SqueletteProduit() {
  return (
    <div className="animate-pulse overflow-hidden rounded-2xl border border-bordure bg-white shadow-sm">
      <div className="aspect-[4/3] w-full bg-marine-50" />
      <div className="space-y-2.5 p-4">
        <div className="h-3.5 w-3/4 rounded-full bg-marine-100" />
        <div className="h-5 w-1/2 rounded-full bg-marine-100" />
      </div>
    </div>
  );
}

// Next 16 (cacheComponents) : useParams exige une frontière Suspense —
// même patron que la fiche produit (lot 7).
export default function PageProfilBoutique() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto w-full max-w-5xl px-4 py-10" aria-hidden="true">
          <div className="h-80 animate-pulse rounded-3xl bg-marine-50" />
        </div>
      }
    >
      <ContenuProfil />
    </Suspense>
  );
}

function ContenuProfil() {
  const parametres = useParams<{ slug: string }>();
  const slug = parametres?.slug ?? "";
  const boutiqueQ = useBoutiquePublique(slug);
  const produitsQ = useProduitsBoutique(slug, 1);
  const boutique = boutiqueQ.data ?? null;
  const produits = produitsQ.data?.results ?? [];

  if (boutiqueQ.isPending) {
    return (
      <div className="mx-auto w-full max-w-5xl px-4 py-10" aria-hidden="true">
        <div className="h-80 animate-pulse rounded-3xl bg-marine-50" />
      </div>
    );
  }

  if (boutiqueQ.isError) {
    return (
      <div className="mx-auto w-full max-w-5xl px-4 py-10">
        <BanniereErreur message="Impossible de charger cette boutique (backend allumé ?)." />
        <Link
          href="/boutiques"
          className="mt-4 inline-block text-sm font-bold text-sarcelle-700 underline"
        >
          Retour à l&apos;annuaire
        </Link>
      </div>
    );
  }

  if (!boutique) {
    return (
      <div className="mx-auto w-full max-w-5xl px-4 py-16 text-center">
        <h1 className="text-2xl font-extrabold text-marine-900">
          Boutique introuvable
        </h1>
        <p className="mt-2 text-sm text-texte-doux">
          Cette boutique a peut-être été fermée ou suspendue par son vendeur.
        </p>
        <Link
          href="/boutiques"
          className="mt-6 inline-block rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
        >
          Explorer l&apos;annuaire
        </Link>
      </div>
    );
  }

  const banniere = urlMedia(boutique.banner);
  const logo = urlMedia(boutique.logo);
  const initiales = boutique.name.trim().slice(0, 2).toUpperCase() || "H";

  return (
    <main className="mx-auto w-full max-w-5xl px-4 py-8 sm:px-6">
      {/* Fil d'Ariane */}
      <nav
        className="mb-5 flex items-center gap-2 text-xs font-semibold text-texte-doux"
        aria-label="Fil d'Ariane"
      >
        <Link href="/boutiques" className="transition hover:text-sarcelle-700">
          Boutiques
        </Link>
        <span aria-hidden="true">/</span>
        <span className="truncate text-marine-900">{boutique.name}</span>
      </nav>

      {/* En-tête du profil */}
      <section className="overflow-hidden rounded-3xl border border-bordure bg-white shadow-sm">
        <div className="relative h-36 bg-gradient-to-br from-marine-800 via-marine-700 to-sarcelle-700 sm:h-44">
          {banniere ? (
            // eslint-disable-next-line @next/next/no-img-element -- média servi par le backend
            <img
              src={banniere}
              alt={"Bannière de " + boutique.name}
              className="h-full w-full object-cover"
            />
          ) : null}
        </div>
        <div className="px-5 pb-6 sm:px-7">
          <div className="-mt-10 flex items-end gap-4">
            <span className="flex h-20 w-20 shrink-0 items-center justify-center overflow-hidden rounded-2xl border-4 border-white bg-gradient-to-br from-marine-900 to-sarcelle-700 text-2xl font-extrabold text-white shadow-lg shadow-marine-900/20">
              {logo ? (
                // eslint-disable-next-line @next/next/no-img-element -- média servi par le backend
                <img
                  src={logo}
                  alt={"Logo de " + boutique.name}
                  className="h-full w-full object-cover"
                />
              ) : (
                initiales
              )}
            </span>
            <span
              className={
                "mb-2 rounded-full px-3 py-1 text-xs font-bold " +
                (boutique.statut === "verifiee"
                  ? "bg-sarcelle-50 text-sarcelle-700"
                  : "bg-marine-50 text-marine-700")
              }
            >
              {LIBELLES_STATUT_BOUTIQUE[boutique.statut] ?? boutique.statut}
            </span>
          </div>

          <h1 className="mt-3 text-2xl font-extrabold tracking-tight text-marine-900">
            {boutique.name}
          </h1>
          <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs font-semibold text-texte-doux">
            <span>Par {boutique.vendeur}</span>
            {boutique.location ? (
              <span className="flex items-center gap-1.5">
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={1.8}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="h-3.5 w-3.5 text-sarcelle-600"
                  aria-hidden="true"
                >
                  <path d="M15 10.5a3 3 0 11-6 0 3 3 0 016 0z" />
                  <path d="M19.5 10.5c0 7.142-7.5 11.25-7.5 11.25S4.5 17.642 4.5 10.5a7.5 7.5 0 1115 0z" />
                </svg>
                {boutique.location}
              </span>
            ) : null}
            <span>Membre depuis le {formatDateFR(boutique.created_at)}</span>
            <span>
              {boutique.nb_produits} produit
              {boutique.nb_produits > 1 ? "s" : ""} au catalogue
            </span>
          </p>

          {/* Badges à plusieurs niveaux (CDC §17) — chacun expliqué au
              survol via title. */}
          <div className="mt-4 flex flex-wrap gap-2">
            {NIVEAUX_CONFIANCE.map((niveau) => (
              <BadgeNiveau
                key={niveau.titre}
                actif={niveau.actif(boutique)}
                titre={niveau.titre}
                explication={niveau.explication}
              />
            ))}
          </div>

          {boutique.description ? (
            <p className="mt-4 whitespace-pre-line text-sm leading-relaxed text-texte">
              {boutique.description}
            </p>
          ) : null}
        </div>
      </section>

      {/* Catalogue publié de la boutique */}
      <section className="mt-10">
        <h2 className="text-lg font-extrabold text-marine-900">
          Catalogue de la boutique
        </h2>
        {produitsQ.isPending ? (
          <div className="mt-4 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {Array.from({ length: 3 }, (_, i) => (
              <SqueletteProduit key={i} />
            ))}
          </div>
        ) : produits.length === 0 ? (
          <div className="mt-4 rounded-2xl border border-bordure bg-white p-8 text-center">
            <p className="text-sm font-bold text-marine-900">
              Cette boutique n&apos;a encore rien publié.
            </p>
            <p className="mt-2 text-sm text-texte-doux">
              Revenez bientôt — ou explorez le reste du catalogue.
            </p>
            <Link
              href="/"
              className="mt-4 inline-block rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
            >
              Retour au catalogue
            </Link>
          </div>
        ) : (
          <div className="mt-4 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {produits.map((produit) => (
              <CarteProduit key={produit.id} produit={produit} />
            ))}
          </div>
        )}
      </section>
    </main>
  );
}
"""

CONTENU_CCM = """// Lot 17 — page publique « Comment ça marche ? » (CDC §15 : étapes achat
// protégé, livraison, inspection et remboursement). Rendu SERVEUR (SEO) :
// la section d'accueil est réutilisée, puis garanties détaillées, FAQ en
// accordéons natifs <details> (aucun JavaScript) et appels à l'action.
// Les textes longs vivent dans des constantes : aucun apostrophe brut
// dans les nœuds JSX (règle react/no-unescaped-entities).

import Link from "next/link";
import CommentCaMarche from "@/components/accueil/CommentCaMarche";

export const metadata = {
  title: "Comment ça marche — Hoolaare Shop",
  description:
    "Étapes de l'achat protégé Hoolaare Shop : paiement bloqué chez le " +
    "prestataire, preuve de préparation, code OTP à la remise, inspection " +
    "de 48 h, puis reversement au vendeur ou remboursement.",
};

const INTRO =
  "Tu paies, le vendeur prépare avec preuve, le livreur présente un code " +
  "OTP, tu inspectes pendant 48 h. Tant que tu n'as pas validé, tes fonds " +
  "restent bloqués.";

const GARANTIES = [
  {
    titre: "Paiement sous séquestre",
    texte:
      "Tu paies via Wave ou Orange Money chez le prestataire partenaire. " +
      "Tes fonds restent bloqués : le vendeur ne peut pas les toucher tant " +
      "que tu n'as pas validé la réception.",
  },
  {
    titre: "Preuve de préparation",
    texte:
      "Le vendeur archive une photo ou vidéo du produit et du colis scellé " +
      "avant expédition — en cas de problème, la preuve existe déjà.",
  },
  {
    titre: "Remise par code OTP",
    texte:
      "À la livraison, un code unique à usage unique est présenté par le " +
      "livreur. Sans ce code, aucune remise n'est confirmée.",
  },
  {
    titre: "Inspection de 48 heures",
    texte:
      "Tu inspectes le colis pendant la fenêtre d'inspection. Conforme → " +
      "le vendeur est payé. Problème → tu ouvres un litige avec photos, " +
      "les fonds restent bloqués le temps de l'examen.",
  },
];

const FAQ = [
  {
    q: "Quand le vendeur reçoit-il son argent ?",
    a: "Uniquement après ta validation, ou après la fenêtre d'inspection de " +
       "48 h sans litige ouvert. C'est le principe du paiement protégé : " +
       "les fonds ne sortent du séquestre qu'une fois la livraison confirmée.",
  },
  {
    q: "Que se passe-t-il si le produit ne correspond pas à l'annonce ?",
    a: "Tu refuses la remise ou tu ouvres un litige pendant l'inspection, " +
       "avec photos ou vidéos à l'appui. L'équipe Hoolaare examine les " +
       "preuves des deux parties puis tranche : remboursement intégral, " +
       "partiel, ou retour du produit.",
  },
  {
    q: "Puis-je changer d'avis après avoir payé ?",
    a: "Avant l'expédition, la commande peut encore être annulée selon son " +
       "statut. Après la livraison, un changement d'avis est un motif de " +
       "litige particulier : les frais de retour sont définis à l'avance et " +
       "l'historique des refus est conservé.",
  },
  {
    q: "Comment savoir si un vendeur est fiable ?",
    a: "Chaque boutique affiche des indicateurs de confiance : téléphone " +
       "vérifié, identité vérifiée, boutique contrôlée, ancienneté et " +
       "catalogue réel. L'annuaire /boutiques liste toutes les boutiques " +
       "visibles avec leurs badges.",
  },
  {
    q: "Les avis sont-ils authentiques ?",
    a: "Oui — c'est la règle RG-09 de la plateforme : un avis ne peut être " +
       "publié que par un acheteur dont la commande a été effectivement " +
       "réalisée. Les avis vérifiés arrivent dans le prochain lot.",
  },
];

const CTA_TITRE = "Prêt à essayer l'achat protégé ?";
const CTA_SOUS_TITRE =
  "Parcourez le catalogue ou ouvrez votre boutique — les vendeurs " +
  "publient gratuitement dès la création du compte.";

export default function PageCommentCaMarche() {
  return (
    <main>
      {/* Bandeau d'intro */}
      <section className="bg-marine-900 text-white">
        <div className="mx-auto w-full max-w-6xl px-4 py-14 sm:px-6">
          <p className="text-xs font-bold uppercase tracking-widest text-sarcelle-300">
            Achat protégé
          </p>
          <h1 className="mt-2 max-w-2xl text-3xl font-extrabold tracking-tight sm:text-4xl">
            Acheter sur Hoolaare Shop, sans stress
          </h1>
          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-white/80 sm:text-base">
            {INTRO}
          </p>
        </div>
      </section>

      {/* Les 4 étapes — section réutilisée de l'accueil (lot 14) */}
      <CommentCaMarche />

      {/* Garanties détaillées */}
      <section className="bg-marine-50">
        <div className="mx-auto w-full max-w-6xl px-4 py-14 sm:px-6">
          <div className="mx-auto max-w-2xl text-center">
            <p className="text-xs font-bold uppercase tracking-widest text-sarcelle-600">
              Nos garanties
            </p>
            <h2 className="mt-2 text-2xl font-bold tracking-tight text-marine-900 sm:text-3xl">
              Ce que Hoolaare Shop protège, à chaque étape
            </h2>
          </div>
          <div className="mt-10 grid gap-5 sm:grid-cols-2">
            {GARANTIES.map((garantie) => (
              <div
                key={garantie.titre}
                className="rounded-2xl border border-bordure bg-white p-6 shadow-sm"
              >
                <div className="flex items-center gap-2.5">
                  <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-sarcelle-50">
                    <svg
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth={2}
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      className="h-4.5 w-4.5 text-sarcelle-700"
                      aria-hidden="true"
                    >
                      <path d="M4.5 12.75l6 6 9-13.5" />
                    </svg>
                  </span>
                  <h3 className="text-sm font-extrabold text-marine-900">
                    {garantie.titre}
                  </h3>
                </div>
                <p className="mt-3 text-sm leading-relaxed text-texte-doux">
                  {garantie.texte}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* FAQ — accordéons natifs, sans JavaScript (SEO) */}
      <section className="bg-white">
        <div className="mx-auto w-full max-w-3xl px-4 py-14 sm:px-6">
          <h2 className="text-center text-2xl font-bold tracking-tight text-marine-900 sm:text-3xl">
            Questions fréquentes
          </h2>
          <div className="mt-8 space-y-3">
            {FAQ.map((entree) => (
              <details
                key={entree.q}
                className="rounded-2xl border border-bordure bg-white p-5 shadow-sm"
              >
                <summary className="cursor-pointer list-none text-sm font-extrabold text-marine-900">
                  {entree.q}
                </summary>
                <p className="mt-3 text-sm leading-relaxed text-texte-doux">
                  {entree.a}
                </p>
              </details>
            ))}
          </div>
        </div>
      </section>

      {/* Appels à l'action */}
      <section className="bg-gradient-to-br from-marine-900 via-marine-800 to-sarcelle-800 text-white">
        <div className="mx-auto w-full max-w-6xl px-4 py-14 text-center sm:px-6">
          <h2 className="text-2xl font-extrabold tracking-tight sm:text-3xl">
            {CTA_TITRE}
          </h2>
          <p className="mx-auto mt-3 max-w-xl text-sm leading-relaxed text-white/80">
            {CTA_SOUS_TITRE}
          </p>
          <div className="mt-7 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <Link
              href="/"
              className="w-full rounded-xl bg-sarcelle-600 px-6 py-3 text-sm font-extrabold text-white shadow-lg shadow-sarcelle-600/30 transition hover:bg-sarcelle-500 sm:w-auto"
            >
              Découvrir le catalogue
            </Link>
            <Link
              href="/inscription"
              className="w-full rounded-xl border border-white/30 bg-white/10 px-6 py-3 text-sm font-extrabold text-white transition hover:bg-white/20 sm:w-auto"
            >
              Devenir vendeur
            </Link>
          </div>
        </div>
      </section>
    </main>
  );
}
"""

NOUVEAUX_FICHIERS = (
    ("frontend/src/hooks/useBoutiques.ts", CONTENU_HOOK),
    ("frontend/src/components/public/CarteBoutique.tsx", CONTENU_CARTE),
    ("frontend/src/app/boutiques/page.tsx", CONTENU_ANNUAIRE),
    ("frontend/src/app/boutiques/[slug]/page.tsx", CONTENU_PROFIL),
    ("frontend/src/app/comment-ca-marche/page.tsx", CONTENU_CCM),
)


def main():
    racine = trouver_racine()
    print(MARQUE + " racine monorepo    : " + str(racine))
    for patch in PATCHS:
        appliquer_patch(racine, patch["chemin"], patch["ancien"], patch["nouveau"])
    for chemin, contenu in NOUVEAUX_FICHIERS:
        ecrire_nouveau(racine, chemin, contenu)
    ignorer_bak(racine)
    print("")
    print(MARQUE + " Terminé. Étapes suivantes :")
    print(MARQUE + "   (backend : aucune migration — juste runserver)")
    print(MARQUE + "   cd frontend && pnpm run lint && pnpm run build && cd ..")
    print(MARQUE + "   bash scripts/qa_lot17.sh")
    print(MARQUE + "   commit : lot 17: pages publiques — annuaire boutiques, profil")
    print(MARQUE + "            vendeur, comment ça marche (CDC §15)")


if __name__ == "__main__":
    sys.exit(main())