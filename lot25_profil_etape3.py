# -*- coding: utf-8 -*-
"""
lot25_profil_etape3.py — Étape 3 / 4 de la page /profile : MODE ÉDITION (CDC §6).

À placer À LA RACINE du monorepo (~/Desktop/ecommerce/hoolaare-shop/) puis :
    python lot25_profil_etape3.py

Prérequis : étape 1 (lot23) appliquée côté backend (PATCH /api/v1/auth/me/).
Le script vérifie la présence de MonProfilSerializer et vous prévient sinon.

Ce que le script fait (fichiers modifiés gardés en .bak_lot25) :

  A. contrôles : backend lot23 détecté ? CSS du design system localisé
     (celui qui contient .h-nav) ? client API (fonction « profil ») localisé ?
  B. app/profile/page.tsx réécrite COMPLÈTE (lecture + édition) :
     - fiche : avatar initiales, badges rôle / téléphone, date française
     - bouton « Modifier » -> formulaire prénom / nom / email / téléphone
     - PATCH /api/v1/auth/me/ avec refresh de token automatique
     - erreurs DRF champ par champ sous chaque input + message global
     - message de succès puis retour en mode lecture (fiche rechargée)
     - « Annuler » pour revenir sans enregistrer
     - non connecté -> redirection /connexion
     Le PATCH est embarqué dans la page (aucune modification de lib/api.ts,
     donc aucun risque côté client API) ; le typage est local et tolérant.
  C. styles : bloc « Lot 25 » (.h-profil-actions, .h-champ-erreur) ajouté au
     CSS choisi ; le bloc « Lot 24 » est remis s'il manque (idempotent).
     La page RÉUTILISE vos classes existantes : h-label, h-input, h-btn,
     h-btn-sec, h-erreur, h-succes.
  D. lien « Mon profil » ajouté à la fin du menu (h-nav-liens) de toutes les
     autres pages qui en ont un — tolérant : page sans menu ou déjà à jour
     = simplement ignorée.
  E. auto-contrôle + récapitulatif.

Aucune étape ne fait planter le script : imprévu -> [WARN] + récapitulatif.

Vérification ensuite (backend port 8000 + front port 3000) :
    http://localhost:3000/profile -> « Modifier » -> changer le prénom ->
    « Enregistrer » -> message vert « Profil mis à jour. » + fiche actualisée.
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


def sauvegarder(chemin: Path, suffixe: str = ".bak_lot25") -> None:
    bak = chemin.with_name(chemin.name + suffixe)
    if not bak.exists():
        shutil.copy2(chemin, bak)
    print("    sauvegarde : " + str(bak.relative_to(RACINE)))


def lire(chemin: Path) -> str:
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


# ----------------------------------------------------------------------
# A) contrôles préalables
# ----------------------------------------------------------------------
print("== A) contrôles ==")

# A.1 backend lot23 (MonProfilSerializer) ?
lot23_ok = False
backend = RACINE / "backend"
if backend.is_dir():
    for chemin in backend.rglob("serializers.py"):
        if any(part in EXCLUS for part in chemin.parts):
            continue
        try:
            if "MonProfilSerializer" in lire(chemin):
                lot23_ok = True
                print("  [OK] backend : MonProfilSerializer trouvé (" + str(chemin.relative_to(RACINE)) + ")")
                break
        except Exception:
            continue
if not lot23_ok:
    print("  [WARN] MonProfilSerializer non trouvé dans backend/ :")
    print("         le PATCH renverra 405 tant que le lot23 n'est pas appliqué.")
    RECAP.append("A) lot23 (backend) non détecté — appliquez lot23 avant de tester le PATCH.")

# A.2 client API : fonction « profil » ?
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
    print("  [WARN] recherche client API impossible : " + repr(erreur))
if apimod is not None:
    print("  [OK] client API : " + str(apimod.relative_to(RACINE)))
else:
    print("  [WARN] fonction « profil » introuvable : la page utilisera un fetch autonome.")
    RECAP.append("A) client API introuvable : la page /profile utilisera un fetch autonome.")

# A.3 CSS du design system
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


css_cree = False
try:
    choix = choisir_css()
except Exception as erreur:
    choix = None
    print("  [WARN] recherche CSS impossible : " + repr(erreur))
if choix is not None:
    chemin_css = choix
    print("  [OK] CSS du design system : " + str(chemin_css.relative_to(RACINE)))
else:
    chemin_css = APP / "hoolaare.css"
    css_cree = True
    print("  [WARN] aucun .css trouvé : il sera créé : " + str(chemin_css.relative_to(RACINE)))

# ----------------------------------------------------------------------
# B) page /profile : lecture + édition
# ----------------------------------------------------------------------
print("== B) app/profile/page.tsx (mode édition) ==")
chemin_page = APP / "profile" / "page.tsx"

rel_css = os.path.relpath(chemin_css.resolve(), chemin_page.parent.resolve())
IMPORT_CSS = Path(rel_css).as_posix()
if not IMPORT_CSS.startswith("."):
    IMPORT_CSS = "./" + IMPORT_CSS
print("  -> import CSS calculé : \"" + IMPORT_CSS + "\"")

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

// Lot 25 — Étape 3 : page /profile avec mode édition (CDC §6 : gestion du profil).
// - Lecture : fiche (avatar, badges, champs, date en français).
// - Édition : bouton « Modifier » -> formulaire (prénom, nom, email, téléphone)
//   -> PATCH /api/v1/auth/me/ (lot23) -> erreurs champ par champ ou succès.
// - Non connecté -> redirection automatique vers /connexion.
// Le typage est LOCAL et tolérant (aucune dépendance à une interface exportée),
// et le PATCH est embarqué ici : lib/api.ts n'est pas modifié par ce lot.

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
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

// PATCH /auth/me/ avec refresh de token automatique ; renvoie la réponse brute
// { ok, statut, corps } pour que la page affiche les erreurs DRF champ par champ.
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

  // Mode édition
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
      <p className="h-mut">
        {mode === "lecture"
          ? "Vos informations personnelles."
          : "Modifiez vos informations puis enregistrez."}
      </p>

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
'''.replace("__IMPORT_API__", IMPORT_API).replace("__IMPORT_CSS__", IMPORT_CSS).replace("__CHARGEUR__", CHARGEUR)

try:
    chemin_page.parent.mkdir(parents=True, exist_ok=True)
    if chemin_page.exists():
        sauvegarder(chemin_page)
    ecrire_brut(chemin_page, PAGE)
    print("  [OK] page écrite (lecture + édition) : " + str(chemin_page.relative_to(RACINE)))
except Exception as erreur:
    RECAP.append("B) écriture de page.tsx impossible : " + repr(erreur))
    print("  [WARN] écriture impossible : " + repr(erreur))

# ----------------------------------------------------------------------
# C) styles : Lot 25 (+ Lot 24 remis s'il manque)
# ----------------------------------------------------------------------
print("== C) styles ==")
BLOC_CSS_24 = """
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
BLOC_CSS_25 = """
/* Lot 25 — page /profile (mode édition) */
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
try:
    if chemin_css.exists():
        texte = lire(chemin_css)
        eol_css = "\r\n" if "\r\n" in texte else "\n"
        ajouts = ""
        if "/* Lot 24" not in texte:
            ajouts += BLOC_CSS_24.replace("\n", eol_css)
        if "/* Lot 25" not in texte:
            ajouts += BLOC_CSS_25.replace("\n", eol_css)
        if ajouts:
            sauvegarder(chemin_css)
            ecrire_brut(chemin_css, texte.rstrip("\r\n") + eol_css + ajouts)
            print("  [OK] styles ajoutés à " + str(chemin_css.relative_to(RACINE)))
        else:
            print("  [SKIP] styles Lot 24 / Lot 25 déjà présents (idempotent).")
    else:
        chemin_css.parent.mkdir(parents=True, exist_ok=True)
        ecrire_brut(chemin_css, "/* Styles Hoolaare Shop */" + BLOC_CSS_24 + BLOC_CSS_25)
        print("  [OK] CSS créé avec les styles Lot 24 + Lot 25 : " + str(chemin_css.relative_to(RACINE)))
except Exception as erreur:
    RECAP.append("C) CSS : échec d'écriture (" + repr(erreur) + ").")
    print("  [WARN] écriture CSS impossible : " + repr(erreur))

# ----------------------------------------------------------------------
# D) lien « Mon profil » dans les menus des autres pages (tolérant)
# ----------------------------------------------------------------------
print("== D) liens « Mon profil » dans les menus ==")
MOTIF_NAV = re.compile(r'(<div\s+className=["\']h-nav-liens["\']>)(.*?)(</div>)', re.DOTALL)
mis_a_jour = 0
ignores = 0
try:
    for chemin in APP.rglob("page.tsx"):
        rel = chemin.relative_to(APP).as_posix()
        if rel == "profile/page.tsx":
            continue
        try:
            texte = lire(chemin)
        except Exception:
            continue
        if 'href="/profile"' in texte:
            ignores += 1
            continue
        if "next/link" not in texte:
            ignores += 1
            continue
        m = MOTIF_NAV.search(texte)
        if not m:
            ignores += 1
            continue
        eol = "\r\n" if "\r\n" in texte else "\n"
        nouveau = (
            m.group(1)
            + m.group(2).rstrip("\r\n \t")
            + eol
            + '          <Link href="/profile">Mon profil</Link>'
            + eol
            + "        "
            + m.group(3)
        )
        sauvegarder(chemin)
        ecrire_brut(chemin, texte[: m.start()] + nouveau + texte[m.end() :])
        mis_a_jour += 1
        print("  [OK] menu mis à jour : " + str(chemin.relative_to(RACINE)))
except Exception as erreur:
    RECAP.append("D) mise à jour des menus impossible : " + repr(erreur))
    print("  [WARN] " + repr(erreur))
print("  -> " + str(mis_a_jour) + " page(s) mise(s) à jour, " + str(ignores) + " ignorée(s).")
if mis_a_jour == 0:
    RECAP.append("D) aucun menu h-nav-liens trouvé : ajoutez à la main <Link href=\"/profile\">Mon profil</Link> dans vos menus.")

# ----------------------------------------------------------------------
# E) auto-contrôle
# ----------------------------------------------------------------------
print("== E) auto-contrôle ==")
problemes = []
try:
    txt = lire(chemin_page)
    for jeton in ("__IMPORT_API__", "__IMPORT_CSS__", "__CHARGEUR__"):
        if jeton in txt:
            problemes.append("placeholder résiduel dans page.tsx : " + jeton)
    for attendu in ("Modifier", "envoyerPatch", "ouvrirEdition"):
        if attendu not in txt:
            problemes.append("morceau manquant dans page.tsx : " + attendu)
    cible = (chemin_page.parent / IMPORT_CSS.replace("/", os.sep)).resolve()
    if not cible.is_file():
        problemes.append("CSS référencé introuvable : " + str(cible))
    else:
        contenu = lire(cible)
        if "/* Lot 24" not in contenu:
            problemes.append("styles Lot 24 absents du CSS")
        if "/* Lot 25" not in contenu:
            problemes.append("styles Lot 25 absents du CSS")
except Exception as erreur:
    problemes.append("auto-contrôle impossible : " + repr(erreur))

if problemes:
    for p in problemes:
        RECAP.append("E) " + p)
        print("  [ECHEC] " + p)
else:
    print("  [OK] page édition + imports + styles : tout est en place.")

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
print("Étape 3 terminée. Vérification (backend 8000 + front 3000) :")
print("  1. http://localhost:3000/profile -> fiche + bouton « Modifier »")
print("  2. Modifier -> changer le prénom -> Enregistrer -> « Profil mis à jour. »")
print("  3. Téléphone invalide (ex. « abc ») -> erreur rouge sous le champ")
print("     (un email mal formé est bloqué par le navigateur avant l'envoi).")
print("Étape suivante (lot26) : validation E2E complète avant push.")
print("=" * 64)