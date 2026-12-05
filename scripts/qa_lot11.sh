#!/usr/bin/env bash
# QA lot 11 — page de paiement en cards illustrées : logos officiels Wave
# et Orange Money sur fond de marque, badge de coche sarcelle, carte
# « auto » à pastilles. Objectif CDC (§15, accessibilité) : un acheteur
# qui ne sait pas lire distingue les canaux AU VISUEL, sans lire.
#
# QA STRUCTURELLE (read-only) : vérifie les fichiers et les marqueurs du
# code — aucun backend ni navigateur requis. Le build pnpm reste une
# étape à part (pnpm run build). Sort non-zéro en cas d'échec.
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
PAGE="$ROOT/frontend/src/app/paiement/[reference]/page.tsx"
DOSSIER="$ROOT/frontend/public/images/paiement"
LOGO_W="$DOSSIER/wave.png"
LOGO_O="$DOSSIER/orange-money.png"
ECHEC=0

ok() { echo "  OK      : $1"; }
ko() { echo "  ECHEC   : $1"; ECHEC=1; }

echo "=== 1. Logos de marque installés (PNG valides, poids raisonnable) ==="
if [ -f "$LOGO_W" ]; then
  OKW=$(head -c 8 "$LOGO_W" | od -An -tx1 | tr -d ' \n')
  POIDS_W=$(wc -c < "$LOGO_W")
  if [ "$OKW" = "89504e470d0a1a0a" ]; then
    ok "wave.png présent, signature PNG valide ($POIDS_W octets)"
  else
    ko "wave.png n'est PAS un PNG valide"
  fi
else
  ko "wave.png absent ($LOGO_W)"
fi
if [ -f "$LOGO_O" ]; then
  OKO=$(head -c 8 "$LOGO_O" | od -An -tx1 | tr -d ' \n')
  POIDS_O=$(wc -c < "$LOGO_O")
  if [ "$OKO" = "89504e470d0a1a0a" ]; then
    ok "orange-money.png présent, signature PNG valide ($POIDS_O octets)"
  else
    ko "orange-money.png n'est PAS un PNG valide"
  fi
else
  ko "orange-money.png absent ($LOGO_O)"
fi

echo "=== 2. Page de paiement : grille de cards avec logos ==="
verif() { # $1 = fichier, $2 = motif, $3 = description
  if [ -f "$1" ] && grep -qF -- "$2" "$1"; then
    ok "$3"
  else
    ko "$3"
  fi
}
verif "$PAGE" 'role="radiogroup"' "radiogroup conservé (accessibilité)"
verif "$PAGE" 'grid grid-cols-1 gap-3 sm:grid-cols-3' "grille de cards responsive (1 colonne mobile, 3 desktop)"
verif "$PAGE" '/images/paiement/wave.png' "logo Wave référencé"
verif "$PAGE" '/images/paiement/orange-money.png' "logo Orange Money référencé"
verif "$PAGE" 'bg-[#1dc8ff]' "bloc Wave sur fond de marque Wave (bleu ciel)"
verif "$PAGE" '"bg-black"' "bloc Orange Money sur fond noir"
verif "$PAGE" 'IconeMultiCanaux' "carte « auto » : pastilles multi-moyens"
verif "$PAGE" 'bg-sarcelle-600' "badge de sélection sarcelle"
verif "$PAGE" 'M4.5 12.75l6 6 9-13.5' "coche du badge présent"

echo "=== 3. Clavier et anciens styles ==="
verif "$PAGE" 'type="radio"' "radios réels conservés (sélection au clavier)"
verif "$PAGE" 'sr-only' "radio visuellement caché (le visuel passe au logo)"
verif "$PAGE" 'has-[:focus-visible]:ring-2' "anneau de focus visible au clavier"
if [ -f "$PAGE" ] && ! grep -qF 'accent-marine-700' "$PAGE"; then
  ok "ancien point-radio gris supprimé (accent-marine-700 absent)"
else
  ko "ancien point-radio gris encore présent"
fi

echo "=== 4. Cohérence avec le backend (canaux de paiement) ==="
MODELES="$ROOT/backend/apps/payments/models.py"
verif "$MODELES" 'WAVE = "wave"' "backend : canal wave"
verif "$MODELES" 'ORANGE_MONEY = "orange_money"' "backend : canal orange_money"
verif "$MODELES" 'AUTO = "auto"' "backend : canal auto"

echo ""
if [ "$ECHEC" = "0" ]; then
  echo "QA lot 11 : 100% vert — cards illustrées en place."
  exit 0
else
  echo "QA lot 11 : ÉCHEC — corriger les points ci-dessus puis relancer lot11.py."
  exit 1
fi
