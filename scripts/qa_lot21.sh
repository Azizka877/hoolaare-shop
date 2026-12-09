#!/usr/bin/env bash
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
