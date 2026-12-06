#!/usr/bin/env bash
# QA lot 13 — notifications du compte (cloche) + champ téléphone à indicatif.
#
# Vérifications STATIQUES (toujours exécutées) :
#   - l'app notifications est complète (models/services/api/urls/migration) ;
#   - le chat du lot 12 notifie le destinataire (branchement services) ;
#   - le front : hooks TanStack, cloche, ChampTelephone, types, api.ts ;
#   - EnTete : useState réparé, cloche montée bureau + mobile ;
#   - AUCUNE dépendance ajoutée (convention zéro-dep, lots 6-13).
#
# Partie LIVE (optionnelle) : si un backend répond sur :8000, elle teste
#   GET /notifications/ (401 anonyme, 200 connecté), la notification
#   créée par un message de chat (lot 12), PATCH lu, 404 pour un tiers,
#   et POST tout_marquer_lu. Comptes de démo créés si absents :
#   demo_modou (vendeur), demo_fatou (acheteuse), demo_tiers — Demo1234!.
#
# Usage : bash scripts/qa_lot13.sh   (depuis la racine ou n'importe où)
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"

PYTHON_BIN=$(command -v python || command -v python3)
PASS=0
TOTAL=0
verif() {
  TOTAL=$((TOTAL + 1))
  if eval "$2" >/dev/null 2>&1; then
    PASS=$((PASS + 1))
    echo "OK  $1"
  else
    echo "FAIL $1"
    exit 1
  fi
}

echo "=== A. Backend — app notifications (lot 13) ==="
verif "1. models.py : model Notification" "grep -q 'class Notification' backend/apps/notifications/models.py"
verif "2. models.py : champ type_notification + lu + cree_le" "grep -q 'type_notification' backend/apps/notifications/models.py && grep -q 'lu = models.BooleanField' backend/apps/notifications/models.py && grep -q 'cree_le' backend/apps/notifications/models.py"
verif "3. models.py : index (user, lu)" "grep -q 'fields=\[.user., .lu.\]' backend/apps/notifications/models.py"
verif "4. services.py : notifier (best effort) + tout_marquer_lu + plafond 50" "grep -q 'def notifier' backend/apps/notifications/services.py && grep -q 'def tout_marquer_lu' backend/apps/notifications/services.py && grep -q 'PLAFOND_LISTE = 50' backend/apps/notifications/services.py"
verif "5. services.py : 404 générique pour autrui (N-1)" "grep -q 'Introuvable ou non autorisée' backend/apps/notifications/services.py"
verif "6. api/views.py : les 3 vues" "grep -q 'NotificationListView' backend/apps/notifications/api/views.py && grep -q 'NotificationDetailView' backend/apps/notifications/api/views.py && grep -q 'ToutMarquerLuView' backend/apps/notifications/api/views.py"
verif "7. api/urls.py : routes liste/detail/tout_marquer_lu" "grep -q 'tout_marquer_lu/' backend/apps/notifications/api/urls.py && grep -q '<int:pk>/' backend/apps/notifications/api/urls.py"
verif "8. migration 0001 présente" "grep -q 'CreateModel' backend/apps/notifications/migrations/0001_initial.py"
verif "9. config/urls.py : include notifications" "grep -q 'apps.notifications.api.urls' backend/config/urls.py"

echo "=== B. Backend — branchement chat (lot 12 -> lot 13) ==="
verif "10. chat/services.py : _notifier_destinataire définie et appelée" "grep -q 'def _notifier_destinataire' backend/apps/chat/services.py && grep -q '_notifier_destinataire(message)$' backend/apps/chat/services.py"
verif "11. chat/services.py : lien deep-link ?chat=1&avec=" "grep -q 'chat=1&avec=' backend/apps/chat/services.py"

echo "=== C. Frontend — hooks, cloche, ChampTelephone ==="
verif "12. use-notifications.ts : polling 60 s + clé de cache" "grep -q 'refetchInterval: 60_000' frontend/src/hooks/use-notifications.ts && grep -q 'CLE_NOTIFICATIONS' frontend/src/hooks/use-notifications.ts"
verif "13. PopoverNotifications.tsx : badge, tout marquer lu, temps relatif" "grep -q 'Tout marquer lu' frontend/src/components/layout/PopoverNotifications.tsx && grep -q 'tempsRelatif' frontend/src/components/layout/PopoverNotifications.tsx && grep -q '9+' frontend/src/components/layout/PopoverNotifications.tsx"
verif "14. PopoverNotifications.tsx : sans bibliothèque externe" "! grep -q 'lucide' frontend/src/components/layout/PopoverNotifications.tsx && ! grep -q 'shadcn\|@/components/ui/' frontend/src/components/layout/PopoverNotifications.tsx"
verif "15. ChampTelephone.tsx : Sénégal en tête + E.164 + recherche pays" "grep -q '+221' frontend/src/components/auth/ChampTelephone.tsx && grep -q 'E.164' frontend/src/components/auth/ChampTelephone.tsx && grep -q 'Rechercher un pays' frontend/src/components/auth/ChampTelephone.tsx"
verif "16. ChampTelephone.tsx : sans react-phone-number-input (aucun import)" "! grep -qE 'from .(react-phone-number-input|libphonenumber-js)' frontend/src/components/auth/ChampTelephone.tsx"
verif "17. types : interface NotificationItem" "grep -q 'export interface NotificationItem' frontend/src/types/index.ts"
verif "18. lib/api.ts : listerNotifications + marquerNotificationLue + toutMarquerLu" "grep -q 'listerNotifications' frontend/src/lib/api.ts && grep -q 'marquerNotificationLue' frontend/src/lib/api.ts && grep -q 'export async function toutMarquerLu' frontend/src/lib/api.ts"

echo "=== D. Frontend — intégration EnTete + inscription ==="
verif "19. EnTete : useState réparé (crochet ouvert)" "grep -q 'const \[menuOuvert, setMenuOuvert\] = useState(false);' frontend/src/components/layout/EnTete.tsx"
verif "20. EnTete : plus de ligne cassée" "! grep -q 'const enuOuvert' frontend/src/components/layout/EnTete.tsx"
verif "21. EnTete : cloche montée bureau + mobile" "[ \$(grep -c '<PopoverNotifications' frontend/src/components/layout/EnTete.tsx) -ge 2 ]"
verif "22. inscription : ChampTelephone branché" "grep -q '<ChampTelephone' 'frontend/src/app/(auth)/inscription/page.tsx' && grep -q 'import ChampTelephone from' 'frontend/src/app/(auth)/inscription/page.tsx'"
verif "23. package.json : aucune dépendance ajoutée" "! grep -q 'react-phone-number-input\|lucide-react\|framer-motion\|zustand' frontend/package.json"

echo ""
echo "=== E. Partie LIVE (optionnelle) ==="
CODE=$(curl -s -o /dev/null -w "%{http_code}" --max-time 3 http://127.0.0.1:8000/api/v1/notifications/ 2>/dev/null || echo "000")
if [ "$CODE" = "000" ]; then
  echo "SKIP — backend absent sur :8000 (lancez : python backend/manage.py runserver)"
  LIVE=0
else
  LIVE=1
  API=http://127.0.0.1:8000/api/v1
  json() { python3 -c "import sys,json;d=json.load(sys.stdin);print($1)"; }

  echo "— comptes et produit de démo (idempotent) —"
  "$PYTHON_BIN" "$ROOT/backend/manage.py" shell -c "
from django.contrib.auth import get_user_model
from apps.catalog.models import Product, Category
from apps.stores.models import Store
U = get_user_model()
modou, c = U.objects.get_or_create(username='demo_modou', defaults={'role':'vendeur','email':'modou@demo.sn'})
if c: modou.set_password('Demo1234!'); modou.save()
fatou, c = U.objects.get_or_create(username='demo_fatou', defaults={'role':'acheteur','email':'fatou@demo.sn'})
if c: fatou.set_password('Demo1234!'); fatou.save()
tiers, c = U.objects.get_or_create(username='demo_tiers', defaults={'role':'acheteur','email':'tiers@demo.sn'})
if c: tiers.set_password('Demo1234!'); tiers.save()
boutique, c = Store.objects.get_or_create(seller=modou, defaults={'name':'Boutique demo', 'slug':'boutique-demo-notif'})
categorie, c = Category.objects.get_or_create(name='Test notif', defaults={'slug':'test-notif'})
produit = Product.objects.filter(store=boutique, title='Telephone demo notif').first()
if produit is None:
    produit = Product.objects.create(store=boutique, category=categorie, title='Telephone demo notif', price='120000', stock=10, statut='publie', description='Demo QA lot 13.')
print('PRODUIT_ID=' + str(produit.id))
" | tail -1
  PROD=$("$PYTHON_BIN" "$ROOT/backend/manage.py" shell -c "
from apps.catalog.models import Product
print(Product.objects.get(store__seller__username='demo_modou', title='Telephone demo notif').id)" | tail -1)

  echo "— L1. GET /notifications/ anonyme -> 401 —"
  CODE=$(curl -s -o /dev/null -w "%{http_code}" $API/notifications/)
  [ "$CODE" = "401" ] || { echo "FAIL L1 ($CODE)"; exit 1; }
  echo "OK  L1"
  PASS=$((PASS + 1)); TOTAL=$((TOTAL + 1))

  # Login avec attente anti-throttle (connexion : 8/min côté backend)
  token_de() {
    local user="$1" tente code corps
    for tente in 1 2 3 4; do
      corps=$(curl -s -X POST $API/auth/token/ -H "Content-Type: application/json" -d "{\"username\":\"$user\",\"password\":\"Demo1234!\"}")
      code=$(echo "$corps" | json "d.get('access','')")
      if [ -n "$code" ] && [ "$code" != "" ]; then
        echo "$code"; return 0
      fi
      sleep 12
    done
    echo "FAIL token $user" >&2; exit 1
  }
  TM=$(token_de demo_modou)
  TF=$(token_de demo_fatou)
  TT=$(token_de demo_tiers)

  echo "— L2. l'acheteuse écrit au vendeur (chat lot 12) —"
  CODE=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/chat/messages/ -H "Authorization: Bearer $TF" -H "Content-Type: application/json" -d "{\"produit\":$PROD,\"content\":\"QA lot 13 : notification\"}")
  [ "$CODE" = "201" ] || { echo "FAIL L2 ($CODE)"; exit 1; }
  echo "OK  L2"
  PASS=$((PASS + 1)); TOTAL=$((TOTAL + 1))

  echo "— L3. le vendeur reçoit la notification (titre + lien deep-link) —"
  NID=$(curl -s $API/notifications/ -H "Authorization: Bearer $TM" | json "next((n['id'] for n in d if n['lu'] is False), None)")
  URL=$(curl -s $API/notifications/ -H "Authorization: Bearer $TM" | json "next((n['url'] for n in d if n['id']==$NID), '')")
  [ -n "$NID" ] && [ "$NID" != "None" ] || { echo "FAIL L3 (aucune non-lue)"; exit 1; }
  case "$URL" in
    *"?chat=1&avec="*) echo "OK  L3 (url=$URL)" ;;
    *) echo "FAIL L3 (url=$URL)"; exit 1 ;;
  esac
  PASS=$((PASS + 1)); TOTAL=$((TOTAL + 1))

  echo "— L4. PATCH {lu: true} —"
  CODE=$(curl -s -o /dev/null -w "%{http_code}" -X PATCH $API/notifications/$NID/ -H "Authorization: Bearer $TM" -H "Content-Type: application/json" -d '{"lu":true}')
  [ "$CODE" = "200" ] || { echo "FAIL L4 ($CODE)"; exit 1; }
  echo "OK  L4"
  PASS=$((PASS + 1)); TOTAL=$((TOTAL + 1))

  echo "— L5. PATCH par un tiers -> 404 générique —"
  CODE=$(curl -s -o /dev/null -w "%{http_code}" -X PATCH $API/notifications/$NID/ -H "Authorization: Bearer $TT" -H "Content-Type: application/json" -d '{"lu":true}')
  [ "$CODE" = "404" ] || { echo "FAIL L5 ($CODE)"; exit 1; }
  echo "OK  L5"
  PASS=$((PASS + 1)); TOTAL=$((TOTAL + 1))

  echo "— L6. POST tout_marquer_lu —"
  NBLU=$(curl -s -X POST $API/notifications/tout_marquer_lu/ -H "Authorization: Bearer $TM" | json "d['marquees']")
  [ -n "$NBLU" ] || { echo "FAIL L6"; exit 1; }
  echo "OK  L6 (marquées : $NBLU)"
  PASS=$((PASS + 1)); TOTAL=$((TOTAL + 1))
fi

echo ""
echo "=== QA lot 13 : $PASS/$TOTAL vérifications exécutées — TOUTES VERTE ==="
echo "(statique 23 + live L1..L6 selon backend ; live SKIP si :8000 muet)"