# -*- coding: utf-8 -*-
"""
lot26_harmonisation_css.py — UN SEUL fichier CSS, chargé à coup sûr + page /profile
au style de la page d'accueil (dégradé bleu subtil).

À placer À LA RACINE du monorepo (~/Desktop/ecommerce/hoolaare-shop/) puis :
    python lot26_harmonisation_css.py

POURQUOI CE LOT (la page /profile sortait « indigne », sans style) :
  - le projet a DEUX feuilles de style : globals.css (importée par layout.tsx,
    donc chargée) et hoolaare.css (styles du Lot 3, JAMAIS importée par le
    layout) ;
  - les lots précédents faisaient importer hoolaare.css DEPUIS la page
    /profile, en « devinant » le bon fichier ; chez vous le mauvais fichier a
    été choisi -> les classes h-label, h-profil, h-avatar... n'existaient
    nulle part de chargé -> page sans style ;
  - Tailwind v4 est bien installé chez vous (c'est lui qui habille votre
    nouvelle navigation) : il continue de fonctionner, on n'y touche pas.

CE QUE FAIT LE SCRIPT (fichiers modifiés gardés en .bak_lot26, idempotent) :

  A. repère le layout racine et la feuille qu'il charge vraiment (globals.css) ;
  B. RÉCOLTE le style de votre page d'accueil : dégradé (classes Tailwind
     bg-gradient-to-*/from-*/to-* ou linear-gradient du CSS) + couleur d'accent ;
  C. CONSOLIDATION : tout le design system (Lot 3 + Lot 24 + Lot 25 + vos
     règles h-* personnalisées) est fusionné DANS globals.css ; les imports
     hoolaare.css sont retirés ; hoolaare.css est renommé en .bak_lot26 ;
  D. page /profile RÉÉCRITE : lecture + édition (PATCH /api/v1/auth/me/ avec
     refresh de token, erreurs DRF champ par champ), bandeau d'en-tête avec le
     MÊME dégradé que l'accueil ; pas de nav en double si votre layout en a
     déjà une ;
  E. styles « Lot 26 » du profil (carte blanche, avatar bleu, badges, boutons)
     alignés sur l'accent récolté ;
  F. auto-contrôles + récapitulatif.

Après le script : ARRÊTEZ « npm run dev » (Ctrl+C) puis RELANCEZ-LE (le cache
de Turbopack garde l'ancien CSS), et rechargez la page avec Ctrl+Shift+R.
Si la page reste sans style : renvoyez-moi la sortie complète du script.
"""

import json
import os
import re
import shutil
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

RACINE = Path(__file__).resolve().parent
RECAP = []
EXCLUS = {"node_modules", ".next", ".git", ".venv", "venv", "env", "out",
          "dist", "build", "coverage", "__pycache__", ".sass-cache"}


def lire(chemin: Path) -> str:
    return chemin.read_text(encoding="utf-8", errors="replace")


def eol_de(texte: str) -> str:
    return "\r\n" if "\r\n" in texte else "\n"


def ecrire_brut(chemin: Path, contenu: str) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "w", encoding="utf-8", newline="") as po:
        po.write(contenu)


def sauvegarder(chemin: Path) -> None:
    bak = chemin.with_name(chemin.name + ".bak_lot26")
    if not bak.exists():
        shutil.copy2(chemin, bak)


def est_exclu(chemin: Path) -> bool:
    return any(part in EXCLUS for part in chemin.parts)


# ----------------------------------------------------------------------
# A) repérage : front, app, layout racine, feuille CSS réellement chargée
# ----------------------------------------------------------------------
print("== A) repérage du projet ==")
FRONT = None
for candidat in (RACINE / "frontend", RACINE):
    if (candidat / "package.json").exists() or ((candidat / "src" / "app").exists()):
        FRONT = candidat
        break
if FRONT is None:
    for p in RACINE.rglob("globals.css"):
        if not est_exclu(p):
            FRONT = p.parent.parent.parent
            break
if FRONT is None:
    print("[ERREUR] frontend introuvable à partir de " + str(RACINE))
    print("         placez ce script à la racine du monorepo (à côté de frontend/).")
    sys.exit(1)
print("  [OK] frontend : " + str(FRONT.relative_to(RACINE) if FRONT != RACINE else FRONT))

layouts = []
for motif in ("layout.tsx", "layout.js", "layout.jsx"):
    for p in FRONT.rglob(motif):
        if not est_exclu(p):
            layouts.append(p)
layouts.sort(key=lambda p: (len(p.parts), str(p).lower()))
layout_racine = layouts[0] if layouts else None
if layout_racine is None:
    print("[ERREUR] aucun layout.tsx trouvé sous " + str(FRONT))
    sys.exit(1)
APP = layout_racine.parent
print("  [OK] layout racine : " + str(layout_racine.relative_to(RACINE)))

MOTIF_IMPORT_CSS = re.compile(r'import\s+["\']([^"\']+\.css)["\']\s*;?')

cible = None
try:
    texte_layout = lire(layout_racine)
except Exception as erreur:
    texte_layout = ""
    print("  [WARN] lecture du layout impossible : " + repr(erreur))
imports_css = []
for m in MOTIF_IMPORT_CSS.finditer(texte_layout):
    essai = (layout_racine.parent / m.group(1)).resolve()
    if essai.exists():
        imports_css.append(essai)
for essai in imports_css:
    if "global" in essai.name.lower():
        cible = essai
        break
if cible is None and imports_css:
    cible = imports_css[0]
cree = False
if cible is None:
    cible = APP / "globals.css"
    cree = not cible.exists()
    if cree:
        ecrire_brut(cible, "/* Hoolaare Shop — feuille de styles unique (lot 26) */\n")
        print("  [WARN] le layout n'importe aucun CSS : globals.css créé.")
    else:
        print("  [WARN] le layout n'importe aucun CSS : on utilise " + cible.name)
print("  [OK] feuille cible (chargée par le layout) : "
      + str(cible.relative_to(RACINE)) + (" (créée)" if cree else ""))

# ----------------------------------------------------------------------
# B) récolte du style de la page d'accueil (dégradé + accent)
# ----------------------------------------------------------------------
print("== B) style de la page d'accueil ==")

PALETTE_BLEU = {"50": "#eff6ff", "100": "#dbeafe", "200": "#bfdbfe", "300": "#93c5fd",
                "400": "#60a5fa", "500": "#3b82f6", "600": "#2563eb", "700": "#1d4ed8",
                "800": "#1e40af", "900": "#1e3a8a", "950": "#172554"}

accueil = APP / "page.tsx"
texte_accueil = ""
if accueil.exists():
    try:
        texte_accueil = lire(accueil)
    except Exception as erreur:
        print("  [WARN] lecture de la page d'accueil impossible : " + repr(erreur))
else:
    for p in list(APP.rglob("page.tsx")):
        if est_exclu(p):
            continue
        try:
            texte_accueil = lire(p)
            accueil = p
            break
        except Exception:
            continue
if texte_accueil:
    print("  [OK] page d'accueil analysée : " + str(accueil.relative_to(RACINE)))
else:
    print("  [WARN] page d'accueil introuvable : palette par défaut (bleu).")

tailwind_actif = False
try:
    pkg = json.loads((FRONT / "package.json").read_text(encoding="utf-8", errors="replace"))
    deps = dict(pkg.get("dependencies", {}))
    deps.update(pkg.get("devDependencies", {}))
    tailwind_actif = "tailwindcss" in deps
except Exception:
    pass

# 1) dégradé Tailwind dans le JSX de l'accueil (ex. bg-gradient-to-b from-blue-50 ...)
jetons = re.findall(r"\b(?:from|via|to)-[a-z0-9]+(?:-[0-9]{2,3}[a-z]?)?\b", texte_accueil)
direction = re.search(r"(?:bg-gradient-to|bg-linear-to)-([trbl]{1,2})\b", texte_accueil)
GRAD_HERO = ""
if jetons and tailwind_actif:
    depart = 0
    for i, j in enumerate(jetons):
        if j.startswith("from-"):
            depart = i
            break
    jetons = jetons[depart:]
    morceaux = [jetons[0]]
    for j in jetons[1:]:
        if len(morceaux) >= 4:
            break
        if j.split("-")[0] in ("via", "to") and morceaux[-1].split("-")[0] != j.split("-")[0]:
            morceaux.append(j)
        else:
            break
    if direction:
        morceaux.insert(0, "bg-gradient-to-" + direction.group(1))
    GRAD_HERO = " ".join(morceaux)
    print("  [OK] dégradé Tailwind récolté : \"" + GRAD_HERO + "\"")
elif jetons and not tailwind_actif:
    print("  [WARN] dégradé Tailwind trouvé mais tailwindcss absent de package.json : "
          "dégradé CSS utilisé à la place.")

famille, nuance = "blue", "600"
m = re.search(r"\b(?:text|bg|border)-(blue|sky|indigo)-([0-9]{2,3})\b", texte_accueil)
if m:
    famille, nuance = m.group(1), m.group(2)
PALETTE = {"blue": PALETTE_BLEU, "sky": PALETTE_BLEU, "indigo": PALETTE_BLEU}
palette = PALETTE.get(famille, PALETTE_BLEU)
ACCENT = palette.get(nuance, "#2563eb")
nuance_f = str(min(int(nuance) + 100, 900)) if nuance.isdigit() else "700"
ACCENT_FONCE = palette.get(nuance_f, "#1d4ed8")
print("  [OK] accent récolté : " + famille + "-" + nuance + " -> " + ACCENT
      + (" (tailwind v4 actif)" if tailwind_actif else " (palette par défaut)"))

# 2) sinon : dégradé CSS trouvé dans les feuilles existantes
GRAD_CSS = ""
if not GRAD_HERO:
    sources_grad = [cible]
    for p in FRONT.rglob("*.css"):
        if not est_exclu(p) and p != cible and "hoolaare" in p.name.lower():
            sources_grad.append(p)
    for src in sources_grad:
        try:
            t = lire(src)
            # ne pas récolter le bloc que ce lot écrit lui-même (feedback)
            t = t.split("Lot 26 — /profile")[0]
        except Exception:
            continue
        mg = re.search(r"linear-gradient\([^;]*\)", t)
        if mg:
            GRAD_CSS = mg.group(0)
            print("  [OK] dégradé CSS récolté dans " + src.name + " : " + GRAD_CSS)
            break
CLAIR = palette.get("100", "#dbeafe")
CLAIR_2 = palette.get("50", "#eff6ff")
if not GRAD_HERO and not GRAD_CSS:
    GRAD_CSS = ("linear-gradient(160deg, " + CLAIR + " 0%, " + CLAIR_2
                + " 45%, #ffffff 100%)")
    print("  [OK] dégradé par défaut (bleu subtil vers blanc).")

# ----------------------------------------------------------------------
# C) consolidation : tout le design system dans la feuille chargée
# ----------------------------------------------------------------------
print("== C) consolidation dans " + cible.name + " ==")

BLOC_LOT3 = """
.h-page {
  max-width: 1080px;
  margin: 0 auto;
  padding: 0 16px 48px;
  font-family: system-ui, -apple-system, sans-serif;
  color: #1f2937;
}

.h-nav {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 16px 0;
  border-bottom: 2px solid #16a34a;
  margin-bottom: 24px;
  flex-wrap: wrap;
}

.h-brand {
  font-size: 22px;
  font-weight: 800;
  color: #16a34a;
  text-decoration: none;
  letter-spacing: 0.5px;
}

.h-nav-liens {
  display: flex;
  gap: 14px;
  flex-wrap: wrap;
}

.h-nav-liens a {
  color: #1f2937;
  text-decoration: none;
  font-weight: 600;
}

.h-nav-liens a:hover {
  color: #16a34a;
}

.h-title {
  font-size: 26px;
  font-weight: 800;
  margin: 0 0 6px;
}

.h-mut {
  color: #6b7280;
  font-size: 14px;
  margin: 0 0 20px;
}

.h-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.h-filtres {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 20px;
}

.h-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
  gap: 16px;
}

.h-card {
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 12px;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.h-card img {
  width: 100%;
  height: 150px;
  object-fit: cover;
  border-radius: 8px;
  background: #f3f4f6;
}

.h-prix {
  font-size: 18px;
  font-weight: 800;
  color: #16a34a;
}

.h-badge {
  display: inline-block;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  background: #e5e7eb;
  color: #374151;
  width: fit-content;
}

.h-badge-publie,
.h-badge-verifiee {
  background: #dcfce7;
  color: #166534;
}

.h-badge-brouillon,
.h-badge-en_attente {
  background: #fef9c3;
  color: #854d0e;
}

.h-badge-archive,
.h-badge-rejetee,
.h-badge-suspendue {
  background: #fee2e2;
  color: #991b1b;
}

.h-badge-occasion {
  background: #ffedd5;
  color: #9a3412;
}

.h-form {
  display: flex;
  flex-direction: column;
  gap: 10px;
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 12px;
  padding: 16px;
  max-width: 460px;
  margin-bottom: 20px;
}

.h-label {
  font-size: 13px;
  font-weight: 700;
  color: #374151;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.h-input,
.h-select,
.h-textarea {
  padding: 9px 12px;
  border: 1px solid #d1d5db;
  border-radius: 8px;
  font-size: 14px;
  font-family: inherit;
}

.h-btn {
  background: #16a34a;
  color: #fff;
  border: none;
  border-radius: 8px;
  padding: 10px 16px;
  font-size: 14px;
  font-weight: 700;
  cursor: pointer;
  text-decoration: none;
  display: inline-block;
  width: fit-content;
}

.h-btn:hover {
  background: #15803d;
}

.h-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.h-btn-sec {
  background: #f3f4f6;
  color: #1f2937;
  border: 1px solid #d1d5db;
}

.h-btn-sec:hover {
  background: #e5e7eb;
}

.h-erreur {
  background: #fee2e2;
  color: #991b1b;
  border-radius: 8px;
  padding: 10px 14px;
  font-size: 14px;
}

.h-succes {
  background: #dcfce7;
  color: #166534;
  border-radius: 8px;
  padding: 10px 14px;
  font-size: 14px;
}

.h-liste {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.h-ligne {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 10px;
  padding: 12px 14px;
  flex-wrap: wrap;
}
"""

BLOC_LOT24 = """
.h-profil {
  display: flex;
  flex-direction: column;
  gap: 16px;
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 12px;
  padding: 20px;
  max-width: 560px;
}

.h-profil-entete {
  display: flex;
  align-items: center;
  gap: 14px;
  border-bottom: 1px solid #f3f4f6;
  padding-bottom: 14px;
}

.h-profil-entete-infos strong {
  font-size: 18px;
}

.h-profil-badges {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 4px;
}

.h-avatar {
  width: 56px;
  height: 56px;
  border-radius: 50%;
  background: #16a34a;
  color: #fff;
  font-weight: 800;
  font-size: 20px;
  letter-spacing: 1px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.h-profil-champs {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 0;
}

.h-profil-champ {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  border-bottom: 1px solid #f3f4f6;
  padding-bottom: 8px;
  flex-wrap: wrap;
  margin: 0;
}

.h-profil-nom {
  color: #6b7280;
  font-size: 13px;
  font-weight: 700;
  margin: 0;
}

.h-profil-valeur {
  margin: 0;
  font-weight: 600;
  word-break: break-word;
}
"""

BLOC_LOT25 = """
.h-profil-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.h-champ-erreur {
  color: #dc2626;
  font-size: 12px;
  font-weight: 600;
}
"""


def regles_de(texte_css: str):
    """-> liste (sélecteur normalisé, bloc source) ; commentaires retirés."""
    sans_com = re.sub(r"/\*.*?\*/", "", texte_css, flags=re.S)
    sorties = []
    for m in re.finditer(r"([^{}]+?)\{([^{}]*)\}", sans_com):
        sel = re.sub(r"\s+", " ", m.group(1)).strip()
        sel = re.sub(r"\s*,\s*", ",", sel)
        if not sel or sel.startswith("@"):
            continue
        corps = m.group(2).rstrip()
        bloc = sel + " {" + corps.rstrip() + "}"
        sorties.append((sel, bloc))
    return sorties


try:
    texte_cible = lire(cible)
except Exception:
    texte_cible = ""
eolc = eol_de(texte_cible)
existants = {sel for sel, _ in regles_de(texte_cible)}

reference = regles_de(BLOC_LOT3) + regles_de(BLOC_LOT24) + regles_de(BLOC_LOT25)
manquants = [bloc for sel, bloc in reference if sel not in existants]

# règles h-* personnalisées présentes uniquement dans hoolaare.css : récupérées
chemin_hoolaare = None
for p in FRONT.rglob("hoolaare.css"):
    if not est_exclu(p):
        chemin_hoolaare = p
        break
regles_hoolaare = []
if chemin_hoolaare is not None:
    try:
        regles_hoolaare = regles_de(lire(chemin_hoolaare))
    except Exception as erreur:
        print("  [WARN] lecture de hoolaare.css impossible : " + repr(erreur))
sel_reference = {sel for sel, _ in reference} | existants
extras = [bloc for sel, bloc in regles_hoolaare
          if sel not in sel_reference and sel.startswith(".")]

ajouts = ""
if manquants:
    ajouts += (eolc + eolc
               + "/* ===== Design system Hoolaare (Lot 3 + 24 + 25) — fusion lot 26 ===== */"
               + eolc + (eolc + eolc).join(manquants) + eolc)
if extras:
    ajouts += (eolc
               + "/* ===== Règles h-* personnalisées récupérées de hoolaare.css (lot 26) ===== */"
               + eolc + (eolc + eolc).join(extras) + eolc)

if ajouts:
    sauvegarder(cible)
    ecrire_brut(cible, texte_cible.rstrip("\r\n") + ajouts.replace("\n", eolc))
    print("  [OK] " + str(len(manquants)) + " règle(s) du design system ajoutée(s) à "
          + cible.name + (" + " + str(len(extras)) + " règle(s) personnalisée(s)" if extras else ""))
else:
    print("  [SKIP] design system déjà complet dans " + cible.name + " (idempotent).")
if manquants:
    RECAP.append("C) " + str(len(manquants)) + " règle(s) fusionnée(s) dans " + cible.name)
if extras:
    RECAP.append("C) " + str(len(extras)) + " règle(s) h-* personnalisée(s) récupérée(s) de hoolaare.css")

# --- retrait des imports hoolaare.css + imports css relatifs de la page profil ---
print("== C.2) nettoyage des imports ==")
MOTIF_IMP_HOOLAARE = re.compile(r'^[ \t]*import\s+["\'][^"\']*hoolaare\.css["\']\s*;?[ \t]*\r?\n?', re.M)
MOTIF_IMP_CSS_REL = re.compile(r'^[ \t]*import\s+["\']\.\.?/[^"\']*\.css["\']\s*;?[ \t]*\r?\n?', re.M)
nettoyes = 0
for p in list(FRONT.rglob("*.ts")) + list(FRONT.rglob("*.tsx")) + \
         list(FRONT.rglob("*.js")) + list(FRONT.rglob("*.jsx")):
    if est_exclu(p) or p.name.endswith(".bak_lot26"):
        continue
    try:
        t = lire(p)
    except Exception:
        continue
    nouveau = MOTIF_IMP_HOOLAARE.sub("", t)
    if p == APP / "profile" / "page.tsx":
        nouveau = MOTIF_IMP_CSS_REL.sub("", nouveau)
    if nouveau != t:
        sauvegarder(p)
        ecrire_brut(p, nouveau)
        nettoyes += 1
print("  [OK] " + str(nettoyes) + " fichier(s) nettoyé(s) des imports hoolaare.css/css relatif.")
if nettoyes:
    RECAP.append("C.2) " + str(nettoyes) + " fichier(s) nettoyé(s) de leurs imports CSS")

# --- le layout racine doit importer la feuille cible ---
try:
    t = lire(layout_racine)
except Exception:
    t = ""
if not MOTIF_IMPORT_CSS.search(t):
    eolL = eol_de(t) if t else "\n"
    lignes = t.splitlines(True)
    dernier = -1
    for i, ligne in enumerate(lignes):
        s = ligne.strip()
        if s.startswith("import ") or s.startswith("//") or s.startswith("/*") or s == "":
            if s.startswith("import "):
                dernier = i
        elif s.startswith("'use client'") or s.startswith('"use client"'):
            continue
        else:
            break
    imp = 'import "./' + cible.name + '";' + eolL
    lignes.insert(dernier + 1, imp)
    sauvegarder(layout_racine)
    ecrire_brut(layout_racine, "".join(lignes))
    print("  [OK] import \"" + cible.name + "\" ajouté au layout racine.")
    RECAP.append("C.2) import de " + cible.name + " ajouté au layout racine")
else:
    print("  [OK] le layout racine importe déjà une feuille CSS.")

# --- hoolaare.css : renommé (contenu désormais fusionné) ---
if chemin_hoolaare is not None and chemin_hoolaare.exists():
    reste = False
    for p in list(FRONT.rglob("*.ts")) + list(FRONT.rglob("*.tsx")):
        if est_exclu(p):
            continue
        try:
            if re.search(r'import\s+["\'][^"\']*hoolaare\.css["\']', lire(p)):
                reste = True
                break
        except Exception:
            continue
    if reste:
        print("  [WARN] hoolaare.css conservé : un import subsiste encore (voir récap).")
        RECAP.append("C) hoolaare.css conservé : un import subsiste — envoyez-moi la sortie")
    else:
        cible_bak = chemin_hoolaare.with_name(chemin_hoolaare.name + ".bak_lot26")
        try:
            if cible_bak.exists():
                chemin_hoolaare.unlink()
            else:
                chemin_hoolaare.rename(cible_bak)
            print("  [OK] hoolaare.css retiré (contenu fusionné ; sauvegarde : "
                  + cible_bak.name + ").")
            RECAP.append("C) hoolaare.css fusionné dans " + cible.name + " puis retiré (backup conservé)")
        except Exception as erreur:
            print("  [WARN] retrait de hoolaare.css impossible : " + repr(erreur))
elif chemin_hoolaare is None:
    print("  [SKIP] hoolaare.css déjà absent (idempotent).")

# ----------------------------------------------------------------------
# D) page /profile réécrite — style accueil, lecture + édition
# ----------------------------------------------------------------------
print("== D) app/profile/page.tsx ==")
chemin_page = APP / "profile" / "page.tsx"

MOTIF_PROFIL = re.compile(
    r"export\s+(?:async\s+)?function\s+profil\b"
    r"|export\s+const\s+profil\b"
)
apimod = None
try:
    for p in list(FRONT.rglob("*.ts")) + list(FRONT.rglob("*.tsx")):
        if est_exclu(p) or p.name.endswith(".bak_lot26"):
            continue
        try:
            if MOTIF_PROFIL.search(lire(p)):
                apimod = p
                break
        except Exception:
            continue
except Exception as erreur:
    print("  [WARN] recherche client API impossible : " + repr(erreur))

IMPORT_API = ""
CHARGEUR = ""
if apimod is not None:
    rel_api = os.path.relpath(apimod.with_suffix("").resolve(), chemin_page.parent.resolve())
    chemin_api = Path(rel_api).as_posix()
    if not chemin_api.startswith("."):
        chemin_api = "./" + chemin_api
    IMPORT_API = 'import { profil } from "' + chemin_api + '";'
    CHARGEUR = """// Chargement via votre client API existant (fonction « profil » détectée).
function chargerProfil(): Promise<InfosUtilisateur> {
  return profil().then((u) => u as unknown as InfosUtilisateur);
}"""
    print("  [OK] client API : " + str(apimod.relative_to(RACINE)))
else:
    CHARGEUR = """// Client API introuvable : chargement autonome avec le token stocké par la
// page de connexion (clés « hoolaare_access » / « hoolaare_refresh »).
async function chargerProfil(): Promise<InfosUtilisateur> {
  const access = window.localStorage.getItem("hoolaare_access");
  if (!access) throw new Error("non connecté");
  const reponse = await fetch("http://localhost:8000/api/v1/auth/me/", {
    headers: { Authorization: "Bearer " + access },
  });
  if (reponse.status === 401) throw new Error("non connecté");
  if (!reponse.ok) throw new Error("Erreur " + reponse.status);
  return (await reponse.json()) as InfosUtilisateur;
}"""
    print("  [WARN] fonction « profil » introuvable : la page utilisera un fetch autonome.")

# nav en double ? si le layout (ou un composant partagé) affiche déjà <nav>,
# la page n'en rajoute pas une.
layout_nav = False
for lay in layouts:
    try:
        if "<nav" in lire(lay):
            layout_nav = True
            break
    except Exception:
        continue
if not layout_nav:
    try:
        for p in FRONT.rglob("*.tsx"):
            if est_exclu(p) or p.name.endswith(".bak_lot26"):
                continue
            n = str(p)
            if "components" in n and "<nav" in lire(p):
                layout_nav = True
                break
    except Exception:
        pass
BLOC_NAV = ""
IMPORT_LINK = ""
if layout_nav:
    print("  [OK] nav déjà présente dans le layout : la page n'en ajoute pas (pas de doublon).")
else:
    IMPORT_LINK = 'import Link from "next/link";\n'
    BLOC_NAV = """
      <nav className="h-nav">
        <Link className="h-brand" href="/">
          Hoolaare Shop
        </Link>
        <div className="h-nav-liens">
          <Link href="/">Catalogue</Link>
          <Link href="/commandes">Mes commandes</Link>
          <Link href="/connexion">Connexion</Link>
          <Link href="/inscription">Inscription</Link>
          <Link href="/vendeur">Espace vendeur</Link>
        </div>
      </nav>
"""

PAGE = '''"use client";

// Lot 26 — page /profile : lecture + édition (CDC §6), style aligné sur la
// page d'accueil (bandeau avec le même dégradé subtil).
// - Non connecté -> redirection /connexion.
// - PATCH /api/v1/auth/me/ embarqué ici (refresh de token automatique) ;
//   erreurs DRF champ par champ sous chaque input.
// - Le CSS vient de la feuille globale (globals.css) : aucun import local.
// Typage LOCAL et tolérant : aucune dépendance aux types de lib/api.ts.

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
__IMPORT_LINK____IMPORT_API__

type InfosUtilisateur = {
  id?: number;
  username?: string;
  email?: string;
  phone?: string;
  first_name?: string;
  last_name?: string;
  role?: string;
  is_phone_verified?: boolean;
  date_joined?: string;
};

__CHARGEUR__

// PATCH /auth/me/ avec refresh de token automatique ; renvoie la réponse brute
// { ok, statut, corps } pour afficher les erreurs DRF champ par champ.
async function envoyerPatch(
  donnees: Record<string, string>
): Promise<{ ok: boolean; statut: number; corps: unknown }> {
  const API_BASE = "http://localhost:8000/api/v1";
  const access = window.localStorage.getItem("hoolaare_access") || "";
  const entetes: Record<string, string> = { "Content-Type": "application/json" };
  if (access) entetes.Authorization = "Bearer " + access;
  let reponse = await fetch(API_BASE + "/auth/me/", {
    method: "PATCH",
    headers: entetes,
    body: JSON.stringify(donnees),
  });
  if (reponse.status === 401 && access) {
    const refresh = window.localStorage.getItem("hoolaare_refresh");
    if (refresh) {
      const rep = await fetch(API_BASE + "/auth/token/refresh/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh: refresh }),
      });
      if (rep.ok) {
        const jetons = (await rep.json()) as { access: string };
        window.localStorage.setItem("hoolaare_access", jetons.access);
        entetes.Authorization = "Bearer " + jetons.access;
        reponse = await fetch(API_BASE + "/auth/me/", {
          method: "PATCH",
          headers: entetes,
          body: JSON.stringify(donnees),
        });
      }
    }
  }
  let corps: unknown = null;
  try {
    corps = await reponse.json();
  } catch {
    corps = null;
  }
  return { ok: reponse.ok, statut: reponse.status, corps: corps };
}

function initiales(u: InfosUtilisateur): string {
  const prenom = (u.first_name || "").trim();
  const nom = (u.last_name || "").trim();
  if (prenom || nom) {
    return ((prenom[0] || "") + (nom[0] || "")).toUpperCase();
  }
  return (u.username || "?").slice(0, 2).toUpperCase();
}

function formatDate(iso?: string): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleDateString("fr-FR", {
      day: "numeric",
      month: "long",
      year: "numeric",
    });
  } catch {
    return iso;
  }
}

export default function PageProfil() {
  const router = useRouter();
  const [utilisateur, setUtilisateur] = useState<InfosUtilisateur | null>(null);
  const [charge, setCharge] = useState(true);

  const [mode, setMode] = useState<"lecture" | "edition">("lecture");
  const [prenom, setPrenom] = useState("");
  const [nom, setNom] = useState("");
  const [email, setEmail] = useState("");
  const [telephone, setTelephone] = useState("");
  const [erreurs, setErreurs] = useState<Record<string, string>>({});
  const [erreurGlobale, setErreurGlobale] = useState("");
  const [succes, setSucces] = useState("");
  const [enregistre, setEnregistre] = useState(false);

  useEffect(() => {
    chargerProfil()
      .then((u) => setUtilisateur(u))
      .catch(() => router.replace("/connexion"))
      .finally(() => setCharge(false));
  }, [router]);

  function ouvrirEdition() {
    setPrenom(utilisateur?.first_name || "");
    setNom(utilisateur?.last_name || "");
    setEmail(utilisateur?.email || "");
    setTelephone(utilisateur?.phone || "");
    setErreurs({});
    setErreurGlobale("");
    setSucces("");
    setMode("edition");
  }

  async function enregistrer(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setEnregistre(true);
    setErreurs({});
    setErreurGlobale("");
    setSucces("");
    try {
      const resultat = await envoyerPatch({
        first_name: prenom,
        last_name: nom,
        email: email,
        phone: telephone,
      });
      if (resultat.ok) {
        setSucces("Profil mis à jour.");
        try {
          setUtilisateur(await chargerProfil());
        } catch {
          // session expirée pendant la sauvegarde : on reste sur la fiche
        }
        setMode("lecture");
      } else {
        const corps = (resultat.corps || {}) as Record<string, unknown>;
        const parChamp: Record<string, string> = {};
        let globale = "";
        for (const [cle, valeur] of Object.entries(corps)) {
          const message = Array.isArray(valeur)
            ? valeur.join(" ")
            : typeof valeur === "string"
              ? valeur
              : "";
          if (!message) continue;
          if (["first_name", "last_name", "email", "phone"].includes(cle)) {
            parChamp[cle] = message;
          } else {
            globale = globale ? globale + " " + message : message;
          }
        }
        setErreurs(parChamp);
        setErreurGlobale(
          globale || "Erreur " + resultat.statut + " : modification refusée."
        );
      }
    } catch {
      setErreurGlobale("Réseau inaccessible : vérifiez que le backend est lancé.");
    }
    setEnregistre(false);
  }

  return (
    <main className="h-page">
__BLOC_NAV__
      <div__GRAD_HERO_CLASSE__>
        <h1 className="h-title">Mon profil</h1>
        <p className="h-mut">
          {mode === "lecture"
            ? "Vos informations personnelles."
            : "Modifiez vos informations puis enregistrez."}
        </p>
      </div>

      {charge ? (
        <p className="h-mut">Chargement...</p>
      ) : mode === "lecture" && utilisateur ? (
        <section className="h-profil">
          <div className="h-profil-entete">
            <span className="h-avatar">{initiales(utilisateur)}</span>
            <div className="h-profil-entete-infos">
              <strong>{utilisateur.username}</strong>
              <div className="h-profil-badges">
                {utilisateur.role ? (
                  <span className="h-badge">{utilisateur.role}</span>
                ) : null}
                {utilisateur.is_phone_verified ? (
                  <span className="h-badge h-badge-verifiee">Téléphone vérifié</span>
                ) : (
                  <span className="h-badge h-badge-en_attente">
                    Téléphone non vérifié
                  </span>
                )}
              </div>
            </div>
          </div>

          <dl className="h-profil-champs">
            <div className="h-profil-champ">
              <dt className="h-profil-nom">Prénom</dt>
              <dd className="h-profil-valeur">{utilisateur.first_name || "—"}</dd>
            </div>
            <div className="h-profil-champ">
              <dt className="h-profil-nom">Nom</dt>
              <dd className="h-profil-valeur">{utilisateur.last_name || "—"}</dd>
            </div>
            <div className="h-profil-champ">
              <dt className="h-profil-nom">Email</dt>
              <dd className="h-profil-valeur">{utilisateur.email || "—"}</dd>
            </div>
            <div className="h-profil-champ">
              <dt className="h-profil-nom">Téléphone</dt>
              <dd className="h-profil-valeur">{utilisateur.phone || "—"}</dd>
            </div>
            <div className="h-profil-champ">
              <dt className="h-profil-nom">Membre depuis</dt>
              <dd className="h-profil-valeur">{formatDate(utilisateur.date_joined)}</dd>
            </div>
          </dl>

          <div className="h-profil-actions">
            <button type="button" className="h-btn" onClick={ouvrirEdition}>
              Modifier
            </button>
          </div>

          {succes ? <p className="h-succes">{succes}</p> : null}
        </section>
      ) : mode === "edition" ? (
        <form className="h-profil" onSubmit={enregistrer}>
          {erreurGlobale ? <p className="h-erreur">{erreurGlobale}</p> : null}

          <label className="h-label">
            Prénom
            <input
              className="h-input"
              value={prenom}
              onChange={(e) => setPrenom(e.target.value)}
              placeholder="Votre prénom"
            />
            {erreurs.first_name ? (
              <span className="h-champ-erreur">{erreurs.first_name}</span>
            ) : null}
          </label>

          <label className="h-label">
            Nom
            <input
              className="h-input"
              value={nom}
              onChange={(e) => setNom(e.target.value)}
              placeholder="Votre nom"
            />
            {erreurs.last_name ? (
              <span className="h-champ-erreur">{erreurs.last_name}</span>
            ) : null}
          </label>

          <label className="h-label">
            Email
            <input
              className="h-input"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="exemple@mail.com"
            />
            {erreurs.email ? (
              <span className="h-champ-erreur">{erreurs.email}</span>
            ) : null}
          </label>

          <label className="h-label">
            Téléphone
            <input
              className="h-input"
              value={telephone}
              onChange={(e) => setTelephone(e.target.value)}
              placeholder="+221 77 123 45 67"
            />
            {erreurs.phone ? (
              <span className="h-champ-erreur">{erreurs.phone}</span>
            ) : null}
          </label>

          <div className="h-profil-actions">
            <button type="submit" className="h-btn" disabled={enregistre}>
              {enregistre ? "Enregistrement..." : "Enregistrer"}
            </button>
            <button
              type="button"
              className="h-btn h-btn-sec"
              onClick={() => setMode("lecture")}
              disabled={enregistre}
            >
              Annuler
            </button>
          </div>
        </form>
      ) : null}
    </main>
  );
}
'''

PAGE = (PAGE
        .replace("__IMPORT_LINK__", IMPORT_LINK)
        .replace("__IMPORT_API__", IMPORT_API)
        .replace("__CHARGEUR__", CHARGEUR)
        .replace("__BLOC_NAV__", BLOC_NAV)
        .replace("__GRAD_HERO_CLASSE__", " className=\"h-profil-hero" + ((" " + GRAD_HERO) if GRAD_HERO else "") + "\""))

for jeton in ("__IMPORT_API__", "__CHARGEUR__", "__BLOC_NAV__", "__GRAD_HERO_CLASSE__", "__IMPORT_LINK__"):
    if jeton in PAGE:
        print("  [WARN] placeholder non résolu : " + jeton)

try:
    chemin_page.parent.mkdir(parents=True, exist_ok=True)
    if chemin_page.exists():
        sauvegarder(chemin_page)
    ecrire_brut(chemin_page, PAGE)
    print("  [OK] page écrite (lecture + édition + dégradé accueil) : "
          + str(chemin_page.relative_to(RACINE)))
    RECAP.append("D) page /profile réécrite (lecture + édition, bandeau dégradé)")
except Exception as erreur:
    RECAP.append("D) écriture de page.tsx impossible : " + repr(erreur))
    print("  [WARN] écriture impossible : " + repr(erreur))

# ----------------------------------------------------------------------
# E) styles « Lot 26 » : le profil reprend l'accent de l'accueil
# ----------------------------------------------------------------------
print("== E) styles du profil (Lot 26) ==")
BLOC_CSS_26 = """
/* ===== Lot 26 — /profile : style accueil (dégradé subtil, accent __FAMILLE__-__NUANCE__) ===== */
.h-profil-hero {
  padding: 22px 24px;
  border-radius: 16px;
  margin-bottom: 20px;
__FOND_HERO__
}

.h-profil {
  border-radius: 16px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.08);
}

.h-avatar {
  background: linear-gradient(135deg, __ACCENT__ 0%, __ACCENT_FONCE__ 100%);
}

.h-profil-actions .h-btn {
  background: __ACCENT__;
}

.h-profil-actions .h-btn:hover {
  background: __ACCENT_FONCE__;
}

.h-profil-badges .h-badge {
  background: #f1f5f9;
  color: #475569;
}

.h-profil-badges .h-badge-verifiee {
  background: __CLAIR__;
  color: __ACCENT_FONCE__;
}

.h-profil-badges .h-badge-en_attente {
  background: #fef9c3;
  color: #854d0e;
}
"""
fond_hero = "" if GRAD_HERO else "  background: " + GRAD_CSS + ";"
bloc26 = (BLOC_CSS_26
          .replace("__FOND_HERO__", fond_hero)
          .replace("__ACCENT__", ACCENT)
          .replace("__ACCENT_FONCE__", ACCENT_FONCE)
          .replace("__CLAIR__", CLAIR)
          .replace("__FAMILLE__", famille)
          .replace("__NUANCE__", nuance))

try:
    texte_cible = lire(cible)
    eolc = eol_de(texte_cible)
    nouveau_bloc = bloc26.strip("\n").replace("\n", eolc)
    idx = texte_cible.find("/* ===== Lot 26")
    if idx != -1:
        # bloc déjà présent : régénéré en place (l'accent peut avoir changé)
        fin = texte_cible.find("/* =====", idx + 12)
        if fin == -1:
            fin = len(texte_cible)
        sauvegarder(cible)
        ecrire_brut(cible, texte_cible[:idx].rstrip("\r\n") + eolc + eolc
                    + nouveau_bloc + eolc + texte_cible[fin:].lstrip("\r\n"))
        print("  [OK] styles Lot 26 régénérés dans " + cible.name
              + " (accent actualisé).")
        RECAP.append("E) styles Lot 26 (profil style accueil) régénérés dans " + cible.name)
    else:
        sauvegarder(cible)
        ecrire_brut(cible, texte_cible.rstrip("\r\n") + eolc + eolc
                    + nouveau_bloc + eolc)
        print("  [OK] styles Lot 26 ajoutés à " + cible.name
              + (" (fond dégradé CSS)" if fond_hero else " (dégradé via classes Tailwind récoltées)"))
        RECAP.append("E) styles Lot 26 (profil style accueil) ajoutés à " + cible.name)
except Exception as erreur:
    RECAP.append("E) écriture CSS impossible : " + repr(erreur))
    print("  [WARN] écriture impossible : " + repr(erreur))

# ----------------------------------------------------------------------
# F) auto-contrôles + récapitulatif
# ----------------------------------------------------------------------
print("== F) auto-contrôles ==")
problemes = []
try:
    final = lire(cible)
    final_sels = {sel for sel, _ in regles_de(final)}
    for attendu in (".h-page", ".h-label", ".h-input,.h-select,.h-textarea",
                    ".h-btn", ".h-profil", ".h-avatar", ".h-profil-actions",
                    ".h-champ-erreur", ".h-profil-hero", ".h-nav"):
        if attendu not in final_sels:
            problemes.append(attendu.replace(",", ", ") + " absent de " + cible.name)
except Exception as erreur:
    problemes.append("lecture finale de " + cible.name + " impossible : " + repr(erreur))
try:
    t = lire(layout_racine)
    if not MOTIF_IMPORT_CSS.search(t):
        problemes.append("le layout racine n'importe aucune feuille CSS")
except Exception:
    pass
try:
    tp = lire(chemin_page)
    if "__" in tp and re.search(r"__[A-Z_]+__", tp):
        problemes.append("placeholders non résolus dans page.tsx")
    if 'import "' in tp and ".css" in tp.split('import "')[1][:40]:
        problemes.append("la page importe encore un CSS en local")
except Exception:
    problemes.append("page.tsx introuvable ou illisible")
for p in FRONT.rglob("*.tsx"):
    if est_exclu(p):
        continue
    try:
        if re.search(r'import\s+["\'][^"\']*hoolaare\.css["\']', lire(p)):
            problemes.append("import hoolaare.css restant : " + str(p.relative_to(RACINE)))
    except Exception:
        continue

if problemes:
    for pb in problemes:
        print("  [WARN] " + pb)
        RECAP.append("F) " + pb)
else:
    print("  [OK] design system complet dans " + cible.name
          + " ; layout branché ; aucun import hoolaare.css restant ; page OK.")

print("")
print("====================  RÉCAPITULATIF LOT 26  ====================")
for ligne in RECAP:
    print("  - " + ligne)
print("")
print("Ce qui change pour vous :")
print("  1. UN SEUL fichier de styles : " + cible.name + " (chargé par le layout racine,")
print("     donc appliqué partout — plus jamais de page sans style).")
print("  2. hoolaare.css n'existe plus : contenu fusionné puis retiré (.bak_lot26).")
print("  3. Tailwind (votre nav, vos pages) continue de fonctionner à l'identique :")
print("     les classes h-* et Tailwind coexistent dans la même feuille.")
print("  4. /profile : lecture + édition, bandeau avec le MÊME dégradé que l'accueil")
print("     + accent " + famille + "-" + nuance + " récolté sur votre page d'accueil.")
print("")
print("À faire maintenant :")
print("  1. ARRÊTEZ « npm run dev » (Ctrl+C) puis relancez-le (cache Turbopack).")
print("  2. Rechargez http://localhost:3000/profile avec Ctrl+Shift+R.")
print("  3. Testez : Modifier -> changer le téléphone -> Enregistrer -> « Profil mis à jour. »")
if problemes:
    print("")
    print("Des [WARN] subsistent : envoyez-moi la SORTIE COMPLÈTE du script.")
print("================================================================")