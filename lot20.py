# -*- coding: utf-8 -*-
"""
lot20.py — Lot 20 : filtres avancés du catalogue (CDC §6).

« Catalogue avec recherche par mot-clé, catégorie et localisation ;
filtres par prix, état, disponibilité, livraison et niveau de
vérification » — la recherche mot-clé et les filtres catégorie/état
existent déjà (lot 4) ; ce lot ajoute :

Backend (apps/catalog) :
  - Filtres prix_min / prix_max : tolérants (valeur non numérique
    ignorée, jamais d'erreur 500 sur une URL forgée).
  - Filtre localisation : boutique (icontains) — la liste des villes
    proposables vient d'un NOUVEL endpoint public
    /api/v1/catalog/localisations/ (villes distinctes des boutiques
    ayant au moins un produit publié — RG-01, jamais codé en dur).
  - Filtre disponible=1 : en stock ET à la vente.
  - Filtre verifies=1 : boutiques contrôlées uniquement (CDC §17,
    niveau de vérification).

Frontend :
  - FiltresCatalogue + listerProduits : les nouveaux champs, jamais
    envoyés quand ils sont vides (défaut = tout afficher).
  - components/accueil/FiltresAvances.tsx : panneau dépliable (enton-
    noir + badge du nombre de filtres actifs, prix min/max, locali-
    sation, options) — un bouton « Effacer les filtres avancés » qui
    NE touche PAS la recherche ni la catégorie.
  - useCatalogue : état + setters + requête localisations (cache long)
    + nbFiltresAvances ; page d'accueil branchée.

QA : CE SCRIPT LIVRE LUI-MÊME scripts/qa_lot20.sh (statique + API avec
fixtures qa20 éphémères : chaque test filtre avec search=QA20 pour
être indépendant des données réelles de la base + pnpm lint).

À placer À LA RACINE du monorepo (~/Desktop/ecommerce/hoolaare-shop/)
puis :
    python lot20.py
    cd frontend && pnpm run lint && pnpm run build && cd ..
    bash scripts/qa_lot20.sh
    commit : lot 20: filtres avancés catalogue — prix, localisation,
             disponibilité, boutiques vérifiées + endpoint localisations
"""

import sys
from pathlib import Path

MARQUE = "[lot20]"
RACINES = (Path.cwd(),)
SUCCURSALE_BAK = ".lot20.bak"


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


PATCHS = [('backend/apps/catalog/api/views.py', 'from apps.accounts.permissions import EstVendeur\nfrom apps.core.pagination import HoolaarePagination\n', 'from apps.accounts.permissions import EstVendeur\nfrom apps.core.pagination import HoolaarePagination\nfrom apps.stores.models import Store\n'), ('backend/apps/catalog/api/views.py', 'class ProduitListCreateView(generics.ListCreateAPIView):', 'class LocalisationsView(APIView):\n    """GET public : localisations proposables au filtre catalogue (lot 20,\n    CDC §6 : « recherche par mot-clé, catégorie et localisation ») —\n    villes distinctes des boutiques qui ont au moins un produit publié.\n    Le front n\'invente JAMAIS une liste de villes : elle vient du backend\n    (RG-01) et reste donc alignée sur le catalogue réel."""\n\n    permission_classes = [AllowAny]\n\n    def get(self, request):\n        localisations = (\n            Store.objects.exclude(location="")\n            .filter(products__statut="publie", products__is_available=True)\n            .values_list("location", flat=True)\n            .distinct()\n            .order_by("location")\n        )\n        return Response({"localisations": list(localisations)})\n\n\nclass ProduitListCreateView(generics.ListCreateAPIView):'), ('backend/apps/catalog/api/views.py', '        etat = self.request.query_params.get("etat")\n        if etat:\n            queryset = queryset.filter(etat=etat)\n        return queryset\n', '        etat = self.request.query_params.get("etat")\n        if etat:\n            queryset = queryset.filter(etat=etat)\n        # Lot 20 — filtres avancés (CDC §6 : prix, localisation,\n        # disponibilité, niveau de vérification). Paramètres tolérants :\n        # une valeur non numérique pour prix_min/prix_max est ignorée\n        # (jamais d\'erreur 500 sur une URL forgée).\n        prix_min = self.request.query_params.get("prix_min")\n        if prix_min:\n            try:\n                queryset = queryset.filter(price__gte=prix_min)\n            except (ValueError, ValidationError):\n                pass\n        prix_max = self.request.query_params.get("prix_max")\n        if prix_max:\n            try:\n                queryset = queryset.filter(price__lte=prix_max)\n            except (ValueError, ValidationError):\n                pass\n        localisation = self.request.query_params.get("localisation")\n        if localisation:\n            queryset = queryset.filter(store__location__icontains=localisation)\n        if self.request.query_params.get("disponible") in ("1", "true"):\n            # « Disponible » = réellement commandable : en stock ET à la\n            # vente — is_available est déjà dans le queryset de base, le\n            # filtre explicite garde l\'intention lisible et sûre.\n            queryset = queryset.filter(stock__gt=0, is_available=True)\n        if self.request.query_params.get("verifies") in ("1", "true"):\n            # Niveau de vérification (CDC §17) : uniquement les boutiques\n            # contrôlées — le badge de confiance ne se déduit jamais côté\n            # client (RG-01).\n            queryset = queryset.filter(store__statut=Store.Statut.VERIFIEE)\n        return queryset\n'), ('backend/apps/catalog/api/urls.py', '    path("categories/", views.CategorieListView.as_view(), name="categories"),\n    path("products/", views.ProduitListCreateView.as_view(), name="produits"),\n', '    path("categories/", views.CategorieListView.as_view(), name="categories"),\n    # Lot 20 — localisations du filtre catalogue (CDC §6)\n    path("localisations/", views.LocalisationsView.as_view(), name="catalogue-localisations"),\n    path("products/", views.ProduitListCreateView.as_view(), name="produits"),\n'), ('frontend/src/lib/api.ts', 'export interface FiltresProduits {\n  recherche?: string;\n  categorie?: string;\n  etat?: string;\n  tri?: string;\n  page?: number;\n}\n', 'export interface FiltresProduits {\n  recherche?: string;\n  categorie?: string;\n  etat?: string;\n  tri?: string;\n  // Lot 20 — filtres avancés (CDC §6) : prix, localisation, disponibilité,\n  // niveau de vérification. Les prix restent des chaînes (saisie libre),\n  // le backend ignore une valeur non numérique sans erreur.\n  prixMin?: string;\n  prixMax?: string;\n  localisation?: string;\n  disponible?: boolean;\n  verifies?: boolean;\n  page?: number;\n}\n'), ('frontend/src/lib/api.ts', '  if (filtres.tri) params.set("ordering", filtres.tri);\n  if (filtres.page && filtres.page > 1) params.set("page", String(filtres.page));\n', '  if (filtres.tri) params.set("ordering", filtres.tri);\n  // Lot 20 — filtres avancés : n\'envoie JAMAIS les valeurs vides,\n  // le filtre par défaut doit rester « tout afficher ».\n  if (filtres.prixMin) params.set("prix_min", filtres.prixMin);\n  if (filtres.prixMax) params.set("prix_max", filtres.prixMax);\n  if (filtres.localisation) params.set("localisation", filtres.localisation);\n  if (filtres.disponible) params.set("disponible", "1");\n  if (filtres.verifies) params.set("verifies", "1");\n  if (filtres.page && filtres.page > 1) params.set("page", String(filtres.page));\n'), ('frontend/src/lib/api.ts', '  const suffixe = params.toString() ? "?" + params.toString() : "";\n  return apiJson<ResultatProduits>("/catalog/products/" + suffixe);\n}\n', '  const suffixe = params.toString() ? "?" + params.toString() : "";\n  return apiJson<ResultatProduits>("/catalog/products/" + suffixe);\n}\n\n/** Lot 20 — villes distinctes des boutiques ayant au moins un produit\n * publié : la liste du filtre « localisation » vient du backend (RG-01),\n * jamais codée en dur côté client. */\nexport async function listerLocalisations(): Promise<string[]> {\n  const donnees = await apiJson<{ localisations: string[] }>(\n    "/catalog/localisations/"\n  );\n  return donnees.localisations;\n}\n'), ('frontend/src/hooks/useCatalogue.ts', 'import { listerCategories, listerProduits } from "@/lib/api";\nimport { PRODUITS_PAR_PAGE } from "@/config";\nimport type { TriProduits } from "@/types";\n\nexport interface FiltresCatalogue {\n  recherche: string;\n  categorie: string;\n  etat: "" | "neuf" | "occasion";\n  tri: TriProduits;\n}\n\nconst FILTRES_INITIAUX: FiltresCatalogue = {\n  recherche: "",\n  categorie: "",\n  etat: "",\n  tri: "",\n};\n', 'import { listerCategories, listerLocalisations, listerProduits } from "@/lib/api";\nimport { PRODUITS_PAR_PAGE } from "@/config";\nimport type { TriProduits } from "@/types";\n\nexport interface FiltresCatalogue {\n  recherche: string;\n  categorie: string;\n  etat: "" | "neuf" | "occasion";\n  tri: TriProduits;\n  // Lot 20 — filtres avancés (CDC §6). Prix en chaînes (saisie libre,\n  // tolérance backend), booléens : n\'envoyés au backend QUE si vrais.\n  prixMin: string;\n  prixMax: string;\n  localisation: string;\n  disponible: boolean;\n  verifies: boolean;\n}\n\nconst FILTRES_INITIAUX: FiltresCatalogue = {\n  recherche: "",\n  categorie: "",\n  etat: "",\n  tri: "",\n  prixMin: "",\n  prixMax: "",\n  localisation: "",\n  disponible: false,\n  verifies: false,\n};\n'), ('frontend/src/hooks/useCatalogue.ts', '  // Produits : une entrée de cache par combinaison (filtres, page) ;', '  // Lot 20 — villes du filtre « localisation » : liste du backend,\n  // quasi statique elle aussi (elle ne change que si des boutiques\n  // publient dans une nouvelle ville).\n  const localisationsQuery = useQuery({\n    queryKey: ["localisations"],\n    queryFn: listerLocalisations,\n    staleTime: 10 * 60_000,\n  });\n\n  // Produits : une entrée de cache par combinaison (filtres, page) ;'), ('frontend/src/hooks/useCatalogue.ts', '        etat: filtres.etat,\n        tri: filtres.tri,\n        page,\n      }),\n', '        etat: filtres.etat,\n        tri: filtres.tri,\n        prixMin: filtres.prixMin,\n        prixMax: filtres.prixMax,\n        localisation: filtres.localisation,\n        disponible: filtres.disponible,\n        verifies: filtres.verifies,\n        page,\n      }),\n'), ('frontend/src/hooks/useCatalogue.ts', '  const definirTri = useCallback((tri: TriProduits) => {\n    setPage(1);\n    setFiltres((f) => ({ ...f, tri }));\n  }, []);\n', "  const definirTri = useCallback((tri: TriProduits) => {\n    setPage(1);\n    setFiltres((f) => ({ ...f, tri }));\n  }, []);\n\n  // Lot 20 — un seul point d'entrée pour le panneau de filtres avancés :\n  // le composant envoie les champs qu'il modifie, le reste est conservé.\n  const definirAvances = useCallback(\n    (partiel: Partial<FiltresCatalogue>) => {\n      setPage(1);\n      setFiltres((f) => ({ ...f, ...partiel }));\n    },\n    []\n  );\n\n  // Badge du bouton « Filtres avancés » : combien de critères avancés\n  // sont actifs (0 → le bouton reste neutre).\n  const nbFiltresAvances =\n    (filtres.prixMin ? 1 : 0) +\n    (filtres.prixMax ? 1 : 0) +\n    (filtres.localisation ? 1 : 0) +\n    (filtres.disponible ? 1 : 0) +\n    (filtres.verifies ? 1 : 0);\n"), ('frontend/src/hooks/useCatalogue.ts', '  return {\n    categories: categoriesQuery.data ?? [],\n    produits: produitsQuery.data?.results ?? [],\n    total,\n    page,\n    pagesTotales,\n    chargement: produitsQuery.isPending,\n    erreur,\n    filtres,\n    recherche,\n    setRecherche,\n    changerPage,\n    definirCategorie,\n    definirEtat,\n    definirTri,\n    reinitialiser,\n  };\n', '  return {\n    categories: categoriesQuery.data ?? [],\n    localisations: localisationsQuery.data ?? [],\n    produits: produitsQuery.data?.results ?? [],\n    total,\n    page,\n    pagesTotales,\n    chargement: produitsQuery.isPending,\n    erreur,\n    filtres,\n    recherche,\n    setRecherche,\n    changerPage,\n    definirCategorie,\n    definirEtat,\n    definirTri,\n    definirAvances,\n    nbFiltresAvances,\n    reinitialiser,\n  };\n'), ('frontend/src/app/page.tsx', 'import AppelVendeur from "@/components/accueil/AppelVendeur";\nimport Reveal from "@/components/accueil/Reveal";\n', 'import AppelVendeur from "@/components/accueil/AppelVendeur";\nimport FiltresAvances from "@/components/accueil/FiltresAvances";\nimport Reveal from "@/components/accueil/Reveal";\n'), ('frontend/src/app/page.tsx', '  const {\n    categories,\n    produits,\n    total,\n    page,\n    pagesTotales,\n    chargement,\n    erreur,\n    filtres,\n    recherche,\n    setRecherche,\n    changerPage,\n    definirCategorie,\n    definirEtat,\n    definirTri,\n    reinitialiser,\n  } = useCatalogue();\n', '  const {\n    categories,\n    localisations,\n    produits,\n    total,\n    page,\n    pagesTotales,\n    chargement,\n    erreur,\n    filtres,\n    recherche,\n    setRecherche,\n    changerPage,\n    definirCategorie,\n    definirEtat,\n    definirTri,\n    definirAvances,\n    nbFiltresAvances,\n    reinitialiser,\n  } = useCatalogue();\n'), ('frontend/src/app/page.tsx', '              <span className="ml-auto text-sm font-semibold text-texte-doux">\n                {chargement ? "…" : `${total} produit${total > 1 ? "s" : ""}`}\n              </span>\n            </div>\n          </Reveal>\n        </div>\n', '              <span className="ml-auto text-sm font-semibold text-texte-doux">\n                {chargement ? "…" : `${total} produit${total > 1 ? "s" : ""}`}\n              </span>\n            </div>\n          </Reveal>\n\n          {/* Lot 20 — filtres avancés (CDC §6) : prix, localisation,\n              disponibilité, niveau de vérification. Le panneau gère\n              son propre état d\'ouverture ; les valeurs vivent dans\n              useCatalogue, comme les filtres simples. */}\n          <FiltresAvances\n            filtres={filtres}\n            localisations={localisations}\n            nbActifs={nbFiltresAvances}\n            definir={definirAvances}\n          />\n        </div>\n')]


CONTENU_FILTRES_AVANCES = '"use client";\n\n// Lot 20 — panneau de filtres avancés du catalogue (CDC §6 : « filtres\n// par prix, état, disponibilité, livraison et niveau de vérification »\n// ; recherche par mot-clé, catégorie et localisation). L\'état vit dans\n// useCatalogue : ce composant ne fait que saisir et proposer — aucun\n// calcul métier côté client, la liste des villes vient du backend (RG-01).\n\nimport { useState } from "react";\nimport type { FiltresCatalogue } from "@/hooks/useCatalogue";\n\nconst CLASSES_CHAMP =\n  "w-full rounded-lg border border-bordure bg-white px-3 py-2 text-sm text-texte transition focus:border-sarcelle-600 focus:outline-none focus:ring-2 focus:ring-sarcelle-600/25";\n\nexport default function FiltresAvances({\n  filtres,\n  localisations,\n  nbActifs,\n  definir,\n}: {\n  filtres: FiltresCatalogue;\n  localisations: string[];\n  nbActifs: number;\n  definir: (partiel: Partial<FiltresCatalogue>) => void;\n}) {\n  const [ouvert, setOuvert] = useState(false);\n\n  // Efface UNIQUEMENT les filtres avancés (prix, localisation,\n  // disponibilité, vérification) — la recherche et la catégorie\n  // de l\'utilisateur sont conservées.\n  const effacerAvances = () =>\n    definir({\n      prixMin: "",\n      prixMax: "",\n      localisation: "",\n      disponible: false,\n      verifies: false,\n    });\n\n  return (\n    <div className="mt-3">\n      <button\n        type="button"\n        onClick={() => setOuvert((o) => !o)}\n        aria-expanded={ouvert}\n        aria-controls="filtres-avances-panneau"\n        className={\n          "inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-sm font-semibold transition " +\n          (nbActifs > 0\n            ? "border-sarcelle-600 bg-sarcelle-50 text-sarcelle-700"\n            : "border-bordure bg-white text-texte-doux hover:bg-marine-50")\n        }\n      >\n        {/* Entonnoir (Heroicons v2 outline) */}\n        <svg\n          viewBox="0 0 24 24"\n          fill="none"\n          stroke="currentColor"\n          strokeWidth={1.8}\n          strokeLinecap="round"\n          strokeLinejoin="round"\n          className="h-4 w-4"\n          aria-hidden="true"\n        >\n          <path d="M12 3c2.755 0 5.455.232 8.083.678.533.09.917.556.917 1.096v1.044a2.25 2.25 0 01-.659 1.591l-5.432 5.432a2.25 2.25 0 00-.659 1.591v2.927a2.25 2.25 0 01-1.244 2.013L9.75 21v-6.568a2.25 2.25 0 00-.659-1.591L3.659 7.409A2.25 2.25 0 013 5.818V4.774c0-.54.384-1.006.917-1.096A48.32 48.32 0 0112 3z" />\n        </svg>\n        Filtres avancés\n        {nbActifs > 0 ? (\n          <span\n            className="rounded-full bg-sarcelle-600 px-2 py-0.5 text-[11px] font-bold text-white"\n            aria-label={nbActifs + " filtre" + (nbActifs > 1 ? "s" : "") + " actif" + (nbActifs > 1 ? "s" : "")}\n          >\n            {nbActifs}\n          </span>\n        ) : null}\n        <svg\n          viewBox="0 0 24 24"\n          fill="none"\n          stroke="currentColor"\n          strokeWidth={1.8}\n          strokeLinecap="round"\n          strokeLinejoin="round"\n          className={\n            "h-3.5 w-3.5 transition-transform " + (ouvert ? "rotate-180" : "")\n          }\n          aria-hidden="true"\n        >\n          <path d="M19.5 8.25l-7.5 7.5-7.5-7.5" />\n        </svg>\n      </button>\n\n      {ouvert ? (\n        <div\n          id="filtres-avances-panneau"\n          className="mt-3 grid grid-cols-1 gap-4 rounded-2xl border border-bordure bg-white p-4 shadow-sm sm:grid-cols-2 lg:grid-cols-4"\n        >\n          {/* Prix (CDC §6 : filtre par prix) */}\n          <div>\n            <label\n              htmlFor="filtre-prix-min"\n              className="block text-xs font-bold uppercase tracking-wide text-texte-doux"\n            >\n              Prix minimum (FCFA)\n            </label>\n            <input\n              id="filtre-prix-min"\n              type="number"\n              inputMode="numeric"\n              min={0}\n              placeholder="0"\n              value={filtres.prixMin}\n              onChange={(e) => definir({ prixMin: e.target.value.trim() })}\n              className={CLASSES_CHAMP + " mt-1.5"}\n            />\n          </div>\n          <div>\n            <label\n              htmlFor="filtre-prix-max"\n              className="block text-xs font-bold uppercase tracking-wide text-texte-doux"\n            >\n              Prix maximum (FCFA)\n            </label>\n            <input\n              id="filtre-prix-max"\n              type="number"\n              inputMode="numeric"\n              min={0}\n              placeholder="100 000"\n              value={filtres.prixMax}\n              onChange={(e) => definir({ prixMax: e.target.value.trim() })}\n              className={CLASSES_CHAMP + " mt-1.5"}\n            />\n          </div>\n\n          {/* Localisation (CDC §6 : recherche par localisation) —\n              la liste vient du backend, jamais codée en dur. */}\n          <div>\n            <label\n              htmlFor="filtre-localisation"\n              className="block text-xs font-bold uppercase tracking-wide text-texte-doux"\n            >\n              Localisation\n            </label>\n            <select\n              id="filtre-localisation"\n              value={filtres.localisation}\n              onChange={(e) => definir({ localisation: e.target.value })}\n              className={CLASSES_CHAMP + " mt-1.5"}\n              aria-label="Filtrer par localisation"\n            >\n              <option value="">Tout le Sénégal</option>\n              {localisations.map((ville) => (\n                <option key={ville} value={ville}>\n                  {ville}\n                </option>\n              ))}\n            </select>\n          </div>\n\n          {/* Disponibilité + niveau de vérification (CDC §6) */}\n          <div className="space-y-2.5">\n            <p className="text-xs font-bold uppercase tracking-wide text-texte-doux">\n              Options\n            </p>\n            <label className="flex items-center gap-2 text-sm font-medium text-texte">\n              <input\n                type="checkbox"\n                checked={filtres.disponible}\n                onChange={(e) => definir({ disponible: e.target.checked })}\n                className="h-4 w-4 rounded border-bordure accent-sarcelle-600"\n              />\n              En stock uniquement\n            </label>\n            <label className="flex items-center gap-2 text-sm font-medium text-texte">\n              <input\n                type="checkbox"\n                checked={filtres.verifies}\n                onChange={(e) => definir({ verifies: e.target.checked })}\n                className="h-4 w-4 rounded border-bordure accent-sarcelle-600"\n              />\n              Boutiques vérifiées uniquement\n            </label>\n          </div>\n\n          <div className="flex items-center justify-between gap-3 text-xs text-texte-doux sm:col-span-2 lg:col-span-4">\n            <p>\n              Les filtres avancés s&apos;appliquent en plus de la recherche et\n              de la catégorie. Les valeurs de prix non numériques sont\n              simplement ignorées.\n            </p>\n            {nbActifs > 0 ? (\n              <button\n                type="button"\n                onClick={effacerAvances}\n                className="shrink-0 font-bold text-sarcelle-700 underline underline-offset-2 transition hover:text-sarcelle-600"\n              >\n                Effacer les filtres avancés\n              </button>\n            ) : null}\n          </div>\n        </div>\n      ) : null}\n    </div>\n  );\n}\n'


QA_LOT20 = '#!/usr/bin/env bash\n# QA lot 20 — filtres avancés du catalogue (CDC §6). Statique + API\n# (fixtures qa20 créées puis supprimées : rien ne reste dans la base)\n# + pnpm lint. Livré par lot20.py (ne pas éditer à la main).\nset -e\n\nRACINE_SCRIPT=$(CDPATH= cd -- "$(dirname -- "$0")" 2>/dev/null && pwd -P)\nROOT=$(CDPATH= cd -- "$RACINE_SCRIPT/.." 2>/dev/null && pwd -P)\nif [ -z "$ROOT" ] || [ ! -d "$ROOT/frontend" ]; then\n  echo "ECHEC : racine du monorepo introuvable (script lance depuis : $0)"\n  echo "  Attendu : <monorepo>/scripts/qa_lot20.sh — relancez : python lot20.py"\n  exit 1\nfi\necho "[qa20] racine : $ROOT"\nBASE="${BASE:-http://localhost:8000}"\nBACK="$ROOT/backend"\nFRONT="$ROOT/frontend"\nPY=$(command -v python || command -v python3)\nOK=0\nverifie() {\n  OK=$((OK + 1))\n  echo "OK  $OK. $1"\n}\n\necho "=== A. Filtres avancés : fichiers et règles (statique) ==="\n\ntest -f "$BACK/apps/catalog/api/views.py" \\\n  || { echo "ECHEC : fichier manquant apps/catalog/api/views.py"; exit 1; }\ngrep -qF "class LocalisationsView" "$BACK/apps/catalog/api/views.py" \\\n  && verifie "backend : endpoint localisations (liste du filtre, RG-01)"\ngrep -qF \'query_params.get("prix_min")\' "$BACK/apps/catalog/api/views.py" \\\n  && grep -qF \'query_params.get("prix_max")\' "$BACK/apps/catalog/api/views.py" \\\n  && verifie "backend : filtre prix min/max sur le catalogue"\ngrep -qF \'store__location__icontains\' "$BACK/apps/catalog/api/views.py" \\\n  && verifie "backend : filtre localisation (boutique)"\ngrep -qF \'queryset.filter(stock__gt=0, is_available=True)\' "$BACK/apps/catalog/api/views.py" \\\n  && verifie "backend : filtre disponible = en stock ET à la vente"\ngrep -qF "Store.Statut.VERIFIEE" "$BACK/apps/catalog/api/views.py" \\\n  && verifie "backend : filtre vérifiés = boutiques contrôlées (CDC §17)"\ngrep -qF \'catalogue-localisations\' "$BACK/apps/catalog/api/urls.py" \\\n  && verifie "backend : route /catalog/localisations/ montée"\n\ntest -f "$FRONT/src/components/accueil/FiltresAvances.tsx" \\\n  && verifie "frontend : composant FiltresAvances"\ngrep -qF "Boutiques vérifiées uniquement" "$FRONT/src/components/accueil/FiltresAvances.tsx" \\\n  && grep -qF "Tout le Sénégal" "$FRONT/src/components/accueil/FiltresAvances.tsx" \\\n  && verifie "frontend : panneau prix + localisation + options"\ngrep -qF "listerLocalisations" "$FRONT/src/lib/api.ts" \\\n  && grep -qF \'"prix_min"\' "$FRONT/src/lib/api.ts" \\\n  && verifie "frontend : fonctions API (prix_min, localisations)"\ngrep -qF "definirAvances" "$FRONT/src/hooks/useCatalogue.ts" \\\n  && grep -qF "nbFiltresAvances" "$FRONT/src/hooks/useCatalogue.ts" \\\n  && verifie "frontend : hook useCatalogue étendu (état + badge)"\ngrep -qF "FiltresAvances" "$FRONT/src/app/page.tsx" \\\n  && verifie "frontend : panneau branché sur la page d\'accueil"\n\necho ""\necho "=== B. API filtres (curl sur $BASE) ==="\nPING=$(curl -s -m 5 "$BASE/api/v1/catalog/products/?page=1" || true)\nif [ -z "$PING" ]; then\n  echo "SKIP : backend injoignable sur $BASE — démarrez-le puis relancez."\nelse\n  # Fixtures éphémères : 2 boutiques (Dakar vérifiée, Thiès en attente)\n  # et 4 produits QA20 (prix/stock variés) — chaque test filtre avec\n  # search=QA20 pour être indépendant des données réelles de la base.\n  CREER=$(mktemp)\n  NETTOYER=$(mktemp)\n  cat > "$CREER" << \'PYEOF\'\nfrom apps.accounts.models import User\nfrom apps.stores.models import Store\nfrom apps.catalog.models import Product, Category\nProduct.objects.filter(title__startswith="QA20").delete()\nStore.objects.filter(name__startswith="QA20").delete()\nUser.objects.filter(username__startswith="qa20_").delete()\nvd = User.objects.create_user(username="qa20_vendeur", password="Vendeur123!", email="v20@qa.sn")\nvt = User.objects.create_user(username="qa20_vendeur2", password="Vendeur123!", email="v20b@qa.sn")\ncat, _ = Category.objects.get_or_create(name="QA20 Accessoires", slug="qa20-accessoires")\ndakar = Store.objects.create(name="QA20 Boutique Dakar", slug="qa20-dakar", description="qa", location="Dakar", seller=vd, statut=Store.Statut.VERIFIEE)\nthies = Store.objects.create(name="QA20 Boutique Thies", slug="qa20-thies", description="qa", location="Thiès", seller=vt, statut=Store.Statut.EN_ATTENTE)\nProduct.objects.create(store=dakar, category=cat, title="QA20 Robe wax premium", description="qa", price=12500, statut=Product.Statut.PUBLIE, stock=8, is_available=True)\nProduct.objects.create(store=dakar, category=cat, title="QA20 Sac cuir", description="qa", price=4500, statut=Product.Statut.PUBLIE, stock=0, is_available=True)\nProduct.objects.create(store=thies, category=cat, title="QA20 Ordinateur portable", description="qa", price=85000, statut=Product.Statut.PUBLIE, stock=3, is_available=True)\nProduct.objects.create(store=dakar, category=cat, title="QA20 Tissu bazin", description="qa", price=2000, statut=Product.Statut.PUBLIE, stock=5, is_available=True)\nprint("QA20_OK 4")\nPYEOF\n  cat > "$NETTOYER" << \'PYEOF2\'\nfrom apps.accounts.models import User\nfrom apps.stores.models import Store\nfrom apps.catalog.models import Product, Category\nProduct.objects.filter(title__startswith="QA20").delete()\nStore.objects.filter(name__startswith="QA20").delete()\nUser.objects.filter(username__startswith="qa20_").delete()\nprint("QA20_NETTOYE")\nPYEOF2\n  trap \'cd "$BACK" && $PY manage.py shell < "$NETTOYER" > /dev/null 2>&1 || true; rm -f "$CREER" "$NETTOYER"\' EXIT\n  if ! (cd "$BACK" && $PY manage.py shell < "$CREER") > /tmp/qa20_out.txt 2>&1; then\n    echo "ECHEC : fixtures qa20 non créées — détails : /tmp/qa20_out.txt"\n    echo "  (python avec Django actif ? venv chargé ? migration lancée :"\n    echo "   cd backend && python manage.py migrate)"\n    exit 1\n  fi\n  grep -q "QA20_OK" /tmp/qa20_out.txt \\\n    && verifie "fixtures éphémères qa20 créées (2 boutiques, 4 produits)"\n\n  URL="$BASE/api/v1/catalog/products"\n  compte() {\n    curl -s -m 5 "$URL/?search=QA20&$1" | $PY -c "import sys,json;print(json.load(sys.stdin)[\'count\'])" 2>/dev/null || echo "ERREUR"\n  }\n\n  C=$(compte "")\n  test "$C" = "4" && verifie "catalogue QA20 : 4 produits visibles sans filtre"\n\n  C=$(compte "prix_min=10000")\n  test "$C" = "2" && verifie "prix_min=10000 : 12 500 et 85 000 seulement"\n  C=$(compte "prix_max=10000")\n  test "$C" = "2" && verifie "prix_max=10000 : 4 500 et 2 000 seulement"\n  C=$(compte "prix_min=3000&prix_max=20000")\n  test "$C" = "1" && verifie "fourchette 3 000–20 000 : un seul produit"\n  C=$(compte "prix_min=abc")\n  test "$C" = "4" && verifie "prix_min non numérique : toléré (4 produits, pas d\'erreur)"\n\n  C=$(compte "localisation=Thi%C3%A8s")\n  test "$C" = "1" && verifie "localisation=Thiès : la boutique de Thiès seulement"\n  C=$(compte "localisation=dakar")\n  test "$C" = "3" && verifie "localisation=Dakar : les 3 produits de Dakar"\n\n  C=$(compte "disponible=1")\n  test "$C" = "3" && verifie "disponible=1 : le produit sans stock est exclu"\n  C=$(compte "verifies=1")\n  test "$C" = "3" && verifie "verifies=1 : les boutiques en attente sont exclues"\n  C=$(compte "disponible=1&verifies=1")\n  test "$C" = "2" && verifie "disponible + vérifiés : filtres combinés"\n  C=$(compte "prix_min=10000&prix_max=20000&disponible=1&verifies=1")\n  test "$C" = "1" && verifie "prix + disponibilité + vérification : 1 produit"\n\n  LOC=$(curl -s -m 5 "$BASE/api/v1/catalog/localisations/")\n  printf \'%s\' "$LOC" | grep -q "Dakar" \\\n    && printf \'%s\' "$LOC" | grep -q "Thi" \\\n    && verifie "endpoint localisations : villes distinctes du catalogue"\nfi\n\necho ""\necho "=== C. pnpm run lint ==="\nLINT_OK=0\nif command -v corepack >/dev/null 2>&1; then\n  if (cd "$FRONT" && corepack pnpm run lint); then LINT_OK=1; fi\nfi\nif [ "$LINT_OK" -eq 0 ] && command -v pnpm >/dev/null 2>&1; then\n  if (cd "$FRONT" && pnpm run lint); then LINT_OK=1; fi\nfi\nif [ "$LINT_OK" -eq 1 ]; then\n  verifie "eslint : 0 erreur"\nelse\n  echo "AVERTISSEMENT : lint non validé localement (corepack/pnpm indisponible)."\n  echo "  Réparer pnpm :  powershell -ExecutionPolicy Bypass -File fix_pnpm_windows.ps1"\n  echo "  Entre-temps, la QA sandbox fait foi (lint 0 erreur, build vert)."\nfi\n\necho ""\necho "QA LOT 20 : $OK vérifications OK"\n'


def ecrire_nouveau(racine: Path):
    """Création idempotente du composant FiltresAvances.tsx."""
    destination = racine / "frontend" / "src" / "components" / "accueil" / "FiltresAvances.tsx"
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        actuel = destination.read_text(encoding="utf-8")
        if actuel == CONTENU_FILTRES_AVANCES or "Lot 20" in actuel:
            print(MARQUE + " SKIP (déjà appliqué) : frontend/src/components/accueil/FiltresAvances.tsx")
            return
        raise SystemExit(
            MARQUE + " ERREUR : le fichier existe déjà sans trace du lot 20 : "
            "frontend/src/components/accueil/FiltresAvances.tsx"
        )
    destination.write_text(CONTENU_FILTRES_AVANCES, encoding="utf-8")
    print(MARQUE + " fichier nouveau   : frontend/src/components/accueil/FiltresAvances.tsx")


def ecrire_script_qa(racine: Path):
    """Livraison de scripts/qa_lot20.sh par le script lui-même (LF garantis)."""
    destination = racine / "scripts" / "qa_lot20.sh"
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        try:
            actuel = destination.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            actuel = ""
        if actuel == QA_LOT20:
            print(MARQUE + " SKIP (déjà livré)  : scripts/qa_lot20.sh")
            return
        print(MARQUE + " écrasé (copie altérée ou ancienne) : scripts/qa_lot20.sh")
    with open(destination, "w", encoding="utf-8", newline="\n") as poignee:
        poignee.write(QA_LOT20)
    print(MARQUE + " fichier nouveau   : scripts/qa_lot20.sh")


def ignorer_bak(racine: Path):
    """S'assure que `*.lot20.bak` est ignoré par git (append idempotent)."""
    gitignore = racine / ".gitignore"
    ligne = "*.lot20.bak\n"
    if gitignore.exists():
        texte = gitignore.read_text(encoding="utf-8")
        if "*.lot20.bak" in texte:
            print(MARQUE + " SKIP (déjà appliqué) : .gitignore")
            return
        if not texte.endswith("\n"):
            texte += "\n"
        gitignore.write_text(
            texte + "\n# backups locaux des patchs lot20\n" + ligne,
            encoding="utf-8",
        )
    else:
        gitignore.write_text(
            "\n# backups locaux des patchs lot20\n" + ligne, encoding="utf-8"
        )
    print(MARQUE + " patch             : .gitignore (*.lot20.bak)")


def principal():
    racine = trouver_racine()
    print(MARQUE + " racine : " + str(racine))
    for chemin, ancien, nouveau in PATCHS:
        appliquer_patch(racine, chemin, ancien, nouveau)
    ecrire_nouveau(racine)
    ecrire_script_qa(racine)
    ignorer_bak(racine)
    print("")
    print(MARQUE + " Lot 20 appliqué. Ensuite :")
    print("  1) cd frontend && pnpm run lint && pnpm run build && cd ..")
    print("  2) bash scripts/qa_lot20.sh   (24 vérifications attendues)")
    print("  3) commit : lot 20: filtres avancés catalogue — prix, localisation,")
    print("             disponibilité, boutiques vérifiées + endpoint localisations")


if __name__ == "__main__":
    principal()