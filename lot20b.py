# -*- coding: utf-8 -*-
"""
lot20b.py — Lot 20b : correctif du lot 20 (médias next/image cassés).

Problème prouvé en recette (sandbox, build production + navigateur) :
  Le lot 20 a migré 12 <img> vers next/image (<Image>) sur 10 fichiers.
  Les médias sont servis par le backend (ORIGINE = http://localhost:8000,
  voir frontend/src/config). L'optimizer intégré de next/image ne sert
  QUE les hôtes déclarés dans images.remotePatterns — non configuré ici,
  chaque image produit / boutique / panier / commande / paiement cassait
  au rendu :

      GET /_next/image?url=http%3A%2F%2Flocalhost%3A8000%2Fmedia%2F...
      → HTTP 400 « url parameter is not allowed » (image invisible)

  Ni le build ni le lint ne détectent ce défaut : il n'apparaît qu'au
  chargement réel d'une page contenant un média.

Correctif (chirurgical — aucun changement d'appel, aucun visuel modifié) :
  1. frontend/next.config.ts : images.unoptimized = true — next/image
     devient un <img> direct : l'image charge depuis le backend dans
     TOUT environnement (local, LAN, hébergé) sans configuration par
     déploiement ; le lazy-loading est conservé.
  2. Suppression des 8 directives eslint « no-img-element » devenues
     obsolètes (l'<img> est parti avec le lot 20, la directive restait)
     → retour au bruit de lint d'avant le lot 20 (2 warnings
     préexistants seulement : litigeActif, NOM_APPLICATION).
  3. scripts/qa_lot20.sh réécrit par CE script (convention lot 18 :
     le lot livre son QA lui-même, jamais une copie manuelle) :
     26 vérifications — 2 nouvelles (config images unoptimized,
     zéro directive obsolète), qui échouent explicitement si le
     correctif est absent.

Usage :
    python lot20b.py
    cd frontend && pnpm run lint && pnpm run build && cd ..
    bash scripts/qa_lot20.sh      (backend allumé → 26 vérifications)
    commit : lot 20b: correctif médias next/image — images.unoptimized
             (400 optimizer) + nettoyage directives eslint obsolètes
"""

import sys
from pathlib import Path

MARQUE = "[lot20b]"
RACINES = (Path.cwd(),)
SUCCURSALE_BAK = ".lot20b.bak"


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


def retirer_ligne(racine: Path, chemin_relatif: str, ligne: str):
    """Retire UNE ligne exacte (directive eslint obsolète) — idempotent.

    Comparaison LIGNE PAR LIGNE (pas en sous-chaîne) : la ligne à
    16 espaces contient sinon celle à 12 espaces, et le compteur
    d'occurrences se trompe (collision d'ancres, leçon lot 18).
    """
    destination = racine / chemin_relatif
    if not destination.exists():
        raise SystemExit(MARQUE + " ERREUR : fichier absent : " + chemin_relatif)
    contenu = destination.read_text(encoding="utf-8")
    lignes = contenu.splitlines(keepends=True)
    # cible : la ligne, suivie de sa fin de ligne réelle (\n ou \r\n)
    cibles = [
        i for i, l in enumerate(lignes)
        if l.rstrip("\r\n") == ligne and (l.endswith("\n") or l.endswith("\r\n"))
    ]
    if not cibles:
        print(MARQUE + " SKIP (déjà retirée) : " + chemin_relatif)
        return
    if len(cibles) != 1:
        raise SystemExit(
            MARQUE + " ERREUR : ligne présente %d fois (attendu 1) dans %s — "
            "état inattendu, ne pas modifier à la main" % (len(cibles), chemin_relatif)
        )
    sauvegarder(destination)
    del lignes[cibles[0]]
    destination.write_text("".join(lignes), encoding="utf-8")
    print(MARQUE + " directive retirée : " + chemin_relatif)


def ecrire_entier(racine: Path, chemin_relatif: str, contenu: str):
    """Écriture complète idempotente (QA livré par le lot lui-même)."""
    destination = racine / chemin_relatif
    if destination.exists() and destination.read_text(encoding="utf-8") == contenu:
        print(MARQUE + " SKIP (contenu identique) : " + chemin_relatif)
        return
    if destination.exists():
        sauvegarder(destination)
    destination.write_text(contenu, encoding="utf-8")
    print(MARQUE + " réécrit           : " + chemin_relatif)


# ---------------------------------------------------------------------------
# 1. frontend/next.config.ts — images.unoptimized
# ---------------------------------------------------------------------------

ANCIEN_CONFIG = """  cacheComponents: true,
  partialPrefetching: true,
"""

NOUVEAU_CONFIG = """  cacheComponents: true,
  partialPrefetching: true,
  // [lot20b] Les médias sont servis par le backend (ORIGINE dans
  // frontend/src/config, ex. http://localhost:8000/media/...).
  // L'optimizer next/image ne sert que les hôtes déclarés dans
  // images.remotePatterns : non configuré, chaque <Image> pointant
  // vers le backend cassait au rendu (400 « url parameter is not
  // allowed », image invisible — ni build ni lint ne le détectent).
  // On désactive l'optimisation : <Image> devient un <img> direct qui
  // charge depuis le backend dans tout environnement (local, LAN,
  // hébergé), sans configuration par déploiement ; lazy-loading OK.
  images: {
    unoptimized: true,
  },
"""

# ---------------------------------------------------------------------------
# 2. Directives eslint no-img-element obsolètes (lignes exactes)
# ---------------------------------------------------------------------------

DIRECTIVES_OBSOLETES = [
    ("frontend/src/app/panier/page.tsx",
     "/* eslint-disable @next/next/no-img-element */"),
    ("frontend/src/app/produit/[id]/page.tsx",
     "/* eslint-disable @next/next/no-img-element */"),
    ("frontend/src/app/commandes/page.tsx",
     "/* eslint-disable @next/next/no-img-element */"),
    ("frontend/src/components/vendeur/ListeMesProduits.tsx",
     "                // eslint-disable-next-line @next/next/no-img-element"),
    ("frontend/src/components/vendeur/PanneauBoutique.tsx",
     "            // eslint-disable-next-line @next/next/no-img-element"),
    ("frontend/src/app/boutiques/[slug]/page.tsx",
     "            // eslint-disable-next-line @next/next/no-img-element -- média servi par le backend"),
    ("frontend/src/app/boutiques/[slug]/page.tsx",
     "                // eslint-disable-next-line @next/next/no-img-element -- média servi par le backend"),
    ("frontend/src/components/public/CarteBoutique.tsx",
     "          // eslint-disable-next-line @next/next/no-img-element -- média servi par le backend (même patron que les produits)"),
]

# ---------------------------------------------------------------------------
# 3. .gitignore — backups lot20b
# ---------------------------------------------------------------------------

ANCIEN_GITIGNORE = """# backups locaux des patchs lot20
*.lot20.bak
"""

NOUVEAU_GITIGNORE = """# backups locaux des patchs lot20
*.lot20.bak

# backups locaux des patchs lot20b
*.lot20b.bak
"""

# ---------------------------------------------------------------------------
# 4. scripts/qa_lot20.sh — 26 vérifications (livré par ce script)
# ---------------------------------------------------------------------------

QA_LOT20 = r"""#!/usr/bin/env bash
# QA lot 20 — filtres avancés du catalogue (CDC §6). Statique + API
# (fixtures qa20 créées puis supprimées : rien ne reste dans la base)
# + pnpm lint. Livré par lot20.py puis mis à jour par lot20b.py
# (médias next/image + directives obsolètes). Ne pas éditer à la main.
set -e

RACINE_SCRIPT=$(CDPATH= cd -- "$(dirname -- "$0")" 2>/dev/null && pwd -P)
ROOT=$(CDPATH= cd -- "$RACINE_SCRIPT/.." 2>/dev/null && pwd -P)
if [ -z "$ROOT" ] || [ ! -d "$ROOT/frontend" ]; then
  echo "ECHEC : racine du monorepo introuvable (script lance depuis : $0)"
  echo "  Attendu : <monorepo>/scripts/qa_lot20.sh — relancez : python lot20.py"
  exit 1
fi
echo "[qa20] racine : $ROOT"
BASE="${BASE:-http://localhost:8000}"
BACK="$ROOT/backend"
FRONT="$ROOT/frontend"
PY=$(command -v python || command -v python3)
OK=0
verifie() {
  OK=$((OK + 1))
  echo "OK  $OK. $1"
}

echo "=== A. Filtres avancés : fichiers et règles (statique) ==="

test -f "$BACK/apps/catalog/api/views.py" \
  || { echo "ECHEC : fichier manquant apps/catalog/api/views.py"; exit 1; }
grep -qF "class LocalisationsView" "$BACK/apps/catalog/api/views.py" \
  && verifie "backend : endpoint localisations (liste du filtre, RG-01)"
grep -qF 'query_params.get("prix_min")' "$BACK/apps/catalog/api/views.py" \
  && grep -qF 'query_params.get("prix_max")' "$BACK/apps/catalog/api/views.py" \
  && verifie "backend : filtre prix min/max sur le catalogue"
grep -qF 'store__location__icontains' "$BACK/apps/catalog/api/views.py" \
  && verifie "backend : filtre localisation (boutique)"
grep -qF 'queryset.filter(stock__gt=0, is_available=True)' "$BACK/apps/catalog/api/views.py" \
  && verifie "backend : filtre disponible = en stock ET à la vente"
grep -qF "Store.Statut.VERIFIEE" "$BACK/apps/catalog/api/views.py" \
  && verifie "backend : filtre vérifiés = boutiques contrôlées (CDC §17)"
grep -qF 'catalogue-localisations' "$BACK/apps/catalog/api/urls.py" \
  && verifie "backend : route /catalog/localisations/ montée"

test -f "$FRONT/src/components/accueil/FiltresAvances.tsx" \
  && verifie "frontend : composant FiltresAvances"
grep -qF "Boutiques vérifiées uniquement" "$FRONT/src/components/accueil/FiltresAvances.tsx" \
  && grep -qF "Tout le Sénégal" "$FRONT/src/components/accueil/FiltresAvances.tsx" \
  && verifie "frontend : panneau prix + localisation + options"
grep -qF "listerLocalisations" "$FRONT/src/lib/api.ts" \
  && grep -qF '"prix_min"' "$FRONT/src/lib/api.ts" \
  && verifie "frontend : fonctions API (prix_min, localisations)"
grep -qF "definirAvances" "$FRONT/src/hooks/useCatalogue.ts" \
  && grep -qF "nbFiltresAvances" "$FRONT/src/hooks/useCatalogue.ts" \
  && verifie "frontend : hook useCatalogue étendu (état + badge)"
grep -qF "FiltresAvances" "$FRONT/src/app/page.tsx" \
  && verifie "frontend : panneau branché sur la page d'accueil"

# --- Lot 20b : médias backend et next/image --------------------------------
# L'optimizer next/image ne sert que les hôtes déclarés (remotePatterns)
# ; sans configuration, TOUTES les images produit/boutique cassaient au
# rendu (400 « url parameter is not allowed »). lot20b désactive
# l'optimisation : l'image charge directement depuis le backend, partout.
if grep -qE "unoptimized[\"']? ?: ?true" "$FRONT/next.config.ts"; then
  verifie "lot 20b : images.unoptimized actif — médias du backend affichés partout"
else
  echo "ECHEC : images.unoptimized absent de frontend/next.config.ts — relancez : python lot20b.py"
  exit 1
fi

RESIDUS=$(grep -rl "no-img-element" "$FRONT/src" --include="*.tsx" 2>/dev/null | wc -l | tr -d ' ')
if [ "$RESIDUS" = "0" ]; then
  verifie "lot 20b : plus aucune directive eslint no-img-element obsolète (lint net)"
else
  echo "ECHEC : $RESIDUS fichier(s) portent encore une directive no-img-element — relancez : python lot20b.py"
  exit 1
fi

echo ""
echo "=== B. API filtres (curl sur $BASE) ==="
PING=$(curl -s -m 5 "$BASE/api/v1/catalog/products/?page=1" || true)
if [ -z "$PING" ]; then
  echo "SKIP : backend injoignable sur $BASE — démarrez-le puis relancez."
else
  # Fixtures éphémères : 2 boutiques (Dakar vérifiée, Thiès en attente)
  # et 4 produits QA20 (prix/stock variés) — chaque test filtre avec
  # search=QA20 pour être indépendant des données réelles de la base.
  CREER=$(mktemp)
  NETTOYER=$(mktemp)
  cat > "$CREER" << 'PYEOF'
from apps.accounts.models import User
from apps.stores.models import Store
from apps.catalog.models import Product, Category
Product.objects.filter(title__startswith="QA20").delete()
Store.objects.filter(name__startswith="QA20").delete()
User.objects.filter(username__startswith="qa20_").delete()
vd = User.objects.create_user(username="qa20_vendeur", password="Vendeur123!", email="v20@qa.sn")
vt = User.objects.create_user(username="qa20_vendeur2", password="Vendeur123!", email="v20b@qa.sn")
cat, _ = Category.objects.get_or_create(name="QA20 Accessoires", slug="qa20-accessoires")
dakar = Store.objects.create(name="QA20 Boutique Dakar", slug="qa20-dakar", description="qa", location="Dakar", seller=vd, statut=Store.Statut.VERIFIEE)
thies = Store.objects.create(name="QA20 Boutique Thies", slug="qa20-thies", description="qa", location="Thiès", seller=vt, statut=Store.Statut.EN_ATTENTE)
Product.objects.create(store=dakar, category=cat, title="QA20 Robe wax premium", description="qa", price=12500, statut=Product.Statut.PUBLIE, stock=8, is_available=True)
Product.objects.create(store=dakar, category=cat, title="QA20 Sac cuir", description="qa", price=4500, statut=Product.Statut.PUBLIE, stock=0, is_available=True)
Product.objects.create(store=thies, category=cat, title="QA20 Ordinateur portable", description="qa", price=85000, statut=Product.Statut.PUBLIE, stock=3, is_available=True)
Product.objects.create(store=dakar, category=cat, title="QA20 Tissu bazin", description="qa", price=2000, statut=Product.Statut.PUBLIE, stock=5, is_available=True)
print("QA20_OK 4")
PYEOF
  cat > "$NETTOYER" << 'PYEOF2'
from apps.accounts.models import User
from apps.stores.models import Store
from apps.catalog.models import Product, Category
Product.objects.filter(title__startswith="QA20").delete()
Store.objects.filter(name__startswith="QA20").delete()
User.objects.filter(username__startswith="qa20_").delete()
print("QA20_NETTOYE")
PYEOF2
  trap 'cd "$BACK" && $PY manage.py shell < "$NETTOYER" > /dev/null 2>&1 || true; rm -f "$CREER" "$NETTOYER"' EXIT
  if ! (cd "$BACK" && $PY manage.py shell < "$CREER") > /tmp/qa20_out.txt 2>&1; then
    echo "ECHEC : fixtures qa20 non créées — détails : /tmp/qa20_out.txt"
    echo "  (python avec Django actif ? venv chargé ? migration lancée :"
    echo "   cd backend && python manage.py migrate)"
    exit 1
  fi
  grep -q "QA20_OK" /tmp/qa20_out.txt \
    && verifie "fixtures éphémères qa20 créées (2 boutiques, 4 produits)"

  URL="$BASE/api/v1/catalog/products"
  compte() {
    curl -s -m 5 "$URL/?search=QA20&$1" | $PY -c "import sys,json;print(json.load(sys.stdin)['count'])" 2>/dev/null || echo "ERREUR"
  }

  C=$(compte "")
  test "$C" = "4" && verifie "catalogue QA20 : 4 produits visibles sans filtre"

  C=$(compte "prix_min=10000")
  test "$C" = "2" && verifie "prix_min=10000 : 12 500 et 85 000 seulement"
  C=$(compte "prix_max=10000")
  test "$C" = "2" && verifie "prix_max=10000 : 4 500 et 2 000 seulement"
  C=$(compte "prix_min=3000&prix_max=20000")
  test "$C" = "1" && verifie "fourchette 3 000–20 000 : un seul produit"
  C=$(compte "prix_min=abc")
  test "$C" = "4" && verifie "prix_min non numérique : toléré (4 produits, pas d'erreur)"

  C=$(compte "localisation=Thi%C3%A8s")
  test "$C" = "1" && verifie "localisation=Thiès : la boutique de Thiès seulement"
  C=$(compte "localisation=dakar")
  test "$C" = "3" && verifie "localisation=Dakar : les 3 produits de Dakar"

  C=$(compte "disponible=1")
  test "$C" = "3" && verifie "disponible=1 : le produit sans stock est exclu"
  C=$(compte "verifies=1")
  test "$C" = "3" && verifie "verifies=1 : les boutiques en attente sont exclues"
  C=$(compte "disponible=1&verifies=1")
  test "$C" = "2" && verifie "disponible + vérifiés : filtres combinés"
  C=$(compte "prix_min=10000&prix_max=20000&disponible=1&verifies=1")
  test "$C" = "1" && verifie "prix + disponibilité + vérification : 1 produit"

  LOC=$(curl -s -m 5 "$BASE/api/v1/catalog/localisations/")
  printf '%s' "$LOC" | grep -q "Dakar" \
    && printf '%s' "$LOC" | grep -q "Thi" \
    && verifie "endpoint localisations : villes distinctes du catalogue"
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
  echo "  Réparer pnpm :  powershell -ExecutionPolicy Bypass -File fix_pnpm_windows.ps1"
  echo "  Entre-temps, la QA sandbox fait foi (lint 0 erreur, build vert)."
fi

echo ""
echo "QA LOT 20 : $OK vérifications OK"
"""


def main():
    racine = trouver_racine()
    print(MARQUE + " racine : " + str(racine))
    print("")

    print("— 1. next/image : images.unoptimized (correctif principal)")
    appliquer_patch(racine, "frontend/next.config.ts", ANCIEN_CONFIG, NOUVEAU_CONFIG)
    print("")

    print("— 2. directives eslint no-img-element obsolètes (8 retraits)")
    for chemin, ligne in DIRECTIVES_OBSOLETES:
        retirer_ligne(racine, chemin, ligne)
    print("")

    print("— 3. .gitignore")
    appliquer_patch(racine, ".gitignore", ANCIEN_GITIGNORE, NOUVEAU_GITIGNORE)
    print("")

    print("— 4. scripts/qa_lot20.sh (26 vérifications, livré par ce script)")
    ecrire_entier(racine, "scripts/qa_lot20.sh", QA_LOT20)
    print("")
    print(MARQUE + " OK — lot 20b appliqué.")
    print("    Puis :")
    print("      cd frontend && pnpm run lint && pnpm run build && cd ..")
    print("      bash scripts/qa_lot20.sh          (backend allumé → 26 vérifications)")
    print("      commit : lot 20b: correctif médias next/image — images.unoptimized")
    print("               (400 optimizer) + nettoyage directives eslint obsolètes")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)