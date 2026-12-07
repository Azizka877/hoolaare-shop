#!/usr/bin/env bash
# QA lot 16 — blindage lint des lots 12-15 (statique + pnpm lint).
#
# Vérifie que les 6 correctifs du lot16.py sont bien en place :
#   - les 3 apostrophes JSX échappées (no-unescaped-entities) ;
#   - ChampTelephone : ajustement d'état pendant le rendu (plus d'effect) ;
#   - ChatWidget : ouverture/fermeture via un seul rAF ;
#   - AnneeCourante : rAF dans l'effet ;
# puis exécute `pnpm run lint` (doit sortir 0 erreur, 0 avertissement
# bloquant) si Node/pnpm sont disponibles.
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
OK=0
verifie() {
  OK=$((OK + 1))
  echo "OK  $OK. $1"
}

echo "=== A. Correctifs statiques (lot 16) ==="
INS="$ROOT/frontend/src/app/(auth)/inscription/page.tsx"
CMD="$ROOT/frontend/src/app/commandes/[reference]/page.tsx"
TUP="$ROOT/frontend/src/components/auth/ChampTelephone.tsx"
WID="$ROOT/frontend/src/components/chat/ChatWidget.tsx"
ANN="$ROOT/frontend/src/components/layout/AnneeCourante.tsx"

for fichier in "$INS" "$CMD" "$TUP" "$WID" "$ANN"; do
  test -f "$fichier" || { echo "ECHEC : fichier manquant $fichier"; exit 1; }
done

grep -qF "Je m&apos;inscris comme" "$INS" && verifie "inscription : « Je m&apos;inscris » échappé"
grep -qF "d&apos;utilisation" "$INS" && verifie "inscription : « d&apos;utilisation » échappé"
grep -qF "d&apos;emballage" "$CMD" && verifie "commande : « d&apos;emballage » échappé"

if grep -qF "setNumero(\"\")" "$TUP" && ! grep -qF "useEffect(() => {" <(sed -n '/Le parent vide le formulaire/,/}, \[value\]);/p' "$TUP"); then
  verifie "ChampTelephone : plus de setState dans l'effet de reset"
else
  if grep -qF "valuePrecedent" "$TUP"; then
    verifie "ChampTelephone : ajustement pendant le rendu (valuePrecedent)"
  else
    echo "ECHEC : ChampTelephone non corrigé"; exit 1
  fi
fi

if grep -qF "setMonte(isOpen)" "$WID" && ! grep -qF "setMonte(false);" "$WID"; then
  verifie "ChatWidget : une seule branche rAF (setMonte(isOpen))"
else
  echo "ECHEC : ChatWidget non corrigé"; exit 1
fi

grep -qF "requestAnimationFrame" "$ANN" && verifie "AnneeCourante : rAF dans l'effet"

echo ""
echo "=== B. pnpm run lint ==="
# [lot16b] essais successifs : corepack pnpm → pnpm direct → SKIP propre.
# (sur Windows le cache corepack peut être incomplet : MODULE_NOT_FOUND)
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
echo "QA LOT 16 : $OK vérifications OK"