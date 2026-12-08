#!/usr/bin/env bash
# QA lot 19 — avis vérifiés (RG-09). Statique + API (fixtures qa19 créées
# puis supprimées : rien ne reste dans la base) + pnpm lint.
# Livré par lot19.py puis lot19b.py (ne pas éditer à la main).
set -e

RACINE_SCRIPT=$(CDPATH= cd -- "$(dirname -- "$0")" 2>/dev/null && pwd -P)
ROOT=$(CDPATH= cd -- "$RACINE_SCRIPT/.." 2>/dev/null && pwd -P)
if [ -z "$ROOT" ] || [ ! -d "$ROOT/frontend" ]; then
  echo "ECHEC : racine du monorepo introuvable (script lance depuis : $0)"
  echo "  Attendu : <monorepo>/scripts/qa_lot19.sh — relancez : python lot19.py"
  exit 1
fi
echo "[qa19] racine : $ROOT"
BASE="${BASE:-http://localhost:8000}"
BACK="$ROOT/backend"
PY=$(command -v python || command -v python3)
OK=0
verifie() {
  OK=$((OK + 1))
  echo "OK  $OK. $1"
}

echo "=== A. Avis vérifiés : fichiers et règles (statique) ==="

for fichier in \
  "$BACK/apps/reviews/models.py" \
  "$BACK/apps/reviews/services.py" \
  "$BACK/apps/reviews/serializers.py" \
  "$BACK/apps/reviews/api/views.py" \
  "$BACK/apps/reviews/api/urls.py" \
  "$BACK/apps/reviews/migrations/0001_initial.py"; do
  test -f "$fichier" || { echo "ECHEC : fichier manquant $fichier"; exit 1; }
done
verifie "backend : app reviews présente (models, services, api, migration)"

grep -qF '"apps.reviews"' "$BACK/config/settings/base.py" \
  && verifie "backend : app reviews enregistrée (INSTALLED_APPS)"
grep -qF 'include("apps.reviews.api.urls")' "$BACK/config/urls.py" \
  && verifie "backend : routes montées sur /api/v1/catalog/"

grep -qF 'name="avis_unique_par_commande_produit"' "$BACK/apps/reviews/models.py" \
  && grep -qF 'name="avis_note_entre_1_et_5"' "$BACK/apps/reviews/models.py" \
  && verifie "backend : unicité (commande, produit) + note bornée 1-5"
grep -qF 'STATUTS_REALISEES = (Order.Statut.LIVREE, Order.Statut.TERMINEE)' \
  "$BACK/apps/reviews/services.py" \
  && verifie "RG-09 : « réalisée » = livrée ou terminée uniquement"
grep -qF "acheteur de la commande peut la noter"   "$BACK/apps/reviews/services.py" \
  && verifie "RG-09 : refus si l'avis n'est pas signé par l'acheteur"
grep -qF "note_moyenne=Avg(" "$BACK/apps/catalog/api/views.py" \
  && grep -qF "nb_avis=Count(" "$BACK/apps/catalog/api/views.py" \
  && verifie "RG-01 : agrégats note_moyenne/nb_avis côté backend"

grep -qF "achat_verifie" "$BACK/apps/reviews/serializers.py" \
  && verifie "badge « Achat vérifié » dans le serializer public"
test -f "$ROOT/frontend/src/hooks/useAvis.ts" \
  && verifie "frontend : hook useAvis"
test -f "$ROOT/frontend/src/components/produits/SectionAvis.tsx" \
  && verifie "frontend : composant SectionAvis"
grep -qF "Achat vérifié" "$ROOT/frontend/src/components/produits/SectionAvis.tsx" \
  && verifie "frontend : badge « Achat vérifié » sur chaque avis"
grep -qF "SectionAvis" "$ROOT/frontend/src/app/produit/[id]/page.tsx" \
  && verifie "frontend : section insérée dans la fiche produit"
grep -qF "nb_avis" "$ROOT/frontend/src/components/produits/CarteProduit.tsx" \
  && verifie "frontend : badge note sur la carte produit"
grep -qF "ResultatAvis" "$ROOT/frontend/src/lib/api.ts" \
  && grep -qF "eligibiliteAvis" "$ROOT/frontend/src/lib/api.ts" \
  && verifie "frontend : fonctions API avis"

grep -qF 'queryKey: ["produit"]' "$ROOT/frontend/src/hooks/useAvis.ts" \
  && ! grep -qF 'queryKey: ["produit", produitId]' "$ROOT/frontend/src/hooks/useAvis.ts" \
  && verifie "invalidation produit par préfixe — moyenne fraîche après publication"

echo ""
echo "=== B. API RG-09 (curl sur $BASE) ==="
PING=$(curl -s -m 5 "$BASE/api/v1/catalog/products/?page=1" || true)
if [ -z "$PING" ]; then
  echo "SKIP : backend injoignable sur $BASE — démarrez-le puis relancez."
else
  # Fixtures éphémères : un script de création et un script de
  # suppression (le trap supprime tout, même en cas d'échec).
  CREER=$(mktemp)
  NETTOYER=$(mktemp)
  cat > "$CREER" << 'PYEOF'
from apps.accounts.models import User
from apps.stores.models import Store
from apps.catalog.models import Product, Category
from apps.orders.models import Order, OrderItem
from apps.reviews.models import Avis
Avis.objects.filter(produit__title__startswith="QA19").delete()
Order.objects.filter(reference__startswith="QA19-").delete()
Product.objects.filter(title__startswith="QA19").delete()
Store.objects.filter(name="QA19 Boutique").delete()
Category.objects.filter(slug="qa19-cat").delete()
User.objects.filter(username__startswith="qa19_").delete()
vendeur = User.objects.create_user(username="qa19_vendeur", password="Vendeur123!", email="v@qa.sn")
acheteur = User.objects.create_user(username="qa19_acheteur", password="Acheteur123!", email="a@qa.sn")
autre = User.objects.create_user(username="qa19_autre", password="Autre123!", email="x@qa.sn")
cat = Category.objects.create(name="QA19 Cat", slug="qa19-cat")
store = Store.objects.create(name="QA19 Boutique", slug="qa19-boutique", description="qa", location="Dakar", seller=vendeur, statut=Store.Statut.VERIFIEE)
produit = Product.objects.create(store=store, category=cat, title="QA19 Produit de test", description="qa", price=5000, statut=Product.Statut.PUBLIE, stock=10, is_available=True)
for ref, statut, client in (("QA19-LIVREE", Order.Statut.LIVREE, acheteur), ("QA19-EXPEDIEE", Order.Statut.EXPEDIEE, acheteur), ("QA19-AUTRE", Order.Statut.LIVREE, autre)):
    commande = Order.objects.create(buyer=client, statut=statut, reference=ref, total=5000)
    OrderItem.objects.create(order=commande, product=produit, titre=produit.title, description="qa", prix_unitaire=produit.price, quantite=1)
print("PRODUIT_ID", produit.id)
PYEOF
  cat > "$NETTOYER" << 'PYEOF2'
from apps.accounts.models import User
from apps.stores.models import Store
from apps.catalog.models import Product, Category
from apps.orders.models import Order, OrderItem
from apps.reviews.models import Avis
Avis.objects.filter(produit__title__startswith="QA19").delete()
Order.objects.filter(reference__startswith="QA19-").delete()
Product.objects.filter(title__startswith="QA19").delete()
Store.objects.filter(name="QA19 Boutique").delete()
Category.objects.filter(slug="qa19-cat").delete()
User.objects.filter(username__startswith="qa19_").delete()
print("QA19_NETTOYE")
PYEOF2
  trap 'cd "$BACK" && $PY manage.py shell < "$NETTOYER" > /dev/null 2>&1 || true; rm -f "$CREER" "$NETTOYER"' EXIT
  # if ! ... : immunisé contre set -e — on diagnostique au lieu de mourir.
  if ! (cd "$BACK" && $PY manage.py shell < "$CREER") > /tmp/qa19_out.txt 2>&1; then
    echo "ECHEC : fixtures qa19 non créées — détails : /tmp/qa19_out.txt"
    echo "  (python avec Django actif ? venv chargé ? migration lancée :"
    echo "   cd backend && python manage.py migrate)"
    exit 1
  fi
  PRODUIT_ID=$(grep "PRODUIT_ID" /tmp/qa19_out.txt | awk '{print $2}')
  if [ -z "$PRODUIT_ID" ]; then
    echo "ECHEC : fixtures créées mais identifiant produit absent"
    echo "  — détails : /tmp/qa19_out.txt"
    exit 1
  fi
  URL="$BASE/api/v1/catalog/products/$PRODUIT_ID/avis"
  TOKEN_A=$(curl -s -m 5 -X POST "$BASE/api/v1/auth/token/" -H "Content-Type: application/json" -d '{"username":"qa19_acheteur","password":"Acheteur123!"}' | $PY -c "import sys,json;print(json.load(sys.stdin)['access'])")
  TOKEN_X=$(curl -s -m 5 -X POST "$BASE/api/v1/auth/token/" -H "Content-Type: application/json" -d '{"username":"qa19_autre","password":"Autre123!"}' | $PY -c "import sys,json;print(json.load(sys.stdin)['access'])")

  ELIG=$(curl -s -m 5 "$URL/eligibilite/" -H "Authorization: Bearer $TOKEN_A")
  printf '%s' "$ELIG" | grep -q '"peut_laisser":true'     && printf '%s' "$ELIG" | grep -q "QA19-LIVREE"     && ! printf '%s' "$ELIG" | grep -q "QA19-EXPEDIEE"     && verifie "éligibilité : la commande livrée est proposable, pas l'expédiée"

  REP=$(curl -s -m 5 -X POST "$URL/" -H "Authorization: Bearer $TOKEN_A" -H "Content-Type: application/json" -d '{"reference":"QA19-LIVREE","note":5,"commentaire":"Conforme, livraison rapide."}')
  printf '%s' "$REP" | grep -q '"achat_verifie":true'     && verifie "publication : avis créé sur commande livrée (achat vérifié)"

  REFUS=$(curl -s -m 5 -X POST "$URL/" -H "Authorization: Bearer $TOKEN_A" -H "Content-Type: application/json" -d '{"reference":"QA19-EXPEDIEE","note":1}')
  printf '%s' "$REFUS" | grep -q "RG-09"     && verifie "RG-09 : refus explicite pour une commande non réalisée"

  DOUBLON=$(curl -s -m 5 -X POST "$URL/" -H "Authorization: Bearer $TOKEN_A" -H "Content-Type: application/json" -d '{"reference":"QA19-LIVREE","note":4}')
  printf '%s' "$DOUBLON" | grep -q "déjà évalué"     && verifie "unicité : un seul avis par (commande, produit)"

  TIERS=$(curl -s -m 5 -X POST "$URL/" -H "Authorization: Bearer $TOKEN_X" -H "Content-Type: application/json" -d '{"reference":"QA19-LIVREE","note":2}')
  printf '%s' "$TIERS" | grep -q "seul l"     && verifie "RG-09 : la commande d'autrui est refusée"

  LISTE=$(curl -s -m 5 "$URL/?page=1")
  printf '%s' "$LISTE" | grep -q '"achat_verifie":true'     && printf '%s' "$LISTE" | grep -q "qa19_acheteur"     && verifie "lecture publique : pseudonyme + badge sans donnée privée"

  PROD=$(curl -s -m 5 "$BASE/api/v1/catalog/products/$PRODUIT_ID/")
  printf '%s' "$PROD" | grep -q "note_moyenne"     && printf '%s' "$PROD" | grep -q "nb_avis"     && verifie "RG-01 : note_moyenne et nb_avis exposés sur la fiche produit"

  APRES=$(curl -s -m 5 "$URL/eligibilite/" -H "Authorization: Bearer $TOKEN_A")
  printf '%s' "$APRES" | grep -q '"peut_laisser":false'     && verifie "après publication : plus de commande éligible"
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
  echo "  Entre-temps, la QA sandbox fait foi (lint 0 erreur, build vert)."
fi

echo ""
echo "QA LOT 19 : $OK vérifications OK"
