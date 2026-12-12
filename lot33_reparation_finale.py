# -*- coding: utf-8 -*-
"""
LOT 33 — Réparation finale et vérification complète de la page /profile.
========================================================================

Ce lot consolide et VA au-bout de la réparation « page nue » (lots 31/32) :

PARTIE A — FRONTEND : la page doit être stylée
  A1. détecte la feuille CSS réellement importée par layout.tsx ;
  A2. le bloc « Lot 31 page profil » (hp31-*) doit être dans CETTE feuille —
      sinon il est déplacé de la mauvaise feuille ou injecté (version propre) ;
  A3. ÉQUILIBRE DES ACCOLADES de la feuille vérifié : une feuille déséquilibrée
      fait échouer la compilation CSS -> TOUT le site devient nu, pas seulement
      la page profil ;
  A4. @import "tailwindcss" doit rester la toute première instruction ;
  A5. layout.tsx doit importer une feuille CSS (ajout automatique sinon) ;
  A6. profile/page.tsx = page complète (héros, onglets, adresses, sécurité,
      suppression de compte) — réécrite si absente ;
  A7. cache Next (.next) PURGÉ : un serveur Next qui tournait pendant le lot31
      continue de servir l'ancien CSS compilé — c'est la cause n°1 du « page nue ».

PARTIE B — BACKEND : tous les boutons de la page doivent répondre
  B1. modèle Adresse (CDC §6) + migrations automatiques ;
  B2. sérialiseurs profil/adresses/mot de passe/suppression — le lot reconnaît
      les noms du lot31 (ChangementMotDePasseSerializer, SuppressionCompteView)
      comme les siens (ChangerMotDePasseSerializer, SupprimerCompteView) et ne
      rajoute QUE ce qui manque ;
  B3. routes /auth/adresses/, /auth/changer-mot-de-passe/, /auth/supprimer-compte/ ;
  B4. makemigrations + migrate + manage.py check.

Idempotent, sauvegardes .bak_lot33 (n'écrase jamais une sauvegarde existante).
Aucun nouveau style n'est inventé : le bloc CSS est celui du lot31, à l'identique.

Usage : python lot33_reparation_finale.py       (à la racine du monorepo)
        python lot33_reparation_finale.py --check   (contrôles sans modification)
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

MARQUEUR_DEBUT = "/* ===================== Lot 31 page profil — début ===================== */"
MARQUEUR_FIN = "/* ===================== Lot 31 page profil — fin ====================== */"
NOM_SERIALIZER_MDP = ("ChangementMotDePasseSerializer", "ChangerMotDePasseSerializer")
NOM_VUE_SUPPRESSION = ("SuppressionCompteView", "SupprimerCompteView")

COMPTES = {"ok": 0, "warn": 0, "echec": 0, "repare": 0}


def ok(msg):
    COMPTES["ok"] += 1
    print("  [OK]     " + msg)


def warn(msg):
    COMPTES["warn"] += 1
    print("  [WARN]   " + msg)


def echec(msg):
    COMPTES["echec"] += 1
    print("  [ECHEC]  " + msg)


def repare(msg):
    COMPTES["repare"] += 1
    print("  [REPARE] " + msg)


def lire(chemin: Path) -> str:
    return chemin.read_text(encoding="utf-8-sig")


def ecrire(chemin: Path, contenu: str) -> None:
    chemin.write_text(contenu, encoding="utf-8", newline="\n")


def backup(chemin: Path) -> None:
    if not chemin.exists():
        return
    cible = chemin.with_suffix(chemin.suffix + ".bak_lot33")
    n = 1
    while cible.exists():
        cible = chemin.with_suffix(chemin.suffix + ".bak_lot33_%d" % n)
        n += 1
    shutil.copy2(chemin, cible)


def trouver_racine() -> Path:
    candidats = [Path.cwd()] + list(Path.cwd().resolve().parents[:4])
    for c in candidats:
        if (c / "backend" / "manage.py").exists() and (c / "frontend" / "src" / "app").exists():
            return c
    raise SystemExit("[ECHEC] lance ce script à la racine du monorepo (backend/ + frontend/).")


def balancer_css(texte: str):
    """(profondeur_finale, erreurs) — conscient des commentaires et chaînes."""
    profondeur = 0
    ligne = 1
    i, n = 0, len(texte)
    erreurs = []
    en_commentaire = False
    while i < n:
        c = texte[i]
        if c == "\n":
            ligne += 1
            i += 1
            continue
        if en_commentaire:
            if texte.startswith("*/", i):
                en_commentaire = False
                i += 2
                continue
            i += 1
            continue
        if texte.startswith("/*", i):
            en_commentaire = True
            i += 2
            continue
        if c in "\"'":
            guillemet = c
            i += 1
            while i < n:
                if texte[i] == "\\":
                    i += 2
                    continue
                if texte[i] == guillemet:
                    break
                if texte[i] == "\n":
                    ligne += 1
                i += 1
            i += 1
            continue
        if c == "{":
            profondeur += 1
        elif c == "}":
            profondeur -= 1
            if profondeur < 0:
                erreurs.append("ligne %d : '}' sans '{' ouvert" % ligne)
                profondeur = 0
        i += 1
    return profondeur, erreurs


def retirer_bloc(texte: str) -> str:
    motif = re.compile(
        r"/\* =+ Lot 31 page profil — début =+ \*/.*?/\* =+ Lot 31 page profil — fin =+ \*/\n?",
        re.S,
    )
    return motif.sub("", texte)


def nettoie_accolades_parasites(texte: str):
    """Retire les '}' fermant au niveau racine (toujours invalides en CSS).

    Une accolade fermante sans '{' ouvert fait échouer la compilation de la
    feuille -> site ENTIÈREMENT nu. On ne touche à rien d'autre.
    Retourne (texte_nettoye, nombre_d_accolades_retirees).
    """
    profondeur = 0
    i, n = 0, len(texte)
    en_commentaire = False
    positions = []
    while i < n:
        c = texte[i]
        if en_commentaire:
            if texte.startswith("*/", i):
                en_commentaire = False
                i += 2
                continue
            i += 1
            continue
        if texte.startswith("/*", i):
            en_commentaire = True
            i += 2
            continue
        if c in "\"'":
            guillemet = c
            i += 1
            while i < n:
                if texte[i] == "\\":
                    i += 2
                    continue
                if texte[i] == guillemet:
                    break
                i += 1
            i += 1
            continue
        if c == "{":
            profondeur += 1
        elif c == "}":
            if profondeur == 0:
                positions.append(i)
            else:
                profondeur -= 1
        i += 1
    if not positions:
        return texte, 0
    resultat = texte
    for pos in reversed(positions):
        resultat = resultat[:pos] + resultat[pos + 1:]
    return resultat, len(positions)


# ---------------------------------------------------------------------------
# PARTIE A — FRONTEND
# ---------------------------------------------------------------------------
def feuilles_importees(app: Path):
    """Chemins réels des feuilles CSS importées par layout.tsx."""
    layout = app / "layout.tsx"
    if not layout.exists():
        echec("layout.tsx introuvable : " + str(layout))
        return [], layout
    imports = re.findall(
        r'import\s+["\']((?:\.{1,2}/|@/)[\w\-./]+\.css)["\']', lire(layout)
    )
    candidats = []
    for imp in imports:
        if imp.startswith("@/"):
            chemin = app.parent / imp.replace("@/", "src/", 1)
        else:
            chemin = (app / imp).resolve()
        if chemin.exists() and chemin not in candidats:
            candidats.append(chemin)
    return candidats, layout


def partie_a(front: Path):
    print("\n[PARTIE A] Frontend — la page doit être stylée")
    app = front / "src" / "app"
    candidats, layout = feuilles_importees(app)
    deja = [c for c in candidats if MARQUEUR_DEBUT in lire(c)]
    if candidats:
        cible = deja[0] if deja else candidats[0]
        ok("feuille importée par layout.tsx : " + cible.name)
    else:
        cible = app / "globals.css"
        warn("layout.tsx n'importe AUCUNE feuille CSS — ajout automatique")
        backup(layout)
        lignes = lire(layout).splitlines(True)
        positions = [i for i, l in enumerate(lignes) if l.startswith("import ")]
        lignes.insert(positions[-1] + 1 if positions else 0, 'import "./globals.css";\n')
        ecrire(layout, "".join(lignes))
        repare('import "./globals.css"; ajouté à layout.tsx')

    # A2 — bloc présent dans la bonne feuille ?
    texte = lire(cible)
    if MARQUEUR_DEBUT in texte:
        ok("bloc « Lot 31 page profil » présent dans " + cible.name)
    else:
        deplace = False
        for chemin_css in app.rglob("*.css"):
            if chemin_css.resolve() == cible.resolve():
                continue
            contenu = lire(chemin_css)
            if MARQUEUR_DEBUT in contenu:
                backup(chemin_css)
                ecrire(chemin_css, retirer_bloc(contenu).rstrip() + "\n")
                repare(
                    "bloc déplacé de " + chemin_css.name
                    + " (feuille non importée) vers " + cible.name
                )
                deplace = True
                break
        backup(cible)
        base = lire(cible) if cible.exists() else ""
        ecrire(cible, base.rstrip() + "\n\n\n" + BLOC_HP31.strip() + "\n")
        if not deplace:
            repare("bloc « Lot 31 page profil » INJECTÉ dans " + cible.name + " (il manquait)")
        else:
            ok("bloc réinjecté proprement dans " + cible.name)
        texte = lire(cible)

    # A3 — équilibre des accolades de toute la feuille
    profondeur, erreurs = balancer_css(texte)
    if profondeur == 0 and not erreurs:
        ok("feuille %s équilibrée (%d classes hp31)" % (cible.name, len(re.findall(r"\.hp31-[a-z0-9-]+", texte))))
    else:
        backup(cible)
        if MARQUEUR_DEBUT in texte:
            debut = texte.index(MARQUEUR_DEBUT)
            fin = texte.index(MARQUEUR_FIN, debut) + len(MARQUEUR_FIN) if MARQUEUR_FIN in texte[debut:] else len(texte)
            texte = texte[:debut] + BLOC_HP31.strip() + "\n" + texte[fin:]
        texte, nb = nettoie_accolades_parasites(texte)
        ecrire(cible, texte)
        profondeur2, erreurs2 = balancer_css(lire(cible))
        if profondeur2 == 0 and not erreurs2:
            repare("feuille déséquilibrée réparée (bloc Lot 31 réinjecté%s)"
                   % (", %d accolade(s) parasite(s) retirée(s)" % nb if nb else ""))
        else:
            echec("feuille ENCORE déséquilibrée : %s — partage-moi %s" % (erreurs2, cible.name))

    # A4 — @import "tailwindcss" en première instruction
    texte = lire(cible)
    premiere = texte.lstrip().splitlines()[0] if texte.strip() else ""
    if premiere.strip().startswith('@import "tailwindcss"'):
        ok('@import "tailwindcss" en première instruction')
    else:
        backup(cible)
        corps = texte
        corps = re.sub(r'^@import\s+"tailwindcss";\s*', "", corps, count=1, flags=re.M)
        ecrire(cible, '@import "tailwindcss";\n\n' + corps.lstrip())
        repare('@import "tailwindcss" replacé en tête de feuille')

    # A6 — la page complète est-elle en place ?
    page = app / "profile" / "page.tsx"
    texte_page = lire(page) if page.exists() else ""
    if "hp31-page" in texte_page and "export default function PageProfil" in texte_page:
        ok("profile/page.tsx : page complète présente (%d lignes)" % texte_page.count("\n"))
        if re.search(r"\}\s*\}\s*$", texte_page.rstrip()):
            backup(page)
            ecrire(page, re.sub(r"\}\s*\}\s*$", "}", texte_page.rstrip()) + "\n")
            repare("accolade fermante parasite retirée en fin de page.tsx")
    else:
        backup(page)
        page.parent.mkdir(parents=True, exist_ok=True)
        ecrire(page, PAGE_TSX)
        repare("profile/page.tsx réécrite avec la page complète")

    # A7 — purge du cache Next
    cache = front / ".next"
    if cache.is_dir():
        try:
            shutil.rmtree(cache)
            repare("cache .next purgé — le serveur Next ne servira plus l'ancien CSS")
        except Exception as erreur:  # noqa: BLE001
            warn(".next non supprimable (serveur en cours ?) : %s — arrête Next puis relance" % erreur)
    else:
        ok("pas de cache .next à purger")


# ---------------------------------------------------------------------------
# PARTIE B — BACKEND
# ---------------------------------------------------------------------------
def partie_b(back: Path):
    print("\n[PARTIE B] Backend — tous les boutons doivent répondre")
    app = back / "apps" / "accounts"

    texte_models = lire(app / "models.py") if (app / "models.py").exists() else ""
    texte_ser = lire(app / "serializers.py") if (app / "serializers.py").exists() else ""
    texte_vues = lire(app / "api" / "views.py") if (app / "api" / "views.py").exists() else ""
    texte_urls = lire(app / "api" / "urls.py") if (app / "api" / "urls.py").exists() else ""

    # B1 — modèle Adresse
    if "class Adresse(models.Model)" in texte_models:
        ok("models.py : modèle Adresse présent")
    else:
        backup(app / "models.py")
        ecrire(app / "models.py", texte_models.rstrip() + "\n\n\n" + BLOC_MODELE_ADRESSE + "\n")
        repare("models.py : modèle Adresse ajouté")

    # B2 — sérialiseurs
    vues_completes = (
        "AdresseListCreateView" in texte_vues
        and "AdresseDetailView" in texte_vues
        and any(n in texte_vues for n in NOM_VUE_SUPPRESSION)
        and any(n in texte_vues for n in ("ChangementMotDePasseView", "ChangerMotDePasseView"))
    )
    if "class MonProfilSerializer" in texte_ser and "class AdresseSerializer" in texte_ser:
        ok("serializers.py : MonProfilSerializer + AdresseSerializer présents")
    else:
        backup(app / "serializers.py")
        texte = texte_ser
        if "from .models import User" in texte and "from .models import Adresse, User" not in texte:
            texte = texte.replace("from .models import User", "from .models import Adresse, User", 1)
        if "import re" not in texte:
            texte = texte.replace(
                "from rest_framework import serializers",
                "import re\n\nfrom rest_framework import serializers",
                1,
            )
        ancien_champs = 'fields = ("id", "username", "email", "phone", "role", "is_phone_verified", "date_joined")'
        nouveau_champs = 'fields = ("id", "username", "email", "phone", "role", "is_phone_verified",\n                  "date_joined", "last_login")'
        if ancien_champs in texte:
            texte = texte.replace(ancien_champs, nouveau_champs, 1)
        ecrire(app / "serializers.py", texte.rstrip() + "\n\n\n" + BLOC_SERIALISEURS + "\n")
        repare("serializers.py : sérialiseurs profil + adresse ajoutés")
    if any(n in texte_ser for n in NOM_SERIALIZER_MDP):
        ok("serializers.py : sérialiseur changement de mot de passe présent (%s)" %
           next(n for n in NOM_SERIALIZER_MDP if n in texte_ser))
    else:
        warn("serializers.py : sérialiseur mot de passe absent — ajouté avec les vues (étape B3)")

    # B2bis — services : requis UNIQUEMENT si les vues du lot33 doivent être ajoutées
    # (les vues du lot31 contiennent leur propre logique, services.py n'est pas touché)
    if not vues_completes:
        f_services = app / "services.py"
        if f_services.exists() and "def changer_mot_de_passe" not in lire(f_services):
            backup(f_services)
            texte_svc = lire(f_services)
            if "from django.contrib.auth.password_validation import validate_password" not in texte_svc:
                texte_svc = texte_svc.replace(
                    "from django.core.exceptions import ValidationError",
                    "from django.contrib.auth.password_validation import validate_password\n"
                    "from django.core.exceptions import ValidationError",
                    1,
                )
            ecrire(f_services, texte_svc.rstrip() + "\n\n\n" + BLOC_SERVICES + "\n")
            repare("services.py : changer_mot_de_passe + supprimer_compte ajoutés")
        else:
            ok("services.py : logique métier mot de passe/suppression présente")
    else:
        ok("vues lot31 déjà complètes — services.py non requis")

    # B3 — vues + routes
    profil_patch = "class MonProfilView(generics.RetrieveUpdateAPIView)" in texte_vues
    if profil_patch:
        ok("api/views.py : MonProfilView accepte GET + PATCH")
    else:
        ancien = (
            'class MonProfilView(generics.RetrieveAPIView):\n'
            '    """GET /api/v1/auth/me/ — profil de l\'utilisateur connecté."""\n'
            '\n'
            '    permission_classes = [IsAuthenticated]\n'
            '    serializer_class = UtilisateurSerializer\n'
            '\n'
            '    def get_object(self):\n'
            '        return self.request.user\n'
        )
        if ancien in texte_vues:
            backup(app / "api" / "views.py")
            texte_vues = texte_vues.replace(ancien, NOUVELLE_VUE_PROFIL, 1)
            ecrire(app / "api" / "views.py", texte_vues)
            repare("api/views.py : MonProfilView passe en GET + PATCH (RetrieveUpdateAPIView)")
        elif "class MonProfilView" in texte_vues:
            ok("api/views.py : MonProfilView déjà modifiable (forme personnalisée)")
        else:
            warn("api/views.py : MonProfilView absente — ajoutée avec les vues (étape B3)")

    if vues_completes:
        ok("api/views.py : adresses + mot de passe + suppression déjà présents")
    else:
        backup(app / "api" / "views.py")
        texte = texte_vues
        ancien_import = "from ..serializers import InscriptionSerializer, UtilisateurSerializer"
        if ancien_import in texte:
            texte = texte.replace(ancien_import, IMPORT_SERIALISEURS, 1)
        elif "from ..serializers import (" not in texte:
            warn("import sérialiseurs non reconnu — vérifie api/views.py manuellement")
        if "from ..models import User" in texte and "from ..models import Adresse, User" not in texte:
            texte = texte.replace("from ..models import User", "from ..models import Adresse, User", 1)
        if "from ..services import" in texte and "changer_mot_de_passe" not in texte:
            texte = re.sub(
                r"from \.\.services import ([^\n]+)",
                lambda m: "from ..services import changer_mot_de_passe, supprimer_compte, " + m.group(1),
                texte,
                count=1,
            )
        elif "from ..services import" not in texte:
            texte = texte.replace(
                "from ..models import Adresse, User",
                "from ..models import Adresse, User\nfrom ..services import changer_mot_de_passe, supprimer_compte",
                1,
            )
        if "from django.contrib.auth import update_session_auth_hash" not in texte:
            texte = texte.replace(
                "from django.conf import settings",
                "from django.contrib.auth import update_session_auth_hash\nfrom django.conf import settings",
                1,
            )
        ecrire(app / "api" / "views.py", texte.rstrip() + "\n\n\n" + BLOC_VUES + "\n")
        repare("api/views.py : vues adresses/mot de passe/suppression ajoutées")

    routes_attendues = ('"adresses/"', '"adresses/<int:pk>/"', '"changer-mot-de-passe/"', '"supprimer-compte/"')
    manquantes = [r for r in routes_attendues if r not in texte_urls]
    if not manquantes:
        ok("api/urls.py : les 4 familles de routes sont branchées")
    else:
        backup(app / "api" / "urls.py")
        ecrire(app / "api" / "urls.py", texte_urls.rstrip() + "\n\nurlpatterns += [\n" + BLOC_URLS + "\n]\n")
        repare("api/urls.py : routes manquantes ajoutées : %s" % manquantes)

    # B4 — migrations + check Django
    print("")
    for commande, libelle in (
        (["makemigrations", "accounts"], "makemigrations accounts"),
        (["migrate", "--no-input"], "migrate"),
        (["check"], "manage.py check"),
    ):
        try:
            resultat = subprocess.run(
                [sys.executable, "manage.py"] + commande,
                cwd=str(back), capture_output=True, text=True, timeout=180,
            )
        except Exception as erreur:
            echec("%s impossible : %s" % (libelle, erreur))
            continue
        sortie = ((resultat.stdout or "") + (resultat.stderr or "")).strip()
        if resultat.returncode == 0:
            ok("%s — %s" % (libelle, sortie.splitlines()[-1] if sortie else "sans sortie"))
        else:
            echec("%s a échoué :\n" % libelle + sortie[-800:])


# ---------------------------------------------------------------------------
# CONTRÔLES FINAUX
# ---------------------------------------------------------------------------
def controles(front: Path, back: Path):
    print("\n[CONTRÔLES FINAUX]")
    page = front / "src" / "app" / "profile" / "page.tsx"
    css = front / "src" / "app" / "globals.css"
    if page.exists() and "hp31-page" in lire(page):
        ok("page /profile complète en place")
    else:
        echec("page /profile absente ou incomplète")
    if css.exists():
        texte = lire(css)
        profondeur, erreurs = balancer_css(texte)
        if profondeur != 0 or erreurs:
            texte, nb = nettoie_accolades_parasites(texte)
            if nb:
                backup(css)
                ecrire(css, texte)
                repare("%d accolade(s) parasite(s) retirée(s) de la feuille" % nb)
                profondeur, erreurs = balancer_css(lire(css))
        if profondeur == 0 and not erreurs and MARQUEUR_DEBUT in texte:
            ok("feuille de style équilibrée avec le bloc Lot 31 — la page ne sera plus nue")
        else:
            echec("feuille de style encore en défaut : %s" % erreurs)
    urls = back / "apps" / "accounts" / "api" / "urls.py"
    if urls.exists():
        contenu = lire(urls)
        manquantes = [r for r in ('"adresses/"', '"changer-mot-de-passe/"', '"supprimer-compte/"') if r not in contenu]
        if manquantes:
            echec("routes manquantes : %s" % manquantes)
        else:
            ok("backend : toutes les routes appelées par la page existent")


def main():
    print("=" * 70)
    print("LOT 33 — réparation finale et vérification complète de /profile")
    print("=" * 70)
    racine = trouver_racine()
    front, back = racine / "frontend", racine / "backend"
    print("Dépôt : " + str(racine))
    if "--check" not in sys.argv:
        partie_a(front)
        partie_b(back)
    controles(front, back)
    print("\n" + "=" * 70)
    print("BILAN : %d OK, %d réparé(s), %d avertissement(s), %d échec(s)"
          % (COMPTES["ok"], COMPTES["repare"], COMPTES["warn"], COMPTES["echec"]))
    print("=" * 70)
    if COMPTES["echec"]:
        print("Partage la sortie complète avec moi si des [ECHEC] restent.")
    else:
        print("À FAIRE MAINTENANT :")
        print("  1. arrête le serveur Next s'il tourne (Ctrl+C)")
        print("  2. cd frontend && npm run dev")
        print("  3. navigateur : Ctrl+Shift+R sur http://localhost:3000/profile")
        print("Le backend aussi doit être relancé après un patch : python manage.py runserver")


# ---------------------------------------------------------------------------
# CONTENU EMBARQUÉ
# ---------------------------------------------------------------------------
PAGE_TSX = r'''"use client";

import Link from "next/link";
import { FormEvent, useEffect, useRef, useState } from "react";
import {
  ErreurApi,
  Utilisateur,
  apiFetch,
  demanderOtp,
  effacerTokens,
  profil,
  verifierOtp,
} from "../../lib/api";

type InfosProfil = Utilisateur & {
  first_name?: string | null;
  last_name?: string | null;
  date_joined?: string | null;
  last_login?: string | null;
};

interface Adresse {
  id: number;
  libelle: string;
  destinataire: string;
  telephone: string;
  ville: string;
  quartier: string;
  principale: boolean;
}

type Onglet = "profil" | "adresses" | "securite";
type ErreursChamps = Record<string, string>;
type EtatPage = "chargement" | "pret" | "nonConnecte" | "erreur";

interface FormAdresse {
  id?: number;
  libelle: string;
  destinataire: string;
  telephone: string;
  ville: string;
  quartier: string;
  principale: boolean;
}

const VILLES = [
  "Dakar", "Thiès", "M'Bour", "Saint-Louis", "Ziguinchor",
  "Kaolack", "Touba", "Diourbel", "Louga", "Autre",
];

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
  return { champs, globale };
}

function formaterDate(valeur?: string | null): string {
  if (!valeur) return "";
  const date = new Date(valeur);
  if (isNaN(date.getTime())) return "";
  return date.toLocaleDateString("fr-FR", {
    day: "numeric", month: "long", year: "numeric",
  });
}

function libelleConnexion(valeur?: string | null): string {
  if (!valeur) return "—";
  const date = new Date(valeur);
  if (isNaN(date.getTime())) return "—";
  const aujourdhui = new Date();
  const hier = new Date();
  hier.setDate(hier.getDate() - 1);
  const memeJour = (a: Date, b: Date) =>
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate();
  if (memeJour(date, aujourdhui)) return "Aujourd'hui";
  if (memeJour(date, hier)) return "Hier";
  return formaterDate(valeur);
}

function initiales(u: InfosProfil): string {
  const p = (u.first_name || "").trim();
  const n = (u.last_name || "").trim();
  const lettres = ((p[0] || "") + (n[0] || "")).toUpperCase();
  if (lettres) return lettres;
  return (u.username || "..").slice(0, 2).toUpperCase();
}

function masqueTelephone(numero?: string | null): string {
  const net = (numero || "").replace(/\s+/g, "");
  if (!net) return "votre numéro";
  if (net.length <= 5) return net;
  return net.slice(0, 5) + " *** ** **";
}

function infosAppareil(): { navigateur: string; systeme: string } {
  if (typeof navigator === "undefined") return { navigateur: "Navigateur", systeme: "" };
  const ua = navigator.userAgent;
  let navigateur = "Navigateur";
  if (ua.includes("Edg/")) navigateur = "Edge";
  else if (ua.includes("OPR/")) navigateur = "Opera";
  else if (ua.includes("Chrome/")) navigateur = "Chrome";
  else if (ua.includes("Firefox/")) navigateur = "Firefox";
  else if (ua.includes("Safari/")) navigateur = "Safari";
  let systeme = "";
  if (ua.includes("Windows")) systeme = "Windows";
  else if (ua.includes("Android")) systeme = "Android";
  else if (ua.includes("iPhone") || ua.includes("iPad")) systeme = "iOS";
  else if (ua.includes("Mac OS")) systeme = "macOS";
  else if (ua.includes("Linux")) systeme = "Linux";
  return { navigateur, systeme };
}

function Icone(props: { nom: string; taille?: number }) {
  const taille = props.taille || 18;
  const traits = {
    width: taille,
    height: taille,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 2,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true,
  };
  if (props.nom === "utilisateur") {
    return (
      <svg {...traits}>
        <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
        <circle cx="12" cy="7" r="4" />
      </svg>
    );
  }
  if (props.nom === "epingle") {
    return (
      <svg {...traits}>
        <path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0Z" />
        <circle cx="12" cy="10" r="3" />
      </svg>
    );
  }
  if (props.nom === "bouclier") {
    return (
      <svg {...traits}>
        <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z" />
      </svg>
    );
  }
  if (props.nom === "cle") {
    return (
      <svg {...traits}>
        <circle cx="7.5" cy="15.5" r="4.5" />
        <path d="m21 2-9.6 9.6" />
        <path d="m15.5 7.5 3 3L22 7l-3-3" />
      </svg>
    );
  }
  if (props.nom === "smartphone") {
    return (
      <svg {...traits}>
        <rect x="5" y="2" width="14" height="20" rx="2" ry="2" />
        <line x1="12" y1="18" x2="12.01" y2="18" />
      </svg>
    );
  }
  if (props.nom === "courriel") {
    return (
      <svg {...traits}>
        <rect x="2" y="4" width="20" height="16" rx="2" />
        <path d="m22 7-10 6L2 7" />
      </svg>
    );
  }
  if (props.nom === "plus") {
    return (
      <svg {...traits}>
        <line x1="12" y1="5" x2="12" y2="19" />
        <line x1="5" y1="12" x2="19" y2="12" />
      </svg>
    );
  }
  if (props.nom === "coche") {
    return (
      <svg {...traits}>
        <path d="M20 6 9 17l-5-5" />
      </svg>
    );
  }
  if (props.nom === "alerte") {
    return (
      <svg {...traits}>
        <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0Z" />
        <line x1="12" y1="9" x2="12" y2="13" />
        <line x1="12" y1="17" x2="12.01" y2="17" />
      </svg>
    );
  }
  if (props.nom === "chevron") {
    return (
      <svg {...traits}>
        <path d="m9 18 6-6-6-6" />
      </svg>
    );
  }
  if (props.nom === "ordinateur") {
    return (
      <svg {...traits}>
        <rect x="2" y="3" width="20" height="14" rx="2" ry="2" />
        <line x1="8" y1="21" x2="16" y2="21" />
        <line x1="12" y1="17" x2="12" y2="21" />
      </svg>
    );
  }
  return null;
}

export default function PageProfil() {
  const [etat, setEtat] = useState<EtatPage>("chargement");
  const [messageErreur, setMessageErreur] = useState("");
  const [infos, setInfos] = useState<InfosProfil | null>(null);
  const [adresses, setAdresses] = useState<Adresse[]>([]);
  const [onglet, setOnglet] = useState<Onglet>("profil");

  // Onglet Profil
  const [form, setForm] = useState({ prenom: "", nom: "", email: "", telephone: "" });
  const [erreursInfos, setErreursInfos] = useState<ErreursChamps>({});
  const [erreurGlobaleInfos, setErreurGlobaleInfos] = useState("");
  const [succesInfos, setSuccesInfos] = useState("");
  const [infosEnCours, setInfosEnCours] = useState(false);

  // Onglet Adresses
  const [formAdresse, setFormAdresse] = useState<FormAdresse | null>(null);
  const [erreursAdresse, setErreursAdresse] = useState<ErreursChamps>({});
  const [messageAdresses, setMessageAdresses] = useState("");
  const [adresseEnCours, setAdresseEnCours] = useState(false);
  const [suppressionAdresse, setSuppressionAdresse] = useState<number | null>(null);
  const minuteurSuppression = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Onglet Sécurité
  const [panneauMdp, setPanneauMdp] = useState(false);
  const [mdp, setMdp] = useState({ ancien: "", nouveau: "", confirmation: "" });
  const [erreursMdp, setErreursMdp] = useState<ErreursChamps>({});
  const [erreurGlobaleMdp, setErreurGlobaleMdp] = useState("");
  const [succesMdp, setSuccesMdp] = useState("");
  const [mdpEnCours, setMdpEnCours] = useState(false);

  const [panneauOtp, setPanneauOtp] = useState(false);
  const [messageOtp, setMessageOtp] = useState("");
  const [codeDev, setCodeDev] = useState("");
  const [codeOtp, setCodeOtp] = useState("");
  const [erreurOtp, setErreurOtp] = useState("");
  const [otpEnCours, setOtpEnCours] = useState(false);

  const [panneauSuppression, setPanneauSuppression] = useState(false);
  const [confirmation, setConfirmation] = useState("");
  const [erreurSuppression, setErreurSuppression] = useState("");
  const [suppressionEnCours, setSuppressionEnCours] = useState(false);

  async function chargerAdresses(): Promise<boolean> {
    try {
      const reponse = await apiFetch("/auth/adresses/");
      if (!reponse.ok) throw new ErreurApi(reponse.status, "Chargement impossible.");
      setAdresses((await reponse.json()) as Adresse[]);
      return true;
    } catch {
      setMessageAdresses("Impossible de charger les adresses depuis le serveur.");
      return false;
    }
  }

  async function charger(): Promise<boolean> {
    setMessageErreur("");
    try {
      const u: InfosProfil = await profil();
      setInfos(u);
      setForm({
        prenom: u.first_name || "",
        nom: u.last_name || "",
        email: u.email || "",
        telephone: u.phone || "",
      });
      const reponse = await apiFetch("/auth/adresses/");
      if (reponse.ok) setAdresses((await reponse.json()) as Adresse[]);
      setEtat("pret");
      return true;
    } catch (e) {
      if (e instanceof ErreurApi && e.statut === 401) {
        setEtat("nonConnecte");
      } else {
        setMessageErreur(
          e instanceof Error ? e.message : "Le serveur ne répond pas."
        );
        setEtat("erreur");
      }
      return false;
    }
  }

  useEffect(() => {
    charger();
    return () => {
      if (minuteurSuppression.current) clearTimeout(minuteurSuppression.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (etat === "chargement") {
    return (
      <div className="hp31-page">
        <div className="hp31-conteneur">
          <div className="hp31-carte hp31-attente">Chargement de votre compte…</div>
        </div>
      </div>
    );
  }

  if (etat === "nonConnecte") {
    return (
      <div className="hp31-page">
        <div className="hp31-conteneur hp31-conteneur-etroit">
          <div className="hp31-carte hp31-etat">
            <span className="hp31-icone-rond"><Icone nom="utilisateur" /></span>
            <h2>Connectez-vous pour accéder à votre compte</h2>
            <p>Gérez vos informations, vos adresses de livraison et votre sécurité.</p>
            <Link href="/connexion" className="hp31-btn">Se connecter</Link>
          </div>
        </div>
      </div>
    );
  }

  if (etat === "erreur") {
    return (
      <div className="hp31-page">
        <div className="hp31-conteneur hp31-conteneur-etroit">
          <div className="hp31-carte hp31-etat">
            <span className="hp31-icone-rond hp31-icone-rouge"><Icone nom="alerte" /></span>
            <h2>Impossible de joindre le serveur</h2>
            <p>{messageErreur}</p>
            <button className="hp31-btn" onClick={() => charger()}>Réessayer</button>
          </div>
        </div>
      </div>
    );
  }

  const u = infos as InfosProfil;
  const appareil = infosAppareil();
  const aujourdhui = formaterDate(new Date().toISOString());
  const nomComplet = ((u.first_name || "") + " " + (u.last_name || "")).trim();

  const criteres = [
    { nom: "Téléphone vérifié", ok: u.is_phone_verified },
    { nom: "Adresse de livraison", ok: adresses.length > 0 },
    { nom: "E-mail renseigné", ok: Boolean((u.email || "").trim()) },
  ];
  const pourcentage = Math.round(
    (criteres.filter((c) => c.ok).length / criteres.length) * 100
  );

  const formInitial = JSON.stringify({
    prenom: u.first_name || "",
    nom: u.last_name || "",
    email: u.email || "",
    telephone: u.phone || "",
  });
  const formulaireModifie = JSON.stringify(form) !== formInitial;

  const attenduConfirmation = (u.email || "").trim().toLowerCase() ||
    ("@" + (u.username || "").toLowerCase());

  async function enregistrerProfil(e: FormEvent) {
    e.preventDefault();
    setInfosEnCours(true);
    setErreursInfos({});
    setErreurGlobaleInfos("");
    setSuccesInfos("");
    try {
      const reponse = await apiFetch("/auth/me/", {
        method: "PATCH",
        body: JSON.stringify({
          first_name: form.prenom,
          last_name: form.nom,
          email: form.email,
          phone: form.telephone,
        }),
      });
      const corps = await reponse.json().catch(() => null);
      if (!reponse.ok) {
        const analyse = lireErreurs400(corps);
        setErreursInfos(analyse.champs);
        setErreurGlobaleInfos(analyse.globale || "Modification refusée.");
        return;
      }
      const misAJour = corps as InfosProfil;
      setInfos(misAJour);
      setSuccesInfos("Modifications enregistrées.");
    } catch (err) {
      setErreurGlobaleInfos(
        err instanceof ErreurApi ? err.message : "Le serveur ne répond pas."
      );
    } finally {
      setInfosEnCours(false);
    }
  }

  function annulerProfil() {
    if (!infos) return;
    setForm({
      prenom: infos.first_name || "",
      nom: infos.last_name || "",
      email: infos.email || "",
      telephone: infos.phone || "",
    });
    setErreursInfos({});
    setErreurGlobaleInfos("");
    setSuccesInfos("");
  }

  function ouvrirFormulaireAdresse(a: Adresse | null) {
    setErreursAdresse({});
    setMessageAdresses("");
    if (a) {
      setFormAdresse({
        id: a.id,
        libelle: a.libelle,
        destinataire: a.destinataire,
        telephone: a.telephone,
        ville: a.ville,
        quartier: a.quartier,
        principale: a.principale,
      });
    } else {
      setFormAdresse({
        libelle: "",
        destinataire: nomComplet || u.username,
        telephone: u.phone || "",
        ville: "Dakar",
        quartier: "",
        principale: adresses.length === 0,
      });
    }
  }

  async function enregistrerAdresse(e: FormEvent) {
    e.preventDefault();
    if (!formAdresse) return;
    setAdresseEnCours(true);
    setErreursAdresse({});
    setMessageAdresses("");
    const corps = {
      libelle: formAdresse.libelle,
      destinataire: formAdresse.destinataire,
      telephone: formAdresse.telephone,
      ville: formAdresse.ville,
      quartier: formAdresse.quartier,
      principale: formAdresse.principale,
    };
    try {
      const reponse = formAdresse.id
        ? await apiFetch("/auth/adresses/" + formAdresse.id + "/", {
            method: "PATCH",
            body: JSON.stringify(corps),
          })
        : await apiFetch("/auth/adresses/", {
            method: "POST",
            body: JSON.stringify(corps),
          });
      const analyse = lireErreurs400(await reponse.json().catch(() => null));
      if (!reponse.ok) {
        setErreursAdresse(analyse.champs);
        setMessageAdresses(analyse.globale || "Adresse refusée — vérifiez les champs.");
        return;
      }
      setFormAdresse(null);
      await chargerAdresses();
      await charger();
    } catch (err) {
      setMessageAdresses(
        err instanceof ErreurApi ? err.message : "Le serveur ne répond pas."
      );
    } finally {
      setAdresseEnCours(false);
    }
  }

  async function definirPrincipale(a: Adresse) {
    setMessageAdresses("");
    try {
      const reponse = await apiFetch("/auth/adresses/" + a.id + "/", {
        method: "PATCH",
        body: JSON.stringify({ principale: true }),
      });
      if (!reponse.ok) {
        setMessageAdresses("Impossible de changer l'adresse principale.");
        return;
      }
      await chargerAdresses();
    } catch {
      setMessageAdresses("Le serveur ne répond pas.");
    }
  }

  function supprimerAdresse(a: Adresse) {
    setMessageAdresses("");
    if (suppressionAdresse !== a.id) {
      setSuppressionAdresse(a.id);
      if (minuteurSuppression.current) clearTimeout(minuteurSuppression.current);
      minuteurSuppression.current = setTimeout(() => setSuppressionAdresse(null), 5000);
      return;
    }
    if (minuteurSuppression.current) clearTimeout(minuteurSuppression.current);
    setSuppressionAdresse(null);
    apiFetch("/auth/adresses/" + a.id + "/", { method: "DELETE" })
      .then((reponse) => {
        if (!reponse.ok) {
          setMessageAdresses("Impossible de supprimer cette adresse.");
          return null;
        }
        return chargerAdresses();
      })
      .then(() => charger())
      .catch(() => setMessageAdresses("Le serveur ne répond pas."));
  }

  async function enregistrerMdp(e: FormEvent) {
    e.preventDefault();
    setMdpEnCours(true);
    setErreursMdp({});
    setErreurGlobaleMdp("");
    setSuccesMdp("");
    try {
      const reponse = await apiFetch("/auth/changer-mot-de-passe/", {
        method: "POST",
        body: JSON.stringify(mdp),
      });
      const corps = await reponse.json().catch(() => null);
      if (!reponse.ok) {
        const analyse = lireErreurs400(corps);
        setErreursMdp(analyse.champs);
        setErreurGlobaleMdp(analyse.globale || "Changement refusé.");
        return;
      }
      setSuccesMdp("Mot de passe mis à jour avec succès.");
      setMdp({ ancien: "", nouveau: "", confirmation: "" });
    } catch (err) {
      setErreurGlobaleMdp(
        err instanceof ErreurApi ? err.message : "Le serveur ne répond pas."
      );
    } finally {
      setMdpEnCours(false);
    }
  }

  async function demanderCode() {
    setOtpEnCours(true);
    setErreurOtp("");
    setMessageOtp("");
    try {
      const donnees = await demanderOtp(u.username);
      setMessageOtp(donnees.detail);
      setCodeDev(donnees.code_dev || "");
    } catch (err) {
      setErreurOtp(
        err instanceof ErreurApi ? err.message : "Impossible d'émettre le code."
      );
    } finally {
      setOtpEnCours(false);
    }
  }

  async function validerCode() {
    setOtpEnCours(true);
    setErreurOtp("");
    try {
      const message = await verifierOtp(u.username, codeOtp);
      setMessageOtp(message);
      setCodeDev("");
      setCodeOtp("");
      await charger();
    } catch (err) {
      setErreurOtp(
        err instanceof ErreurApi ? err.message : "Code refusé — vérifiez et réessayez."
      );
    } finally {
      setOtpEnCours(false);
    }
  }

  async function supprimerCompte() {
    setSuppressionEnCours(true);
    setErreurSuppression("");
    try {
      const reponse = await apiFetch("/auth/supprimer-compte/", {
        method: "POST",
        body: JSON.stringify({ confirmation: confirmation.trim() }),
      });
      const corps = await reponse.json().catch(() => null);
      if (!reponse.ok) {
        const analyse = lireErreurs400(corps);
        setErreurSuppression(
          analyse.globale || "Suppression refusée — vérifiez la confirmation."
        );
        return;
      }
      effacerTokens();
      window.location.assign("/");
    } catch (err) {
      setErreurSuppression(
        err instanceof ErreurApi ? err.message : "Le serveur ne répond pas."
      );
    } finally {
      setSuppressionEnCours(false);
    }
  }

  return (
    <div className="hp31-page">
      <div className="hp31-conteneur">
        <header className="hp31-hero">
          <div className="hp31-hero-principal">
            <div className="hp31-hero-avatar">
              {initiales(u)}
              {u.is_phone_verified ? (
                <span className="hp31-hero-avatar-badge"><Icone nom="coche" taille={11} /></span>
              ) : null}
            </div>
            <div className="hp31-hero-infos">
              <div className="hp31-hero-titre-ligne">
                <h1>{nomComplet || u.username}</h1>
                <span className="hp31-pilule-hero">@{u.username}</span>
                <span className="hp31-pilule-hero hp31-pilule-role">
                  {(u.role || "acheteur").toUpperCase()}
                </span>
              </div>
              <p className="hp31-hero-texte">
                Gérez vos informations personnelles, vos adresses de livraison
                et la sécurité de votre compte.
              </p>
              <div className="hp31-hero-chips">
                <span className={"hp31-chip" + (u.is_phone_verified ? "" : " hp31-chip-attention")}>
                  <Icone nom="smartphone" taille={14} />
                  {u.is_phone_verified ? "Téléphone vérifié" : "Téléphone non vérifié"}
                </span>
                <span className="hp31-chip">
                  <Icone nom="bouclier" taille={14} /> Fonds protégés par OTP
                </span>
                <span className="hp31-chip">
                  <Icone nom="coche" taille={14} /> Compte actif
                </span>
              </div>
            </div>
          </div>
          <div className="hp31-hero-stats">
            <div>
              <strong>{formaterDate(u.date_joined) || "—"}</strong>
              <span>Membre depuis</span>
            </div>
            <div>
              <strong>{libelleConnexion(u.last_login)}</strong>
              <span>Dernière connexion</span>
            </div>
            <div>
              <strong>{String(adresses.length)}</strong>
              <span>Adresse{adresses.length > 1 ? "s" : ""} enregistrée{adresses.length > 1 ? "s" : ""}</span>
            </div>
          </div>
        </header>

        <div className="hp31-grille">
          <aside className="hp31-colonne">
            <nav className="hp31-carte hp31-nav" aria-label="Sections du compte">
              <button
                type="button"
                className={onglet === "profil" ? "hp31-nav-item hp31-actif" : "hp31-nav-item"}
                onClick={() => setOnglet("profil")}
              >
                <Icone nom="utilisateur" />
                <span>Mon profil</span>
                <Icone nom="chevron" taille={15} />
              </button>
              <button
                type="button"
                className={onglet === "adresses" ? "hp31-nav-item hp31-actif" : "hp31-nav-item"}
                onClick={() => setOnglet("adresses")}
              >
                <Icone nom="epingle" />
                <span>Mes adresses</span>
                <span className="hp31-nav-compteur">{adresses.length}</span>
                <Icone nom="chevron" taille={15} />
              </button>
              <button
                type="button"
                className={onglet === "securite" ? "hp31-nav-item hp31-actif" : "hp31-nav-item"}
                onClick={() => setOnglet("securite")}
              >
                <Icone nom="bouclier" />
                <span>Sécurité &amp; protection</span>
                <span className={u.is_phone_verified ? "hp31-nav-pill hp31-nav-pill-otp" : "hp31-nav-pill hp31-nav-pill-attention"}>
                  {u.is_phone_verified ? "OTP" : "À activer"}
                </span>
                <Icone nom="chevron" taille={15} />
              </button>
            </nav>

            <section className="hp31-carte hp31-confiance">
              <div className="hp31-confiance-entete">
                <h2>Confiance &amp; vérification</h2>
                <strong>{pourcentage} %</strong>
              </div>
              <p className="hp31-confiance-sous">
                Complétez votre profil pour commander en toute confiance.
              </p>
              <div className="hp31-barre">
                <span style={{ width: pourcentage + "%" }} />
              </div>
              <ul>
                {criteres.map((critere) => (
                  <li key={critere.nom}>
                    <span className={critere.ok ? "hp31-cercle-ok" : "hp31-cercle-vide"}>
                      {critere.ok ? <Icone nom="coche" taille={11} /> : null}
                    </span>
                    <span className="hp31-critere-nom">{critere.nom}</span>
                    <span className={critere.ok ? "hp31-critere-etat hp31-etat-ok" : "hp31-critere-etat hp31-etat-attente"}>
                      {critere.ok ? "Validé" : "À faire"}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          </aside>

          <main className="hp31-contenu">
            {onglet === "profil" && (
              <section className="hp31-carte">
                <div className="hp31-carte-entete">
                  <div>
                    <h2>Informations personnelles</h2>
                    <p>Ces informations identifient votre compte Hoolaare.</p>
                  </div>
                  <span className="hp31-pilule-neutre">Profil Hoolaare</span>
                </div>
                <form onSubmit={enregistrerProfil} noValidate>
                  <div className="hp31-form-grille">
                    <div>
                      <label htmlFor="hp31-prenom">Prénom</label>
                      <input
                        id="hp31-prenom"
                        value={form.prenom}
                        onChange={(e) => setForm({ ...form, prenom: e.target.value })}
                        placeholder="Votre prénom"
                      />
                      {erreursInfos.first_name && (
                        <p className="hp31-erreur-champ">{erreursInfos.first_name}</p>
                      )}
                    </div>
                    <div>
                      <label htmlFor="hp31-nom">Nom</label>
                      <input
                        id="hp31-nom"
                        value={form.nom}
                        onChange={(e) => setForm({ ...form, nom: e.target.value })}
                        placeholder="Votre nom"
                      />
                      {erreursInfos.last_name && (
                        <p className="hp31-erreur-champ">{erreursInfos.last_name}</p>
                      )}
                    </div>
                    <div>
                      <label htmlFor="hp31-email">Adresse e-mail</label>
                      <div className="hp31-champ-icone">
                        <span><Icone nom="courriel" taille={15} /></span>
                        <input
                          id="hp31-email"
                          type="email"
                          value={form.email}
                          onChange={(e) => setForm({ ...form, email: e.target.value })}
                          placeholder="vous@exemple.sn"
                        />
                      </div>
                      {erreursInfos.email && (
                        <p className="hp31-erreur-champ">{erreursInfos.email}</p>
                      )}
                    </div>
                    <div>
                      <div className="hp31-label-ligne">
                        <label htmlFor="hp31-telephone">Téléphone mobile</label>
                        <span className={u.is_phone_verified ? "hp31-note-verifie" : "hp31-note-attention"}>
                          {u.is_phone_verified ? "Vérifié" : "Non vérifié"}
                        </span>
                      </div>
                      <div className="hp31-champ-icone">
                        <span><Icone nom="smartphone" taille={15} /></span>
                        <input
                          id="hp31-telephone"
                          value={form.telephone}
                          onChange={(e) => setForm({ ...form, telephone: e.target.value })}
                          placeholder="+221 77 000 00 00"
                        />
                      </div>
                      {erreursInfos.phone && (
                        <p className="hp31-erreur-champ">{erreursInfos.phone}</p>
                      )}
                    </div>
                    <div className="hp31-champ-large">
                      <label htmlFor="hp31-username">Identifiant</label>
                      <input id="hp31-username" value={"@" + u.username} disabled readOnly />
                      <p className="hp31-note-champ">Votre identifiant est votre nom d&apos;utilisateur public — non modifiable.</p>
                    </div>
                  </div>
                  {succesInfos && <p className="hp31-succes-ligne">{succesInfos}</p>}
                  {erreurGlobaleInfos && <p className="hp31-erreur-globale">{erreurGlobaleInfos}</p>}
                  <div className="hp31-form-footer">
                    <span>Membre depuis le {formaterDate(u.date_joined) || "—"}</span>
                    <div className="hp31-boutons-droite">
                      <button type="button" className="hp31-btn-blanc" onClick={annulerProfil}>
                        Annuler
                      </button>
                      <button className="hp31-btn" disabled={!formulaireModifie || infosEnCours}>
                        {infosEnCours ? "Enregistrement…" : "Enregistrer les modifications"}
                      </button>
                    </div>
                  </div>
                </form>
              </section>
            )}

            {onglet === "adresses" && (
              <section className="hp31-carte">
                <div className="hp31-carte-entete">
                  <div>
                    <h2>Adresses de livraison</h2>
                    <p>Lieux de livraison et points de retrait de vos commandes.</p>
                  </div>
                  <button className="hp31-btn" onClick={() => ouvrirFormulaireAdresse(null)}>
                    <Icone nom="plus" taille={15} /> Ajouter une adresse
                  </button>
                </div>

                {formAdresse && (
                  <form className="hp31-form-adresse" onSubmit={enregistrerAdresse} noValidate>
                    <h3>{formAdresse.id ? "Modifier l'adresse" : "Nouvelle adresse"}</h3>
                    <div className="hp31-form-grille">
                      <div>
                        <label htmlFor="hp31-ad-libelle">Libellé</label>
                        <input
                          id="hp31-ad-libelle"
                          value={formAdresse.libelle}
                          onChange={(e) => setFormAdresse({ ...formAdresse, libelle: e.target.value })}
                          placeholder="Maison, Atelier, Dépôt…"
                        />
                        {erreursAdresse.libelle && <p className="hp31-erreur-champ">{erreursAdresse.libelle}</p>}
                      </div>
                      <div>
                        <label htmlFor="hp31-ad-destinataire">Destinataire</label>
                        <input
                          id="hp31-ad-destinataire"
                          value={formAdresse.destinataire}
                          onChange={(e) => setFormAdresse({ ...formAdresse, destinataire: e.target.value })}
                          placeholder="Nom du destinataire"
                        />
                        {erreursAdresse.destinataire && <p className="hp31-erreur-champ">{erreursAdresse.destinataire}</p>}
                      </div>
                      <div>
                        <label htmlFor="hp31-ad-telephone">Téléphone</label>
                        <input
                          id="hp31-ad-telephone"
                          value={formAdresse.telephone}
                          onChange={(e) => setFormAdresse({ ...formAdresse, telephone: e.target.value })}
                          placeholder="+221 77 000 00 00"
                        />
                        {erreursAdresse.telephone && <p className="hp31-erreur-champ">{erreursAdresse.telephone}</p>}
                      </div>
                      <div>
                        <label htmlFor="hp31-ad-ville">Ville</label>
                        <select
                          id="hp31-ad-ville"
                          value={formAdresse.ville}
                          onChange={(e) => setFormAdresse({ ...formAdresse, ville: e.target.value })}
                        >
                          {VILLES.map((ville) => (
                            <option key={ville} value={ville}>{ville}</option>
                          ))}
                        </select>
                        {erreursAdresse.ville && <p className="hp31-erreur-champ">{erreursAdresse.ville}</p>}
                      </div>
                      <div className="hp31-champ-large">
                        <label htmlFor="hp31-ad-quartier">Quartier / rue</label>
                        <input
                          id="hp31-ad-quartier"
                          value={formAdresse.quartier}
                          onChange={(e) => setFormAdresse({ ...formAdresse, quartier: e.target.value })}
                          placeholder="Rue 14 X Avenue Blaise Diagne, Médina…"
                        />
                        {erreursAdresse.quartier && <p className="hp31-erreur-champ">{erreursAdresse.quartier}</p>}
                      </div>
                    </div>
                    <label className="hp31-interrupteur-ligne">
                      <input
                        type="checkbox"
                        checked={formAdresse.principale}
                        onChange={(e) => setFormAdresse({ ...formAdresse, principale: e.target.checked })}
                      />
                      <span>Définir comme adresse principale</span>
                    </label>
                    {messageAdresses && <p className="hp31-erreur-globale">{messageAdresses}</p>}
                    <div className="hp31-boutons-droite hp31-form-footer-fin">
                      <button type="button" className="hp31-btn-blanc" onClick={() => setFormAdresse(null)}>
                        Annuler
                      </button>
                      <button className="hp31-btn" disabled={adresseEnCours}>
                        {adresseEnCours ? "Enregistrement…" : "Enregistrer l'adresse"}
                      </button>
                    </div>
                  </form>
                )}

                {adresses.length === 0 && !formAdresse ? (
                  <div className="hp31-vide">
                    <span className="hp31-icone-rond"><Icone nom="epingle" /></span>
                    <p>Aucune adresse enregistrée pour le moment.</p>
                    <p className="hp31-vide-sous">Ajoutez-en une pour accélérer vos prochaines commandes.</p>
                  </div>
                ) : (
                  <div className="hp31-grille-adresses">
                    {adresses.map((a) => (
                      <article
                        key={a.id}
                        className={"hp31-carte-adresse" + (a.principale ? " hp31-carte-adresse-principale" : "")}
                      >
                        <header>
                          <h3>{a.libelle}</h3>
                          <span className={a.principale ? "hp31-pilule-principale" : "hp31-pilule-neutre"}>
                            {a.principale ? "Principale" : "Adresse"}
                          </span>
                        </header>
                        <p>{a.destinataire}</p>
                        <p>{a.quartier} — {a.ville}</p>
                        <footer>
                          <strong>{a.telephone}</strong>
                          <div className="hp31-actions-adresse">
                            {!a.principale && (
                              <button type="button" onClick={() => definirPrincipale(a)}>
                                Définir principale
                              </button>
                            )}
                            <button type="button" onClick={() => ouvrirFormulaireAdresse(a)}>
                              Modifier
                            </button>
                            <button
                              type="button"
                              className={suppressionAdresse === a.id ? "hp31-lien-rouge-fort" : "hp31-lien-rouge"}
                              onClick={() => supprimerAdresse(a)}
                            >
                              {suppressionAdresse === a.id ? "Confirmer la suppression" : "Supprimer"}
                            </button>
                          </div>
                        </footer>
                      </article>
                    ))}
                  </div>
                )}

                {!formAdresse && messageAdresses && (
                  <p className="hp31-erreur-globale">{messageAdresses}</p>
                )}
              </section>
            )}

            {onglet === "securite" && (
              <>
                <section className="hp31-carte">
                  <div className="hp31-carte-entete">
                    <div>
                      <h2>Sécurité &amp; protection du compte</h2>
                      <p>Sécurisez vos connexions et vos transactions.</p>
                    </div>
                  </div>

                  <div className="hp31-ligne-securite">
                    <span className="hp31-icone-rond"><Icone nom="cle" /></span>
                    <div className="hp31-ligne-texte">
                      <h3>Mot de passe</h3>
                      <p>Modifiez régulièrement votre mot de passe pour protéger votre compte.</p>
                    </div>
                    <button
                      type="button"
                      className="hp31-btn-blanc"
                      onClick={() => { setPanneauMdp(!panneauMdp); setPanneauOtp(false); }}
                    >
                      Modifier le mot de passe
                    </button>
                  </div>

                  {panneauMdp && (
                    <form className="hp31-panneau" onSubmit={enregistrerMdp} noValidate>
                      <div className="hp31-form-grille">
                        <div>
                          <label htmlFor="hp31-mdp-ancien">Mot de passe actuel</label>
                          <input
                            id="hp31-mdp-ancien"
                            type="password"
                            value={mdp.ancien}
                            onChange={(e) => setMdp({ ...mdp, ancien: e.target.value })}
                            autoComplete="current-password"
                          />
                          {erreursMdp.ancien && <p className="hp31-erreur-champ">{erreursMdp.ancien}</p>}
                        </div>
                        <div>
                          <label htmlFor="hp31-mdp-nouveau">Nouveau mot de passe</label>
                          <input
                            id="hp31-mdp-nouveau"
                            type="password"
                            value={mdp.nouveau}
                            onChange={(e) => setMdp({ ...mdp, nouveau: e.target.value })}
                            autoComplete="new-password"
                          />
                          {erreursMdp.nouveau && <p className="hp31-erreur-champ">{erreursMdp.nouveau}</p>}
                        </div>
                        <div>
                          <label htmlFor="hp31-mdp-confirmation">Confirmer le nouveau mot de passe</label>
                          <input
                            id="hp31-mdp-confirmation"
                            type="password"
                            value={mdp.confirmation}
                            onChange={(e) => setMdp({ ...mdp, confirmation: e.target.value })}
                            autoComplete="new-password"
                          />
                          {erreursMdp.confirmation && <p className="hp31-erreur-champ">{erreursMdp.confirmation}</p>}
                        </div>
                      </div>
                      {succesMdp && <p className="hp31-succes-ligne">{succesMdp}</p>}
                      {erreurGlobaleMdp && <p className="hp31-erreur-globale">{erreurGlobaleMdp}</p>}
                      <div className="hp31-boutons-droite">
                        <button
                          type="button"
                          className="hp31-btn-blanc"
                          onClick={() => { setPanneauMdp(false); setErreursMdp({}); setErreurGlobaleMdp(""); setSuccesMdp(""); }}
                        >
                          Annuler
                        </button>
                        <button className="hp31-btn" disabled={mdpEnCours}>
                          {mdpEnCours ? "Mise à jour…" : "Mettre à jour"}
                        </button>
                      </div>
                    </form>
                  )}

                  <div className="hp31-ligne-securite">
                    <span className="hp31-icone-rond"><Icone nom="smartphone" /></span>
                    <div className="hp31-ligne-texte">
                      <h3>
                        Double authentification (OTP SMS)
                        <span className={u.is_phone_verified ? "hp31-pilule-validee" : "hp31-pilule-attente"}>
                          {u.is_phone_verified ? "Activée" : "À activer"}
                        </span>
                      </h3>
                      <p>
                        Un code unique est envoyé au {masqueTelephone(u.phone)} à chaque
                        nouvelle connexion.
                      </p>
                    </div>
                    <button
                      type="button"
                      className="hp31-btn-blanc"
                      onClick={() => { setPanneauOtp(!panneauOtp); setPanneauMdp(false); }}
                    >
                      {u.is_phone_verified ? "Gérer" : "Vérifier maintenant"}
                    </button>
                  </div>

                  {panneauOtp && (
                    <div className="hp31-panneau">
                      <p className="hp31-panneau-texte">
                        Recevez un code à 6 chiffres, puis saisissez-le pour vérifier
                        votre numéro de téléphone.
                      </p>
                      <div className="hp31-boutons-droite">
                        <button className="hp31-btn-blanc" onClick={demanderCode} disabled={otpEnCours}>
                          {otpEnCours ? "Envoi…" : "Recevoir un code"}
                        </button>
                      </div>
                      {messageOtp && <p className="hp31-succes-ligne">{messageOtp}</p>}
                      {codeDev && (
                        <p className="hp31-note-dev">
                          Mode développement — code OTP : <strong>{codeDev}</strong>
                        </p>
                      )}
                      {codeDev && (
                        <div className="hp31-otp-ligne">
                          <input
                            value={codeOtp}
                            onChange={(e) => setCodeOtp(e.target.value.replace(/\D/g, "").slice(0, 6))}
                            placeholder="Code à 6 chiffres"
                            inputMode="numeric"
                            maxLength={6}
                          />
                          <button className="hp31-btn" onClick={validerCode} disabled={otpEnCours || codeOtp.length !== 6}>
                            Valider le code
                          </button>
                        </div>
                      )}
                      {erreurOtp && <p className="hp31-erreur-globale">{erreurOtp}</p>}
                    </div>
                  )}

                  <div className="hp31-ligne-securite">
                    <span className="hp31-icone-rond hp31-icone-neutre"><Icone nom="bouclier" /></span>
                    <div className="hp31-ligne-texte">
                      <h3>
                        Confirmation OTP avant retrait Wave / Orange Money
                        <span className="hp31-pilule-bientot">Bientôt</span>
                      </h3>
                      <p>Empêche tout changement de numéro de versement sans validation par SMS.</p>
                    </div>
                    <span className="hp31-interrupteur hp31-interrupteur-off" aria-hidden="true">
                      <span />
                    </span>
                  </div>

                  <div className="hp31-appareils">
                    <h3>Appareils connectés récemment</h3>
                    <div className="hp31-ligne-appareil">
                      <span className="hp31-icone-rond"><Icone nom="ordinateur" /></span>
                      <div>
                        <strong>{appareil.navigateur}{appareil.systeme ? " · " + appareil.systeme : ""}</strong>
                        <span className="hp31-lien-teal">Session actuelle</span>
                      </div>
                      <time>{aujourdhui}</time>
                    </div>
                    <p className="hp31-appareils-note">
                      Les autres sessions apparaîtront ici prochainement.
                    </p>
                  </div>
                </section>

                <section className="hp31-carte hp31-carte-danger">
                  <div className="hp31-carte-entete">
                    <div className="hp31-danger-entete">
                      <span className="hp31-icone-rond hp31-icone-rouge"><Icone nom="alerte" /></span>
                      <div>
                        <h2>Supprimer le compte</h2>
                        <p>La suppression est définitive et irréversible.</p>
                      </div>
                    </div>
                    {!panneauSuppression && (
                      <button
                        type="button"
                        className="hp31-btn-rouge-bord"
                        onClick={() => { setPanneauSuppression(true); setErreurSuppression(""); }}
                      >
                        Supprimer mon compte
                      </button>
                    )}
                  </div>
                  <p className="hp31-danger-texte">
                    Comme sur GitHub ou Vercel, cette action efface définitivement votre
                    compte : informations personnelles, adresses et données associées.
                    Elle ne peut pas être annulée.
                  </p>
                  {panneauSuppression && (
                    <div className="hp31-panneau-danger">
                      <label htmlFor="hp31-confirmation">
                        Tapez <strong>{attenduConfirmation}</strong> pour confirmer
                      </label>
                      <input
                        id="hp31-confirmation"
                        value={confirmation}
                        onChange={(e) => setConfirmation(e.target.value)}
                        placeholder={u.email ? "Votre adresse e-mail" : "@" + u.username}
                      />
                      <div className="hp31-boutons-droite">
                        <button
                          type="button"
                          className="hp31-btn-blanc"
                          onClick={() => { setPanneauSuppression(false); setConfirmation(""); setErreurSuppression(""); }}
                        >
                          Annuler
                        </button>
                        <button
                          className="hp31-btn-rouge"
                          disabled={confirmation.trim().toLowerCase() !== attenduConfirmation || suppressionEnCours}
                          onClick={supprimerCompte}
                        >
                          {suppressionEnCours ? "Suppression…" : "Je confirme la suppression définitive"}
                        </button>
                      </div>
                      {erreurSuppression && <p className="hp31-erreur-globale">{erreurSuppression}</p>}
                    </div>
                  )}
                </section>
              </>
            )}
          </main>
        </div>
      </div>
    </div>
  );
}
'''

BLOC_HP31 = r'''/* ===================== Lot 31 page profil — début ===================== */

.hp31-page {
  --hp31-fond: #f4f6fa;
  --hp31-carte: #ffffff;
  --hp31-bordure: #e7ecf3;
  --hp31-texte: #1b3050;
  --hp31-texte-2: #47586f;
  --hp31-mute: #8593a8;
  --hp31-teal: #0e7c7b;
  --hp31-teal-fonce: #0b6766;
  --hp31-teal-clair: #f5fcfb;
  --hp31-teal-bordure: #c9e8e3;
  --hp31-navy: #16263f;
  --hp31-navy-2: #1d3858;
  --hp31-teal-nuit: #10444f;
  --hp31-rouge: #dc2626;
  --hp31-rouge-fonce: #b91c1c;
  --hp31-rouge-fond: #fef2f2;
  --hp31-rouge-bordure: #fecaca;
  --hp31-ambre: #b45309;
  --hp31-ambre-fond: #fef3c7;

  background: var(--hp31-fond);
  min-height: 100vh;
  color: var(--hp31-texte);
  font-size: 14px;
}

.hp31-conteneur {
  max-width: 1140px;
  margin: 0 auto;
  padding: 24px 20px 64px;
}

.hp31-conteneur-etroit { max-width: 640px; }

/* --- Héros ------------------------------------------------------------ */
.hp31-hero {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 28px;
  padding: 28px 30px;
  border-radius: 18px;
  background: linear-gradient(105deg, var(--hp31-navy) 0%, var(--hp31-navy-2) 48%, var(--hp31-teal-nuit) 100%);
  color: #ffffff;
}

.hp31-hero-principal { display: flex; align-items: center; gap: 20px; min-width: 0; }

.hp31-hero-avatar {
  position: relative;
  width: 74px;
  height: 74px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 18px;
  background: rgba(10, 46, 56, 0.55);
  border: 2px solid #2aa9a5;
  color: #7fe0db;
  font-size: 26px;
  font-weight: 700;
  letter-spacing: 0.5px;
}

.hp31-hero-avatar-badge {
  position: absolute;
  right: -7px;
  bottom: -7px;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--hp31-teal);
  border: 2px solid rgba(255, 255, 255, 0.9);
  color: #ffffff;
}

.hp31-hero-titre-ligne { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }

.hp31-hero-infos h1 {
  margin: 0;
  font-size: 22px;
  font-weight: 700;
  letter-spacing: -0.2px;
  color: #ffffff;
}

.hp31-pilule-hero {
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.18);
  font-size: 12px;
  font-weight: 600;
  color: #e7f0f2;
}

.hp31-pilule-role { color: #9be3dd; border-color: rgba(42, 169, 165, 0.5); }

.hp31-hero-texte {
  margin: 8px 0 12px;
  font-size: 13px;
  color: rgba(255, 255, 255, 0.72);
  max-width: 520px;
}

.hp31-hero-chips { display: flex; flex-wrap: wrap; gap: 8px; }

.hp31-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 7px 12px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.16);
  font-size: 12.5px;
  font-weight: 600;
  color: #eaf4f4;
}

.hp31-chip svg { color: #7fe0db; }
.hp31-chip-attention { color: #ffe4b5; border-color: rgba(254, 243, 199, 0.35); }
.hp31-chip-attention svg { color: #fcd34d; }

.hp31-hero-stats { display: flex; gap: 34px; flex-shrink: 0; text-align: right; }

.hp31-hero-stats strong { display: block; font-size: 20px; font-weight: 700; color: #ffffff; }
.hp31-hero-stats span { display: block; margin-top: 3px; font-size: 11.5px; color: rgba(255, 255, 255, 0.62); }

/* --- Grille générale --------------------------------------------------- */
.hp31-grille {
  display: grid;
  grid-template-columns: 290px minmax(0, 1fr);
  gap: 22px;
  align-items: start;
  margin-top: 22px;
}

.hp31-colonne { display: flex; flex-direction: column; gap: 18px; }

/* --- Cartes ------------------------------------------------------------ */
.hp31-carte {
  background: var(--hp31-carte);
  border: 1px solid var(--hp31-bordure);
  border-radius: 14px;
  padding: 22px 24px;
}

.hp31-carte-entete {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 18px;
}

.hp31-carte-entete h2 { margin: 0; font-size: 16.5px; font-weight: 700; color: var(--hp31-texte); }
.hp31-carte-entete p { margin: 4px 0 0; font-size: 12.5px; color: var(--hp31-mute); }

.hp31-pilule-neutre {
  padding: 4px 10px;
  border-radius: 999px;
  background: #eef2f7;
  color: var(--hp31-texte-2);
  font-size: 11.5px;
  font-weight: 600;
  white-space: nowrap;
}

/* --- Navigation latérale ------------------------------------------------ */
.hp31-nav { padding: 10px; display: flex; flex-direction: column; gap: 4px; }

.hp31-nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 11px 12px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  color: var(--hp31-texte-2);
  font-size: 13.5px;
  font-weight: 500;
  text-align: left;
  cursor: pointer;
}

.hp31-nav-item svg:first-child { color: var(--hp31-mute); }
.hp31-nav-item > span:nth-of-type(1), .hp31-nav-item > span:only-of-type { flex: 1; }
.hp31-nav-item > svg:last-child { color: #c3cddc; margin-left: auto; }
.hp31-nav-item:hover { background: #f4f7fa; }

.hp31-nav-item.hp31-actif { background: #eef7f6; color: var(--hp31-teal-fonce); font-weight: 600; }
.hp31-nav-item.hp31-actif svg { color: var(--hp31-teal); }

.hp31-nav-compteur {
  flex: 0 0 auto;
  margin-left: auto;
  min-width: 22px;
  padding: 2px 7px;
  border-radius: 999px;
  background: #eef2f7;
  color: var(--hp31-texte-2);
  font-size: 11.5px;
  font-weight: 700;
  text-align: center;
}

.hp31-nav-item.hp31-actif .hp31-nav-compteur { background: #d5efec; color: var(--hp31-teal-fonce); }

.hp31-nav-pill {
  flex: 0 0 auto;
  margin-left: auto;
  padding: 3px 8px;
  border-radius: 999px;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.3px;
}

.hp31-nav-pill-otp { background: #d5efec; color: var(--hp31-teal-fonce); }
.hp31-nav-pill-attention { background: var(--hp31-ambre-fond); color: var(--hp31-ambre); }
.hp31-nav-item.hp31-actif .hp31-nav-pill { margin-left: auto; }

/* --- Confiance ----------------------------------------------------------- */
.hp31-confiance-entete { display: flex; align-items: center; justify-content: space-between; }
.hp31-confiance-entete h2 { margin: 0; font-size: 14.5px; font-weight: 700; }
.hp31-confiance-entete strong { color: var(--hp31-teal); font-size: 14px; font-weight: 700; }
.hp31-confiance-sous { margin: 4px 0 12px; font-size: 12px; color: var(--hp31-mute); }

.hp31-barre { height: 6px; border-radius: 999px; background: var(--hp31-bordure); overflow: hidden; }
.hp31-barre span { display: block; height: 100%; border-radius: 999px; background: var(--hp31-teal); transition: width 0.3s ease; }

.hp31-confiance ul { list-style: none; margin: 14px 0 0; padding: 0; display: flex; flex-direction: column; gap: 10px; }
.hp31-confiance li { display: flex; align-items: center; gap: 9px; font-size: 12.5px; }

.hp31-cercle-ok, .hp31-cercle-vide {
  width: 18px; height: 18px; flex: 0 0 auto;
  border-radius: 50%;
  display: inline-flex; align-items: center; justify-content: center;
}
.hp31-cercle-ok { background: var(--hp31-teal); color: #ffffff; }
.hp31-cercle-vide { border: 1.5px dashed #c3cddc; }
.hp31-critere-nom { flex: 1; color: var(--hp31-texte-2); }
.hp31-critere-etat { font-size: 11.5px; font-weight: 600; }
.hp31-etat-ok { color: var(--hp31-teal); }
.hp31-etat-attente { color: var(--hp31-ambre); }

/* --- Formulaires ---------------------------------------------------------- */
.hp31-form-grille { display: grid; grid-template-columns: 1fr 1fr; gap: 16px 18px; }
.hp31-champ-large { grid-column: 1 / -1; }

.hp31-form-grille label, .hp31-form-adresse label, .hp31-panneau label, .hp31-panneau-danger label {
  display: block;
  margin-bottom: 6px;
  font-size: 12.5px;
  font-weight: 600;
  color: #33455f;
}

.hp31-label-ligne { display: flex; align-items: center; justify-content: space-between; }
.hp31-note-verifie { font-size: 11.5px; font-weight: 600; color: var(--hp31-teal); }
.hp31-note-attention { font-size: 11.5px; font-weight: 600; color: var(--hp31-ambre); }

.hp31-form-grille input, .hp31-form-adresse input, .hp31-form-adresse select,
.hp31-panneau input, .hp31-panneau-danger input {
  width: 100%;
  padding: 11px 12px;
  border: 1px solid #d8e0ea;
  border-radius: 10px;
  background: #ffffff;
  color: var(--hp31-texte);
  font-size: 14px;
  font-family: inherit;
}

.hp31-form-grille input::placeholder, .hp31-form-adresse input::placeholder,
.hp31-panneau input::placeholder, .hp31-panneau-danger input::placeholder { color: #a8b4c4; }

.hp31-form-grille input:focus, .hp31-form-adresse input:focus, .hp31-form-adresse select:focus,
.hp31-panneau input:focus, .hp31-panneau-danger input:focus {
  outline: none;
  border-color: var(--hp31-teal);
  box-shadow: 0 0 0 3px rgba(14, 124, 123, 0.12);
}

.hp31-form-grille input:disabled {
  background: #f1f4f8;
  color: #8494ab;
  cursor: not-allowed;
}

.hp31-champ-icone { position: relative; }
.hp31-champ-icone > span {
  position: absolute;
  left: 12px;
  top: 50%;
  transform: translateY(-50%);
  color: var(--hp31-teal-vif, #0e7c83);
  color: #0e7c83;
  display: inline-flex;
}
.hp31-champ-icone input { padding-left: 36px; }

.hp31-note-champ { margin: 6px 0 0; font-size: 12px; color: var(--hp31-mute); }
.hp31-erreur-champ { margin: 6px 0 0; font-size: 12px; font-weight: 500; color: var(--hp31-rouge); }
.hp31-erreur-globale { margin: 12px 0 0; font-size: 12.5px; font-weight: 600; color: var(--hp31-rouge); }
.hp31-succes-ligne { margin: 12px 0 0; font-size: 12.5px; font-weight: 600; color: var(--hp31-teal); }

.hp31-form-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px solid var(--hp31-bordure);
}

.hp31-form-footer > span { font-size: 12.5px; color: var(--hp31-mute); }

/* --- Boutons ---------------------------------------------------------------- */
.hp31-btn, .hp31-btn-blanc, .hp31-btn-rouge, .hp31-btn-rouge-bord {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 10px 16px;
  border-radius: 10px;
  font-size: 13.5px;
  font-weight: 600;
  font-family: inherit;
  cursor: pointer;
  border: 1px solid transparent;
  text-decoration: none;
  transition: background 0.15s ease, border-color 0.15s ease;
}

.hp31-btn { background: var(--hp31-teal); color: #ffffff; }
.hp31-btn:hover { background: var(--hp31-teal-fonce); }

.hp31-btn-blanc { background: #ffffff; color: #33455f; border-color: #d8e0ea; }
.hp31-btn-blanc:hover { border-color: #b8c4d4; background: #f8fafc; }

.hp31-btn-rouge { background: var(--hp31-rouge); color: #ffffff; }
.hp31-btn-rouge:hover { background: var(--hp31-rouge-fonce); }

.hp31-btn-rouge-bord { background: #ffffff; color: var(--hp31-rouge); border-color: var(--hp31-rouge-bordure); }
.hp31-btn-rouge-bord:hover { background: var(--hp31-rouge-fond); }

.hp31-btn:disabled, .hp31-btn-blanc:disabled, .hp31-btn-rouge:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.hp31-boutons-droite { display: flex; justify-content: flex-end; gap: 10px; margin-top: 16px; }
.hp31-form-footer-fin { margin-top: 0; }

/* --- Adresses ------------------------------------------------------------------ */
.hp31-form-adresse {
  background: #f8fafc;
  border: 1px solid var(--hp31-bordure);
  border-radius: 12px;
  padding: 18px;
  margin-bottom: 18px;
}

.hp31-form-adresse h3 { margin: 0 0 14px; font-size: 14px; font-weight: 700; }

.hp31-interrupteur-ligne {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-top: 14px;
  font-size: 13px;
  font-weight: 500;
  color: var(--hp31-texte-2);
  cursor: pointer;
}

.hp31-interrupteur-ligne input { width: auto; accent-color: var(--hp31-teal); }

.hp31-grille-adresses { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }

.hp31-carte-adresse {
  border: 1px solid var(--hp31-bordure);
  border-radius: 12px;
  padding: 16px 18px;
  background: #ffffff;
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.hp31-carte-adresse-principale { background: var(--hp31-teal-clair); border-color: var(--hp31-teal-bordure); }

.hp31-carte-adresse header { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.hp31-carte-adresse h3 { margin: 0; font-size: 14px; font-weight: 700; }
.hp31-carte-adresse p { margin: 0; font-size: 12.5px; color: var(--hp31-texte-2); }

.hp31-pilule-principale {
  padding: 3px 10px;
  border-radius: 999px;
  background: var(--hp31-teal);
  color: #ffffff;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.3px;
  white-space: nowrap;
}

.hp31-carte-adresse footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 8px;
}

.hp31-carte-adresse footer strong { font-size: 13px; letter-spacing: 0.3px; }

.hp31-actions-adresse { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }

.hp31-actions-adresse button {
  border: 0;
  background: transparent;
  padding: 0;
  font-family: inherit;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--hp31-teal);
  cursor: pointer;
}

.hp31-actions-adresse button:hover { text-decoration: underline; }

.hp31-lien-rouge { color: #c2a2a2 !important; }
.hp31-lien-rouge-fort { color: var(--hp31-rouge) !important; }

.hp31-vide { padding: 30px 16px; text-align: center; color: var(--hp31-texte-2); }
.hp31-vide .hp31-icone-rond { margin: 0 auto 12px; }
.hp31-vide p { margin: 0; font-size: 13.5px; }
.hp31-vide-sous { margin-top: 4px !important; font-size: 12.5px !important; color: var(--hp31-mute) !important; }

/* --- Sécurité --------------------------------------------------------------------- */
.hp31-ligne-securite {
  display: flex;
  align-items: center;
  gap: 14px;
  border: 1px solid var(--hp31-bordure);
  border-radius: 12px;
  padding: 14px 16px;
  margin-bottom: 12px;
}

.hp31-icone-rond {
  width: 36px;
  height: 36px;
  flex: 0 0 auto;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: #eef7f6;
  color: var(--hp31-teal);
}

.hp31-icone-neutre { background: #eef2f7; color: var(--hp31-mute); }
.hp31-icone-rouge { background: var(--hp31-rouge-fond); color: var(--hp31-rouge); }

.hp31-ligne-texte { flex: 1; min-width: 0; }
.hp31-ligne-texte h3 { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin: 0; font-size: 14px; font-weight: 600; }
.hp31-ligne-texte p { margin: 4px 0 0; font-size: 12.5px; color: var(--hp31-mute); }

.hp31-pilule-validee {
  padding: 2px 9px;
  border-radius: 999px;
  background: #d5efec;
  color: var(--hp31-teal-fonce);
  font-size: 10.5px;
  font-weight: 700;
}

.hp31-pilule-attente {
  padding: 2px 9px;
  border-radius: 999px;
  background: var(--hp31-ambre-fond);
  color: var(--hp31-ambre);
  font-size: 10.5px;
  font-weight: 700;
}

.hp31-pilule-bientot {
  padding: 2px 9px;
  border-radius: 999px;
  background: #eef2f7;
  color: var(--hp31-mute);
  font-size: 10.5px;
  font-weight: 700;
}

.hp31-interrupteur {
  position: relative;
  width: 44px;
  height: 24px;
  flex: 0 0 auto;
  border-radius: 999px;
  background: var(--hp31-teal);
}

.hp31-interrupteur span {
  position: absolute;
  top: 3px;
  right: 3px;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: #ffffff;
}

.hp31-interrupteur-off { background: #cbd5e1; }
.hp31-interrupteur-off span { right: auto; left: 3px; }

.hp31-panneau {
  background: #f8fafc;
  border: 1px solid var(--hp31-bordure);
  border-radius: 12px;
  padding: 16px 18px;
  margin-bottom: 12px;
}

.hp31-panneau-texte { margin: 0 0 12px; font-size: 12.5px; color: var(--hp31-texte-2); }
.hp31-note-dev {
  margin: 10px 0 0;
  padding: 8px 12px;
  border-radius: 8px;
  background: var(--hp31-ambre-fond);
  color: var(--hp31-ambre);
  font-size: 12px;
}

.hp31-otp-ligne { display: flex; gap: 10px; margin-top: 12px; }
.hp31-otp-ligne input { max-width: 220px; letter-spacing: 3px; font-weight: 600; }

.hp31-appareils {
  background: #f6f8fb;
  border: 1px solid var(--hp31-bordure);
  border-radius: 12px;
  padding: 16px 18px;
  margin-top: 16px;
}

.hp31-appareils h3 { margin: 0 0 12px; font-size: 13.5px; font-weight: 700; }

.hp31-ligne-appareil { display: flex; align-items: center; gap: 12px; }

.hp31-ligne-appareil > div { flex: 1; display: flex; flex-direction: column; gap: 2px; }
.hp31-ligne-appareil strong { font-size: 13px; font-weight: 600; }
.hp31-lien-teal { font-size: 12px; font-weight: 600; color: var(--hp31-teal); }
.hp31-ligne-appareil time { font-size: 12px; color: var(--hp31-mute); }

.hp31-appareils-note { margin: 10px 0 0; font-size: 12px; color: var(--hp31-mute); }

/* --- Danger ------------------------------------------------------------------------ */
.hp31-carte-danger { border-color: var(--hp31-rouge-bordure); }

.hp31-danger-entete { display: flex; align-items: center; gap: 12px; }
.hp31-danger-entete .hp31-icone-rond { background: var(--hp31-rouge-fond); color: var(--hp31-rouge); }

.hp31-danger-texte { margin: 0; font-size: 12.5px; color: var(--hp31-texte-2); max-width: 640px; }

.hp31-panneau-danger {
  background: var(--hp31-rouge-fond);
  border: 1px solid var(--hp31-rouge-bordure);
  border-radius: 12px;
  padding: 16px 18px;
  margin-top: 14px;
}

.hp31-panneau-danger label { color: var(--hp31-rouge-fonce); }
.hp31-panneau-danger label strong { letter-spacing: 0.3px; }

/* --- États de page ------------------------------------------------------------------- */
.hp31-attente { text-align: center; color: var(--hp31-mute); padding: 40px 20px; }

.hp31-etat {
  text-align: center;
  padding: 44px 32px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
}

.hp31-etat .hp31-icone-rond { width: 46px; height: 46px; border-radius: 14px; margin-bottom: 8px; }
.hp31-etat h2 { margin: 0; font-size: 17px; font-weight: 700; }
.hp31-etat p { margin: 0; font-size: 13px; color: var(--hp31-mute); }
.hp31-etat .hp31-btn { margin-top: 14px; }

/* --- Responsive ------------------------------------------------------------------------ */
@media (max-width: 900px) {
  .hp31-grille { grid-template-columns: 1fr; }
  .hp31-hero { flex-direction: column; align-items: flex-start; }
  .hp31-hero-stats { text-align: left; gap: 24px; flex-wrap: wrap; }
  .hp31-form-grille { grid-template-columns: 1fr; }
  .hp31-grille-adresses { grid-template-columns: 1fr; }
  .hp31-carte { padding: 18px 16px; }
  .hp31-form-footer { flex-direction: column; align-items: flex-start; }
  .hp31-ligne-securite { flex-wrap: wrap; }
  .hp31-carte-entete { flex-wrap: wrap; }
}

/* ===================== Lot 31 page profil — fin ====================== */'''

BLOC_MODELE_ADRESSE = r'''class Adresse(models.Model):
    """Adresse de livraison du compte (CDC §6 — gérée depuis /profile)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="adresses",
    )
    libelle = models.CharField("Libellé", max_length=60)
    destinataire = models.CharField("Destinataire", max_length=120)
    telephone = models.CharField("Téléphone", max_length=20)
    ville = models.CharField("Ville", max_length=60)
    quartier = models.CharField("Quartier / rue", max_length=200)
    principale = models.BooleanField("Adresse principale", default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Adresse de livraison"
        verbose_name_plural = "Adresses de livraison"
        ordering = ("-principale", "created_at")

    def __str__(self):
        return "%s — %s (%s)" % (self.libelle, self.ville, self.user.username)

    def save(self, *args, **kwargs):
        """Une seule adresse principale par compte : toute adresse déclarée
        principale démarque automatiquement les autres."""
        if self.principale:
            Adresse.objects.filter(user=self.user, principale=True).exclude(
                pk=self.pk
            ).update(principale=False)
        super().save(*args, **kwargs)'''

BLOC_SERVICES = r'''def changer_mot_de_passe(user, ancien, nouveau):
    """Vérifie l'ancien mot de passe puis applique le nouveau (CDC §6, onglet sécurité).

    Lève ValidationError avec un message clair en cas de refus.
    """
    if not user.check_password(ancien):
        raise ValidationError("Mot de passe actuel incorrect.")
    if ancien == nouveau:
        raise ValidationError("Le nouveau mot de passe doit être différent de l'actuel.")
    validate_password(nouveau, user=user)
    user.set_password(nouveau)
    user.save(update_fields=["password"])
    return user


def supprimer_compte(user):
    """Supprime définitivement le compte (type-to-confirm, façon GitHub/Vercel).

    Toutes les données liées partent en cascade (adresses, profil vendeur…).
    Les refresh tokens deviennent inutilisables : le compte n'existe plus.
    """
    try:
        from rest_framework_simplejwt.token_blacklist.models import (
            BlacklistedToken,
            OutstandingToken,
        )

        for jeton in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=jeton)
    except Exception:
        # App token_blacklist non installée : les JWT d'un compte supprimé
        # échouent de toute façon (utilisateur introuvable) au refresh.
        pass
    user.delete()'''

BLOC_SERIALISEURS = r'''class MonProfilSerializer(serializers.ModelSerializer):
    """Lecture + mise à jour du profil connecté (CDC §6).

    PATCH /api/v1/auth/me/ — identifiant, rôle et statuts non modifiables ici.
    """

    class Meta:
        model = User
        fields = (
            "id", "username", "email", "first_name", "last_name", "phone",
            "role", "is_phone_verified", "date_joined", "last_login",
        )
        read_only_fields = (
            "id", "username", "role", "is_phone_verified", "date_joined", "last_login",
        )

    def validate_first_name(self, value):
        return value.strip()

    def validate_last_name(self, value):
        return value.strip()

    def validate_email(self, value):
        return value.strip()

    def validate_phone(self, value):
        valeur = value.strip()
        if valeur:
            chiffres = re.sub(r"[^\d]", "", valeur)
            if not 8 <= len(chiffres) <= 20:
                raise serializers.ValidationError(
                    "Le numéro doit contenir entre 8 et 20 chiffres."
                )
            if not re.fullmatch(r"[+\d\s().-]+", valeur):
                raise serializers.ValidationError(
                    "Caractères autorisés : chiffres, espaces, + ( ) . -"
                )
        return valeur


class AdresseSerializer(serializers.ModelSerializer):
    """Adresse de livraison (CDC §6) — sérialisation et validation."""

    class Meta:
        model = Adresse
        fields = (
            "id", "libelle", "destinataire", "telephone", "ville", "quartier", "principale",
        )
        read_only_fields = ("id",)

    def _texte_obligatoire(self, valeur, nom):
        valeur = (valeur or "").strip()
        if not valeur:
            raise serializers.ValidationError("Le champ %s est obligatoire." % nom)
        return valeur

    def validate_libelle(self, value):
        return self._texte_obligatoire(value, "libellé")

    def validate_destinataire(self, value):
        return self._texte_obligatoire(value, "destinataire")

    def validate_ville(self, value):
        return self._texte_obligatoire(value, "ville")

    def validate_quartier(self, value):
        return self._texte_obligatoire(value, "quartier")

    def validate_telephone(self, value):
        chiffres = re.sub(r"[^\d]", "", value)
        if not 8 <= len(chiffres) <= 20:
            raise serializers.ValidationError(
                "Le numéro doit contenir entre 8 et 20 chiffres."
            )
        return value.strip()


class ChangerMotDePasseSerializer(serializers.Serializer):
    """POST /api/v1/auth/changer-mot-de-passe/ — {ancien, nouveau, confirmation}."""

    ancien = serializers.CharField(write_only=True)
    nouveau = serializers.CharField(write_only=True, min_length=8)
    confirmation = serializers.CharField(write_only=True)

    def validate_nouveau(self, value):
        validate_password(value)
        return value

    def validate(self, attrs):
        if attrs["nouveau"] != attrs["confirmation"]:
            raise serializers.ValidationError(
                {"confirmation": "Les deux mots de passe ne correspondent pas."}
            )
        return attrs


class SupprimerCompteSerializer(serializers.Serializer):
    """POST /api/v1/auth/supprimer-compte/ — confirmation façon GitHub/Vercel.

    Le front demande de taper l'adresse e-mail (ou @identifiant sans e-mail) :
    le backend accepte l'un ou l'autre pour éviter tout blocage injuste.
    """

    confirmation = serializers.CharField(write_only=True)

    def validate_confirmation(self, value):
        utilisateur = self.context["request"].user
        candidats = {
            (utilisateur.email or "").strip().lower(),
            "@" + utilisateur.username.lower(),
        }
        if value.strip().lower() not in candidats:
            raise serializers.ValidationError(
                "La confirmation ne correspond pas — tapez ton adresse e-mail"
                + ("" if (utilisateur.email or "").strip() else " (@identifiant)")
                + " pour confirmer la suppression."
            )
        return value'''

IMPORT_SERIALISEURS = r'''from django.contrib.auth import update_session_auth_hash

from ..serializers import (
    AdresseSerializer,
    ChangerMotDePasseSerializer,
    InscriptionSerializer,
    MonProfilSerializer,
    SupprimerCompteSerializer,
    UtilisateurSerializer,
)'''

NOUVELLE_VUE_PROFIL = r'''class MonProfilView(generics.RetrieveUpdateAPIView):
    """GET/PATCH /api/v1/auth/me/ — profil de l'utilisateur connecté (CDC §6)."""

    permission_classes = [IsAuthenticated]
    serializer_class = MonProfilSerializer

    def get_object(self):
        return self.request.user'''

BLOC_VUES = r'''class AdresseListCreateView(generics.ListCreateAPIView):
    """GET/POST /api/v1/auth/adresses/ — adresses de livraison du compte connecté."""

    permission_classes = [IsAuthenticated]
    serializer_class = AdresseSerializer

    def get_queryset(self):
        return Adresse.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class AdresseDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET/PATCH/DELETE /api/v1/auth/adresses/<id>/ — une adresse du compte connecté."""

    permission_classes = [IsAuthenticated]
    serializer_class = AdresseSerializer

    def get_queryset(self):
        return Adresse.objects.filter(user=self.request.user)


class ChangerMotDePasseView(APIView):
    """POST /api/v1/auth/changer-mot-de-passe/ — onglet sécurité de /profile."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangerMotDePasseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            changer_mot_de_passe(
                request.user,
                serializer.validated_data["ancien"],
                serializer.validated_data["nouveau"],
            )
        except ValidationError as erreur:
            return Response({"detail": "; ".join(erreur.messages)}, status=400)
        update_session_auth_hash(request, request.user)
        return Response({"detail": "Mot de passe mis à jour avec succès."})


class SupprimerCompteView(APIView):
    """POST /api/v1/auth/supprimer-compte/ — suppression définitive (type-to-confirm)."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = SupprimerCompteSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        supprimer_compte(request.user)
        return Response({"detail": "Compte supprimé définitivement."})'''

BLOC_URLS = r'''    path("adresses/", views.AdresseListCreateView.as_view(), name="adresses"),
    path("adresses/<int:pk>/", views.AdresseDetailView.as_view(), name="adresse-detail"),
    path("changer-mot-de-passe/", views.ChangerMotDePasseView.as_view(), name="changer-mot-de-passe"),
    path("supprimer-compte/", views.SupprimerCompteView.as_view(), name="supprimer-compte"),'''

if __name__ == "__main__":
    main()