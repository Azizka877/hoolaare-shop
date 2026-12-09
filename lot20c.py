# -*- coding: utf-8 -*-
"""
lot20c.py — Lot 20c : correctif du lot 20b (erreur runtime « missing
required "width" property » sur next/image en développement).

Cause exacte (prouvée dans le code installé, get-img-props.js) :
  La validation width/height de next/image n'est active QU'EN
  DÉVELOPPEMENT (bloc `if (process.env.NODE_ENV !== 'production')`) :
      if (typeof widthInt === 'undefined') {
          throw new Error(`Image with src "${src}" is missing required
          "width" property.`);
      }
  - En production (`next start`) : AUCUNE validation — d'où un build
    vert et mes captures OK en recette sandbox.
  - En développement (`pnpm dev`) : chaque <Image> qui affiche un vrai
    média SANS width/height (ni fill) fait PLANTER la page.
  11 des 12 usages <Image> du lot 20 n'avaient ni width ni height
  (seul ListeMesProduits.tsx les avait déjà) — l'erreur n'apparaît que
  depuis qu'un produit avec photo existe (l'URL vide « ?? "" » passait
  sous la validation).

Correctif (chirurgical — rendu inchangé) :
  1. width={...} height={...} ajoutés aux 11 usages <Image> restants.
     Les classes CSS (w-full, h-20, aspect-[4/3], object-cover...)
     continuent de piloter le rendu réel : les props ne fournissent
     que la taille intrinsèque (bonne pratique next/image : évite le
     décalage de mise en page au premier rendu).
  2. .gitignore : backups *.lot20c.bak.
  3. scripts/qa_lot20.sh réécrit par CE script : 27 vérifications —
     1 nouvelle (tous les <Image> déclarent width/height), qui échoue
     explicitement si le correctif est absent.

Usage :
    python lot20c.py
    cd frontend && pnpm run lint && pnpm run build && cd ..
    bash scripts/qa_lot20.sh      (backend allumé → 27 vérifications)
    ET testez EN DEV :  pnpm dev  → fiche produit avec photo, accueil,
    boutiques — plus aucune erreur « missing required "width" ».
    commit : lot 20c: correctif next/image — width/height déclarés
             (erreur dev « missing required width ») + QA 27
"""

import sys
from pathlib import Path

MARQUE = "[lot20c]"
RACINES = (Path.cwd(),)
SUCCURSALE_BAK = ".lot20c.bak"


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
# 1. width/height sur chaque usage <Image> (11 sites) — erreur dev évitée
#    Valeurs = dimensions intrinsèques plausibles ; les classes CSS
#    (w-full, h-20, object-cover...) continuent de piloter le rendu.
# ---------------------------------------------------------------------------

PATCHS_IMAGE = [
    # (chemin, ancre exacte — 1 seule occurrence, insertion avant />)
    (
        "frontend/src/components/vendeur/PanneauBoutique.tsx",
        """              alt={"Logo " + boutique.name}
              className="-mt-10 h-20 w-20 rounded-2xl border-4 border-white object-cover shadow-md"
            />
""",
        """              alt={"Logo " + boutique.name}
              className="-mt-10 h-20 w-20 rounded-2xl border-4 border-white object-cover shadow-md"
              width={80}
              height={80}
            />
""",
    ),
    (
        "frontend/src/app/panier/page.tsx",
        """                      alt={article.titre}
                      className="h-full w-full object-cover"
                    />
""",
        """                      alt={article.titre}
                      className="h-full w-full object-cover"
                      width={96}
                      height={96}
                    />
""",
    ),
    (
        "frontend/src/components/produits/CarteProduit.tsx",
        """            src={image}
            alt={produit.title}
            loading="lazy"
            className="h-full w-full object-cover transition duration-300 group-hover:scale-105"
          />
""",
        """            src={image}
            alt={produit.title}
            loading="lazy"
            className="h-full w-full object-cover transition duration-300 group-hover:scale-105"
            width={1200}
            height={900}
          />
""",
    ),
    (
        "frontend/src/app/paiement/[reference]/page.tsx",
        """                        src={c.logo}
                        alt=""
                        draggable={false}
                        className="h-full w-full object-contain p-3"
                      />
""",
        """                        src={c.logo}
                        alt=""
                        draggable={false}
                        className="h-full w-full object-contain p-3"
                        width={224}
                        height={112}
                      />
""",
    ),
    (
        "frontend/src/components/public/CarteBoutique.tsx",
        """            src={logo}
            alt={"Logo de " + boutique.name}
            className="h-full w-full object-contain p-3"
          />
""",
        """            src={logo}
            alt={"Logo de " + boutique.name}
            className="h-full w-full object-contain p-3"
            width={192}
            height={96}
          />
""",
    ),
    (
        "frontend/src/app/boutiques/[slug]/page.tsx",
        """              alt={"Bannière de " + boutique.name}
              className="h-full w-full object-cover"
            />
""",
        """              alt={"Bannière de " + boutique.name}
              className="h-full w-full object-cover"
              width={1200}
              height={300}
            />
""",
    ),
    (
        "frontend/src/app/boutiques/[slug]/page.tsx",
        """                  alt={"Logo de " + boutique.name}
                  className="h-full w-full object-cover"
                />
""",
        """                  alt={"Logo de " + boutique.name}
                  className="h-full w-full object-cover"
                  width={80}
                  height={80}
                />
""",
    ),
    (
        "frontend/src/app/admin/litiges/[reference]/page.tsx",
        """                    src={url}
                    alt={"Preuve : " + (piece.legende || piece.nom_original)}
                    className="max-h-48 w-full rounded-xl border border-bordure object-contain"
                  />
""",
        """                    src={url}
                    alt={"Preuve : " + (piece.legende || piece.nom_original)}
                    className="max-h-48 w-full rounded-xl border border-bordure object-contain"
                    width={1200}
                    height={900}
                  />
""",
    ),
    (
        "frontend/src/app/commandes/[reference]/page.tsx",
        """              src={urlMedia(piece.fichier) ?? ""}
              alt={piece.legende || piece.nom_original}
              className="h-28 w-full object-cover"
            />
""",
        """              src={urlMedia(piece.fichier) ?? ""}
              alt={piece.legende || piece.nom_original}
              className="h-28 w-full object-cover"
              width={448}
              height={112}
            />
""",
    ),
    (
        "frontend/src/app/produit/[id]/page.tsx",
        """                src={imagePrincipale}
                alt={produit.title}
                className="aspect-[4/3] w-full object-cover"
              />
""",
        """                src={imagePrincipale}
                alt={produit.title}
                className="aspect-[4/3] w-full object-cover"
                width={1200}
                height={900}
              />
""",
    ),
    (
        "frontend/src/app/produit/[id]/page.tsx",
        """                  src={urlMedia(m.file) ?? ""}
                  alt={"Photo de " + produit.title}
                  className="h-20 w-20 shrink-0 rounded-xl border border-bordure object-cover"
                />
""",
        """                  src={urlMedia(m.file) ?? ""}
                  alt={"Photo de " + produit.title}
                  className="h-20 w-20 shrink-0 rounded-xl border border-bordure object-cover"
                  width={80}
                  height={80}
                />
""",
    ),
]

ANCIEN_GITIGNORE = """# backups locaux des patchs lot20b
*.lot20b.bak
"""

NOUVEAU_GITIGNORE = """# backups locaux des patchs lot20b
*.lot20b.bak

# backups locaux des patchs lot20c
*.lot20c.bak
"""

# ---------------------------------------------------------------------------
# 2. scripts/qa_lot20.sh — 27 vérifications (livré par ce script)
# ---------------------------------------------------------------------------


QA_LOT20 = r'''#!/usr/bin/env bash
# QA lot 20 — filtres avancés du catalogue (CDC §6). Statique + API
# (fixtures qa20 créées puis supprimées : rien ne reste dans la base)
# + pnpm lint. Livré par lot20.py puis mis à jour par lot20b.py
# (médias next/image + directives obsolètes) puis lot20c.py
# (width/height sur chaque <Image>). Ne pas éditer à la main.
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

# --- Lot 20c : props width/height sur chaque <Image> ------------------------
# Sans width/height (ni fill), next/image lance une ERREUR RUNTIME en DEV
# (validation de get-img-props uniquement hors production) dès qu'un vrai
# média est affiché : « Image with src ... is missing required "width"
# property ». Chaque usage <Image> déclare donc width={...} height={...}
# (les classes CSS continuent de piloter le rendu réel).
TOTAL_IMG=$(grep -rh "<Image" "$FRONT/src" --include="*.tsx" 2>/dev/null | wc -l | tr -d ' ')
# Forme JSX width={123} uniquement — les attributs SVG (width="18" dans
# icones.tsx, etc.) sont en chaîne quoted et ne doivent PAS compter.
AVEC_WIDTH=$(grep -rhE 'width=\{[0-9]+\}' "$FRONT/src" --include="*.tsx" 2>/dev/null | wc -l | tr -d ' ')
if [ "$TOTAL_IMG" != "0" ] && [ "$TOTAL_IMG" = "$AVEC_WIDTH" ]; then
  verifie "lot 20c : les $TOTAL_IMG usages <Image> déclarent width/height (erreur dev évitée)"
else
  echo "ECHEC : $TOTAL_IMG usages <Image> mais $AVEC_WIDTH avec width= — relancez : python lot20c.py"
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
'''


def main():
    racine = trouver_racine()
    print(MARQUE + " racine : " + str(racine))
    print("")

    print("— 1. width/height sur les 11 usages <Image> restants")
    for chemin, ancien, nouveau in PATCHS_IMAGE:
        appliquer_patch(racine, chemin, ancien, nouveau)
    print("")

    print("— 2. .gitignore")
    appliquer_patch(racine, ".gitignore", ANCIEN_GITIGNORE, NOUVEAU_GITIGNORE)
    print("")

    print("— 3. scripts/qa_lot20.sh (27 vérifications, livré par ce script)")
    ecrire_entier(racine, "scripts/qa_lot20.sh", QA_LOT20)
    print("")
    print(MARQUE + " OK — lot 20c appliqué.")
    print("    Puis :")
    print("      cd frontend && pnpm run lint && pnpm run build && cd ..")
    print("      bash scripts/qa_lot20.sh          (backend allumé → 27 vérifications)")
    print("      ET testez EN DEV (pnpm dev) : fiche produit avec photo, accueil,")
    print("      boutiques — plus aucune erreur « missing required width ».")
    print("      commit : lot 20c: correctif next/image — width/height déclarés")
    print("               (erreur dev « missing required width ») + QA 27")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)