# -*- coding: utf-8 -*-
"""
lot28_refonte_design_profil.py — REFONTE DESIGN de la page /profile.

Pourquoi ce lot ?
  Le lot 26 avait rendu la page profil avec un style bleu générique (boutons
  bleus, avatar bleu, bandeau dégradé bleu) qui contredisait le système
  Hoolaare : boutons VERTS dédiés (#16a34a), boutons secondaires gris,
  badges pastel. Le dégradé demandé était un petit dégradé ponctuel, pas un
  grand bandeau. Ce lot 28 remplace entièrement la page et son CSS :

  1. La page /profile est RÉÉCRITE dans le langage du site :
     - boutons h-btn (vert de marque) et h-btn-sec (gris), jamais de bleu ;
     - badges pastel du système (h-badge, h-badge-verifiee, h-badge-en_attente) ;
     - en-tête avec un simple lavis vert très léger (le « petit dégradé »
       ponctuel, comme le coin supérieur de l'accueil) + avatar légèrement
       dégradé : deux touches, rien d'autre ;
     - deux colonnes : informations personnelles (lecture/édition) à gauche,
       identité + sécurité à droite (plus de demi-page vide) ;
     - s'appuie sur la lib existante src/lib/api.ts (profil(), apiFetch avec
       refresh automatique, ErreurApi) au lieu de fetch bruts.

  2. Le CSS profil est ajouté (bloc marqué « Lot 28 ») dans la feuille de
     style réellement importée par layout.tsx. Les classes sont préfixées
     hp- : AUCUNE collision avec vos styles existants, jamais d'écrasement.
     Si la feuille ne contient pas encore le socle h-* (cas d'un clone neuf),
     il est ajouté une seule fois (bloc marqué « Lot 28 socle »).

  3. Aucun autre fichier de style n'est modifié ni supprimé : votre accueil
     et sa nav restent exactement tels quels.

Utilisation :
    python lot28_refonte_design_profil.py
    (à lancer À LA RACINE du monorepo, ou : python lot28_refonte_design_profil.py /chemin/vers/hoolaare-shop)

Le script est idempotent (relançable sans doublon), sauvegarde les fichiers
remplacés en *.bak_lot28 (une seule fois) et affiche un contrôle final.
Après application : redémarrez le serveur Next (Ctrl+C puis `npm run dev`)
et rechargez /profile avec Ctrl+Shift+R.
"""
import os
import re
import sys

MARQUEUR_SOCLE = "Lot 28 socle design system"
MARQUEUR_PROFIL = "Lot 28 page profil"

# ---------------------------------------------------------------------------
# La page /profile réécrite (App Router, client component).
# Sans import de hoolaare.css : la feuille unique importée par layout.tsx
# contient le socle h-* (fusion lot 26) ; lot28 garantit le socle si absent.
# ---------------------------------------------------------------------------
PAGE_TSX = '''"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import { ErreurApi, Utilisateur, apiFetch, profil } from "../../lib/api";

// Le lot 23 a ajouté first_name / last_name côté API : on étend le type
// Utilisateur sans toucher à src/lib/api.ts.
type InfosProfil = Utilisateur & {
  first_name?: string | null;
  last_name?: string | null;
};

type ErreursChamps = Record<string, string>;

const LIBELLES_ROLES: Record<string, string> = {
  acheteur: "Acheteur",
  vendeur: "Vendeur",
};

function formaterDate(valeur?: string): string {
  if (!valeur) return "—";
  const date = new Date(valeur);
  if (isNaN(date.getTime())) return valeur;
  return date.toLocaleDateString("fr-FR", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

function initiales(u: InfosProfil): string {
  const p = (u.first_name || "").trim();
  const n = (u.last_name || "").trim();
  const lettres = ((p[0] || "") + (n[0] || "")).toUpperCase();
  if (lettres) return lettres;
  return (u.username || "..").slice(0, 2).toUpperCase();
}

// Les erreurs DRF arrivent sous la forme { champ: ["message"] } ou { detail }.
function lireErreurs400(corps: unknown): { champs: ErreursChamps; globale: string } {
  const champs: ErreursChamps = {};
  let globale = "";
  if (corps && typeof corps === "object" && !Array.isArray(corps)) {
    for (const [cle, valeur] of Object.entries(corps as Record<string, unknown>)) {
      const message = Array.isArray(valeur) ? String(valeur[0]) : String(valeur);
      if (cle === "detail" || cle === "non_field_errors") {
        if (!globale) globale = message;
      } else {
        champs[cle] = message;
      }
    }
  }
  if (!globale && Object.keys(champs).length === 0) {
    globale = "Modification refusée — vérifiez les valeurs saisies.";
  }
  return { champs, globale };
}

export default function PageProfil() {
  const [utilisateur, setUtilisateur] = useState<InfosProfil | null>(null);
  const [chargement, setChargement] = useState(true);
  const [nonConnecte, setNonConnecte] = useState(false);
  const [erreurChargement, setErreurChargement] = useState("");

  const [mode, setMode] = useState<"lecture" | "edition">("lecture");
  const [prenom, setPrenom] = useState("");
  const [nom, setNom] = useState("");
  const [email, setEmail] = useState("");
  const [telephone, setTelephone] = useState("");
  const [occupe, setOccupe] = useState(false);
  const [erreursChamps, setErreursChamps] = useState<ErreursChamps>({});
  const [erreurGlobale, setErreurGlobale] = useState("");
  const [succes, setSucces] = useState("");

  async function charger() {
    setChargement(true);
    setNonConnecte(false);
    setErreurChargement("");
    try {
      const u = await profil();
      setUtilisateur(u as InfosProfil);
    } catch (err) {
      if (err instanceof ErreurApi && err.statut === 401) {
        setNonConnecte(true);
        setUtilisateur(null);
      } else {
        setErreurChargement("Impossible de charger le profil (backend allumé ?).");
      }
    } finally {
      setChargement(false);
    }
  }

  useEffect(() => {
    charger();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function remplirFormulaire(u: InfosProfil) {
    setPrenom(u.first_name || "");
    setNom(u.last_name || "");
    setEmail(u.email || "");
    setTelephone(u.phone || "");
  }

  function passerEnEdition() {
    if (utilisateur) remplirFormulaire(utilisateur);
    setErreursChamps({});
    setErreurGlobale("");
    setSucces("");
    setMode("edition");
  }

  function annuler() {
    setErreursChamps({});
    setErreurGlobale("");
    setMode("lecture");
  }

  async function enregistrer(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setOccupe(true);
    setErreursChamps({});
    setErreurGlobale("");
    setSucces("");
    try {
      const reponse = await apiFetch("/auth/me/", {
        method: "PATCH",
        body: JSON.stringify({
          first_name: prenom.trim(),
          last_name: nom.trim(),
          email: email.trim(),
          phone: telephone.trim(),
        }),
      });
      if (!reponse.ok) {
        let corps: unknown = null;
        try {
          corps = await reponse.json();
        } catch {
          corps = null;
        }
        if (reponse.status === 400) {
          const { champs, globale } = lireErreurs400(corps);
          setErreursChamps(champs);
          setErreurGlobale(globale);
        } else if (reponse.status === 401) {
          setNonConnecte(true);
        } else {
          setErreurGlobale("Erreur " + reponse.status + " : modification refusée.");
        }
        return;
      }
      const u = (await reponse.json()) as InfosProfil;
      setUtilisateur(u);
      setMode("lecture");
      setSucces("Profil mis à jour.");
    } catch {
      setErreurGlobale("Impossible de contacter le serveur (backend allumé ?).");
    } finally {
      setOccupe(false);
    }
  }

  const valeurOuTiret = (valeur?: string | null): string => {
    const t = (valeur || "").trim();
    return t ? t : "—";
  };
  const classeValeur = (valeur?: string | null): string =>
    "hp-valeur" + ((valeur || "").trim() ? "" : " hp-valeur-vide");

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

      <header className="hp-entete">
        <h1 className="h-title">Mon profil</h1>
        <p className="hp-entete-texte">
          Vos informations personnelles et l&apos;état de votre compte.
        </p>
      </header>

      {chargement ? <p className="h-mut">Chargement...</p> : null}

      {!chargement && erreurChargement ? (
        <div className="h-card hp-carte">
          <p className="h-erreur">{erreurChargement}</p>
          <div className="hp-actions">
            <button type="button" className="h-btn h-btn-sec" onClick={charger}>
              Réessayer
            </button>
          </div>
        </div>
      ) : null}

      {!chargement && nonConnecte ? (
        <div className="h-card hp-carte">
          <p>
            Vous n&apos;êtes pas connecté — connectez-vous pour consulter et
            modifier votre profil.
          </p>
          <div className="hp-actions">
            <Link className="h-btn" href="/connexion">
              Se connecter
            </Link>
          </div>
        </div>
      ) : null}

      {!chargement && utilisateur ? (
        <div className="hp-grille">
          <section className="h-card hp-carte">
            <div className="hp-carte-entete">
              <h2 className="hp-carte-titre">Informations personnelles</h2>
              {mode === "lecture" ? (
                <button type="button" className="h-btn" onClick={passerEnEdition}>
                  Modifier
                </button>
              ) : null}
            </div>

            {succes && mode === "lecture" ? <p className="h-succes">{succes}</p> : null}
            {erreurGlobale ? <p className="h-erreur">{erreurGlobale}</p> : null}

            {mode === "lecture" ? (
              <>
                <dl className="hp-liste">
                  <div className="hp-ligne">
                    <dt className="hp-terme">Prénom</dt>
                    <dd className={classeValeur(utilisateur.first_name)}>
                      {valeurOuTiret(utilisateur.first_name)}
                    </dd>
                  </div>
                  <div className="hp-ligne">
                    <dt className="hp-terme">Nom</dt>
                    <dd className={classeValeur(utilisateur.last_name)}>
                      {valeurOuTiret(utilisateur.last_name)}
                    </dd>
                  </div>
                  <div className="hp-ligne">
                    <dt className="hp-terme">Email</dt>
                    <dd className={classeValeur(utilisateur.email)}>
                      {valeurOuTiret(utilisateur.email)}
                    </dd>
                  </div>
                  <div className="hp-ligne">
                    <dt className="hp-terme">Téléphone</dt>
                    <dd className={classeValeur(utilisateur.phone)}>
                      {valeurOuTiret(utilisateur.phone)}
                    </dd>
                  </div>
                  <div className="hp-ligne">
                    <dt className="hp-terme">Membre depuis</dt>
                    <dd className="hp-valeur">{formaterDate(utilisateur.date_joined)}</dd>
                  </div>
                </dl>
                <p className="hp-note">
                  Le nom d&apos;utilisateur <strong>@{utilisateur.username}</strong>{" "}
                  identifie votre compte et ne peut pas être modifié.
                </p>
              </>
            ) : (
              <form onSubmit={enregistrer} noValidate>
                <label className="h-label hp-champ">
                  Prénom
                  <input
                    className="h-input"
                    value={prenom}
                    onChange={(e) => setPrenom(e.target.value)}
                    placeholder="Votre prénom"
                    autoComplete="given-name"
                  />
                  {erreursChamps.first_name ? (
                    <span className="hp-champ-erreur">{erreursChamps.first_name}</span>
                  ) : null}
                </label>
                <label className="h-label hp-champ">
                  Nom
                  <input
                    className="h-input"
                    value={nom}
                    onChange={(e) => setNom(e.target.value)}
                    placeholder="Votre nom"
                    autoComplete="family-name"
                  />
                  {erreursChamps.last_name ? (
                    <span className="hp-champ-erreur">{erreursChamps.last_name}</span>
                  ) : null}
                </label>
                <label className="h-label hp-champ">
                  Email
                  <input
                    className="h-input"
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="ex. : aziz.ka@exemple.sn"
                    autoComplete="email"
                  />
                  {erreursChamps.email ? (
                    <span className="hp-champ-erreur">{erreursChamps.email}</span>
                  ) : null}
                </label>
                <label className="h-label hp-champ">
                  Téléphone
                  <input
                    className="h-input"
                    type="tel"
                    value={telephone}
                    onChange={(e) => setTelephone(e.target.value)}
                    placeholder="+221 77 123 45 67"
                    autoComplete="tel"
                  />
                  {erreursChamps.phone ? (
                    <span className="hp-champ-erreur">{erreursChamps.phone}</span>
                  ) : null}
                </label>
                <div className="hp-actions">
                  <button className="h-btn" type="submit" disabled={occupe}>
                    {occupe ? "Enregistrement..." : "Enregistrer"}
                  </button>
                  <button type="button" className="h-btn h-btn-sec" onClick={annuler}>
                    Annuler
                  </button>
                </div>
              </form>
            )}
          </section>

          <aside className="hp-colonne">
            <section className="h-card hp-carte hp-carte-identite">
              <div className="hp-avatar">{initiales(utilisateur)}</div>
              <p className="hp-identite-nom">
                {[utilisateur.first_name, utilisateur.last_name]
                  .filter(Boolean)
                  .join(" ") || utilisateur.username}
              </p>
              <p className="hp-identite-pseudo">@{utilisateur.username}</p>
              <div className="hp-badges">
                <span className="h-badge">
                  {LIBELLES_ROLES[utilisateur.role || ""] || utilisateur.role}
                </span>
                {utilisateur.is_phone_verified ? (
                  <span className="h-badge h-badge-verifiee">Téléphone vérifié</span>
                ) : (
                  <span className="h-badge h-badge-en_attente">Téléphone non vérifié</span>
                )}
              </div>
            </section>

            <section className="h-card hp-carte">
              <h2 className="hp-carte-titre">Sécurité et vérifications</h2>
              <ul className="hp-avenir">
                <li>
                  <span>Modifier mon mot de passe</span>
                  <span className="h-badge h-badge-en_attente">Bientôt</span>
                </li>
                <li>
                  <span>Renvoyer un code SMS</span>
                  <span className="h-badge h-badge-en_attente">Bientôt</span>
                </li>
                <li>
                  <span>Gérer mes adresses de livraison</span>
                  <span className="h-badge h-badge-en_attente">Bientôt</span>
                </li>
              </ul>
              <p className="hp-note">
                Ces fonctions du cahier des charges arrivent dans une prochaine
                mise à jour.
              </p>
            </section>
          </aside>
        </div>
      ) : null}
    </main>
  );
}
'''

# ---------------------------------------------------------------------------
# Bloc CSS « profil » : classes hp-* uniquement (zéro collision), couleurs du
# système Hoolaare. Le dégradé se limite à deux touches subtiles.
# ---------------------------------------------------------------------------
CSS_PROFIL = '''/* ============================================================
   Lot 28 page profil — refonte dans le système Hoolaare.
   Boutons dédiés (h-btn vert / h-btn-sec gris), badges pastel,
   dégradé réduit à deux touches subtiles (en-tête + avatar).
   ============================================================ */
.hp-entete {
  border: 1px solid #e5e7eb;
  border-left: 3px solid #16a34a;
  border-radius: 12px;
  padding: 20px 24px;
  margin-bottom: 24px;
  background:
    linear-gradient(115deg, rgba(22, 163, 74, 0.10) 0%, rgba(22, 163, 74, 0.04) 42%, rgba(255, 255, 255, 0) 70%),
    #ffffff;
}

.hp-entete .h-title {
  margin-bottom: 4px;
}

.hp-entete-texte {
  color: #6b7280;
  font-size: 14px;
  margin: 0;
}

.hp-grille {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 300px;
  gap: 16px;
  align-items: start;
}

@media (max-width: 780px) {
  .hp-grille {
    grid-template-columns: 1fr;
  }
}

.hp-colonne {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.hp-carte {
  padding: 20px 22px;
}

.hp-carte-entete {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 6px;
}

.hp-carte-titre {
  font-size: 16px;
  font-weight: 800;
  color: #1f2937;
  margin: 0;
}

.hp-liste {
  margin: 6px 0 0;
}

.hp-ligne {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 16px;
  padding: 11px 0;
  border-bottom: 1px solid #f3f4f6;
}

.hp-ligne:last-child {
  border-bottom: none;
}

.hp-terme {
  color: #6b7280;
  font-size: 13px;
  font-weight: 600;
}

.hp-valeur {
  color: #1f2937;
  font-size: 14px;
  font-weight: 700;
  text-align: right;
  word-break: break-word;
  margin: 0;
}

.hp-valeur-vide {
  color: #9ca3af;
  font-weight: 500;
}

.hp-note {
  color: #6b7280;
  font-size: 13px;
  margin: 14px 0 0;
}

.hp-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: 16px;
}

.hp-champ {
  margin-top: 12px;
}

.hp-champ-erreur {
  color: #991b1b;
  font-size: 13px;
  font-weight: 600;
}

.hp-carte-identite {
  align-items: center;
  text-align: center;
}

.hp-avatar {
  width: 64px;
  height: 64px;
  border-radius: 999px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 22px;
  font-weight: 800;
  color: #166534;
  background: linear-gradient(145deg, #dcfce7 0%, #a7f3d0 100%);
  border: 1px solid #bbf7d0;
}

.hp-identite-nom {
  font-size: 16px;
  font-weight: 800;
  color: #1f2937;
  margin: 12px 0 0;
}

.hp-identite-pseudo {
  color: #6b7280;
  font-size: 13px;
  margin: 2px 0 0;
}

.hp-badges {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  justify-content: center;
  margin-top: 14px;
}

.hp-avenir {
  list-style: none;
  margin: 4px 0 0;
  padding: 0;
}

.hp-avenir li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 0;
  border-bottom: 1px solid #f3f4f6;
  font-size: 14px;
  font-weight: 600;
  color: #1f2937;
}

.hp-avenir li:last-child {
  border-bottom: none;
}
'''

# ---------------------------------------------------------------------------
# Socle design system (contenu de hoolaare.css, Lot 3). N'est ajouté QUE si
# la feuille cible ne contient pas déjà .h-btn — jamais d'écrasement.
# ---------------------------------------------------------------------------
CSS_SOCLE = '''/* ============================================================
   ''' + MARQUEUR_SOCLE + ''' — ajouté une seule fois par lot28 si absent.
   Identique au design system Lot 3 (ex-hoolaare.css) : vert de marque
   #16a34a, boutons dédiés, badges pastel, cartes blanches.
   ============================================================ */
'''


def lire(chemin):
    with open(chemin, "r", encoding="utf-8") as f:
        return f.read()


def ecrire(chemin, contenu):
    with open(chemin, "w", encoding="utf-8", newline="\n") as f:
        f.write(contenu)


def sauvegarde_unique(chemin):
    """Crée <fichier>.bak_lot28 une seule fois (premier état pré-lot28)."""
    copie = chemin + ".bak_lot28"
    if os.path.exists(chemin) and not os.path.exists(copie):
        with open(chemin, "rb") as src, open(copie, "wb") as dst:
            dst.write(src.read())
        return True
    return False


def trouver_app(racine):
    candidats = [
        os.path.join(racine, "frontend", "src", "app"),
        os.path.join(racine, "src", "app"),
        racine,
    ]
    try:
        entrees = sorted(os.listdir(racine))
        for nom in entrees:
            candidats.append(os.path.join(racine, nom, "src", "app"))
    except OSError:
        pass
    for c in candidats:
        if os.path.isdir(c) and os.path.exists(os.path.join(c, "layout.tsx")):
            return c
    return None


def major(css):
    """Détecte un sélecteur .h-btn réel (évitons les faux positifs de commentaires)."""
    return re.search(r"\.h-btn\s*[,{]", css) is not None


def main():
    racine = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
    print("=" * 62)
    print("lot28 — REFONTE DESIGN de la page /profile (système Hoolaare)")
    print("=" * 62)

    app = trouver_app(racine)
    if not app:
        print("[ECHEC] dossier src/app introuvable sous " + racine)
        return 1
    print("[OK] dossier frontend détecté : " + app)

    echecs = []

    # -- 1. Feuille de style réellement importée par layout.tsx -------------
    layout = os.path.join(app, "layout.tsx")
    contenu_layout = lire(layout)
    m = re.search(r'import\s+["\']\.\/([\w\-.]+\.css)["\']', contenu_layout)
    if m:
        cible = os.path.join(app, m.group(1))
        print("[OK] layout.tsx importe la feuille : " + m.group(1))
    else:
        # Le layout n'importe aucun CSS : on crée/répare l'import globals.css.
        cible = os.path.join(app, "globals.css")
        if not os.path.exists(cible):
            ecrire(cible, "/* feuille de styles du projet */\n")
        contenu_layout = re.sub(
            r'(import\s+\w+\s+from\s+["\']next/font/google["\'];\s*\n)',
            r'\1import "./globals.css";\n',
            contenu_layout,
            count=1,
        )
        if 'import "./globals.css"' not in contenu_layout:
            lignes = contenu_layout.splitlines(keepends=True)
            dernier_import = 0
            for i, l in enumerate(lignes):
                if l.startswith("import "):
                    dernier_import = i
            lignes.insert(dernier_import + 1, 'import "./globals.css";\n')
            contenu_layout = "".join(lignes)
        sauvegarde_unique(layout)
        ecrire(layout, contenu_layout)
        print("[OK] import ./globals.css ajouté à layout.tsx (il n'importait aucun CSS)")

    if not os.path.exists(cible):
        ecrire(cible, "/* feuille de styles du projet */\n")

    # -- 2. Socle h-* si absent, puis bloc profil hp-* (jamais d'écrasement) -
    css = lire(cible)
    modifie = False

    if major(css):
        print("[OK] socle h-* déjà présent dans " + os.path.basename(cible) + " — inchangé")
    elif MARQUEUR_SOCLE in css:
        print("[SKIP] socle h-* Lot 28 déjà ajouté précédemment")
    else:
        css += "\n" + CSS_SOCLE
        css += Hoolaare_sole()
        modifie = True
        print("[OK] socle design system h-* ajouté (bloc marqué " + MARQUEUR_SOCLE + ")")

    if MARQUEUR_PROFIL in css:
        print("[SKIP] styles profil Lot 28 déjà présents — rien à doubler")
    else:
        css = css.rstrip() + "\n\n" + CSS_PROFIL
        modifie = True
        print("[OK] styles profil hp-* ajoutés (bloc marqué " + MARQUEUR_PROFIL + ")")

    if modifie:
        sauvegarde_unique(cible)
        ecrire(cible, css)

    # -- 3. Réécriture complète de la page /profile -------------------------
    dossier_page = os.path.join(app, "profile")
    os.makedirs(dossier_page, exist_ok=True)
    page = os.path.join(dossier_page, "page.tsx")
    ancien = lire(page) if os.path.exists(page) else ""
    if ancien.strip() == PAGE_TSX.strip():
        print("[SKIP] page /profile déjà à jour (réécriture idempotente)")
    else:
        if ancien:
            sauvegarde_unique(page)
        ecrire(page, PAGE_TSX)
        print("[OK] page /profile réécrite (design Hoolaare, classes hp-*)")

    # -- 4. Contrôles --------------------------------------------------------
    print("")
    print("Contrôles :")
    css_final = lire(cible)
    page_finale = lire(page)

    verifs = [
        ("la feuille importée par layout contient .h-btn", major(css_final)),
        ("la feuille contient le bloc profil hp-*", ".hp-entete" in css_final and ".hp-avatar" in css_final),
        ("la page démarre par use client", page_finale.lstrip().startswith('"use client"')),
        ("la page utilise la lib api.ts (profil/apiFetch)", "profil()" in page_finale and "apiFetch(" in page_finale),
        ("la page ne référence pas hoolaare.css (fichier supprimé par lot 26)", "hoolaare.css" not in page_finale),
        ("la page ne contient aucun style bleu (classes hp-* vert/gris)", "#2563eb" not in page_finale and "#3b82f6" not in page_finale),
    ]
    for libelle, ok in verifs:
        print(("  [OK]    " if ok else "  [ECHEC] ") + libelle)
        if not ok:
            echecs.append(libelle)

    if "h-profil-" in css_final:
        print("  [WARN]  anciens styles bleus Lot 26 encore présents dans la feuille :")
        print("          ils sont désormais INUTILISÉS (la page n'emploie que h-* / hp-*)")
        print("          et ne peuvent donc plus avoir d'effet. Aucun risque de conflit.")

    print("")
    if echecs:
        print("[ECHEC] " + str(len(echecs)) + " contrôle(s) en échec — corrigez puis relancez.")
        return 1
    print("[OK] lot28 appliqué. Relancez le serveur Next (Ctrl+C puis `npm run dev`),")
    print("     puis rechargez /profile avec Ctrl+Shift+R.")
    return 0


def Hoolaare_sole():
    """Corps du design system Lot 3 (ex-hoolaare.css), repris à l'identique."""
    return '''/* Hoolaare Shop — design system (Lot 3, CSS pur, compatible avec ou sans Tailwind) */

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
'''


if __name__ == "__main__":
    sys.exit(main())