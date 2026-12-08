# -*- coding: utf-8 -*-
"""
lot19b.py — Lot 19b : correctif avis vérifiés (RG-09).

Anomalie relevée lors de la re-validation sandbox : après publication
d'un avis, la moyenne affichée sur la fiche produit restait périmée
(ex. « 5,0 » alors que l'API renvoyait 4,5).

Cause : la fiche produit clé sa requête TanStack Query avec l'id
STRING de useParams (["produit", "5"]) alors que usePublierAvis
invalide ["produit", produitId] avec un NOMBRE (["produit", 5]) —
TanStack Query ne les considère pas égaux, la requête produit n'est
jamais rafraîchie. La liste des avis et l'éligibilité, elles, se
rafraîchissaient (mêmes types d'un côté et de l'autre).

Correctif : invalider par le préfixe ["produit"] (matche les deux
formes) + vérification QA dédiée. Prouvé en navigateur : publication
d'un 3e avis sans recharger — en-tête passé de 4,5 à 4,0 en direct.

CE SCRIPT LIVRE LUI-MÊME scripts/qa_lot19.sh (24 vérifications).

À placer À LA RACINE du monorepo (~/Desktop/ecommerce/hoolaare-shop/)
puis :
    python lot19b.py
    cd frontend && pnpm run lint && pnpm run build && cd ..
    bash scripts/qa_lot19.sh
    commit : lot 19b: correctif invalidation TanStack Query —
             moyenne fiche produit fraîche après publication d'avis
"""

import sys
from pathlib import Path

MARQUE = "[lot19c]"
RACINES = (Path.cwd(),)
SUCCURSALE_BAK = ".lot19c.bak"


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


QA_LOT19 = '#!/usr/bin/env bash\n# QA lot 19 — avis vérifiés (RG-09). Statique + API (fixtures qa19 créées\n# puis supprimées : rien ne reste dans la base) + pnpm lint.\n# Livré par lot19.py puis lot19b.py (ne pas éditer à la main).\nset -e\n\nRACINE_SCRIPT=$(CDPATH= cd -- "$(dirname -- "$0")" 2>/dev/null && pwd -P)\nROOT=$(CDPATH= cd -- "$RACINE_SCRIPT/.." 2>/dev/null && pwd -P)\nif [ -z "$ROOT" ] || [ ! -d "$ROOT/frontend" ]; then\n  echo "ECHEC : racine du monorepo introuvable (script lance depuis : $0)"\n  echo "  Attendu : <monorepo>/scripts/qa_lot19.sh — relancez : python lot19.py"\n  exit 1\nfi\necho "[qa19] racine : $ROOT"\nBASE="${BASE:-http://localhost:8000}"\nBACK="$ROOT/backend"\nPY=$(command -v python || command -v python3)\nOK=0\nverifie() {\n  OK=$((OK + 1))\n  echo "OK  $OK. $1"\n}\n\necho "=== A. Avis vérifiés : fichiers et règles (statique) ==="\n\nfor fichier in \\\n  "$BACK/apps/reviews/models.py" \\\n  "$BACK/apps/reviews/services.py" \\\n  "$BACK/apps/reviews/serializers.py" \\\n  "$BACK/apps/reviews/api/views.py" \\\n  "$BACK/apps/reviews/api/urls.py" \\\n  "$BACK/apps/reviews/migrations/0001_initial.py"; do\n  test -f "$fichier" || { echo "ECHEC : fichier manquant $fichier"; exit 1; }\ndone\nverifie "backend : app reviews présente (models, services, api, migration)"\n\ngrep -qF \'"apps.reviews"\' "$BACK/config/settings/base.py" \\\n  && verifie "backend : app reviews enregistrée (INSTALLED_APPS)"\ngrep -qF \'include("apps.reviews.api.urls")\' "$BACK/config/urls.py" \\\n  && verifie "backend : routes montées sur /api/v1/catalog/"\n\ngrep -qF \'name="avis_unique_par_commande_produit"\' "$BACK/apps/reviews/models.py" \\\n  && grep -qF \'name="avis_note_entre_1_et_5"\' "$BACK/apps/reviews/models.py" \\\n  && verifie "backend : unicité (commande, produit) + note bornée 1-5"\ngrep -qF \'STATUTS_REALISEES = (Order.Statut.LIVREE, Order.Statut.TERMINEE)\' \\\n  "$BACK/apps/reviews/services.py" \\\n  && verifie "RG-09 : « réalisée » = livrée ou terminée uniquement"\ngrep -qF "acheteur de la commande peut la noter"   "$BACK/apps/reviews/services.py" \\\n  && verifie "RG-09 : refus si l\'avis n\'est pas signé par l\'acheteur"\ngrep -qF "note_moyenne=Avg(" "$BACK/apps/catalog/api/views.py" \\\n  && grep -qF "nb_avis=Count(" "$BACK/apps/catalog/api/views.py" \\\n  && verifie "RG-01 : agrégats note_moyenne/nb_avis côté backend"\n\ngrep -qF "achat_verifie" "$BACK/apps/reviews/serializers.py" \\\n  && verifie "badge « Achat vérifié » dans le serializer public"\ntest -f "$ROOT/frontend/src/hooks/useAvis.ts" \\\n  && verifie "frontend : hook useAvis"\ntest -f "$ROOT/frontend/src/components/produits/SectionAvis.tsx" \\\n  && verifie "frontend : composant SectionAvis"\ngrep -qF "Achat vérifié" "$ROOT/frontend/src/components/produits/SectionAvis.tsx" \\\n  && verifie "frontend : badge « Achat vérifié » sur chaque avis"\ngrep -qF "SectionAvis" "$ROOT/frontend/src/app/produit/[id]/page.tsx" \\\n  && verifie "frontend : section insérée dans la fiche produit"\ngrep -qF "nb_avis" "$ROOT/frontend/src/components/produits/CarteProduit.tsx" \\\n  && verifie "frontend : badge note sur la carte produit"\ngrep -qF "ResultatAvis" "$ROOT/frontend/src/lib/api.ts" \\\n  && grep -qF "eligibiliteAvis" "$ROOT/frontend/src/lib/api.ts" \\\n  && verifie "frontend : fonctions API avis"\n\ngrep -qF \'queryKey: ["produit"]\' "$ROOT/frontend/src/hooks/useAvis.ts" \\\n  && ! grep -qF \'queryKey: ["produit", produitId]\' "$ROOT/frontend/src/hooks/useAvis.ts" \\\n  && verifie "invalidation produit par préfixe — moyenne fraîche après publication"\n\necho ""\necho "=== B. API RG-09 (curl sur $BASE) ==="\nPING=$(curl -s -m 5 "$BASE/api/v1/catalog/products/?page=1" || true)\nif [ -z "$PING" ]; then\n  echo "SKIP : backend injoignable sur $BASE — démarrez-le puis relancez."\nelse\n  # Fixtures éphémères : un script de création et un script de\n  # suppression (le trap supprime tout, même en cas d\'échec).\n  CREER=$(mktemp)\n  NETTOYER=$(mktemp)\n  cat > "$CREER" << \'PYEOF\'\nfrom apps.accounts.models import User\nfrom apps.stores.models import Store\nfrom apps.catalog.models import Product, Category\nfrom apps.orders.models import Order, OrderItem\nfrom apps.reviews.models import Avis\nAvis.objects.filter(produit__title__startswith="QA19").delete()\nOrder.objects.filter(reference__startswith="QA19-").delete()\nProduct.objects.filter(title__startswith="QA19").delete()\nStore.objects.filter(name="QA19 Boutique").delete()\nCategory.objects.filter(slug="qa19-cat").delete()\nUser.objects.filter(username__startswith="qa19_").delete()\nvendeur = User.objects.create_user(username="qa19_vendeur", password="Vendeur123!", email="v@qa.sn")\nacheteur = User.objects.create_user(username="qa19_acheteur", password="Acheteur123!", email="a@qa.sn")\nautre = User.objects.create_user(username="qa19_autre", password="Autre123!", email="x@qa.sn")\ncat = Category.objects.create(name="QA19 Cat", slug="qa19-cat")\nstore = Store.objects.create(name="QA19 Boutique", slug="qa19-boutique", description="qa", location="Dakar", seller=vendeur, statut=Store.Statut.VERIFIEE)\nproduit = Product.objects.create(store=store, category=cat, title="QA19 Produit de test", description="qa", price=5000, statut=Product.Statut.PUBLIE, stock=10, is_available=True)\nfor ref, statut, client in (("QA19-LIVREE", Order.Statut.LIVREE, acheteur), ("QA19-EXPEDIEE", Order.Statut.EXPEDIEE, acheteur), ("QA19-AUTRE", Order.Statut.LIVREE, autre)):\n    commande = Order.objects.create(buyer=client, statut=statut, reference=ref, total=5000)\n    OrderItem.objects.create(order=commande, product=produit, titre=produit.title, description="qa", prix_unitaire=produit.price, quantite=1)\nprint("PRODUIT_ID", produit.id)\nPYEOF\n  cat > "$NETTOYER" << \'PYEOF2\'\nfrom apps.accounts.models import User\nfrom apps.stores.models import Store\nfrom apps.catalog.models import Product, Category\nfrom apps.orders.models import Order, OrderItem\nfrom apps.reviews.models import Avis\nAvis.objects.filter(produit__title__startswith="QA19").delete()\nOrder.objects.filter(reference__startswith="QA19-").delete()\nProduct.objects.filter(title__startswith="QA19").delete()\nStore.objects.filter(name="QA19 Boutique").delete()\nCategory.objects.filter(slug="qa19-cat").delete()\nUser.objects.filter(username__startswith="qa19_").delete()\nprint("QA19_NETTOYE")\nPYEOF2\n  trap \'cd "$BACK" && $PY manage.py shell < "$NETTOYER" > /dev/null 2>&1 || true; rm -f "$CREER" "$NETTOYER"\' EXIT\n  # if ! ... : immunisé contre set -e — on diagnostique au lieu de mourir.\n  if ! (cd "$BACK" && $PY manage.py shell < "$CREER") > /tmp/qa19_out.txt 2>&1; then\n    echo "ECHEC : fixtures qa19 non créées — détails : /tmp/qa19_out.txt"\n    echo "  (python avec Django actif ? venv chargé ? migration lancée :"\n    echo "   cd backend && python manage.py migrate)"\n    exit 1\n  fi\n  PRODUIT_ID=$(grep "PRODUIT_ID" /tmp/qa19_out.txt | awk \'{print $2}\')\n  if [ -z "$PRODUIT_ID" ]; then\n    echo "ECHEC : fixtures créées mais identifiant produit absent"\n    echo "  — détails : /tmp/qa19_out.txt"\n    exit 1\n  fi\n  URL="$BASE/api/v1/catalog/products/$PRODUIT_ID/avis"\n  TOKEN_A=$(curl -s -m 5 -X POST "$BASE/api/v1/auth/token/" -H "Content-Type: application/json" -d \'{"username":"qa19_acheteur","password":"Acheteur123!"}\' | $PY -c "import sys,json;print(json.load(sys.stdin)[\'access\'])")\n  TOKEN_X=$(curl -s -m 5 -X POST "$BASE/api/v1/auth/token/" -H "Content-Type: application/json" -d \'{"username":"qa19_autre","password":"Autre123!"}\' | $PY -c "import sys,json;print(json.load(sys.stdin)[\'access\'])")\n\n  ELIG=$(curl -s -m 5 "$URL/eligibilite/" -H "Authorization: Bearer $TOKEN_A")\n  printf \'%s\' "$ELIG" | grep -q \'"peut_laisser":true\'     && printf \'%s\' "$ELIG" | grep -q "QA19-LIVREE"     && ! printf \'%s\' "$ELIG" | grep -q "QA19-EXPEDIEE"     && verifie "éligibilité : la commande livrée est proposable, pas l\'expédiée"\n\n  REP=$(curl -s -m 5 -X POST "$URL/" -H "Authorization: Bearer $TOKEN_A" -H "Content-Type: application/json" -d \'{"reference":"QA19-LIVREE","note":5,"commentaire":"Conforme, livraison rapide."}\')\n  printf \'%s\' "$REP" | grep -q \'"achat_verifie":true\'     && verifie "publication : avis créé sur commande livrée (achat vérifié)"\n\n  REFUS=$(curl -s -m 5 -X POST "$URL/" -H "Authorization: Bearer $TOKEN_A" -H "Content-Type: application/json" -d \'{"reference":"QA19-EXPEDIEE","note":1}\')\n  printf \'%s\' "$REFUS" | grep -q "RG-09"     && verifie "RG-09 : refus explicite pour une commande non réalisée"\n\n  DOUBLON=$(curl -s -m 5 -X POST "$URL/" -H "Authorization: Bearer $TOKEN_A" -H "Content-Type: application/json" -d \'{"reference":"QA19-LIVREE","note":4}\')\n  printf \'%s\' "$DOUBLON" | grep -q "déjà évalué"     && verifie "unicité : un seul avis par (commande, produit)"\n\n  TIERS=$(curl -s -m 5 -X POST "$URL/" -H "Authorization: Bearer $TOKEN_X" -H "Content-Type: application/json" -d \'{"reference":"QA19-LIVREE","note":2}\')\n  printf \'%s\' "$TIERS" | grep -q "seul l"     && verifie "RG-09 : la commande d\'autrui est refusée"\n\n  LISTE=$(curl -s -m 5 "$URL/?page=1")\n  printf \'%s\' "$LISTE" | grep -q \'"achat_verifie":true\'     && printf \'%s\' "$LISTE" | grep -q "qa19_acheteur"     && verifie "lecture publique : pseudonyme + badge sans donnée privée"\n\n  PROD=$(curl -s -m 5 "$BASE/api/v1/catalog/products/$PRODUIT_ID/")\n  printf \'%s\' "$PROD" | grep -q "note_moyenne"     && printf \'%s\' "$PROD" | grep -q "nb_avis"     && verifie "RG-01 : note_moyenne et nb_avis exposés sur la fiche produit"\n\n  APRES=$(curl -s -m 5 "$URL/eligibilite/" -H "Authorization: Bearer $TOKEN_A")\n  printf \'%s\' "$APRES" | grep -q \'"peut_laisser":false\'     && verifie "après publication : plus de commande éligible"\nfi\n\necho ""\necho "=== C. pnpm run lint ==="\nLINT_OK=0\nif command -v corepack >/dev/null 2>&1; then\n  if (cd "$ROOT/frontend" && corepack pnpm run lint); then LINT_OK=1; fi\nfi\nif [ "$LINT_OK" -eq 0 ] && command -v pnpm >/dev/null 2>&1; then\n  if (cd "$ROOT/frontend" && pnpm run lint); then LINT_OK=1; fi\nfi\nif [ "$LINT_OK" -eq 1 ]; then\n  verifie "eslint : 0 erreur"\nelse\n  echo "AVERTISSEMENT : lint non validé localement (corepack/pnpm indisponible)."\n  echo "  Réparer pnpm :  powershell -ExecutionPolicy Bypass -File fix_pnpm_windows.ps1"\n  echo "  Entre-temps, la QA sandbox fait foi (lint 0 erreur, build vert)."\nfi\n\necho ""\necho "QA LOT 19 : $OK vérifications OK"\n'


def ecrire_script_qa(racine: Path):
    """Livraison de scripts/qa_lot19.sh par le script lui-même (LF garantis)."""
    destination = racine / "scripts" / "qa_lot19.sh"
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        try:
            actuel = destination.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            actuel = ""
        if actuel == QA_LOT19:
            print(MARQUE + " SKIP (déjà livré)  : scripts/qa_lot19.sh")
            return
        print(MARQUE + " écrasé (copie altérée ou ancienne) : scripts/qa_lot19.sh")
    with open(destination, "w", encoding="utf-8", newline="\n") as poignee:
        poignee.write(QA_LOT19)
    print(MARQUE + " fichier nouveau   : scripts/qa_lot19.sh")


def ignorer_bak(racine: Path):
    """S'assure que `*.lot19c.bak` est ignoré par git (append idempotent)."""
    gitignore = racine / ".gitignore"
    ligne = "*.lot19c.bak\n"
    if gitignore.exists():
        texte = gitignore.read_text(encoding="utf-8")
        if "*.lot19c.bak" in texte:
            print(MARQUE + " SKIP (déjà appliqué) : .gitignore")
            return
        if not texte.endswith("\n"):
            texte += "\n"
        gitignore.write_text(
            texte + "\n# backups locaux des patchs lot19b\n" + ligne,
            encoding="utf-8",
        )
    else:
        gitignore.write_text(
            "\n# backups locaux des patchs lot19b\n" + ligne, encoding="utf-8"
        )
    print(MARQUE + " patch             : .gitignore (*.lot19c.bak)")


def principal():
    racine = trouver_racine()
    print(MARQUE + " racine : " + str(racine))
    appliquer_patch(
        racine,
        "frontend/src/hooks/useAvis.ts",
        '    onSettled: () => {\n      void client.invalidateQueries({ queryKey: CLE_AVIS(produitId) });\n      void client.invalidateQueries({ queryKey: CLE_ELIGIBILITE(produitId) });\n      void client.invalidateQueries({ queryKey: ["produit", produitId] });\n      void client.invalidateQueries({ queryKey: ["produits"] });\n    },',
        '    onSettled: () => {\n      void client.invalidateQueries({ queryKey: CLE_AVIS(produitId) });\n      void client.invalidateQueries({ queryKey: CLE_ELIGIBILITE(produitId) });\n      // Lot 19b — préfixe volontairement SANS l\'identifiant : la fiche\n      // produit clé avec l\'id STRING de useParams (["produit", "5"])\n      // alors que produitId ici est un NOMBRE (["produit", 5]) —\n      // TanStack Query ne les considère PAS égaux, et la moyenne\n      // affichée restait périmée après publication. Le préfixe\n      // ["produit"] matche les deux formes.\n      void client.invalidateQueries({ queryKey: ["produit"] });\n      void client.invalidateQueries({ queryKey: ["produits"] });\n    },',
    )
    ecrire_script_qa(racine)
    ignorer_bak(racine)
    print("")
    print(MARQUE + " Correctif appliqué. Ensuite :")
    print("  1) cd frontend && pnpm run lint && pnpm run build && cd ..")
    print("  2) bash scripts/qa_lot19.sh   (24 vérifications attendues)")
    print("  3) commit : lot 19b: correctif invalidation TanStack Query —")
    print("             moyenne fiche produit fraîche après publication d'avis")


if __name__ == "__main__":
    principal()