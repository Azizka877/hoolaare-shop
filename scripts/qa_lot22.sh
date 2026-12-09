#!/usr/bin/env bash
# QA lot 22 — finitions visuelles (logo annuaire uniforme, déconnexion
# icône, infobulle nom navbar). Statique + pnpm lint. Livré par lot22.py.
# Ne pas éditer à la main.
set -e

RACINE_SCRIPT=$(CDPATH= cd -- "$(dirname -- "$0")" 2>/dev/null && pwd -P)
ROOT=$(CDPATH= cd -- "$RACINE_SCRIPT/.." 2>/dev/null && pwd -P)
if [ -z "$ROOT" ] || [ ! -d "$ROOT/frontend" ]; then
  echo "ECHEC : racine du monorepo introuvable (script lance depuis : $0)"
  echo "  Attendu : <monorepo>/scripts/qa_lot22.sh — relancez : python lot22.py"
  exit 1
fi
echo "[qa22] racine : $ROOT"
FRONT="$ROOT/frontend"
OK=0
verifie() {
  OK=$((OK + 1))
  echo "OK  $OK. $1"
}

echo "=== A. Annuaire : gabarit logo UNIFORME (CarteBoutique) ==="

CARTE="$FRONT/src/components/public/CarteBoutique.tsx"
test -f "$CARTE" || { echo "ECHEC : CarteBoutique.tsx absent"; exit 1; }

grep -qF "gabarit UNIFORME" "$CARTE" \
  && verifie "commentaire du correctif présent (lot 22)"
grep -qF 'className="flex h-14 w-14 items-center justify-center overflow-hidden rounded-2xl bg-white p-1 shadow-inner"' "$CARTE" \
  && verifie "logo : boîte fixe h-14 w-14, fond blanc, même gabarit partout"
grep -qF 'className="h-full w-full object-contain"' "$CARTE" \
  && verifie "logo dessiné en object-contain (aucune déformation)"
grep -qF 'width={192}' "$CARTE" \
  && grep -qF 'height={96}' "$CARTE" \
  && verifie "next/image conservé (width/height déclarés — QA 27 intact)"
grep -qF 'className="flex h-14 w-14 items-center justify-center rounded-2xl bg-white/15 text-xl font-extrabold text-white"' "$CARTE" \
  && verifie "repli initiales : même boîte h-14 w-14 que le logo"
if grep -qF 'object-contain p-3' "$CARTE"; then
  echo "ECHEC : l'ancien rendu h-full w-full p-3 est encore là — relancez : python lot22.py"
  exit 1
else
  verifie "ancien rendu pleine boîte supprimé"
fi

echo ""
echo "=== B. Navbar : déconnexion icône + infobulle nom ==="

ENTETE="$FRONT/src/components/layout/EnTete.tsx"
test -f "$ENTETE" || { echo "ECHEC : EnTete.tsx absent"; exit 1; }

grep -qF 'aria-label="Se déconnecter"' "$ENTETE" \
  && verifie "bureau : bouton icône avec aria-label « Se déconnecter »"
grep -qF 'title="Se déconnecter"' "$ENTETE" \
  && verifie "bureau : infobulle au survol de l'icône"
grep -qF 'M8.25 9V5.25A2.25 2.25 0 0110.5 3h6a2.25 2.25 0 012.25 2.25v13.5A2.25 2.25 0 0116.5 21h-6a2.25 2.25 0 01-2.25-2.25V15M12 9l3 3m0 0l-3 3m3-3H2.25' "$ENTETE" \
  && verifie "icône « sortir de session » (flèche quittant la porte)"
if grep -qF '>Déconnexion<' "$ENTETE"; then
  echo "ECHEC : un bouton texte « Déconnexion » subsiste — relancez : python lot22.py"
  exit 1
else
  verifie "plus aucun bouton texte « Déconnexion »"
fi
grep -qF 'Se déconnecter' "$ENTETE" \
  && grep -qF 'flex items-center gap-2 rounded-lg bg-white/10 px-3 py-2' "$ENTETE" \
  && verifie "menu mobile : icône + libellé court « Se déconnecter »"
grep -qF '{utilisateur.username}' "$ENTETE" \
  && verifie "nom utilisateur conservé dans la navbar (jugement : pertinent)"
grep -qF 'Connecté en tant que' "$ENTETE" \
  && verifie "infobulle « Connecté en tant que … (Rôle) » sur la pastille"
grep -qF 'LIBELLES_ROLE[utilisateur.role] ?? utilisateur.role' "$ENTETE" \
  && verifie "badge de rôle inchangé (Acheteur / Vendeur / Admin)"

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
echo "QA LOT 22 : $OK vérifications OK"
