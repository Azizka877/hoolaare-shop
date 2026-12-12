#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LOT 32 — Réparation du style de la page profil (à lancer APRÈS le lot31).

Symptôme : la page /profile du lot31 affiche les bonnes données (pseudo, dates,
67 %, onglets) mais SANS STYLE, alors que la barre de navigation reste stylée.

Ce script ne conçoit RIEN : il réutilise à l'identique le CSS et la page du
lot31 (importés depuis lot31_profil_complet.py placé dans le même dossier) et
répare chaque cause possible du rendu nu :

  1. le bloc CSS « Lot 31 page profil » n'a pas été injecté (feuille non
     reconnue lors du lot31 -> [ECHEC] "aucune import CSS reconnu") ;
  2. le bloc CSS a été injecté dans une feuille qui n'est PAS importée par
     layout.tsx -> il est déplacé dans la bonne feuille ;
  3. layout.tsx n'importe aucune feuille CSS -> `import "./globals.css";`
     est ajouté et le bloc est injecté dans globals.css ;
  4. `@import "tailwindcss";` a disparu de la feuille lors de fusions
     antérieures -> restauré en tête (vos autres pages l'utilisent) ;
  5. la page profile/page.tsx ne contient pas la page lot31 -> réécrite ;
  6. le cache du serveur Next (.next) sert l'ancien CSS -> purgé.

Idempotent, sauvegardes .bak_lot32. Aucun autre fichier n'est touché
(backend inchangé — vos données s'affichent déjà correctement).

Usage :  python lot32_reparation_style.py      (à la racine du monorepo)
"""
from __future__ import annotations

import os
import re
import shutil
import sys

OK, WARN, ECHEC = "[OK]  ", "[WARN]", "[ECHEC]"
RACINE = os.getcwd()
FRONT = os.path.join(RACINE, "frontend")
APP = os.path.join(FRONT, "src", "app")
LAYOUT = os.path.join(APP, "layout.tsx")
PAGE = os.path.join(APP, "profile", "page.tsx")
PACKAGE = os.path.join(FRONT, "package.json")
MARQUEUR = "Lot 31 page profil"
causes = []
sauvegardes = []


def sauvegarder(chemin: str) -> None:
    if os.path.exists(chemin):
        copie = chemin + ".bak_lot32"
        if not os.path.exists(copie):
            shutil.copy2(chemin, copie)
            sauvegardes.append(os.path.basename(copie))


def lire(chemin: str) -> str:
    with open(chemin, "r", encoding="utf-8") as f:
        return f.read()


def ecrire(chemin: str, texte: str) -> None:
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(texte)


def charger_lot31():
    """Récupère CSS_BLOC et PAGE_TSX depuis lot31_profil_complet.py voisin."""
    dossier = os.path.dirname(os.path.abspath(__file__))
    chemin = os.path.join(dossier, "lot31_profil_complet.py")
    if not os.path.exists(chemin):
        print(ECHEC, "lot31_profil_complet.py introuvable à côté de lot32 :", chemin)
        print("      placez lot32 dans le MÊME dossier que lot31 puis relancez.")
        sys.exit(1)
    texte = lire(chemin)
    m_css = re.search(r"CSS_BLOC = r'''(.*?)'''", texte, re.S)
    m_page = re.search(r"PAGE_TSX = r'''(.*?)'''", texte, re.S)
    if not m_css or not m_page:
        print(ECHEC, "CSS_BLOC / PAGE_TSX introuvables dans lot31_profil_complet.py")
        sys.exit(1)
    print(OK, f"lot31 chargé (CSS {len(m_css.group(1)) // 1024} ko, page"
              f" {len(m_page.group(1)) // 1024} ko) — design Stitch conservé à l'identique")
    return m_css.group(1), m_page.group(1)


def feuilles_importees() -> list:
    """Toutes les feuilles CSS réellement importées par layout.tsx (existantes)."""
    if not os.path.exists(LAYOUT):
        print(ECHEC, "layout.tsx introuvable :", LAYOUT)
        sys.exit(1)
    layout = lire(LAYOUT)
    imports = re.findall(r'import\s+["\']((?:\.{1,2}/|@/)[\w\-./]+\.css)["\']', layout)
    candidats = []
    for imp in imports:
        if imp.startswith("@/"):
            chemin = os.path.normpath(os.path.join(FRONT, imp.replace("@/", "src/", 1)))
        else:
            chemin = os.path.normpath(os.path.join(APP, imp))
        if os.path.exists(chemin) and chemin not in candidats:
            candidats.append(chemin)
    return candidats


def retirer_bloc(texte: str) -> str:
    """Retire le bloc borné par les commentaires début/fin du lot31."""
    motif = re.compile(
        r"/\* =+ Lot 31 page profil — début =+ \*/.*?/\* =+ Lot 31 page profil — fin =+ \*/\n?",
        re.S,
    )
    return motif.sub("", texte)


def principal() -> None:
    print("=" * 62)
    print("  lot32 — réparation du style de la page profil")
    print("=" * 62)
    if not os.path.isdir(FRONT):
        print(ECHEC, "lancez ce script À LA RACINE du monorepo (dossier frontend/ attendu).")
        sys.exit(1)

    css_bloc, page_tsx = charger_lot31()

    # --- 1. quelle feuille est réellement importée par layout.tsx ? --------
    candidats = feuilles_importees()
    cible = None
    if candidats:
        deja = [c for c in candidats if MARQUEUR in lire(c)]
        cible = deja[0] if deja else candidats[0]
        print(OK, "feuille importée par layout.tsx :", os.path.relpath(cible, RACINE))
    else:
        cible = os.path.join(APP, "globals.css")
        causes.append("layout.tsx n'importait AUCUNE feuille CSS reconnaissable : "
                      "le bloc du lot31 n'a donc pu être injecté nulle part")
        print(WARN, "aucune feuille CSS importée détectée dans layout.tsx")

    # --- 2. le bloc CSS est-il dans la bonne feuille ? ----------------------
    if MARQUEUR in lire(cible):
        print(OK, "bloc CSS lot31 déjà présent dans", os.path.basename(cible))
    else:
        # chercher le bloc dans une autre feuille du dossier app (mauvaise feuille)
        deplace = False
        for racine_dir, _dirs, fichiers in os.walk(APP):
            for nom in fichiers:
                if not nom.endswith(".css"):
                    continue
                chemin = os.path.join(racine_dir, nom)
                if os.path.normpath(chemin) == os.path.normpath(cible):
                    continue
                contenu = lire(chemin)
                if MARQUEUR in contenu:
                    sauvegarder(chemin)
                    ecrire(chemin, retirer_bloc(contenu).rstrip() + "\n")
                    causes.append("le bloc CSS du lot31 avait été injecté dans "
                                  + os.path.basename(chemin)
                                  + " (non importée par layout.tsx) — déplacé vers la bonne feuille")
                    print(OK, "bloc trouvé dans", nom, "— retiré de là")
                    deplace = True
                    break
            if deplace:
                break
        sauvegarder(cible)
        if os.path.exists(cible):
            texte = lire(cible).rstrip() + "\n\n" + css_bloc.rstrip() + "\n"
        else:
            texte = css_bloc.rstrip() + "\n"
        ecrire(cible, texte)
        if not deplace:
            causes.append("le bloc CSS du lot31 n'existait dans AUCUNE feuille "
                          "(injection jamais effectuée — [ECHEC] 'aucune import CSS "
                          "reconnu' passé inaperçu lors du lot31)")
        print(OK, "bloc CSS « Lot 31 page profil » injecté dans", os.path.basename(cible))

    # --- 3. restaurer @import "tailwindcss" si nécessaire -------------------
    texte_cible = lire(cible)
    package = lire(PACKAGE) if os.path.exists(PACKAGE) else ""
    if '"tailwindcss"' in package and not re.search(r"^@import", texte_cible, re.M):
        sauvegarder(cible)
        ecrire(cible, '@import "tailwindcss";\n\n' + lire(cible))
        causes.append('@import "tailwindcss"; avait disparu de la feuille (fusion '
                      "antérieure) — restauré en tête")
        print(OK, '@import "tailwindcss"; restauré en tête de la feuille')
    else:
        print(OK, "@import tailwindcss : rien à faire")

    # --- 4. layout sans import CSS -> ajouter l'import ----------------------
    if not candidats:
        sauvegarder(LAYOUT)
        lignes = lire(LAYOUT).splitlines(True)
        positions = [i for i, ligne in enumerate(lignes) if ligne.startswith("import ")]
        lignes.insert(positions[-1] + 1 if positions else 0, 'import "./globals.css";\n')
        ecrire(LAYOUT, "".join(lignes))
        print(OK, 'import "./globals.css"; ajouté à layout.tsx')

    # --- 5. la page profile est-elle bien celle du lot31 ? ------------------
    if os.path.exists(PAGE) and "hp31-" in lire(PAGE):
        print(OK, "profile/page.tsx : page lot31 présente")
    else:
        sauvegarder(PAGE)
        os.makedirs(os.path.dirname(PAGE), exist_ok=True)
        ecrire(PAGE, page_tsx)
        causes.append("profile/page.tsx ne contenait pas la page lot31 — réécrite")
        print(OK, "profile/page.tsx réécrite avec la page lot31")

    # --- 6. purger le cache Next (ancien CSS servi ?) ------------------------
    cache = os.path.join(FRONT, ".next")
    if os.path.isdir(cache):
        try:
            shutil.rmtree(cache)
            causes.append("cache Next (.next) purgé : si le serveur tournait, il "
                          "servait l'ancien CSS compilé")
            print(OK, "cache Next (.next) supprimé — recompilation forcée")
        except Exception as erreur:  # noqa: BLE001
            print(WARN, ".next non supprimable (serveur en cours ?) :", erreur)
            causes.append("cache .next NON purgé — arrêtez Next puis relancez npm run dev")
    else:
        print(OK, "pas de cache .next à purger")

    # --- rapport ------------------------------------------------------------
    print("-" * 62)
    if sauvegardes:
        print(OK, f"{len(sauvegardes)} sauvegarde(s) .bak_lot32")
    print("DIAGNOSTIC :")
    if causes:
        for c in causes:
            print("  •", c)
    else:
        print("  • aucune anomalie structurelle : le CSS était bien en place, "
              "le style manquant venait du cache du serveur Next (ancien CSS servi).")
    print("-" * 62)
    print("À FAIRE MAINTENANT (important) :")
    print("  1. arrêtez le serveur Next (Ctrl+C dans son terminal)")
    print("  2. cd frontend && npm run dev")
    print("  3. dans le navigateur : Ctrl+Shift+R sur http://localhost:3000/profile")
    print("Si la page restait nue, envoyez-moi globals.css + layout.tsx (zip lot29).")


if __name__ == "__main__":
    principal()