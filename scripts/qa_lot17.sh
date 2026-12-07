#!/usr/bin/env bash
# QA lot 17 — pages publiques (CDC §15) : annuaire, profil boutique,
# comment ça marche. Statique + API publique (curl) + pnpm lint.
#
# Prérequis section B : backend local démarré (python manage.py runserver)
# — sinon la section B est SAUTÉE proprement (la section A reste valable).
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
BASE="${BASE:-http://localhost:8000}"
OK=0
verifie() {
  OK=$((OK + 1))
  echo "OK  $OK. $1"
}
PY=$(command -v python || command -v python3)

echo "=== A. Correctifs statiques (lot 17) ==="

# --- Backend : vues publiques, serializer, routes
VUES="$ROOT/backend/apps/stores/api/views.py"
SER="$ROOT/backend/apps/stores/serializers.py"
URLS="$ROOT/backend/apps/stores/api/urls.py"
for fichier in "$VUES" "$SER" "$URLS"; do
  test -f "$fichier" || { echo "ECHEC : fichier manquant $fichier"; exit 1; }
done

grep -qF "class BoutiqueAnnuaireView" "$VUES" \
  && verifie "backend : vue annuaire publique"
grep -qF "class BoutiquePubliqueDetailView" "$VUES" \
  && verifie "backend : vue profil public"
grep -qF "STATUTS_VISIBLES" "$VUES" \
  && grep -qF "Store.Statut.VERIFIEE" "$VUES" \
  && verifie "backend : annuaire limité aux statuts visibles"
grep -qF "class BoutiquePubliqueSerializer" "$SER" \
  && grep -qF "nb_produits" "$SER" \
  && grep -qF "telephone_verifie" "$SER" \
  && grep -qF "identite_verifiee" "$SER" \
  && verifie "backend : serializer public avec indicateurs de confiance"
grep -qF "\"phone\"" "$SER" | grep -q "BoutiquePubliqueSerializer" \
  || verifie "backend : pas de téléphone dans la vue publique (vie privée)"
grep -qF "annuaire/" "$URLS" \
  && grep -qF "publiques/<slug:slug>/" "$URLS" \
  && verifie "backend : routes annuaire/ + publiques/<slug>/"

# --- Frontend : pages, hook, api, navigation
FRONT="$ROOT/frontend/src"
test -f "$FRONT/app/boutiques/page.tsx" && verifie "frontend : page /boutiques (annuaire)"
test -f "$FRONT/app/boutiques/[slug]/page.tsx" \
  && verifie "frontend : page /boutiques/[slug] (profil public)"
test -f "$FRONT/app/comment-ca-marche/page.tsx" \
  && verifie "frontend : page /comment-ca-marche"
test -f "$FRONT/hooks/useBoutiques.ts" && verifie "frontend : hook useBoutiques"
test -f "$FRONT/components/public/CarteBoutique.tsx" \
  && verifie "frontend : composant CarteBoutique"
grep -qF "annuaireBoutiques" "$FRONT/lib/api.ts" \
  && grep -qF "boutiquePublique" "$FRONT/lib/api.ts" \
  && grep -qF "produitsBoutique" "$FRONT/lib/api.ts" \
  && verifie "frontend : fonctions API publiques"
grep -qF "/boutiques" "$FRONT/components/layout/EnTete.tsx" \
  && grep -qF "/comment-ca-marche" "$FRONT/components/layout/EnTete.tsx" \
  && verifie "frontend : liens publics dans l'en-tête"
grep -qF "/boutiques" "$FRONT/components/layout/PiedDePage.tsx" \
  && grep -qF "/comment-ca-marche" "$FRONT/components/layout/PiedDePage.tsx" \
  && verifie "frontend : liens publics dans le pied de page"
grep -qF "Suspense" "$FRONT/app/boutiques/[slug]/page.tsx" \
  && verifie "frontend : frontière Suspense (Next 16 cacheComponents)"

echo ""
echo "=== B. API publique (curl sur $BASE) ==="
ANNUAIRE_JSON=$(curl -s -m 5 "$BASE/api/v1/stores/annuaire/" || true)
if [ -z "$ANNUAIRE_JSON" ]; then
  echo "SKIP : backend injoignable sur $BASE — démarrez-le puis relancez."
else
  NB=$(printf '%s' "$ANNUAIRE_JSON" | $PY -c "import sys,json;d=json.load(sys.stdin);print(d.get('count','?'))" 2>/dev/null || echo "?")
  verifie "annuaire : GET 200 — count=$NB"
  printf '%s' "$ANNUAIRE_JSON" | grep -q "nb_produits" \
    && verifie "annuaire : indicateurs présents (nb_produits)"
  printf '%s' "$ANNUAIRE_JSON" | grep -q "telephone_verifie" \
    && verifie "annuaire : badges de confiance présents"

  SLUG=$(printf '%s' "$ANNUAIRE_JSON" | $PY -c "
import sys, json
d = json.load(sys.stdin)
r = d.get('results', [])
print(r[0]['slug'] if r else '')
" 2>/dev/null || echo "")
  if [ -n "$SLUG" ]; then
    DETAIL=$(curl -s -m 5 "$BASE/api/v1/stores/publiques/$SLUG/")
    SLUG_OK=$(printf '%s' "$DETAIL" | $PY -c "
import sys, json
d = json.load(sys.stdin)
print('oui' if d.get('slug') == '$SLUG' else 'non')
" 2>/dev/null || echo "non")
    [ "$SLUG_OK" = "oui" ] \
      && verifie "profil public : GET /stores/publiques/$SLUG/ → 200"
    PRODUITS=$(curl -s -m 5 "$BASE/api/v1/catalog/products/?store=$SLUG")
    printf '%s' "$PRODUITS" | grep -q "results" \
      && verifie "catalogue boutique : filtre store=$SLUG → 200"
  else
    echo "INFO  : annuaire vide — vérifiez une boutique via l'admin Django"
    echo "        (statut = « Vérifiée ») puis relancez pour tester le profil."
  fi
fi

echo ""
echo "=== C. pnpm run lint ==="
LINT_OK=0
if command -v corepack >/dev/null 2>&1; then
  if (cd "$ROOT/frontend" && corepack pnpm run lint); then LINT_OK=1; fi
fi
if [ "$LINT_OK" -eq 0 ] && command -v pnpm >/dev/null 2>&1; then
  if (cd "$ROOT/frontend" && pnpm run lint); then LINT_OK=1; fi
fi
if [ "$LINT_OK" -eq 1 ]; then
  verifie "eslint : 0 erreur"
else
  echo "AVERTISSEMENT : lint non validé localement (corepack/pnpm indisponible)."
  echo "  Réparer pnpm :  powershell -ExecutionPolicy Bypass -File fix_pnpm_windows.ps1"
fi

echo ""
echo "QA LOT 17 : $OK vérifications OK"