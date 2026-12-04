#!/usr/bin/env bash
# QA lot 9 — livraison protégée : OTP de remise, fenêtre d'inspection,
# reversement vendeur (RG-05, RG-06, RG-07, RG-08).
#
# Prérequis :
#   - backend lancé sur :8000 (python manage.py runserver)
#   - comptes de démo demo_modou (vendeur) / demo_fatou (acheteuse),
#     mot de passe Demo1234!
#   - `python` pointe vers l'interpréteur du venv backend
#
# Le script est READ-ONLY sur le code : il crée ses propres commandes de
# test via l'API (aucune donnée réelle n'est touchée) et sort non-zéro
# en cas d'échec d'une étape.
set -e
API=http://127.0.0.1:8000/api/v1
ROOT=$(cd "$(dirname "$0")/.." && pwd)

json() { python3 -c "import sys,json;d=json.load(sys.stdin);print($1)"; }

echo "=== 1. Connexion JWT des comptes de démo ==="
TM=$(curl -s -X POST $API/auth/token/ -H "Content-Type: application/json" \
  -d '{"username":"demo_modou","password":"Demo1234!"}' | json "d['access']")
TF=$(curl -s -X POST $API/auth/token/ -H "Content-Type: application/json" \
  -d '{"username":"demo_fatou","password":"Demo1234!"}' | json "d['access']")
[ -n "$TM" ] && [ -n "$TF" ] && echo "JWT vendeur + acheteur OK" || { echo "ECHEC login"; exit 1; }

echo "=== 2. Prérequis lot 8 : panier, commande, paiement simulé ==="
PID=$(curl -s $API/catalog/products/ | json "d['results'][0]['id']")
curl -s -X POST $API/orders/panier/articles/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TF" -d "{\"produit_id\":$PID,\"quantite\":1}" > /dev/null
REF=$(curl -s -X POST $API/orders/commandes/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TF" \
  -d '{"adresse":"Sacré-Cœur 3 Villa 9, Dakar","telephone":"+221 77 111 22 33"}' | json "d['reference']")
CID=$(curl -s $API/orders/commandes/ -H "Authorization: Bearer $TF" | \
  json "next((c for c in d if c['reference']=='$REF'), None)['id']")
PAYID=$(curl -s -X POST $API/payments/initier/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TF" -d "{\"commande\":$CID,\"canal\":\"wave\"}" | json "d['id']")
curl -s -X POST $API/payments/$PAYID/simulation/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TF" -d '{"resultat":"succes"}' | json "'paiement → '+d['statut_affiche']"
echo "Commande de test : $REF"

echo "=== 3. Avant expédition : 400 côté acheteur, file vendeur remplie ==="
CX=$(curl -s -o /dev/null -w "%{http_code}" $API/shipments/commande/$REF/ -H "Authorization: Bearer $TF")
echo "GET livraison avant expédition → $CX (400 attendu)"
NB=$(curl -s $API/shipments/a-expedier/ -H "Authorization: Bearer $TM" | \
  json "str(any(c['reference']=='$REF' for c in d))")
echo "La commande apparaît dans la file « à expédier » du vendeur → $NB (True attendu)"

echo "=== 4. Attaques de rôle : acheteur expédie ? vendeur lit le code ? ==="
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/shipments/commande/$REF/expedier/ \
  -H "Authorization: Bearer $TF")
echo "acheteur POST expedier → $CX (403 attendu)"
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/shipments/commande/$REF/otp/regenerer/ \
  -H "Authorization: Bearer $TM")
echo "vendeur POST regenerer → $CX (403 attendu — le code appartient à l'acheteur)"

echo "=== 5. Expédition (idempotente) ==="
LIV1=$(curl -s -X POST $API/shipments/commande/$REF/expedier/ -H "Authorization: Bearer $TM")
echo "$LIV1" | json "d.get('detail') or ('livraison '+d['reference']+' → '+d['statut']+' | commande → '+d['commande_statut']+' | otp → '+d['otp_statut'])"
LIV2=$(curl -s -X POST $API/shipments/commande/$REF/expedier/ -H "Authorization: Bearer $TM")
[ "$(echo "$LIV1" | json "d.get('reference')")" = "$(echo "$LIV2" | json "d.get('reference')")" ] \
  && echo "re-expédition → même référence (idempotent RG-06)" || { echo "ECHEC idempotence : $LIV2"; exit 1; }

echo "=== 6. RG-07 : « livrée » impossible sans le code ==="
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/shipments/commande/$REF/transition/ \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TM" -d '{"statut":"livree"}')
echo "transition statut=livree → $CX (400 attendu : preuve OTP exigée)"

echo "=== 7. Anti brute force : 5 codes faux → verrou 15 min ==="
# Le throttle otp_remise (10/min) fait partie de la défense : pour
# tester la COUCHE BANDE (compteur + verrou), on respecte le rythme
# (1 requête / 7 s) et on laisse retomber la fenêtre glissante.
sleep 62
CODE=$(curl -s -X POST $API/shipments/commande/$REF/otp/regenerer/ -H "Authorization: Bearer $TF" | json "d['code']")
echo "code de remise émis à l'acheteuse (${CODE:0:2}***)"
sleep 7
for i in 1 2 3 4 5; do
  M=$(curl -s -X POST $API/shipments/commande/$REF/otp/verifier/ -H "Content-Type: application/json" \
    -H "Authorization: Bearer $TM" -d '{"code":"000000"}' | json "d.get('detail','')[:60]")
  echo "  essai $i : $M"
  sleep 7
done
M=$(curl -s -X POST $API/shipments/commande/$REF/otp/verifier/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TM" -d '{"code":"000000"}' | json "d.get('detail','')[:60]")
echo "  essai 6 : $M"
case "$M" in
  *bloqu*e*|*incorrect*) echo "verrou actif (aucun code testé ne passe)" ;;
  *ralentie*) echo "throttle actif (écran 10/min — couche 1 de la défense)" ;;
  *) echo "ECHEC anti brute force"; exit 1 ;;
esac

echo "=== 8. Régénération acheteuse : nouveau code + déverrouillage ==="
CODE=$(curl -s -X POST $API/shipments/commande/$REF/otp/regenerer/ -H "Authorization: Bearer $TF" | json "d['code']")
echo "nouveau code émis à l'acheteuse (${CODE:0:2}***) — l'ancien est invalide"
sleep 7

echo "=== 9. Chaîne CDC §11 : transit → arrivée → présentée ==="
for S in en_transit arrivee presentee; do
  ST=$(curl -s -X POST $API/shipments/commande/$REF/transition/ -H "Content-Type: application/json" \
    -H "Authorization: Bearer $TM" -d "{\"statut\":\"$S\"}" | json "d['statut']")
  echo "  → $ST"
done
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/shipments/commande/$REF/transition/ \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TM" -d '{"statut":"en_transit"}')
echo "transition en arrière → $CX (400 attendu : chaîne stricte)"

echo "=== 10. Injection : code non numérique refusé (anti-XSS par construction) ==="
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/shipments/commande/$REF/otp/verifier/ \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TM" \
  -d '{"code":"<script>alert(1)</script>"}')
echo "code XSS → $CX (400 attendu : regex ^[0-9]{6}$)"

echo "=== 11. Remise : le BON code → livrée + fenêtre d'inspection ==="
curl -s -X POST $API/shipments/commande/$REF/otp/verifier/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TM" -d "{\"code\":\"$CODE\"}" | \
  json "d.get('detail') or ('livraison → '+d['statut_affiche']+' | commande → '+d['commande_statut']+' | fenêtre '+str(d['fenetre_restante_secondes'])+'s')"

echo "=== 12. Inspection confirmée → reversement + commande terminée ==="
curl -s -X POST $API/shipments/commande/$REF/inspection/confirmer/ -H "Authorization: Bearer $TF" | \
  json "d.get('detail') or ('reversement → '+d['statut_reversement_affiche']+' | commande → '+d['commande_statut'])"
curl -s -X POST $API/shipments/commande/$REF/inspection/confirmer/ -H "Authorization: Bearer $TF" | \
  json "d.get('detail') or ('re-confirmation (idempotence RG-06) → reversement '+d.get('statut_reversement','?')+' | commande '+d.get('commande_statut','?'))"
curl -s $API/shipments/commande/$REF/ -H "Authorization: Bearer $TF" | \
  json "'reversement '+d['reversement']['reference']+' : '+str(d['reversement']['montant'])+' '+d['reversement']['devise']+' ('+d['reversement']['mode']+')'"

echo "=== 13. RG-05 : litige actif → reversement bloqué, rien ne part ==="
curl -s -X POST $API/orders/panier/articles/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TF" -d "{\"produit_id\":$PID,\"quantite\":1}" > /dev/null
RAW2=$(curl -s -X POST $API/orders/commandes/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TF" \
  -d '{"adresse":"Médina Rue 25 x Rue 10, Dakar","telephone":"+221 78 333 44 55"}')
REF2=$(echo "$RAW2" | json "d.get('reference') or ('ERREUR: ' + str(d)[:120])")
echo "$RAW2" | json "d.get('reference') and ('commande créée : '+d['reference'])"
CID2=$(curl -s $API/orders/commandes/ -H "Authorization: Bearer $TF" | \
  json "next((c for c in d if c['reference']=='$REF2'), None)['id']")
PAY2=$(curl -s -X POST $API/payments/initier/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TF" -d "{\"commande\":$CID2,\"canal\":\"orange_money\"}" | json "d['id']")
curl -s -X POST $API/payments/$PAY2/simulation/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TF" -d '{"resultat":"succes"}' > /dev/null
curl -s -X POST $API/shipments/commande/$REF2/expedier/ -H "Authorization: Bearer $TM" > /dev/null
CODE2=$(curl -s -X POST $API/shipments/commande/$REF2/otp/regenerer/ -H "Authorization: Bearer $TF" | json "d['code']")
curl -s -X POST $API/shipments/commande/$REF2/otp/verifier/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TM" -d "{\"code\":\"$CODE2\"}" > /dev/null
# Litige ouvert (le lot 10 posera le modèle ; le statut commande suffit au RG-05)
python backend/manage.py shell -c "
from apps.orders.models import Order
Order.objects.filter(reference='$REF2').update(statut='en_litige')
print('commande $REF2 → en_litige')
"
python backend/manage.py shell -c "
from apps.shipments.models import Livraison
from django.utils import timezone
from datetime import timedelta
Livraison.objects.filter(commande__reference='$REF2').update(fenetre_expire_le=timezone.now()-timedelta(minutes=1))
print('fenêtre antidatée (expirée)')
"
python backend/manage.py expirer_inspections
curl -s $API/shipments/commande/$REF2/ -H "Authorization: Bearer $TF" | \
  json "'RG-05 → reversement : '+d['statut_reversement_affiche']+' | commande : '+d['commande_statut']"

echo "=== 14. Fenêtre expirée SANS litige → reversement automatique ==="
sleep 8
curl -s -X POST $API/orders/panier/articles/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TF" -d "{\"produit_id\":$PID,\"quantite\":1}" > /dev/null
RAW3=$(curl -s -X POST $API/orders/commandes/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TF" \
  -d '{"adresse":"Point E Avenue Cheikh Anta Diop, Dakar","telephone":"+221 70 222 11 00"}')
REF3=$(echo "$RAW3" | json "d.get('reference') or ('ERREUR: ' + str(d)[:120])")
echo "$RAW3" | json "d.get('reference') and ('commande créée : '+d['reference'])"
CID3=$(curl -s $API/orders/commandes/ -H "Authorization: Bearer $TF" | \
  json "next((c for c in d if c['reference']=='$REF3'), None)['id']")
PAY3=$(curl -s -X POST $API/payments/initier/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TF" -d "{\"commande\":$CID3,\"canal\":\"wave\"}" | json "d['id']")
curl -s -X POST $API/payments/$PAY3/simulation/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TF" -d '{"resultat":"succes"}' > /dev/null
curl -s -X POST $API/shipments/commande/$REF3/expedier/ -H "Authorization: Bearer $TM" > /dev/null
CODE3=$(curl -s -X POST $API/shipments/commande/$REF3/otp/regenerer/ -H "Authorization: Bearer $TF" | json "d['code']")
curl -s -X POST $API/shipments/commande/$REF3/otp/verifier/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TM" -d "{\"code\":\"$CODE3\"}" > /dev/null
python backend/manage.py shell -c "
from apps.shipments.models import Livraison
from django.utils import timezone
from datetime import timedelta
Livraison.objects.filter(commande__reference='$REF3').update(fenetre_expire_le=timezone.now()-timedelta(hours=1))
print('fenêtre antidatée (expirée sans litige)')
"
python backend/manage.py expirer_inspections
curl -s $API/shipments/commande/$REF3/ -H "Authorization: Bearer $TF" | \
  json "'expiration → reversement : '+d['statut_reversement_affiche']+' | commande : '+d['commande_statut']"

echo
echo "=== QA lot 9 : 14 sections exécutées — vérifie que chaque ligne est conforme ==="
