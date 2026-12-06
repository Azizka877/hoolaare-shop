#!/usr/bin/env bash
# QA lot 12 — chat acheteur ↔ vendeur (CDC §12 : « échanges internes »).
#
# Dérivation du destinataire côté serveur (C-2), confidentialité des
# conversations (C-4 : 404 générique pour un tiers), règles d'édition et
# de suppression (C-5), marquage « lu » au chargement (C-6), validation
# binaire des vocaux (extension + taille + signature du conteneur).
#
# Prérequis :
#   - backend lancé sur :8000 (python manage.py runserver) APRÈS
#     `python manage.py migrate` (l'app chat ajoute une table) ;
#   - `python` pointe vers l'interpréteur du venv backend ;
#   - comptes de démo créés ici si absents : demo_modou (vendeur),
#     demo_fatou (acheteuse), demo_tiers — mot de passe Demo1234!.
#
# Le script crée ses propres messages de test via l'API et sort non-zéro
# en cas d'échec d'une étape. Il est READ-ONLY sur le code.
set -e
API=http://127.0.0.1:8000/api/v1
ROOT=$(cd "$(dirname "$0")/.." && pwd)

json() { python3 -c "import sys,json;d=json.load(sys.stdin);print($1)"; }

echo "=== 0. Comptes et produit de démo (idempotent) ==="
INFO=$(python "$ROOT/backend/manage.py" shell -c "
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
boutique, c = Store.objects.get_or_create(seller=modou, defaults={'name':'Boutique demo', 'slug':'boutique-demo-chat'})
categorie, c = Category.objects.get_or_create(name='Test chat', defaults={'slug':'test-chat'})
produit = Product.objects.filter(store=boutique, title='Telephone demo chat', statut='publie').first()
if produit is None:
    produit = Product.objects.create(store=boutique, category=categorie, title='Telephone demo chat', price='120000', stock=10, statut='publie', description='Produit de demonstration pour le QA du chat.')
if produit.statut != 'publie':
    produit.statut = 'publie'; produit.is_available = True; produit.save()
print('PID=' + str(produit.id) + ' VENDEUR=' + str(modou.id) + ' FATOU=' + str(fatou.id) + ' TIERS=' + str(tiers.id))
" | tail -1)
PID=$(echo "$INFO" | sed -n 's/.*PID=\([0-9]*\).*/\1/p')
VENDEUR=$(echo "$INFO" | sed -n 's/.*VENDEUR=\([0-9]*\).*/\1/p')
FATOU=$(echo "$INFO" | sed -n 's/.*FATOU=\([0-9]*\).*/\1/p')
echo "produit #$PID — vendeur demo_modou #$VENDEUR, acheteuse demo_fatou #$FATOU"

echo "=== 1. Connexion JWT des trois rôles ==="
TF=$(curl -s -X POST $API/auth/token/ -H "Content-Type: application/json" \
  -d '{"username":"demo_fatou","password":"Demo1234!"}' | json "d['access']")
TM=$(curl -s -X POST $API/auth/token/ -H "Content-Type: application/json" \
  -d '{"username":"demo_modou","password":"Demo1234!"}' | json "d['access']")
TT=$(curl -s -X POST $API/auth/token/ -H "Content-Type: application/json" \
  -d '{"username":"demo_tiers","password":"Demo1234!"}' | json "d['access']")
[ -n "$TF" ] && [ -n "$TM" ] && [ -n "$TT" ] \
  && echo "JWT acheteuse + vendeur + tiers OK" || { echo "ECHEC login"; exit 1; }

echo "=== 2. Envoi texte : le destinataire est dérivé serveur (C-2) ==="
CODE=$(curl -s -o /tmp/qa12_r.json -w "%{http_code}" -X POST $API/chat/messages/ \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TF" \
  -d '{"produit":'"$PID"',"content":"Bonjour, ce telephone est-il encore disponible ? <script>x</script>"}')
echo "POST message → $CODE (201 attendu)"
[ "$CODE" = "201" ] || { echo "ECHEC envoi"; cat /tmp/qa12_r.json; exit 1; }
MID=$(json "d['id']" < /tmp/qa12_r.json)
RX=$(json "d['receiver']" < /tmp/qa12_r.json)
CONTENU=$(json "d['content']" < /tmp/qa12_r.json)
echo "message #$MID → receiver=$RX (vendeur $VENDEUR attendu) ; texte nettoyé : « $CONTENU »"
[ "$RX" = "$VENDEUR" ] || { echo "ECHEC : receiver non dérivé"; exit 1; }
case "$CONTENU" in *"<"*) echo "ECHEC : balise résiduelle (nettoyer_texte)"; exit 1;; *) echo "aucune balise résiduelle (anti-XSS stocké)";; esac

echo "=== 3. Lecture côté acheteuse : avec implicite puis avec explicite ==="
CODE=$(curl -s -o /tmp/qa12_l.json -w "%{http_code}" $API/chat/messages/?produit=$PID -H "Authorization: Bearer $TF")
echo "GET ?produit (sans avec) → $CODE (200 attendu)"
[ "$CODE" = "200" ] || exit 1
CODE=$(curl -s -o /dev/null -w "%{http_code}" "$API/chat/messages/?produit=$PID&avec=$VENDEUR" -H "Authorization: Bearer $TF")
echo "GET ?produit&avec=vendeur (deep-link /messages) → $CODE (200 attendu)"
[ "$CODE" = "200" ] || exit 1

echo "=== 4. Le vendeur ne se message pas lui-même ; message vide refusé ==="
CODE=$(curl -s -o /tmp/qa12_v.json -w "%{http_code}" -X POST $API/chat/messages/ \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TM" \
  -d '{"produit":'"$PID"',"content":"je me ecris"}')
echo "vendeur POST sur son produit → $CODE (400 attendu)"
[ "$CODE" = "400" ] || exit 1
CODE=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/chat/messages/ \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TF" -d '{"produit":'"$PID"',"content":"   "}')
echo "message vide (espaces) → $CODE (400 attendu)"
[ "$CODE" = "400" ] || exit 1

echo "=== 5. Edition : expéditeur seul, étranger 404 (C-4/C-5) ==="
CODE=$(curl -s -o /tmp/qa12_m.json -w "%{http_code}" -X PATCH $API/chat/messages/$MID/ \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TF" \
  -d '{"content":"Bonjour, ce telephone est-il encore disponible en neuf ?"}')
echo "PATCH par l'expéditrice → $CODE ; est_modifie=$(json "d['est_modifie']" < /tmp/qa12_m.json) (True attendu)"
[ "$CODE" = "200" ] && [ "$(json "d['est_modifie']" < /tmp/qa12_m.json)" = "True" ] || exit 1
CODE=$(curl -s -o /dev/null -w "%{http_code}" -X PATCH $API/chat/messages/$MID/ \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TM" -d '{"content":"je modifie"}')
echo "PATCH par le destinataire → $CODE (403 attendu)"
[ "$CODE" = "403" ] || exit 1
CODE=$(curl -s -o /dev/null -w "%{http_code}" -X PATCH $API/chat/messages/999999/ \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TF" -d '{"content":"rien"}')
echo "PATCH message inexistant → $CODE (404 attendu)"
[ "$CODE" = "404" ] || exit 1

echo "=== 6. Un tiers : peut démarrer SA conversation, jamais lire celle d'autrui ==="
CODE=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/chat/messages/ \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TT" \
  -d '{"produit":'"$PID"',"content":"Question du tiers, dans MA conversation."}')
echo "tiers POST (sa propre discussion) → $CODE (201 attendu)"
[ "$CODE" = "201" ] || exit 1
CODE=$(curl -s -o /dev/null -w "%{http_code}" "$API/chat/messages/?produit=$PID&avec=$FATOU" -H "Authorization: Bearer $TT")
echo "tiers GET la conversation de fatou → $CODE (404 attendu : rien ne fuit)"
[ "$CODE" = "404" ] || exit 1
CODE=$(curl -s -o /dev/null -w "%{http_code}" "$API/chat/messages/?produit=$PID" -H "Authorization: Bearer $TT")
echo "tiers GET sa propre discussion → $CODE (200 attendu)"
[ "$CODE" = "200" ] || exit 1
CODE=$(curl -s -o /dev/null -w "%{http_code}" "$API/chat/messages/?produit=$PID&avec=abc" -H "Authorization: Bearer $TF")
echo "GET ?avec=abc (forgé) → $CODE (404 attendu, pas de 500)"
[ "$CODE" = "404" ] || exit 1

echo "=== 7. Vocaux : signature binaire exigée, taille plafonnée ==="
python3 -c "open('/tmp/qa12_vocal.webm','wb').write(b'\x1a\x45\xdf\xa3' + b'\x00' * 2000)"
CODE=$(curl -s -o /tmp/qa12_v2.json -w "%{http_code}" -X POST $API/chat/messages/ \
  -H "Authorization: Bearer $TF" -F "produit=$PID" -F "duree=6" \
  -F "fichier_audio=@/tmp/qa12_vocal.webm;type=audio/webm")
echo "vocal webm valide → $CODE ; audio=$(json "'oui' if d['audio'] else 'non'" < /tmp/qa12_v2.json) (201 attendu)"
[ "$CODE" = "201" ] && [ "$(json "'oui' if d['audio'] else 'non'" < /tmp/qa12_v2.json)" = "oui" ] || exit 1
echo "contenu faux, extension mensongère" > /tmp/qa12_faux.webm
CODE=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/chat/messages/ \
  -H "Authorization: Bearer $TF" -F "produit=$PID" -F "fichier_audio=@/tmp/qa12_faux.webm;type=audio/webm")
echo "texte renommé .webm → $CODE (400 attendu : signature)"
[ "$CODE" = "400" ] || exit 1
echo "pièce interdite" > /tmp/qa12_vocal.txt
CODE=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/chat/messages/ \
  -H "Authorization: Bearer $TF" -F "produit=$PID" -F "fichier_audio=@/tmp/qa12_vocal.txt")
echo ".txt → $CODE (400 attendu : liste d'extensions)"
[ "$CODE" = "400" ] || exit 1
python3 -c "open('/tmp/qa12_gros.webm','wb').write(b'\x1a\x45\xdf\xa3' + b'\x00' * (6*1024*1024))"
CODE=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/chat/messages/ \
  -H "Authorization: Bearer $TF" -F "produit=$PID" -F "fichier_audio=@/tmp/qa12_gros.webm;type=audio/webm")
echo "6 Mo → $CODE (400 attendu : taille plafonnée)"
[ "$CODE" = "400" ] || exit 1

echo "=== 8. Conversations : compteur non-lus puis lecture (C-6) ==="
NONLUS=$(curl -s $API/chat/conversations/ -H "Authorization: Bearer $TM" | \
  json "sum(c['non_lus'] for c in d)")
NBC=$(curl -s $API/chat/conversations/ -H "Authorization: Bearer $TM" | json "len(d)")
echo "vendeur : $NBC conversation(s), $NONLUS message(s) non lus (≥1 attendu)"
[ "$NONLUS" -ge 1 ] || exit 1
CODE=$(curl -s -o /dev/null -w "%{http_code}" "$API/chat/messages/?produit=$PID&avec=$FATOU" -H "Authorization: Bearer $TM")
echo "vendeur GET le fil de fatou → $CODE (200 attendu)"
[ "$CODE" = "200" ] || exit 1
NL_FATOU=$(curl -s $API/chat/conversations/ -H "Authorization: Bearer $TM" | \
  json "next((c['non_lus'] for c in d if c['interlocuteur_nom']=='demo_fatou'), -1)")
echo "fil fatou après lecture → non_lus=$NL_FATOU (0 attendu)"
[ "$NL_FATOU" = "0" ] || exit 1

echo "=== 9. Suppression : expéditeur seul, idempotence d'absence ==="
CODE=$(curl -s -o /dev/null -w "%{http_code}" -X DELETE $API/chat/messages/$MID/ -H "Authorization: Bearer $TM")
echo "DELETE par le destinataire → $CODE (403 attendu)"
[ "$CODE" = "403" ] || exit 1
CODE=$(curl -s -o /dev/null -w "%{http_code}" -X DELETE $API/chat/messages/$MID/ -H "Authorization: Bearer $TF")
echo "DELETE par l'expéditrice → $CODE (204 attendu)"
[ "$CODE" = "204" ] || exit 1
CODE=$(curl -s -o /dev/null -w "%{http_code}" -X DELETE $API/chat/messages/$MID/ -H "Authorization: Bearer $TF")
echo "re-DELETE → $CODE (404 attendu)"
[ "$CODE" = "404" ] || exit 1

echo "=== 10. Le fil de l'acheteuse contient la conversation ==="
TROUVE=$(curl -s $API/chat/conversations/ -H "Authorization: Bearer $TF" | \
  json "any(c['produit_id']==$PID for c in d)")
echo "conversation produit #$PID côté acheteuse : $TROUVE (True attendu)"
[ "$TROUVE" = "True" ] || exit 1

echo
echo "=== QA lot 12 : 10 sections exécutées — vérifie que chaque ligne est conforme ==="
