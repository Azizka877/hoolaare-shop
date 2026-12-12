# -*- coding: utf-8 -*-
"""
lot24_profil_etape2.py — Étape 2 / 4 de la page /profil : FRONT en lecture seule.
VERSION 2 (tolérante) : corrige les deux blocages de la v1.

À placer À LA RACINE du monorepo (~/Desktop/ecommerce/hoolaare-shop/) puis :
    python lot24_profil_etape2.py

Nécessite l'étape 1 (lot23) déjà appliquée : le GET /me/ renvoie first_name
et last_name.

Ce que le script fait (chaque fichier modifié est gardé en .bak_lot24) :

  A. interface Utilisateur : ajout de first_name / last_name
     -> v2 cherche l'interface (ou le type) « Utilisateur » dans TOUS les .ts/.tsx
        du front (plus seulement lib/api.ts), supporte les champs imbriqués
        et les retours à la ligne Windows (CRLF).
  B. localisation de hoolaare.css où qu'il soit dans le front
     -> le chemin d'import de la page est calculé automatiquement
        (la v1 supposait app/hoolaare.css : d'où le crash chez toi).
  C. app/profile/page.tsx : page « Mon profil » en lecture seule :
     - avatar avec initiales, badges rôle + téléphone vérifié
     - prénom, nom, email, téléphone, date d'inscription
     - non connecté -> redirection automatique vers /connexion
     (réécrit avec le BON chemin d'import si la v1 l'avait mal rédigé)
  D. styles « Lot 24 » ajoutés À LA FIN du CSS trouvé (aucune classe modifiée).

Aucune étape ne fait planter le script : en cas d'imprévu il affiche [WARN]
et continue, puis un récapitulatif liste tout.

Ensuite, pour vérifier :
    backend : python manage.py runserver        (port 8000)
    front   : npm run dev                       (port 3000)
    puis connectez-vous et ouvrez http://localhost:3000/profile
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
LIB = FRONT / "src" / "lib"
if not APP.is_dir():
    APP = FRONT / "app"
    LIB = FRONT / "lib"
if not APP.is_dir():
    print("ERREUR : dossier app/ introuvable dans " + FRONT.name + ".")
    sys.exit(1)

EXCLUS = ("node_modules", ".next", ".git", "dist", ".turbo")


def sauvegarder(chemin: Path) -> None:
    bak = chemin.with_name(chemin.name + ".bak_lot24")
    if not bak.exists():
        shutil.copy2(chemin, bak)
    print(f"    sauvegarde : {bak.relative_to(RACINE)}")


def lire(chemin: Path) -> str:
    """Lecture SANS traduction des fins de ligne (préserve CRLF Windows)."""
    with open(chemin, "r", encoding="utf-8", newline="") as f:
        return f.read()


def ecrire_brut(chemin: Path, contenu: str) -> None:
    """Écriture SANS traduction des fins de ligne."""
    with open(chemin, "w", encoding="utf-8", newline="") as f:
        f.write(contenu)


def fichiers_code():
    for motif in ("*.ts", "*.tsx"):
        for chemin in FRONT.rglob(motif):
            if not any(part in EXCLUS for part in chemin.parts):
                yield chemin


def fermeture_accolade(texte: str, ouverture: int) -> int:
    """Position de l'accolade fermante qui correspond à celle en « ouverture »."""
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
# A) interface Utilisateur : + first_name / last_name
# ----------------------------------------------------------------------
print("== A) interface Utilisateur ==")
MOTIF = re.compile(
    r"(?:export\s+)?interface\s+Utilisateur\b[^{]*\{"
    r"|(?:export\s+)?type\s+Utilisateur\s*=\s*\{"
)
fait = False
for chemin in fichiers_code():
    try:
        texte = lire(chemin)
    except Exception:
        continue
    m = MOTIF.search(texte)
    if not m:
        continue
    fin = fermeture_accolade(texte, m.end() - 1)
    if fin == -1:
        print(f"  [WARN] accolade non fermée dans {chemin.relative_to(RACINE)} — à la main :")
        print("         first_name: string;  last_name: string;")
        break
    bloc = texte[m.start() : fin + 1]
    if "first_name" in bloc:
        print(f"  [SKIP] Utilisateur a déjà first_name / last_name ({chemin.relative_to(RACINE)}).")
        fait = True
        break
    eol = "\r\n" if "\r\n" in texte else "\n"
    insertion = eol + "  first_name: string;" + eol + "  last_name: string;"
    sauvegarder(chemin)
    ecrire_brut(chemin, texte[: m.end()] + insertion + texte[m.end() :])
    print(f"  [OK] Utilisateur : + first_name / last_name ({chemin.relative_to(RACINE)})")
    fait = True
    break

if not fait:
    RECAP.append("A) interface Utilisateur NON trouvée — à ajouter à la main :")
    RECAP.append("     first_name: string;  last_name: string;")
    print("  [WARN] interface (ou type) Utilisateur introuvable dans tout le front.")
    print("         La page fonctionnera quand même, mais sans prénom/nom typés.")

# ----------------------------------------------------------------------
# B) localisation de hoolaare.css
# ----------------------------------------------------------------------
print("== B) localisation de hoolaare.css ==")
candidats_css = [
    c
    for c in FRONT.rglob("hoolaare.css")
    if not any(part in EXCLUS for part in c.parts)
]
if candidats_css:
    chemin_css = next(
        (c for c in candidats_css if APP.resolve() in c.resolve().parents),
        candidats_css[0],
    )
    print(f"  [OK] CSS trouvé : {chemin_css.relative_to(RACINE)}")
else:
    chemin_css = APP / "hoolaare.css"
    print(f"  [WARN] aucun hoolaare.css trouvé — il sera créé : {chemin_css.relative_to(RACINE)}")

# ----------------------------------------------------------------------
# C) app/profile/page.tsx (import calculé d'après le vrai chemin du CSS)
# ----------------------------------------------------------------------
print("== C) app/profile/page.tsx ==")
chemin = APP / "profile" / "page.tsx"

relatif = os.path.relpath(chemin_css.resolve(), chemin.parent.resolve())
IMPORT_CSS = Path(relatif).as_posix()
if not IMPORT_CSS.startswith("."):
    IMPORT_CSS = "./" + IMPORT_CSS
print(f"  -> import CSS calculé : « {IMPORT_CSS} »")

PAGE = '''"use client";

// Lot 24 — Étape 2 : page /profile en lecture seule (CDC §6 : gestion du profil).
// Non connecté -> redirection automatique vers /connexion.
// L'édition (bouton « Modifier » -> PATCH /me/) arrive à l'étape 3 (lot25).

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Utilisateur, profil } from "../../lib/api";
import "IMPORT_CSS_A_REMPLACER";

function initiales(u: Utilisateur): string {
  const prenom = (u.first_name || "").trim();
  const nom = (u.last_name || "").trim();
  if (prenom || nom) {
    return ((prenom[0] || "") + (nom[0] || "")).toUpperCase();
  }
  return u.username.slice(0, 2).toUpperCase();
}

function formatDate(iso: string): string {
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
  const [utilisateur, setUtilisateur] = useState<Utilisateur | null>(null);
  const [charge, setCharge] = useState(true);

  useEffect(() => {
    profil()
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
                <span className="h-badge">{utilisateur.role}</span>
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

          <p className="h-mut" style={{ marginBottom: 0 }}>
            Pour modifier ces informations, attendez le lot 25 (mode édition).
          </p>
        </section>
      ) : null}
    </main>
  );
}
'''.replace("IMPORT_CSS_A_REMPLACER", IMPORT_CSS)

chemin.parent.mkdir(parents=True, exist_ok=True)
chemin.write_text(PAGE, encoding="utf-8")
print(f"  [OK] {chemin.relative_to(RACINE)} écrit (page lecture seule)")
print(f"       import CSS utilisé : « {IMPORT_CSS} »")

# ----------------------------------------------------------------------
# D) styles du profil ajoutés au CSS trouvé
# ----------------------------------------------------------------------
print("== D) styles hoolaare.css ==")
BLOC_CSS = '''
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
'''
try:
    texte = lire(chemin_css)
    if "/* Lot 24" in texte:
        print("  [SKIP] styles Lot 24 déjà présents (idempotent).")
    else:
        sauvegarder(chemin_css)
        eol_css = "\r\n" if "\r\n" in texte else "\n"
        ecrire_brut(chemin_css, texte.rstrip("\r\n") + eol_css + BLOC_CSS.replace("\n", eol_css))
        print(f"  [OK] styles « Lot 24 » ajoutés à {chemin_css.relative_to(RACINE)}")
except Exception as erreur:
    RECAP.append(f"D) CSS : échec d'écriture ({erreur}) — ajoutez les styles h-profil à la main.")
    print(f"  [WARN] écriture CSS impossible : {erreur}")

# ----------------------------------------------------------------------
# Récapitulatif
# ----------------------------------------------------------------------
print()
print("=" * 64)
if RECAP:
    print("POINTS À VÉRIFIER MANUELLEMENT :")
    for ligne in RECAP:
        print("  " + ligne)
    print("-" * 64)
print("Étape 2 terminée. Vérification :")
print("  1. backend lancé (port 8000) + npm run dev (port 3000)")
print("  2. connecté    -> http://localhost:3000/profile affiche la fiche")
print("  3. déconnecté  -> redirection vers /connexion")
print("Étape suivante (lot25) : bouton « Modifier » + formulaire PATCH.")
print("=" * 64)