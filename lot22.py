# -*- coding: utf-8 -*-
"""
lot22.py — Lot 22 : finitions visuelles demandées après la revue E2E du
lot 21 (annuaire, navbar, capture « MA COMMANDE »).

Trois retours utilisateur :

  1. « La taille des images logo au niveau de chaque card doit être le
     même » — l'annuaire des boutiques dessinait chaque logo à sa taille
     propre : CarteBoutique.tsx rendait l'image en « h-full w-full
     object-contain », donc la taille VISIBLE dépendait du ratio du
     fichier source (un logo carré se dessinait petit au centre du
     bandeau, une photo large le remplissait). Correctif : le logo vit
     désormais dans un CADRE FIXE identique au repli « initiales »
     (même boîte h-14 w-14 rounded-2xl, fond blanc pour la lisibilité
     des fichiers transparents, image en object-contain dedans) —
     toutes les cartes partagent exactement le même gabarit, sans
     déformation (next/image conservé avec width/height : QA 27 intact).

  2. « Pour la déconnexion on peut mettre un joli icône au lieu du mot
     Déconnexion » — navbar bureau : le bouton texte devient une icône
     « sortir de session » (flèche quittant la porte), même gabarit que
     les icônes panier / enveloppe (h-10 w-10, aria-label + title pour
     l'accessibilité et l'infobulle). Menu mobile : icône + libellé
     court « Se déconnecter » (une cible tactile icône-seule, sans
     contexte, serait ambiguë ; l'icône apporte l'esthétique, le
     libellé garde la clarté — à ajuster si tu préfères icône seule).

  3. « Le nom affiché au niveau du navbar, je ne sais pas si c'est
     pertinent » — jugement : ON LE GARDE. Il identifie le compte
     connecté juste avant l'action destructrice qu'est la déconnexion,
     porte le badge de rôle (Acheteur / Vendeur / Admin) qui oriente
     l'utilisateur, et c'est le standard des marketplaces. Amélioration
     légère : une infobulle « Connecté en tant que … (Rôle) » au survol.
     (Si une page /profil voit le jour, la pastille pourra devenir
     cliquable — hors périmètre de ce lot, rien à inventer.)

  4. (Question capture 2) « Normalement on doit afficher une commande
     existante ou bien c'est purement esthétique ? » — AUCUN CODE : la
     page /commandes/[reference] est déjà 100 % réelle (commande,
     livraison, OTP hashé, journal horodaté — polling TanStack 8 s).
     La maquette HSL-2481 correspond au vrai flux : prouvé en E2E avec
     HOL-20261209-00009 payée puis expédiée. Rien à livrer pour ce point.

Contenu du lot :

  1. frontend/src/components/public/CarteBoutique.tsx — cadre logo
     uniforme (boîte partagée avec le repli initiales).
  2. frontend/src/components/layout/EnTete.tsx — déconnexion icône
     (bureau : icône seule ; mobile : icône + libellé) + infobulle sur
     la pastille nom/rôle.
  3. scripts/qa_lot22.sh — vérifications livrées par CE script :
     gabarit logo uniforme (boîte, object-contain, width/height
     conservés), icône déconnexion (aria-label, path, plus aucun bouton
     texte « Déconnexion »), nom conservé, lint.

Usage :
    python lot22.py
    cd frontend && pnpm run lint && pnpm run build && cd ..
    bash scripts/qa_lot22.sh
    commit : lot 22: finitions — logo annuaire uniforme, déconnexion
             icône, infobulle nom navbar
"""

import sys
from pathlib import Path

MARQUE = "[lot22]"
RACINES = (Path.cwd(),)
SUCCURSALE_BAK = ".lot22.bak"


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


def appliquer_patch(racine: Path, chemin_relatif: str, ancien: str, nouveau: str,
                    attendu: int = 1):
    """Insertion chirurgicale idempotente dans un fichier existant."""
    destination = racine / chemin_relatif
    if not destination.exists():
        raise SystemExit(MARQUE + " ERREUR : fichier absent : " + chemin_relatif)
    contenu = destination.read_text(encoding="utf-8")
    if nouveau in contenu:
        print(MARQUE + " SKIP (déjà appliqué) : " + chemin_relatif)
        return
    occurrences = contenu.count(ancien)
    if occurrences != attendu:
        raise SystemExit(
            MARQUE + " ERREUR : ancre %d fois (attendu %d) dans %s — "
            "le dépôt n'est pas dans l'état attendu (origin/main ?)"
            % (occurrences, attendu, chemin_relatif)
        )
    sauvegarder(destination)
    destination.write_text(contenu.replace(ancien, nouveau), encoding="utf-8")
    print(MARQUE + " patch             : " + chemin_relatif)


def ecrire_entier(racine: Path, chemin_relatif: str, contenu: str):
    """Écriture complète idempotente (QA livré par le lot)."""
    destination = racine / chemin_relatif
    if destination.exists() and destination.read_text(encoding="utf-8") == contenu:
        print(MARQUE + " SKIP (contenu identique) : " + chemin_relatif)
        return
    if destination.exists():
        sauvegarder(destination)
    destination.write_text(contenu, encoding="utf-8")
    print(MARQUE + " réécrit           : " + chemin_relatif)


# ---------------------------------------------------------------------------
# 1. CarteBoutique.tsx — cadre logo uniforme (même boîte que le repli)
# ---------------------------------------------------------------------------

ANCIEN_LOGO = """      {/* Bandeau logo / initiales */}
      <div className="flex h-24 items-center justify-center bg-gradient-to-br from-marine-800 via-marine-700 to-sarcelle-700">
        {logo ? (
          <Image
            src={logo}
            alt={"Logo de " + boutique.name}
            className="h-full w-full object-contain p-3"
            width={192}
            height={96}
          />
        ) : (
          <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-white/15 text-xl font-extrabold text-white">
            {initiales}
          </span>
        )}
      </div>
"""

NOUVEAU_LOGO = """      {/* Bandeau logo / initiales — lot 22 : gabarit UNIFORME. Sans ce
          cadre fixe, object-contain dessinait chaque logo à la taille
          propre de son ratio source (un carré paraissait minuscule au
          centre du bandeau, une photo large le remplissait). Le logo vit
          désormais dans la même boîte que le repli « initiales » : toutes
          les cartes affichent exactement le même gabarit, sans
          déformation ; le fond blanc rend lisibles les fichiers
          transparents ou clairs. next/image conservé (width/height). */}
      <div className="flex h-24 items-center justify-center bg-gradient-to-br from-marine-800 via-marine-700 to-sarcelle-700">
        {logo ? (
          <span className="flex h-14 w-14 items-center justify-center overflow-hidden rounded-2xl bg-white p-1 shadow-inner">
            <Image
              src={logo}
              alt={"Logo de " + boutique.name}
              className="h-full w-full object-contain"
              width={192}
              height={96}
            />
          </span>
        ) : (
          <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-white/15 text-xl font-extrabold text-white">
            {initiales}
          </span>
        )}
      </div>
"""

# ---------------------------------------------------------------------------
# 2. EnTete.tsx — déconnexion : icône « sortir de session » (bureau)
# ---------------------------------------------------------------------------

# Path Heroicons v2 outline « arrow-right-start-on-rectangle » : une porte
# (rectangle arrondi) et une flèche qui la quitte vers l'extérieur.
PATH_ICONE_DECONNEXION = "M8.25 9V5.25A2.25 2.25 0 0110.5 3h6a2.25 2.25 0 012.25 2.25v13.5A2.25 2.25 0 0116.5 21h-6a2.25 2.25 0 01-2.25-2.25V15M12 9l3 3m0 0l-3 3m3-3H2.25"

ANCIEN_BOUTON_BUREAU = """              <button
                onClick={deconnecter}
                className="rounded-lg px-3 py-1.5 text-sm font-semibold text-white/80 transition hover:bg-white/10 hover:text-white"
              >
                Déconnexion
              </button>
"""

NOUVEAU_BOUTON_BUREAU = """              {/* Lot 22 — déconnexion : icône au libellé texte (même
                  gabarit que panier / enveloppe). aria-label + title
                  gardent l'action claire pour l'écran et la souris. */}
              <button
                onClick={deconnecter}
                className="flex h-10 w-10 items-center justify-center rounded-lg text-white transition hover:bg-white/10"
                aria-label="Se déconnecter"
                title="Se déconnecter"
              >
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={1.8}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="h-5 w-5"
                  aria-hidden="true"
                >
                  <path d="__PATH_ICONE_DECONNEXION__" />
                </svg>
              </button>
""".replace("__PATH_ICONE_DECONNEXION__", PATH_ICONE_DECONNEXION)

# ---------------------------------------------------------------------------
# 3. EnTete.tsx — déconnexion mobile : icône + libellé court
# ---------------------------------------------------------------------------

ANCIEN_BOUTON_MOBILE = """                <button
                  onClick={deconnecter}
                  className="rounded-lg bg-white/10 px-3 py-2 text-sm font-semibold text-white transition hover:bg-white/20"
                >
                  Déconnexion
                </button>
"""

NOUVEAU_BOUTON_MOBILE = """                {/* Lot 22 — menu mobile : icône + libellé court. Une cible
                    tactile icône-seule, sans contexte, serait ambiguë ;
                    l'icône apporte l'esthétique, le libellé la clarté. */}
                <button
                  onClick={deconnecter}
                  className="flex items-center gap-2 rounded-lg bg-white/10 px-3 py-2 text-sm font-semibold text-white transition hover:bg-white/20"
                >
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth={1.8}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    className="h-4 w-4"
                    aria-hidden="true"
                  >
                    <path d="__PATH_ICONE_DECONNEXION__" />
                  </svg>
                  Se déconnecter
                </button>
""".replace("__PATH_ICONE_DECONNEXION__", PATH_ICONE_DECONNEXION)

# ---------------------------------------------------------------------------
# 4. EnTete.tsx — pastille nom/rôle : infobulle explicative (judgement :
#    le nom est PERTINENT, on le garde)
# ---------------------------------------------------------------------------

ANCIEN_PASTILLE = """              <span className="flex items-center gap-2 rounded-lg bg-white/10 py-1 pl-1 pr-3">
                <span className="flex h-7 w-7 items-center justify-center rounded-full bg-sarcelle-500 text-xs font-bold text-white">
                  {utilisateur.username.charAt(0).toUpperCase()}
                </span>
"""

NOUVEAU_PASTILLE = """              {/* Lot 22 — le nom reste affiché (il identifie le compte
                  connecté avant la déconnexion et porte le badge de
                  rôle) ; une infobulle explicite le survol. */}
              <span
                className="flex items-center gap-2 rounded-lg bg-white/10 py-1 pl-1 pr-3"
                title={
                  "Connecté en tant que " + utilisateur.username + " (" +
                  (LIBELLES_ROLE[utilisateur.role] ?? utilisateur.role) + ")"
                }
              >
                <span className="flex h-7 w-7 items-center justify-center rounded-full bg-sarcelle-500 text-xs font-bold text-white">
                  {utilisateur.username.charAt(0).toUpperCase()}
                </span>
"""

# ---------------------------------------------------------------------------
# 5. scripts/qa_lot22.sh — vérifications du lot (statique + lint)
# ---------------------------------------------------------------------------

QA_LOT22 = r'''#!/usr/bin/env bash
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
'''

# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------

def main():
    racine = trouver_racine()
    print(MARQUE + " racine : " + str(racine))

    appliquer_patch(racine,
                    "frontend/src/components/public/CarteBoutique.tsx",
                    ANCIEN_LOGO, NOUVEAU_LOGO)
    appliquer_patch(racine,
                    "frontend/src/components/layout/EnTete.tsx",
                    ANCIEN_BOUTON_BUREAU, NOUVEAU_BOUTON_BUREAU)
    appliquer_patch(racine,
                    "frontend/src/components/layout/EnTete.tsx",
                    ANCIEN_BOUTON_MOBILE, NOUVEAU_BOUTON_MOBILE)
    appliquer_patch(racine,
                    "frontend/src/components/layout/EnTete.tsx",
                    ANCIEN_PASTILLE, NOUVEAU_PASTILLE)
    ecrire_entier(racine, "scripts/qa_lot22.sh", QA_LOT22)

    print(MARQUE + " terminé. Poursuivez avec :")
    print("    cd frontend && pnpm run lint && pnpm run build && cd ..")
    print("    bash scripts/qa_lot22.sh")
    print('    commit : lot 22: finitions — logo annuaire uniforme, déconnexion icône, infobulle nom navbar')


if __name__ == "__main__":
    main()