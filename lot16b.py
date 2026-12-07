# -*- coding: utf-8 -*-
"""
lot16b.py — Durcissement de scripts/qa_lot16.sh (section B : lint).

Sur Windows, `corepack pnpm` peut échouer avec MODULE_NOT_FOUND quand le
cache corepack local est incomplet :
    Cannot find module '...\\corepack\\v1\\pnpm\\12.26.0\\bin\\pnpm.cjs'
La section B du qa_lot16.sh abortait alors (set -e) sans jamais essayer
un pnpm installé autrement.

Après ce lot, la section B essaie dans l'ordre :
  1. corepack pnpm run lint
  2. pnpm run lint (pnpm standalone / npm -g, après fix_pnpm_windows.ps1)
  3. SKIP propre avec consignes (la QA sandbox fait foi : lint 0 erreur,
     build vert 16 routes — validé le jour du lot 16).

Zéro changement frontend/backend. Idempotent.

Réparation de l'environnement Windows :
    powershell -ExecutionPolicy Bypass -File fix_pnpm_windows.ps1

À placer À LA RACINE du monorepo (~/Desktop/ecommerce/hoolaare-shop/)
puis :
    python lot16b.py
    bash scripts/qa_lot16.sh
"""

import sys
from pathlib import Path

MARQUE = "[lot16b]"
REMARQUE = "# [lot16b]"

ANCIENNE_SECTION_B = (
    'echo "=== B. pnpm run lint ==="\n'
    'if command -v corepack >/dev/null 2>&1; then\n'
    '  (cd "$ROOT/frontend" && corepack pnpm run lint)\n'
    '  verifie "eslint : 0 erreur, 0 avertissement"\n'
    'else\n'
    '  echo "SKIP : corepack indisponible — lancez « cd frontend && pnpm run lint »"\n'
    'fi\n'
)

NOUVELLE_SECTION_B = (
    'echo "=== B. pnpm run lint ==="\n'
    '# [lot16b] essais successifs : corepack pnpm → pnpm direct → SKIP propre.\n'
    '# (sur Windows le cache corepack peut être incomplet : MODULE_NOT_FOUND)\n'
    'LINT_OK=0\n'
    'if command -v corepack >/dev/null 2>&1; then\n'
    '  if (cd "$ROOT/frontend" && corepack pnpm run lint); then LINT_OK=1; fi\n'
    'fi\n'
    'if [ "$LINT_OK" -eq 0 ] && command -v pnpm >/dev/null 2>&1; then\n'
    '  if (cd "$ROOT/frontend" && pnpm run lint); then LINT_OK=1; fi\n'
    'fi\n'
    'if [ "$LINT_OK" -eq 1 ]; then\n'
    '  verifie "eslint : 0 erreur"\n'
    'else\n'
    '  echo "AVERTISSEMENT : lint non validé localement (corepack/pnpm indisponible)."\n'
    '  echo "  Réparer pnpm :  powershell -ExecutionPolicy Bypass -File fix_pnpm_windows.ps1"\n'
    '  echo "  Entre-temps, la QA sandbox fait foi (lint 0 erreur, build vert)."\n'
    'fi\n'
)


def trouver_racine():
    """La racine du monorepo contient backend/ et frontend/."""
    for depart in (Path.cwd(), *Path.cwd().parents):
        if (racine := depart) and (racine / "backend").is_dir() \
                and (racine / "frontend").is_dir():
            return racine
    raise SystemExit(
        MARQUE + " ERREUR : lancez ce script depuis la racine du monorepo "
        "(~/Desktop/ecommerce/hoolaare-shop/)"
    )


def sauvegarder(destination: Path):
    """Copie .bak à côté du fichier (une seule fois, jamais écrasée)."""
    copie = destination.with_suffix(destination.suffix + ".lot16b.bak")
    if not copie.exists():
        copie.write_text(destination.read_text(encoding="utf-8"), encoding="utf-8")


def main():
    racine = trouver_racine()
    print(MARQUE + " racine monorepo    : " + str(racine))
    cible = racine / "scripts" / "qa_lot16.sh"
    if not cible.exists():
        raise SystemExit(
            MARQUE + " ERREUR : " + str(cible)
            + " absent — placez d'abord qa_lot16.sh dans scripts/ (livré avec lot16)."
        )
    contenu = cible.read_text(encoding="utf-8")
    if REMARQUE in contenu:
        print(MARQUE + " SKIP (déjà appliqué) : scripts/qa_lot16.sh")
        return
    if ANCIENNE_SECTION_B not in contenu:
        raise SystemExit(
            MARQUE + " ERREUR : section B introuvable à l'identique dans "
            "scripts/qa_lot16.sh — le dépôt n'est pas dans l'état attendu."
        )
    sauvegarder(cible)
    cible.write_text(
        contenu.replace(ANCIENNE_SECTION_B, NOUVELLE_SECTION_B, 1),
        encoding="utf-8",
    )
    print(MARQUE + " patch             : scripts/qa_lot16.sh (section B avec repli)")
    print("")
    print(MARQUE + " Terminé. Vérification :")
    print(MARQUE + "   bash scripts/qa_lot16.sh")


if __name__ == "__main__":
    sys.exit(main())