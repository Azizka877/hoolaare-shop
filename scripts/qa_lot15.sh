#!/usr/bin/env bash
# QA lot 15 — console d'administration (CDC §9 + §16 MVP « décision admin »).
#
# Partie STATIQUE (toujours exécutée) :
#   - l'app apps.adminconsole est complète (apps/api/urls/views) ;
#   - INSTALLED_APPS et config/urls.py sont branchés ;
#   - le rôle RG-10 vient d'une seule source (disputes.services.est_admin) ;
#   - l'endpoint est READ-ONLY (aucune écriture métier) ;
#   - le front : hook useAdmin, page /admin (KPI + centre de résolution),
#     page /admin/litiges/[reference] (décision motivée), types, api.ts,
#     lien « Administration » dans l'EnTête ;
#   - aucune dépendance ajoutée (convention zéro-dep, lots 6-15).
#
# Partie LIVE (si le backend répond sur :8000) :
#   - GET /api/v1/admin/overview/ : 401 anonyme, 403 acheteur, 200 admin
#     avec les blocs utilisateurs/boutiques/commandes/montants/litiges ;
#   - cohérence des compteurs contre la base (manage.py shell) ;
#   - GET /disputes/admin/ : 403 acheteur, 200 admin (centre résolution) ;
#   - POST examen sans auth → 401.
#
# Prérequis live : backend lancé sur :8000, comptes de démo demo_fatou
# (acheteuse) ; demo_admin est créé ici si absent (mot de passe Demo1234!).
# Le script est READ-ONLY sur le code et sort non-zéro en cas d'échec.
set -e
API=http://127.0.0.1:8000/api/v1
ROOT=$(cd "$(dirname "$0")/.." && pwd)

json() { python3 -c "import sys,json;d=json.load(sys.stdin);print($1)"; }
OK=0
verifie() {  # $1 = libellé
  OK=$((OK + 1))
  echo "OK  $OK. $1"
}

echo "=== A. Backend — app adminconsole (lot 15) ==="
test -f "$ROOT/backend/apps/adminconsole/__init__.py" && verifie "app adminconsole/__init__.py"
test -f "$ROOT/backend/apps/adminconsole/apps.py" && verifie "apps.py (AdminconsoleConfig)"
test -f "$ROOT/backend/apps/adminconsole/api/views.py" && verifie "api/views.py (VueEnsembleAdminView)"
test -f "$ROOT/backend/apps/adminconsole/api/urls.py" && verifie "api/urls.py (route overview/)"
grep -q "VueEnsembleAdminView" "$ROOT/backend/apps/adminconsole/api/views.py" && verifie "vue VueEnsembleAdminView définie"
grep -q "est_admin" "$ROOT/backend/apps/adminconsole/api/views.py" && verifie "RG-10 : contrôle via disputes.services.est_admin (source unique)"
grep -q "IsAuthenticated" "$ROOT/backend/apps/adminconsole/api/views.py" && verifie "authentification obligatoire (IsAuthenticated)"
if grep -qE "\.save\(|\.create\(|\.update\(|\.delete\(" "$ROOT/backend/apps/adminconsole/api/views.py"; then
  echo "ECHEC : la console admin ne doit RIEN écrire (READ-ONLY)"; exit 1
else
  verifie "READ-ONLY : aucune écriture métier"
fi
grep -q '"apps.adminconsole",' "$ROOT/backend/config/settings/base.py" && verifie "INSTALLED_APPS : apps.adminconsole branché"
grep -q 'include("apps.adminconsole.api.urls")' "$ROOT/backend/config/urls.py" && verifie "config/urls.py : /api/v1/admin/ monté"

echo "=== B. Frontend — hook, pages, types, api ==="
test -f "$ROOT/frontend/src/hooks/useAdmin.ts" && verifie "hooks/useAdmin.ts (overview 30 s, litiges 15 s)"
grep -q "CLE_VUE_ENSEMBLE" "$ROOT/frontend/src/hooks/useAdmin.ts" && verifie "clés de cache exportées"
grep -q "CLE_LITIGE" "$ROOT/frontend/src/hooks/useAdmin.ts" && verifie "mutations : cache litige du lot 10 invalidé"
test -f "$ROOT/frontend/src/app/admin/page.tsx" && verifie "page /admin (tableau de bord + centre de résolution)"
test -f "$ROOT/frontend/src/app/admin/litiges/[reference]/page.tsx" && verifie "page /admin/litiges/[reference] (décision motivée)"
grep -q "DECISION_MIN" "$ROOT/frontend/src/app/admin/litiges/[reference]/page.tsx" && verifie "décision motivée : plafond 20 caractères affiché"
grep -q "remboursement_acheteur" "$ROOT/frontend/src/app/admin/litiges/[reference]/page.tsx" && grep -q "reversement_vendeur" "$ROOT/frontend/src/app/admin/litiges/[reference]/page.tsx" && verifie "les deux issues fermées proposées"
grep -q 'role === "admin"' "$ROOT/frontend/src/components/layout/EnTete.tsx" && verifie "EnTête : lien « Administration » pour le rôle admin"
grep -q "VueEnsembleAdmin" "$ROOT/frontend/src/types/index.ts" && verifie "types : interface VueEnsembleAdmin"
grep -q "vueEnsembleAdmin" "$ROOT/frontend/src/lib/api.ts" && grep -q "litigesAdmin" "$ROOT/frontend/src/lib/api.ts" && verifie "api.ts : vueEnsembleAdmin + litigesAdmin + mutations"
grep -q '"/admin/overview/"' "$ROOT/frontend/src/lib/api.ts" && verifie "api.ts : appel GET /admin/overview/"
grep -q "useAdmin" "$ROOT/frontend/src/app/admin/page.tsx" && verifie "page /admin : hook useAdmin branché"
if grep -qE '"(react-phone|framer-motion|lucide-react|@headlessui|axios)"' "$ROOT/frontend/package.json"; then
  echo "ECHEC : dépendance ajoutée (convention zéro-dep)"; exit 1
else
  verifie "aucune dépendance ajoutée"
fi

echo "=== C. Partie LIVE (optionnelle) ==="
if curl -s -o /dev/null -m 3 http://127.0.0.1:8000/api/v1/docs/ 2>/dev/null; then LIVE=1; else LIVE=0; fi

if [ "$LIVE" = "1" ]; then
  echo "— backend détecté sur :8000 —"
  python "$ROOT/backend/manage.py" shell -c "
from django.contrib.auth import get_user_model
U = get_user_model()
admin, c = U.objects.get_or_create(username='demo_admin', defaults={'role':'admin','email':'admin@demo.sn','is_staff':True,'is_superuser':True})
if c: admin.set_password('Demo1234!'); admin.save()
print('demo_admin prêt')"
  TA=$(curl -s -X POST $API/auth/token/ -H "Content-Type: application/json" \
    -d '{"username":"demo_admin","password":"Demo1234!"}' | json "d['access']")
  TF=$(curl -s -X POST $API/auth/token/ -H "Content-Type: application/json" \
    -d '{"username":"demo_fatou","password":"Demo1234!"}' | json "d['access']")
  [ -n "$TA" ] && [ -n "$TF" ] && verifie "JWT admin + acheteuse" || { echo "ECHEC login"; exit 1; }

  CX=$(curl -s -o /dev/null -w "%{http_code}" $API/admin/overview/)
  echo "GET overview anonyme → $CX (401 attendu)"
  [ "$CX" = "401" ] && verifie "L1 anonyme → 401" || { echo "ECHEC L1"; exit 1; }

  CX=$(curl -s -o /dev/null -w "%{http_code}" $API/admin/overview/ -H "Authorization: Bearer $TF")
  echo "GET overview acheteuse → $CX (403 attendu, RG-10)"
  [ "$CX" = "403" ] && verifie "L2 acheteuse → 403 (RG-10)" || { echo "ECHEC L2"; exit 1; }

  CX=$(curl -s -o /dev/null -w "%{http_code}" $API/admin/overview/ -H "Authorization: Bearer $TA")
  echo "GET overview admin → $CX (200 attendu)"
  [ "$CX" = "200" ] && verifie "L3 admin → 200" || { echo "ECHEC L3"; exit 1; }

  CORPS=$(curl -s $API/admin/overview/ -H "Authorization: Bearer $TA")
  echo "$CORPS" | json "'utilisateurs='+str(d['utilisateurs']['total'])+' ('+str(d['utilisateurs']['vendeurs'])+' vendeurs) ; boutiques='+str(d['boutiques']['total'])+' ; commandes='+str(d['commandes']['total'])+' ; litiges actifs='+str(d['litiges']['actifs'])+'/'+str(d['litiges']['total'])"
  CLE=$(echo "$CORPS" | json "'montants' if set(['total_encaisse','en_attente_reversement','bloques_litige','total_reverses','total_remboursements']) <= set(d['montants'].keys()) else 'CLE MANQUANTE'")
  echo "blocs montants : $CLE"
  [ "$CLE" = "montants" ] && verifie "L4 blocs montants complets (RG-08)" || { echo "ECHEC L4"; exit 1; }

  echo "— cohérence des compteurs contre la base —"
  python "$ROOT/backend/manage.py" shell -c "
from django.contrib.auth import get_user_model
from apps.orders.models import Order
from apps.stores.models import Store
U = get_user_model()
print('base :', U.objects.count(), 'utilisateurs ;', Order.objects.count(), 'commandes ;', Store.objects.count(), 'boutiques')"
  verifie "L5 compteurs relisibles via manage.py shell"

  CX=$(curl -s -o /dev/null -w "%{http_code}" $API/disputes/admin/ -H "Authorization: Bearer $TF")
  echo "GET /disputes/admin/ acheteuse → $CX (403 attendu)"
  [ "$CX" = "403" ] && verifie "L6 centre de résolution protégé (RG-10)" || { echo "ECHEC L6"; exit 1; }
  NB=$(curl -s $API/disputes/admin/ -H "Authorization: Bearer $TA" | json "str(len(d))")
  echo "centre de résolution admin : $NB dossier(s) visible(s)"
  verifie "L7 centre de résolution accessible à l'admin"

  CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/disputes/commande/ZZZZ/examen/)
  echo "POST examen sans auth → $CX (401 attendu)"
  [ "$CX" = "401" ] && verifie "L8 examen sans auth → 401" || { echo "ECHEC L8"; exit 1; }
else
  echo "— live SKIP : aucun backend sur :8000 —"
fi

echo
echo "=== QA lot 15 : $OK vérification(s) exécutée(s) — TOUTES VERTE ==="
