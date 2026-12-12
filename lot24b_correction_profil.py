# -*- coding: utf-8 -*-
"""
lot24b_correction_profil.py — CORRECTIF de l'étape 2 (page /profile, lecture seule).

À placer À LA RACINE du monorepo (~/Desktop/ecommerce/hoolaare-shop/) puis :
    python lot24b_correction_profil.py

Pourquoi ce correctif : la v1 de lot24 supposait des chemins exacts
(frontend/src/app/hoolaare.css et frontend/src/lib/api.ts) qui ne
correspondent pas à votre dépôt réel -> WARN interface + FileNotFoundError,
et la page était écrite avec un import CSS cassé.

Ce correctif ne suppose PLUS RIEN :

  A. interface Utilisateur : ajout tolérant de first_name / last_name
     (cherche dans TOUS les .ts/.tsx du front, interface OU type, CRLF OK).
     Échec = simple WARN : la page n'en dépend plus (typage local).
  B. client API : retrouve la fonction « profil » où qu'elle soit et calcule
     le chemin d'import correct. Introuvable -> la page embarque son propre
     appel fetch (aucune dépendance).
  C. CSS : cherche TOUS les .css du front et choisit celui du design system
     (celui qui contient .h-nav). Aucun -> il est CRÉÉ (la v1 plantait ici).
  D. app/profile/page.tsx réécrite (lecture seule) avec :
     - type local tolérant (compile même sans interface Utilisateur)
     - avatar initiales, badges rôle / téléphone, date en français
     - garde : non connecté -> redirection /connexion
  E. styles « Lot 24 » (.h-profil, .h-avatar...) ajoutés au CSS choisi/créé.
  F. auto-contrôle : vérifie que le CSS référencé existe et contient les
     styles, qu'aucun placeholder ne reste.

Chaque fichier modifié est gardé en .bak_lot24b. Idempotent : relançable.
Aucune étape ne fait planter le script : imprévu -> [WARN] + récapitulatif.

Vérification ensuite :
    backend : python manage.py runserver   (port 8000)
    front   : npm run dev                  (port 3000)
    connecté    -> http://localhost:3000/profile : fiche affichée
    déconnecté  -> redirection vers /connexion
"""
import os
import re
import shutil
import sys
from pathlib import Path

RACINE = Path.cwd()
RECAP = []

FRONT = None
for candidat in ("frontend", "front", "web"):
    if (RACINE / candidat).is_dir() and (RACINE / candidat / "package.json").is_file():
        FRONT = RACINE / candidat
        break
if FRONT is None:
    print("ERREUR : dossier frontend introuvable (frontend/, front/ ou web/).")
    sys.exit(1)

APP = FRONT / "src" / "app"
if not APP.is_dir():
    APP = FRONT / "app"
if not APP.is_dir():
    print("ERREUR : dossier app/ introuvable dans " + FRONT.name + ".")
    sys.exit(1)
print("Front détecté : " + str(FRONT.relative_to(RACINE)) + " | app : " + str(APP.relative_to(FRONT)))

EXCLUS = ("node_modules", ".next", ".git", "dist", ".turbo", "out", "build")


def sauvegarder(chemin: Path) -> None:
    bak = chemin.with_name(chemin.name + ".bak_lot24b")
    if not bak.exists():
        shutil.copy2(chemin, bak)
    print("    sauvegarde : " + str(bak.relative_to(RACINE)))


def lire(chemin: Path) -> str:
    """Lecture SANS traduction des fins de ligne (préserve CRLF Windows)."""
    with open(chemin, "r", encoding="utf-8", newline="") as f:
        return f.read()


def ecrire_brut(chemin: Path, contenu: str) -> None:
    with open(chemin, "w", encoding="utf-8", newline="") as f:
        f.write(contenu)


def fichiers_code():
    for motif in ("*.ts", "*.tsx"):
        for chemin in FRONT.rglob(motif):
            if not any(part in EXCLUS for part in chemin.parts):
                yield chemin


def fermeture_accolade(texte: str, ouverture: int) -> int:
    profondeur = 0
    for i in range(ouverture, len(texte)):
        if texte[i] == "{":
            profondeur += 1
        elif texte[i] == "}":
            profondeur -= 1
            if profondeur == 0:
                return i
    return -1


# ----------------------------------------------------------------------
# A) interface Utilisateur : + first_name / last_name (tolérant, best-effort)
# ----------------------------------------------------------------------
print("== A) interface Utilisateur ==")
# Attention : on ne doit matcher QUE la déclaration (accolade vite atteinte),
# jamais une phrase « interface Utilisateur ... » dans un commentaire.
MOTIF_INTER = re.compile(
    r"(?:export\s+)?interface\s+Utilisateur\s*(?:extends\s+[\w.]+)?\s*\{"
    r"|(?:export\s+)?type\s+Utilisateur\s*=\s*\{"
)
fait = False
try:
    for chemin in fichiers_code():
        try:
            texte = lire(chemin)
        except Exception:
            continue
        m = MOTIF_INTER.search(texte)
        if not m:
            continue
        fin = fermeture_accolade(texte, m.end() - 1)
        if fin == -1:
            print("  [WARN] accolade non fermée dans " + str(chemin.relative_to(RACINE)))
            break
        bloc = texte[m.start() : fin + 1]
        if "first_name" in bloc:
            print("  [SKIP] first_name / last_name déjà présents (" + str(chemin.relative_to(RACINE)) + ").")
            fait = True
            break
        eol = "\r\n" if "\r\n" in texte else "\n"
        insertion = eol + "  first_name: string;" + eol + "  last_name: string;"
        sauvegarder(chemin)
        ecrire_brut(chemin, texte[: m.end()] + insertion + texte[m.end() :])
        print("  [OK] + first_name / last_name dans " + str(chemin.relative_to(RACINE)))
        fait = True
        break
except Exception as erreur:
    print("  [WARN] patch interface impossible : " + repr(erreur))
if not fait:
    print("  [INFO] interface Utilisateur absente — la page utilisera son typage local tolérant.")
    RECAP.append("A) interface Utilisateur non trouvée/patchée — SANS conséquence :")
    RECAP.append("     la page /profile utilise un typage local tolérant (voir D).")

# ----------------------------------------------------------------------
# B) client API : fonction « profil » où qu'elle soit
# ----------------------------------------------------------------------
print("== B) client API (fonction profil) ==")
MOTIF_PROFIL = re.compile(
    r"export\s+(?:async\s+)?function\s+profil\b"
    r"|export\s+const\s+profil\b"
)
apimod = None
try:
    for chemin in fichiers_code():
        try:
            texte = lire(chemin)
        except Exception:
            continue
        if MOTIF_PROFIL.search(texte):
            apimod = chemin
            break
except Exception as erreur:
    print("  [WARN] recherche impossible : " + repr(erreur))

variante = "autonome"
if apimod is not None:
    print("  [OK] fonction profil trouvée : " + str(apimod.relative_to(RACINE)))
    variante = "import"
else:
    print("  [WARN] aucune fonction « profil » exportée trouvée dans le front.")
    print("         -> la page embarquera son propre appel fetch (autonome).")
    RECAP.append("B) client API introuvable : la page /profile utilise un fetch autonome.")
    RECAP.append("     Si votre client est ailleurs, dites-le moi pour aligner le lot 25.")

# ----------------------------------------------------------------------
# C) CSS du design system : détection scorée + création si absent
# ----------------------------------------------------------------------
print("== C) CSS du design system ==")


def choisir_css():
    candidats = []
    for c in FRONT.rglob("*.css"):
        if any(part in EXCLUS for part in c.parts):
            continue
        try:
            texte = lire(c)
        except Exception:
            continue
        score = 0
        if ".h-nav" in texte:
            score += 6
        if ".h-title" in texte:
            score += 3
        nom = c.name.lower()
        if "hoolaare" in nom:
            score += 3
        if "global" in nom:
            score += 2
        try:
            if APP.resolve() in c.resolve().parents:
                score += 1
        except Exception:
            pass
        candidats.append((score, c))
    if not candidats:
        return None
    candidats.sort(key=lambda t: (-t[0], str(t[1]).lower()))
    return candidats[0][1]


choix = None
try:
    choix = choisir_css()
except Exception as erreur:
    print("  [WARN] recherche CSS impossible : " + repr(erreur))

css_cree = False
if choix is not None:
    chemin_css = choix
    print("  [OK] CSS choisi : " + str(chemin_css.relative_to(RACINE)))
else:
    chemin_css = APP / "hoolaare.css"
    css_cree = True
    print("  [WARN] aucun .css trouvé dans tout le front.")
    print("       -> il sera créé : " + str(chemin_css.relative_to(RACINE)))

# ----------------------------------------------------------------------
# D) page /profile (lecture seule) — typage local tolérant
# ----------------------------------------------------------------------
print("== D) app/profile/page.tsx ==")
chemin_page = APP / "profile" / "page.tsx"

rel_css = os.path.relpath(chemin_css.resolve(), chemin_page.parent.resolve())
IMPORT_CSS = Path(rel_css).as_posix()
if not IMPORT_CSS.startswith("."):
    IMPORT_CSS = "./" + IMPORT_CSS
print("  -> import CSS calculé : \"" + IMPORT_CSS + "\"")

IMPORT_API = ""
CHARGEUR = ""
if variante == "import":
    rel_api = os.path.relpath(apimod.with_suffix("").resolve(), chemin_page.parent.resolve())
    chemin_api = Path(rel_api).as_posix()
    if not chemin_api.startswith("."):
        chemin_api = "./" + chemin_api
    IMPORT_API = 'import { profil } from "' + chemin_api + '";'
    CHARGEUR = """// Chargement via votre client API existant (fonction « profil » détectée).
function chargerProfil(): Promise<InfosUtilisateur> {
  return profil().then((u) => u as unknown as InfosUtilisateur);
}"""
else:
    CHARGEUR = """// Client API introuvable : chargement autonome avec le token stocké par la
// page de connexion (clés « hoolaare_access » / « hoolaare_refresh », lot 3).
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

PAGE = '''"use client";

// Lot 24b — Étape 2 : page /profile en lecture seule (CDC §6 : gestion du profil).
// Non connecté -> redirection automatique vers /connexion.
// Le typage est volontairement LOCAL et tolérant : la page ne dépend pas de
// l'interface « Utilisateur » de lib/api.ts (le « as unknown as » garantit la
// compilation quel que soit le nom des types chez vous).

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
__IMPORT_API__
import "__IMPORT_CSS__";

// Type local : tous les champs optionnels ; ce que le backend ne renvoie pas
// s'affiche simplement « — ».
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

  useEffect(() => {
    chargerProfil()
      .then((u) => setUtilisateur(u))
      .catch(() => router.replace("/connexion"))
      .finally(() => setCharge(false));
  }, [router]);

  return (
    <main className="h-page">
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

      <h1 className="h-title">Mon profil</h1>
      <p className="h-mut">Vos informations personnelles (lecture).</p>

      {charge ? (
        <p className="h-mut">Chargement...</p>
      ) : utilisateur ? (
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
        </section>
      ) : null}
    </main>
  );
}
'''.replace("__IMPORT_API__", IMPORT_API).replace("__IMPORT_CSS__", IMPORT_CSS).replace("__CHARGEUR__", CHARGEUR)

try:
    chemin_page.parent.mkdir(parents=True, exist_ok=True)
    if chemin_page.exists():
        sauvegarder(chemin_page)
    ecrire_brut(chemin_page, PAGE)
    print("  [OK] page écrite (lecture seule) : " + str(chemin_page.relative_to(RACINE)))
except Exception as erreur:
    RECAP.append("D) écriture de page.tsx impossible : " + repr(erreur))
    print("  [WARN] écriture impossible : " + repr(erreur))

# Vieux dossier profile écrit au mauvais endroit par la v1 ?
try:
    autre_app = (FRONT / "src" / "app") if APP.resolve() != (FRONT / "src" / "app").resolve() else (FRONT / "app")
    if autre_app.is_dir() and (autre_app / "profile").is_dir():
        RECAP.append("Dossier résiduel détecté : " + str((autre_app / 'profile').relative_to(RACINE)) + " — supprimez-le si votre app réelle est " + str(APP.relative_to(FRONT)))
except Exception:
    pass

# ----------------------------------------------------------------------
# E) styles « Lot 24 » dans le CSS choisi (créé si besoin)
# ----------------------------------------------------------------------
print("== E) styles du profil ==")
BLOC_CSS = """
/* Lot 24 — page /profile (lecture seule) */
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
try:
    if chemin_css.exists():
        texte = lire(chemin_css)
        if "/* Lot 24" in texte:
            print("  [SKIP] styles Lot 24 déjà présents (idempotent).")
        else:
            sauvegarder(chemin_css)
            eol_css = "\r\n" if "\r\n" in texte else "\n"
            ecrire_brut(chemin_css, texte.rstrip("\r\n") + eol_css + BLOC_CSS.replace("\n", eol_css))
            print("  [OK] styles « Lot 24 » ajoutés à " + str(chemin_css.relative_to(RACINE)))
    else:
        chemin_css.parent.mkdir(parents=True, exist_ok=True)
        ecrire_brut(chemin_css, "/* Styles Hoolaare Shop */\n" + BLOC_CSS)
        print("  [OK] CSS créé avec les styles Lot 24 : " + str(chemin_css.relative_to(RACINE)))
except Exception as erreur:
    RECAP.append("E) CSS : échec d'écriture (" + repr(erreur) + ") — ajoutez les styles h-profil à la main.")
    print("  [WARN] écriture CSS impossible : " + repr(erreur))

# ----------------------------------------------------------------------
# F) auto-contrôle
# ----------------------------------------------------------------------
print("== F) auto-contrôle ==")
problemes = []
try:
    txt = lire(chemin_page)
    for jeton in ("__IMPORT_API__", "__IMPORT_CSS__", "__CHARGEUR__"):
        if jeton in txt:
            problemes.append("placeholder résiduel dans page.tsx : " + jeton)
    cible = (chemin_page.parent / IMPORT_CSS.replace("/", os.sep)).resolve()
    if not cible.is_file():
        problemes.append("CSS référencé introuvable : " + str(cible))
    elif "/* Lot 24" not in lire(cible):
        problemes.append("styles Lot 24 absents du CSS : " + str(cible))
    if variante == "import" and apimod is not None and not apimod.is_file():
        problemes.append("module API introuvable : " + str(apimod))
except Exception as erreur:
    problemes.append("auto-contrôle impossible : " + repr(erreur))

if problemes:
    for p in problemes:
        RECAP.append("F) " + p)
        print("  [ECHEC] " + p)
else:
    print("  [OK] page.tsx écrite, import CSS résolu, styles présents.")

# ----------------------------------------------------------------------
# Récapitulatif
# ----------------------------------------------------------------------
print()
print("=" * 64)
if RECAP:
    print("POINTS À VÉRIFIER (non bloquants) :")
    for ligne in RECAP:
        print("  " + ligne)
    print("-" * 64)
print("Étape 2 corrigée. Vérification :")
print("  1. backend lancé (port 8000) + npm run dev (port 3000)")
print("  2. connecté    -> http://localhost:3000/profile : fiche affichée")
print("  3. déconnecté  -> redirection vers /connexion")
print("Étape suivante : python lot25_profil_etape3.py (mode édition).")
print("=" * 64)