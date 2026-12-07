# -*- coding: utf-8 -*-
"""
lot16.py — Lot 16 : blindage QA des lots 12-15 (lint vert, zéro métier).

La QA sandbox des lots pushés (9739270..7cde1f9) a validé le métier :
smoke chat + notifications 24/24 OK, smoke console admin 14/14 OK, build
Next.js vert (16 routes), captures visuelles conformes aux maquettes.
Restaient 6 erreurs `pnpm lint` (bloquantes pour la CI) — toutes
cosmétiques, AUCUNE logique changée :

  1. inscription/page.tsx:150   « Je m'inscris comme »   → m&apos;inscris
  2. inscription/page.tsx:249   « d'utilisation »          → d&apos;utilisation
  3. commandes/[reference]/page.tsx:1100 « d'emballage »   → d&apos;emballage
     (règle react/no-unescaped-entities)
  4. ChampTelephone.tsx         reset du numéro via useEffect(setState)
     → ajustement d'état PENDANT le rendu (pattern officiel React
     « you might not need an effect » ; règle react-hooks v6
     set-state-in-effect)
  5. ChatWidget.tsx             setMonte(false) synchrone dans l'effet
     → passe par requestAnimationFrame (comme la branche d'ouverture)
  6. AnneeCourante.tsx          setAnnee(...) synchrone dans l'effet
     → idem, une frame d'attente (le prerender reste « année vide »,
     aucun flash visible : le pied de page rend le reste en server-side)

Le correctif 1-3 n'affecte que le HTML rendu (&apos; == ' à l'écran).
Les correctifs 4-6 préservent EXACTEMENT le comportement visible.

QA
  scripts/qa_lot16.sh : statique (les 6 correctifs présents) + pnpm lint.

À placer À LA RACINE du monorepo (~/Desktop/ecommerce/hoolaare-shop/)
puis :
    python lot16.py
    cd frontend && pnpm run lint && pnpm run build && cd ..
    bash scripts/qa_lot16.sh
    commit : lot 16: blindage QA lots 12-15 — lint vert (zéro métier)
"""

import sys
from pathlib import Path

MARQUE = "[lot16]"
RACINES = (Path.cwd(),)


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


PATCHS = (
    # ------------------------------------------------------------------ #
    # 1+2. inscription — apostrophes JSX échappées (no-unescaped-entities)
    {
        "chemin": "frontend/src/app/(auth)/inscription/page.tsx",
        "ancien": "Je m'inscris comme",
        "nouveau": "Je m&apos;inscris comme",
    },
    {
        "chemin": "frontend/src/app/(auth)/inscription/page.tsx",
        "ancien": "En créant un compte, vous acceptez les conditions d'utilisation de",
        "nouveau": "En créant un compte, vous acceptez les conditions d&apos;utilisation de",
    },
    # ------------------------------------------------------------------ #
    # 3. page commande — apostrophe JSX échappée
    {
        "chemin": "frontend/src/app/commandes/[reference]/page.tsx",
        "ancien": "(photo d'emballage, colis, produit…)",
        "nouveau": "(photo d&apos;emballage, colis, produit…)",
    },
    # ------------------------------------------------------------------ #
    # 4. ChampTelephone — l'effect setState devient un ajustement pendant
    #    le rendu (pattern React officiel, conforme eslint react-hooks v6).
    {
        "chemin": "frontend/src/components/auth/ChampTelephone.tsx",
        "ancien": (
            "  // Le parent vide le formulaire (envoi réussi) → repartir de zéro.\n"
            "  useEffect(() => {\n"
            "    if (value === \"\") {\n"
            "      setNumero(\"\");\n"
            "    }\n"
            "  }, [value]);\n"
        ),
        "nouveau": (
            "  // Le parent vide le formulaire (envoi réussi) → repartir de zéro.\n"
            "  // Ajustement d'état PENDANT le rendu (pattern React « you might\n"
            "  // not need an effect ») : eslint react-hooks v6 interdit le\n"
            "  // setState synchrone dans un effet (set-state-in-effect).\n"
            "  const [valuePrecedent, setValuePrecedent] = useState(value);\n"
            "  if (value !== valuePrecedent) {\n"
            "    setValuePrecedent(value);\n"
            "    if (value === \"\") {\n"
            "      setNumero(\"\");\n"
            "    }\n"
            "  }\n"
        ),
    },
    # ------------------------------------------------------------------ #
    # 5. ChatWidget — fermeture de l'animation via rAF comme l'ouverture.
    {
        "chemin": "frontend/src/components/chat/ChatWidget.tsx",
        "ancien": (
            "  useEffect(() => {\n"
            "    if (isOpen) {\n"
            "      const id = requestAnimationFrame(() => setMonte(true));\n"
            "      return () => cancelAnimationFrame(id);\n"
            "    }\n"
            "    setMonte(false);\n"
            "    return undefined;\n"
            "  }, [isOpen]);\n"
        ),
        "nouveau": (
            "  // Ouverture ET fermeture via requestAnimationFrame : une seule\n"
            "  // branche, aucun setState synchrone dans l'effet (eslint v6).\n"
            "  useEffect(() => {\n"
            "    const id = requestAnimationFrame(() => setMonte(isOpen));\n"
            "    return () => cancelAnimationFrame(id);\n"
            "  }, [isOpen]);\n"
        ),
    },
    # ------------------------------------------------------------------ #
    # 6. AnneeCourante — l'année arrive une frame plus tard (invisible :
    #    le pied de page est rendu côté serveur autour).
    {
        "chemin": "frontend/src/components/layout/AnneeCourante.tsx",
        "ancien": (
            "import { useEffect, useState } from \"react\";\n"
            "\n"
            "export function AnneeCourante() {\n"
            "  const [annee, setAnnee] = useState<number | null>(null);\n"
            "  useEffect(() => setAnnee(new Date().getFullYear()), []);\n"
            "  return <>{annee ?? \"\"}</>;\n"
            "}\n"
        ),
        "nouveau": (
            "import { useEffect, useState } from \"react\";\n"
            "\n"
            "export function AnneeCourante() {\n"
            "  const [annee, setAnnee] = useState<number | null>(null);\n"
            "  useEffect(() => {\n"
            "    // Une frame d'attente : eslint react-hooks v6 interdit le\n"
            "    // setState synchrone dans un effet (set-state-in-effect).\n"
            "    const id = requestAnimationFrame(() =>\n"
            "      setAnnee(new Date().getFullYear())\n"
            "    );\n"
            "    return () => cancelAnimationFrame(id);\n"
            "  }, []);\n"
            "  return <>{annee ?? \"\"}</>;\n"
            "}\n"
        ),
    },
)


def sauvegarder(destination: Path):
    """Copie .bak à côté du fichier (une seule fois, jamais écrasée)."""
    copie = destination.with_suffix(destination.suffix + ".lot16.bak")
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


def ignorer_bak(racine: Path):
    """S'assure que `*.lot16.bak` est ignoré par git (append idempotent)."""
    gitignore = racine / ".gitignore"
    ligne = "*.lot16.bak\n"
    if gitignore.exists():
        texte = gitignore.read_text(encoding="utf-8")
        if "*.lot16.bak" in texte:
            print(MARQUE + " SKIP (déjà appliqué) : .gitignore")
            return
        if not texte.endswith("\n"):
            texte += "\n"
        gitignore.write_text(texte + "\n# backups locaux des patchs lot16\n" + ligne,
                             encoding="utf-8")
    else:
        gitignore.write_text("\n# backups locaux des patchs lot16\n" + ligne,
                             encoding="utf-8")
    print(MARQUE + " patch             : .gitignore (*.lot16.bak)")


def main():
    racine = trouver_racine()
    print(MARQUE + " racine monorepo    : " + str(racine))
    for patch in PATCHS:
        appliquer_patch(racine, patch["chemin"], patch["ancien"], patch["nouveau"])
    ignorer_bak(racine)
    print("")
    print(MARQUE + " Terminé. Étapes suivantes :")
    print(MARQUE + "   cd frontend && pnpm run lint && pnpm run build && cd ..")
    print(MARQUE + "   bash scripts/qa_lot16.sh")
    print(MARQUE + "   commit : lot 16: blindage QA lots 12-15 — lint vert "
          "(zéro métier)")


if __name__ == "__main__":
    sys.exit(main())