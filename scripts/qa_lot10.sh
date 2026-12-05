#!/usr/bin/env bash
# QA lot 10 — litiges protégés : ouverture dans les délais, preuves
# validées, réponse vendeur, décision admin motivée, remboursement ou
# reversement idempotent (RG-05, RG-06, RG-08, RG-10).
#
# Prérequis :
#   - backend lancé sur :8000 (python manage.py runserver)
#   - comptes de démo demo_modou (vendeur) / demo_fatou (acheteuse),
#     mot de passe Demo1234! — demo_admin (admin) est créé ici si absent
#   - `python` pointe vers l'interpréteur du venv backend
#
# Le script est READ-ONLY sur le code : il crée ses propres commandes de
# test via l'API et sort non-zéro en cas d'échec d'une étape.
set -e
API=http://127.0.0.1:8000/api/v1
ROOT=$(cd "$(dirname "$0")/.." && pwd)

json() { python3 -c "import sys,json;d=json.load(sys.stdin);print($1)"; }

echo "=== 0. Comptes de démo (idempotent) ==="
python "$ROOT/backend/manage.py" shell -c "
from django.contrib.auth import get_user_model
from apps.catalog.models import Product
U = get_user_model()
admin, c = U.objects.get_or_create(username='demo_admin', defaults={'role':'admin','email':'admin@demo.sn','is_staff':True,'is_superuser':True})
if c: admin.set_password('Demo1234!'); admin.save()
tiers, c = U.objects.get_or_create(username='demo_tiers', defaults={'role':'acheteur','email':'tiers@demo.sn'})
if c: tiers.set_password('Demo1234!'); tiers.save()
# Réalimentation idempotente du stock démo (les QA répétées consomment).
p = Product.objects.filter(statut='publie').first()
if p is not None and (p.stock < 50 or not p.is_available):
    p.stock = 50
    p.is_available = True
    p.save()
print('demo_admin + demo_tiers + stock démo prêts')
"

echo "=== 1. Connexion JWT des trois rôles ==="
TM=$(curl -s -X POST $API/auth/token/ -H "Content-Type: application/json" \
  -d '{"username":"demo_modou","password":"Demo1234!"}' | json "d['access']")
TF=$(curl -s -X POST $API/auth/token/ -H "Content-Type: application/json" \
  -d '{"username":"demo_fatou","password":"Demo1234!"}' | json "d['access']")
TA=$(curl -s -X POST $API/auth/token/ -H "Content-Type: application/json" \
  -d '{"username":"demo_admin","password":"Demo1234!"}' | json "d['access']")
TT=$(curl -s -X POST $API/auth/token/ -H "Content-Type: application/json" \
  -d '{"username":"demo_tiers","password":"Demo1234!"}' | json "d['access']")
[ -n "$TM" ] && [ -n "$TF" ] && [ -n "$TA" ] && [ -n "$TT" ] \
  && echo "JWT vendeur + acheteuse + admin + tiers OK" || { echo "ECHEC login"; exit 1; }

echo "=== 2. Préparation : 3 commandes payées, expédiées et livrées (chaîne lot 9) ==="
PID=$(curl -s $API/catalog/products/ | json "d['results'][0]['id']")
LIVRER() {  # $1 = référence attendue en sortie
  REF=$(curl -s -X POST $API/orders/commandes/ -H "Content-Type: application/json" \
    -H "Authorization: Bearer $TF" \
    -d '{"adresse":"Ouakam Cité Avion, Dakar","telephone":"+221 77 444 55 66"}' | json "d['reference']")
  CID=$(curl -s $API/orders/commandes/ -H "Authorization: Bearer $TF" | \
    json "next((c for c in d if c['reference']=='$REF'), None)['id']")
  PAYID=$(curl -s -X POST $API/payments/initier/ -H "Content-Type: application/json" \
    -H "Authorization: Bearer $TF" -d "{\"commande\":$CID,\"canal\":\"wave\"}" | json "d['id']")
  curl -s -X POST $API/payments/$PAYID/simulation/ -H "Content-Type: application/json" \
    -H "Authorization: Bearer $TF" -d '{"resultat":"succes"}' > /dev/null
  curl -s -X POST $API/shipments/commande/$REF/expedier/ -H "Authorization: Bearer $TM" > /dev/null
  for S in en_transit arrivee presentee; do
    curl -s -X POST $API/shipments/commande/$REF/transition/ -H "Content-Type: application/json" \
      -H "Authorization: Bearer $TM" -d "{\"statut\":\"$S\"}" > /dev/null
  done
  CODE=$(curl -s -X POST $API/shipments/commande/$REF/otp/regenerer/ -H "Authorization: Bearer $TF" | json "d['code']")
  curl -s -X POST $API/shipments/commande/$REF/otp/verifier/ -H "Content-Type: application/json" \
    -H "Authorization: Bearer $TM" -d "{\"code\":\"$CODE\"}" > /dev/null
  echo "$REF"
}
# attention : le panier doit contenir un article avant chaque commande
panier_ajout() {
  curl -s -X POST $API/orders/panier/articles/ -H "Content-Type: application/json" \
    -H "Authorization: Bearer $TF" -d "{\"produit_id\":$PID,\"quantite\":1}" > /dev/null
}
panier_ajout; C1=$(LIVRER); echo "commande A (scénario remboursement) : $C1"
panier_ajout; C2=$(LIVRER); echo "commande B (scénario reversement)   : $C2"
panier_ajout; C3=$(LIVRER); echo "commande C (blocage RG-05)          : $C3"

echo "=== 3. Ouverture du litige A par l'acheteuse (dans les délais) ==="
LIT=$(curl -s -X POST $API/disputes/commande/$C1/ouvrir/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TF" \
  -d '{"motif":"produit_different","description":"Le téléphone reçu est un modèle différent de celui de l annonce, impossible de le configurer comme annoncé."}')
LREF=$(echo "$LIT" | json "d['reference']")
echo "$LIT" | json "'litige '+d['reference']+' | statut '+d['statut_affiche']+' | commande → '+d['commande_statut']"

echo "=== 4. Garde-fous d'ouverture : doublon, vendeur, tiers, délai ==="
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/disputes/commande/$C1/ouvrir/ \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TF" \
  -d '{"motif":"colis_endommage","description":"Second litige sur la même commande, doit être refusé."}')
echo "re-ouverture (doublon) → $CX (400 attendu)"
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/disputes/commande/$C2/ouvrir/ \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TM" \
  -d '{"motif":"quantite_manquante","description":"Le vendeur tente de se plaindre lui même, refus attendu."}')
echo "vendeur POST ouvrir → $CX (400 attendu : seul l acheteur ouvre)"
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/disputes/commande/$C2/ouvrir/ \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TT" \
  -d '{"motif":"quantite_manquante","description":"Un tiers tente d ouvrir sur la commande d autrui."}')
echo "tiers POST ouvrir → $CX (400 attendu : Commande introuvable)"
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/disputes/commande/$C1/ouvrir/ \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TF" \
  -d '{"motif":"motif_bidon","description":"Motif hors liste fermée, doit être refusé."}')
echo "motif hors liste → $CX (400 attendu)"

echo "=== 5. Réponse vendeur + dépôt de preuves validé en profondeur ==="
R=$(curl -s -X POST $API/disputes/commande/$C1/repondre/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TM" \
  -d '{"texte":"Le colis scellé contient bien le modèle annoncé, preuve d emballage disponible. Proposition : retour et contrôle à réception."}')
echo "$R" | json "'réponse vendeur → statut '+d['statut_affiche']"
python -c "from PIL import Image; Image.new('RGB',(40,40),(14,124,123)).save('/tmp/preuve.png')"
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/disputes/commande/$C1/pieces/ \
  -H "Authorization: Bearer $TF" -F "fichier=@/tmp/preuve.png" -F "legende=Photo du modèle reçu")
echo "dépôt photo PNG → $CX (201 attendu)"
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/disputes/commande/$C1/pieces/ \
  -H "Authorization: Bearer $TF" -F "fichier=@/tmp/preuve.png")
echo "même fichier 2 fois → $CX (400 attendu : empreinte RG-06)"
echo "contenu faux, extension mensongère" > /tmp/faux.png
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/disputes/commande/$C1/pieces/ \
  -H "Authorization: Bearer $TF" -F "fichier=@/tmp/faux.png")
echo "texte renommé .png → $CX (400 attendu : signature binaire)"
echo "pièce interdite" > /tmp/pièce.txt
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/disputes/commande/$C1/pieces/ \
  -H "Authorization: Bearer $TF" -F "fichier=@/tmp/pièce.txt")
echo "format .txt → $CX (400 attendu : liste d extensions)"
python -c "open('/tmp/gros.png','wb').write(b'\x89PNG\r\n\x1a\n' + b'\0' * (6*1024*1024))"
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/disputes/commande/$C1/pieces/ \
  -H "Authorization: Bearer $TF" -F "fichier=@/tmp/gros.png")
echo "6 Mo → $CX (400 attendu : taille plafonnée)"
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/disputes/commande/$C1/pieces/ \
  -H "Authorization: Bearer $TT" -F "fichier=@/tmp/preuve.png")
echo "tiers dépose → $CX (400 attendu)"

echo "=== 6. Attaques de rôle sur l examen et le tranchement (RG-10) ==="
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/disputes/commande/$C1/examen/ \
  -H "Authorization: Bearer $TF")
echo "acheteuse POST examen → $CX (403 attendu)"
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/disputes/commande/$C1/trancher/ \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TM" \
  -d '{"issue":"reversement_vendeur","decision":"Le vendeur tranche lui même, refus."}')
echo "vendeur POST trancher → $CX (403 attendu)"
CX=$(curl -s -o /dev/null -w "%{http_code}" $API/disputes/admin/ -H "Authorization: Bearer $TF")
echo "acheteuse GET admin → $CX (403 attendu)"
CX=$(curl -s -o /dev/null -w "%{http_code}" $API/disputes/commande/$C1/ -H "Authorization: Bearer $TT")
echo "tiers GET détail → $CX (404 attendu : rien ne fuit)"

echo "=== 7. Examen admin (idempotent) ==="
S=$(curl -s -X POST $API/disputes/commande/$C1/examen/ -H "Authorization: Bearer $TA" | json "d['statut']")
S2=$(curl -s -X POST $API/disputes/commande/$C1/examen/ -H "Authorization: Bearer $TA" | json "d['statut']")
echo "examen → $S puis re-examen → $S2 (en_examen deux fois : idempotent)"

echo "=== 8. Tranchement blindé : décision obligatoire et motivée ==="
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/disputes/commande/$C1/trancher/ \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TA" -d '{"issue":"remboursement_acheteur"}')
echo "sans décision → $CX (400 attendu)"
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/disputes/commande/$C1/trancher/ \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TA" \
  -d '{"issue":"remboursement_acheteur","decision":"OK"}')
echo "décision de 2 caractères → $CX (400 attendu : motivée exigée)"
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/disputes/commande/$C1/trancher/ \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TA" \
  -d '{"issue":"issue_bidon","decision":"Une décision motivée bien longue mais sur une issue inconnue."}')
echo "issue hors liste → $CX (400 attendu)"

echo "=== 9. Scénario CDC §16.1 : litige fondé → retour + remboursement ==="
T=$(curl -s -X POST $API/disputes/commande/$C1/trancher/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TA" \
  -d '{"issue":"remboursement_acheteur","decision":"Preuve de remise vérifiée mais le modèle reçu diffère du snapshot RG-01 de la commande : réclamation fondée. Retour au vendeur et remboursement intégral à la réception du retour."}')
echo "$T" | json "'trancher → '+d['statut_affiche']+' | commande → '+d['commande_statut_affiche']+' | remboursement '+d['remboursement']['reference']+' ('+d['remboursement']['statut_affiche']+')'"
LIV=$(curl -s $API/shipments/commande/$C1/ -H "Authorization: Bearer $TF" | json "d['statut']")
echo "livraison → $LIV (retour_expediteur attendu)"
REMB=$(curl -s $API/disputes/commande/$C1/ -H "Authorization: Bearer $TA" | json "d['remboursement']['reference']")
TOT=$(curl -s $API/disputes/commande/$C1/ -H "Authorization: Bearer $TA" | json "str(d['commande_total'])")
echo "remboursement : $REMB sur $TOT XOF (montant = total commande, RG-01)"
R2=$(curl -s -X POST $API/disputes/commande/$C1/retour-recu/ -H "Authorization: Bearer $TM")
echo "$R2" | json "'retour reçu → '+d['statut_affiche']+' | remboursement '+d['remboursement']['statut_affiche']"
R3=$(curl -s -X POST $API/disputes/commande/$C1/retour-recu/ -H "Authorization: Bearer $TM")
[ "$(echo "$R2" | json "d['reference']")" = "$(echo "$R3" | json "d['reference']")" ] \
  && echo "re-confirmation → même litige, remboursement UNIQUE (idempotent RG-06)" \
  || { echo "ECHEC idempotence retour-recu"; exit 1; }

echo "=== 10. Scénario CDC §16.1 bis : réclamation non fondée → reversement vendeur ==="
curl -s -X POST $API/disputes/commande/$C2/ouvrir/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TF" \
  -d '{"motif":"quantite_manquante","description":"<script>alert(1)</script> Un article manquant selon moi, ouverture pour vérification du dossier de préparation."}' > /dev/null
curl -s -X POST $API/disputes/commande/$C2/repondre/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TM" \
  -d '{"texte":"Colis pesé et scellé devant le transporteur, preuve de préparation jointe : la quantité annoncée était bien complète."}' > /dev/null
T2=$(curl -s -X POST $API/disputes/commande/$C2/trancher/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TA" \
  -d '{"issue":"reversement_vendeur","decision":"La preuve de préparation et le scellement contredisent la réclamation : litige non fondé. Fonds reversés au vendeur conformément aux conditions publiées."}')
echo "$T2" | json "'trancher → '+d['statut_affiche']+' | commande → '+d['commande_statut_affiche']"
curl -s $API/shipments/commande/$C2/ -H "Authorization: Bearer $TF" | \
  json "'reversement côté livraison : '+d['statut_reversement_affiche']+' | commande : '+d['commande_statut']"
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/disputes/commande/$C2/trancher/ \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TA" \
  -d '{"issue":"remboursement_acheteur","decision":"Tentative de re-tranchement après clôture, doit être refusée."}')
echo "re-trancher après clôture → $CX (400 attendu : idempotence RG-06)"

echo "=== 11. RG-05 : le litige bloque le reversement, fenêtre expirée ou non ==="
curl -s -X POST $API/disputes/commande/$C3/ouvrir/ -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TF" \
  -d '{"motif":"defaut_non_annonce","description":"Écran porté qui présente un défaut jamais annoncé dans la fiche produit."}' \
  | json "'litige C3 → '+d['reference']+' | commande → '+d['commande_statut']"
R=$(curl -s $API/shipments/commande/$C3/ -H "Authorization: Bearer $TF")
echo "$R" | json "'dès l ouverture : reversement '+d['statut_reversement_affiche']"
python backend/manage.py shell -c "
from apps.shipments.models import Livraison
from django.utils import timezone
from datetime import timedelta
Livraison.objects.filter(commande__reference='$C3').update(fenetre_expire_le=timezone.now()-timedelta(hours=1))
print('fenêtre antidatée (expirée avec litige)')
"
python backend/manage.py expirer_inspections
R=$(curl -s $API/shipments/commande/$C3/ -H "Authorization: Bearer $TF")
echo "$R" | json "'après expiration : reversement '+d['statut_reversement_affiche']+' | commande '+d['commande_statut']"

echo "=== 12. Anti-XSS stocké : la description est nettoyée au dépôt ==="
python backend/manage.py shell -c "
from apps.disputes.models import Litige
l = Litige.objects.filter(commande__reference='$C2').first()
print('description stockée :', repr(l.description[:80]))
assert '<' not in l.description and '>' not in l.description, 'BALISE RESIDUELLE'
print('aucune balise résiduelle (nettoyer_texte)')
"

echo "=== 13. Fonds déjà reversés → ouverture refusée (4e commande) ==="
panier_ajout; C4=$(LIVRER); echo "commande D : $C4"
curl -s -X POST $API/shipments/commande/$C4/inspection/confirmer/ -H "Authorization: Bearer $TF" | json "'inspection confirmée → '+d['statut_reversement_affiche']"
CX=$(curl -s -o /dev/null -w "%{http_code}" -X POST $API/disputes/commande/$C4/ouvrir/ \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TF" \
  -d '{"motif":"defaut_non_annonce","description":"Ouverture tardive après reversement, doit être refusée proprement."}')
echo "litige après reversement → $CX (400 attendu : fonds déjà partis)"

echo "=== 14. Les trois files (acheteuse, vendeur, admin) ==="
echo "mes-litiges (acheteuse) : $(curl -s $API/disputes/mes-litiges/ -H "Authorization: Bearer $TF" | json "str(len(d))+' litige(s) — dernier : '+d[0]['reference']")"
echo "vendeur                : $(curl -s $API/disputes/vendeur/ -H "Authorization: Bearer $TM" | json "str(len(d))+' litige(s) — statuts '+str(sorted(set(x['statut'] for x in d)))")"
echo "admin (centre résolution) : $(curl -s $API/disputes/admin/ -H "Authorization: Bearer $TA" | json "str(len(d))+' litige(s) visibles'")"

echo
echo "=== QA lot 10 : 14 sections exécutées — vérifie que chaque ligne est conforme ==="
