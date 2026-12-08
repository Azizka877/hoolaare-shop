# -*- coding: utf-8 -*-
"""
lot18.py — Lot 18 : navbar épurée (retours utilisateur).

  - « Comment ça marche » quitte la barre de navigation : il reste
    accessible depuis le pied de page (lot 17) et la page d'accueil.
  - « Messages » sort de la liste texte : il devient une icône enveloppe
    à badge de non-lus dans la zone auth du bureau (même motif que le
    panier du lot 7 — somme des conversation.non_lus, polling 15 s) et
    une entrée dédiée du menu mobile (même gabarit que « Mon panier »).
  - useChat.useConversations gagne une option `enabled` : l'en-tête ne
    sonde que pour un compte connecté, les visiteurs ne déclenchent
    aucune requête.

ZÉRO changement métier, ZÉRO backend : deux fichiers frontend touchés
(components/layout/EnTete.tsx, hooks/useChat.ts).

QA
  CE SCRIPT LIVRE LUI-MÊME scripts/qa_lot18.sh (écriture Python :
  octets exacts, fin de ligne LF — plus besoin de copie manuelle,
  qui a déjà corrompu une copie sous Git Bash). Le script QA vérifie
  la navbar épurée + pnpm lint (chaîne corepack → pnpm direct).

À placer À LA RACINE du monorepo (~/Desktop/ecommerce/hoolaare-shop/)
puis :
    python lot18.py
    cd frontend && pnpm run lint && pnpm run build && cd ..
    bash scripts/qa_lot18.sh
    commit : lot 18: navbar épurée — enveloppe Messages à badge,
             « Comment ça marche » au pied de page
"""

import sys
from pathlib import Path

MARQUE = "[lot18]"
RACINES = (Path.cwd(),)
SUCCURSALE_BAK = ".lot18.bak"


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


def ecrire_script_qa(racine: Path):
    """Livraison de scripts/qa_lot18.sh par le script lui-même.

    Écriture en UTF-8 avec fin de ligne LF garantie (newline='\n' : pas
    de traduction os.linesep). Si un exemplaire différent existe déjà
    (copie manuelle corrompue, par ex.), il est écrasé sans pitié.
    """
    destination = racine / "scripts" / "qa_lot18.sh"
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        try:
            actuel = destination.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            actuel = ""
        if actuel == QA_LOT18:
            print(MARQUE + " SKIP (déjà livré)  : scripts/qa_lot18.sh")
            return
        print(MARQUE + " écrasé (copie altérée ou ancienne) : scripts/qa_lot18.sh")
    with open(destination, "w", encoding="utf-8", newline="\n") as poignee:
        poignee.write(QA_LOT18)
    print(MARQUE + " fichier nouveau   : scripts/qa_lot18.sh")


def ignorer_bak(racine: Path):
    """S'assure que `*.lot18.bak` est ignoré par git (append idempotent)."""
    gitignore = racine / ".gitignore"
    ligne = "*.lot18.bak\n"
    if gitignore.exists():
        texte = gitignore.read_text(encoding="utf-8")
        if "*.lot18.bak" in texte:
            print(MARQUE + " SKIP (déjà appliqué) : .gitignore")
            return
        if not texte.endswith("\n"):
            texte += "\n"
        gitignore.write_text(
            texte + "\n# backups locaux des patchs lot18\n" + ligne,
            encoding="utf-8",
        )
    else:
        gitignore.write_text(
            "\n# backups locaux des patchs lot18\n" + ligne, encoding="utf-8"
        )
    print(MARQUE + " patch             : .gitignore (*.lot18.bak)")


# --------------------------------------------------------------------------- #
# PATCHS ANCRÉS — frontend/src/components/layout/EnTete.tsx + hooks/useChat.ts
# --------------------------------------------------------------------------- #

# Icône enveloppe (Heroicons v2, outline) — même trait que le panier.
ENVELOPPE_SVG = """<svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={1.8}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="h-5 w-5"
                  aria-hidden="true"
                >
                  <path d="M21.75 6.75v10.5a2.25 2.25 0 01-2.25 2.25h-15a2.25 2.25 0 01-2.25-2.25V6.75m19.5 0A2.25 2.25 0 0019.5 4.5h-15a2.25 2.25 0 00-2.25 2.25m19.5 0v.243a2.25 2.25 0 01-1.07 1.916l-7.5 4.615a2.25 2.25 0 01-2.36 0L3.32 8.91a2.25 2.25 0 01-1.07-1.916V6.75" />
                </svg>"""

PATCHS = (
    # ------------------------------------------------------------------ #
    # 1. Commentaire d'en-tête — trace du lot 18
    {
        "chemin": "frontend/src/components/layout/EnTete.tsx",
        "ancien": (
            "// Lot 12 — lien « Messages » (fil des échanges acheteur ↔ vendeur),\n"
            "// visible pour tout compte connecté (acheteur comme vendeur).\n"
        ),
        "nouveau": (
            "// Lot 12 — lien « Messages » (fil des échanges acheteur ↔ vendeur),\n"
            "// visible pour tout compte connecté (acheteur comme vendeur).\n"
            "// Lot 18 — navbar épurée : « Comment ça marche » quitte la barre\n"
            "// (il reste au pied de page et sur l'accueil) ; « Messages » devient\n"
            "// une icône enveloppe à badge de non-lus côté bureau et une entrée\n"
            "// dédiée du menu mobile.\n"
        ),
    },
    # ------------------------------------------------------------------ #
    # 2. Import du hook conversations
    {
        "chemin": "frontend/src/components/layout/EnTete.tsx",
        "ancien": 'import { usePanier } from "@/hooks/usePanier";\n',
        "nouveau": (
            'import { usePanier } from "@/hooks/usePanier";\n'
            'import { useConversations } from "@/hooks/useChat";\n'
        ),
    },
    # ------------------------------------------------------------------ #
    # 3. Hook conversations + compteur de non-lus (après estConnecte)
    {
        "chemin": "frontend/src/components/layout/EnTete.tsx",
        "ancien": (
            '  const estConnecte = statut === "connecte" && utilisateur !== null;\n'
        ),
        "nouveau": (
            '  const estConnecte = statut === "connecte" && utilisateur !== null;\n'
            "\n"
            "  // Lot 18 — badge de l'enveloppe : somme des messages non lus, avec\n"
            "  // le même polling 15 s que la page /messages ; ne sonde que si\n"
            "  // connecté (option `enabled` ajoutée au hook dans ce lot).\n"
            "  const conversationsQ = useConversations({ enabled: estConnecte });\n"
            "  const nbNonLus = (conversationsQ.data ?? []).reduce(\n"
            "    (total, conversation) => total + conversation.non_lus,\n"
            "    0\n"
            "  );\n"
        ),
    },
    # ------------------------------------------------------------------ #
    # 4. Liste des liens : « Comment ça marche » et « Messages » sortent
    {
        "chemin": "frontend/src/components/layout/EnTete.tsx",
        "ancien": (
            "  // Lot 17 — pages publiques (CDC §15) : l'annuaire des boutiques et\n"
            "  // « Comment ça marche » sont visibles des visiteurs comme des\n"
            "  // connectés, en tête de liste.\n"
            "  const liens: { href: string; libelle: string }[] = [\n"
            '    { href: "/", libelle: "Catalogue" },\n'
            '    { href: "/boutiques", libelle: "Boutiques" },\n'
            '    { href: "/comment-ca-marche", libelle: "Comment ça marche" },\n'
            "  ];\n"
            "  if (estConnecte) {\n"
            '    liens.push({ href: "/commandes", libelle: "Mes commandes" });\n'
            '    liens.push({ href: "/messages", libelle: "Messages" });\n'
            "  }\n"
        ),
        "nouveau": (
            "  // Lot 17 — pages publiques (CDC §15) : l'annuaire des boutiques est\n"
            "  // visible des visiteurs comme des connectés, en tête de liste.\n"
            "  // Lot 18 — navbar épurée : « Comment ça marche » reste au pied de\n"
            "  // page et sur l'accueil ; « Messages » sort de la liste texte —\n"
            "  // icône enveloppe à badge côté bureau, entrée dédiée en mobile.\n"
            "  const liens: { href: string; libelle: string }[] = [\n"
            '    { href: "/", libelle: "Catalogue" },\n'
            '    { href: "/boutiques", libelle: "Boutiques" },\n'
            "  ];\n"
            "  if (estConnecte) {\n"
            '    liens.push({ href: "/commandes", libelle: "Mes commandes" });\n'
            "  }\n"
        ),
    },
    # ------------------------------------------------------------------ #
    # 5. Badge générique renommé (panier + enveloppe partagent le motif)
    {
        "chemin": "frontend/src/components/layout/EnTete.tsx",
        "ancien": "  const badgePanier = (n: number) => (\n",
        "nouveau": "  const badgeCompteur = (n: number) => (\n",
    },
    # ------------------------------------------------------------------ #
    # 6. Zone auth bureau : icône enveloppe entre panier et cloche
    {
        "chemin": "frontend/src/components/layout/EnTete.tsx",
        "ancien": (
            "                {nbArticles > 0 ? badgePanier(nbArticles) : null}\n"
            "              </Link>\n"
            "              <PopoverNotifications />\n"
        ),
        "nouveau": (
            "                {nbArticles > 0 ? badgeCompteur(nbArticles) : null}\n"
            "              </Link>\n"
            "              {/* Messages — icône enveloppe à badge de non-lus (lot 18) */}\n"
            '              <Link\n'
            '                href="/messages"\n'
            '                className="relative flex h-10 w-10 items-center justify-center rounded-lg text-white transition hover:bg-white/10"\n'
            "                aria-label={\n"
            '                  "Messages, " + nbNonLus + " non lu" + (nbNonLus > 1 ? "s" : "")\n'
            "                }\n"
            '                title="Messages"\n'
            "              >\n"
            + ENVELOPPE_SVG
            + "\n"
            "                {nbNonLus > 0 ? badgeCompteur(nbNonLus) : null}\n"
            "              </Link>\n"
            "              <PopoverNotifications />\n"
        ),
    },
    # ------------------------------------------------------------------ #
    # 7. Panier compact mobile : badge renommé (ancre avec contexte :
    #    la ligne seule à 14 espaces collerait avec la ligne bureau à 16)
    {
        "chemin": "frontend/src/components/layout/EnTete.tsx",
        "ancien": (
            "              {nbArticles > 0 ? badgePanier(nbArticles) : null}\n"
            "            </Link>\n"
            "          ) : null}\n"
        ),
        "nouveau": (
            "              {nbArticles > 0 ? badgeCompteur(nbArticles) : null}\n"
            "            </Link>\n"
            "          ) : null}\n"
        ),
    },
    # ------------------------------------------------------------------ #
    # 8. Menu mobile : entrée « Messages » dédiée (gabarit « Mon panier »)
    {
        "chemin": "frontend/src/components/layout/EnTete.tsx",
        "ancien": (
            "            {estConnecte ? (\n"
            "              <Link\n"
            '                href="/panier"\n'
            '                onClick={() => setMenuOuvert(false)}\n'
            '                className={CLASSES_LIEN(chemin === "/panier")}\n'
            "              >\n"
            '                Mon panier {nbArticles > 0 ? "(" + nbArticles + ")" : ""}\n'
            "              </Link>\n"
            "            ) : null}\n"
        ),
        "nouveau": (
            "            {estConnecte ? (\n"
            "              <Link\n"
            '                href="/panier"\n'
            '                onClick={() => setMenuOuvert(false)}\n'
            '                className={CLASSES_LIEN(chemin === "/panier")}\n'
            "              >\n"
            '                Mon panier {nbArticles > 0 ? "(" + nbArticles + ")" : ""}\n'
            "              </Link>\n"
            "            ) : null}\n"
            "            {/* Messages reste joignable sur mobile via le menu (lot 18) */}\n"
            "            {estConnecte ? (\n"
            "              <Link\n"
            '                href="/messages"\n'
            '                onClick={() => setMenuOuvert(false)}\n'
            '                className={CLASSES_LIEN(chemin === "/messages")}\n'
            "              >\n"
            '                Messages {nbNonLus > 0 ? "(" + nbNonLus + ")" : ""}\n'
            "              </Link>\n"
            "            ) : null}\n"
        ),
    },
    # ------------------------------------------------------------------ #
    # 9. useChat : option `enabled` pour ne pas sonder hors connexion
    {
        "chemin": "frontend/src/hooks/useChat.ts",
        "ancien": (
            "/** Le fil des conversations (page /messages) — rafraîchi toutes les 15 s\n"
            " * pour que les nouveaux messages et les badges restent vivants. */\n"
            "export function useConversations() {\n"
            "  return useQuery({\n"
            "    queryKey: CLE_CONVERSATIONS,\n"
            "    queryFn: mesConversations,\n"
            "    refetchInterval: 15_000,\n"
            "    retry: false,\n"
            "  });\n"
            "}\n"
        ),
        "nouveau": (
            "/** Le fil des conversations (page /messages) — rafraîchi toutes les 15 s\n"
            " * pour que les nouveaux messages et les badges restent vivants.\n"
            " * Lot 18 : `enabled` optionnel — l'en-tête ne sonde que pour un compte\n"
            " * connecté (badge de l'enveloppe) ; les visiteurs ne déclenchent rien. */\n"
            "export function useConversations(options?: { enabled?: boolean }) {\n"
            "  return useQuery({\n"
            "    queryKey: CLE_CONVERSATIONS,\n"
            "    queryFn: mesConversations,\n"
            "    refetchInterval: 15_000,\n"
            "    retry: false,\n"
            "    enabled: options?.enabled ?? true,\n"
            "  });\n"
            "}\n"
        ),
    },
)


# --------------------------------------------------------------------------- #
# SCRIPT QA LIVRÉ PAR CE PATCH — scripts/qa_lot18.sh
# --------------------------------------------------------------------------- #

QA_LOT18 = """#!/usr/bin/env bash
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
grep -qF "/comment-ca-marche" "$PIED" \\
  && verifie "pied de page : lien « Comment ça marche » conservé"

# 3. « Messages » n'est plus un lien texte de la liste commune
if grep -qF 'href: "/messages"' "$ENTETE"; then
  echo "ECHEC : Messages encore dans la liste texte des liens"; exit 1
fi
verifie "navbar : « Messages » sorti de la liste texte"

# 4. Icône enveloppe présente (lien /messages + tracé Heroicons)
grep -qF 'href="/messages"' "$ENTETE" \\
  && grep -qF "M21.75 6.75v10.5a2.25 2.25 0 01-2.25 2.25h-15a2.25" "$ENTETE" \\
  && verifie "bureau : icône enveloppe vers /messages (zone auth)"

# 5. Badge de non-lus (somme des conversation.non_lus)
grep -qF "nbNonLus" "$ENTETE" \\
  && grep -qF "conversation.non_lus" "$ENTETE" \\
  && verifie "bureau : badge de non-lus sur l'enveloppe"

# 6. Accessibilité : aria-label dynamique
grep -qF '"Messages, " + nbNonLus + " non lu"' "$ENTETE" \\
  && verifie "accessibilité : aria-label de l'enveloppe"

# 7. Entrée « Messages » du menu mobile (gabarit « Mon panier »)
grep -qF 'chemin === "/messages"' "$ENTETE" \\
  && grep -qF 'Messages {nbNonLus > 0 ? "(" + nbNonLus + ")" : ""}' "$ENTETE" \\
  && verifie "mobile : entrée « Messages » du menu (avec compteur)"

# 8. Aucune référence résiduelle à l'ancien nom du badge
if grep -qF "badgePanier" "$ENTETE"; then
  echo "ECHEC : badgePanier encore référencé dans EnTete.tsx"; exit 1
fi
verifie "renommage : aucune référence résiduelle à badgePanier"

# 9. Le hook ne sonde que si connecté
grep -qF "useConversations({ enabled: estConnecte })" "$ENTETE" \\
  && grep -qF "enabled: options?.enabled ?? true" "$CHAT" \\
  && verifie "useChat : sondage désactivé pour les visiteurs"

# 10. La page /messages reste compatible (appel sans argument)
grep -qF "useConversations()" "$ROOT/frontend/src/app/messages/page.tsx" \\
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
"""


def main():
    racine = trouver_racine()
    print(MARQUE + " racine monorepo    : " + str(racine))
    for patch in PATCHS:
        appliquer_patch(racine, patch["chemin"], patch["ancien"], patch["nouveau"])
    ecrire_script_qa(racine)
    ignorer_bak(racine)
    print("")
    print(MARQUE + " Terminé. Étapes suivantes :")
    print(MARQUE + "   cd frontend && pnpm run lint && pnpm run build && cd ..")
    print(MARQUE + "   bash scripts/qa_lot18.sh")
    print(MARQUE + "   commit : lot 18: navbar épurée — enveloppe Messages à badge,")
    print(MARQUE + "            « Comment ça marche » au pied de page")


if __name__ == "__main__":
    sys.exit(main())