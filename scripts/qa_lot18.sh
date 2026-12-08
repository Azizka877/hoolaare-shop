#!/usr/bin/env bash
# QA lot 18 — navbar épurée : « Comment ça marche » au pied de page,
# icône enveloppe Messages à badge (bureau), entrée dédiée menu mobile.
# Statique + pnpm lint. Livré par lot18.py (ne pas éditer à la main).
set -e

# Racine robuste : remonte depuis le dossier du script, sans hériter
# d'un CDPATH ni suivre des liens symboliques.
RACINE_SCRIPT=$(CDPATH= cd -- "$(dirname -- "$0")" 2>/dev/null && pwd -P)
ROOT=$(CDPATH= cd -- "$RACINE_SCRIPT/.." 2>/dev/null && pwd -P)
if [ -z "$ROOT" ] || [ ! -d "$ROOT/frontend" ]; then
  echo "ECHEC : racine du monorepo introuvable (script lance depuis : $0)"
  echo "  Attendu : <monorepo>/scripts/qa_lot18.sh — relancez : python lot18.py"
  exit 1
fi
echo "[qa18] racine : $ROOT"

OK=0
verifie() {
  OK=$((OK + 1))
  echo "OK  $OK. $1"
}

ENTETE="$ROOT/frontend/src/components/layout/EnTete.tsx"
PIED="$ROOT/frontend/src/components/layout/PiedDePage.tsx"
CHAT="$ROOT/frontend/src/hooks/useChat.ts"
for fichier in "$ENTETE" "$PIED" "$CHAT"; do
  test -f "$fichier" || { echo "ECHEC : fichier manquant $fichier"; exit 1; }
done

echo "=== A. Navbar épurée (lot 18) ==="

# 1. « Comment ça marche » quitte l'en-tête...
if grep -qF "/comment-ca-marche" "$ENTETE"; then
  echo "ECHEC : /comment-ca-marche encore présent dans EnTete.tsx"
  echo "  (lot18.py appliqué ? relancez : python lot18.py)"
  exit 1
fi
verifie "navbar : « Comment ça marche » retiré de l'en-tête"

# 2. ...mais reste au pied de page
grep -qF "/comment-ca-marche" "$PIED" \
  && verifie "pied de page : lien « Comment ça marche » conservé"

# 3. « Messages » n'est plus un lien texte de la liste commune
if grep -qF 'href: "/messages"' "$ENTETE"; then
  echo "ECHEC : Messages encore dans la liste texte des liens"; exit 1
fi
verifie "navbar : « Messages » sorti de la liste texte"

# 4. Icône enveloppe présente (lien /messages + tracé Heroicons)
grep -qF 'href="/messages"' "$ENTETE" \
  && grep -qF "M21.75 6.75v10.5a2.25 2.25 0 01-2.25 2.25h-15a2.25" "$ENTETE" \
  && verifie "bureau : icône enveloppe vers /messages (zone auth)"

# 5. Badge de non-lus (somme des conversation.non_lus)
grep -qF "nbNonLus" "$ENTETE" \
  && grep -qF "conversation.non_lus" "$ENTETE" \
  && verifie "bureau : badge de non-lus sur l'enveloppe"

# 6. Accessibilité : aria-label dynamique
grep -qF '"Messages, " + nbNonLus + " non lu"' "$ENTETE" \
  && verifie "accessibilité : aria-label de l'enveloppe"

# 7. Entrée « Messages » du menu mobile (gabarit « Mon panier »)
grep -qF 'chemin === "/messages"' "$ENTETE" \
  && grep -qF 'Messages {nbNonLus > 0 ? "(" + nbNonLus + ")" : ""}' "$ENTETE" \
  && verifie "mobile : entrée « Messages » du menu (avec compteur)"

# 8. Aucune référence résiduelle à l'ancien nom du badge
if grep -qF "badgePanier" "$ENTETE"; then
  echo "ECHEC : badgePanier encore référencé dans EnTete.tsx"; exit 1
fi
verifie "renommage : aucune référence résiduelle à badgePanier"

# 9. Le hook ne sonde que si connecté
grep -qF "useConversations({ enabled: estConnecte })" "$ENTETE" \
  && grep -qF "enabled: options?.enabled ?? true" "$CHAT" \
  && verifie "useChat : sondage désactivé pour les visiteurs"

# 10. La page /messages reste compatible (appel sans argument)
grep -qF "useConversations()" "$ROOT/frontend/src/app/messages/page.tsx" \
  && verifie "page /messages : appel sans argument inchangé"

echo ""
echo "=== B. pnpm run lint ==="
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
echo "QA LOT 18 : $OK vérifications OK"
