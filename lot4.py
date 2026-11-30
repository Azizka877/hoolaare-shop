# -*- coding: utf-8 -*-
"""
lot4b.py — Lot 4b : migration des hooks vers TanStack Query (code pro).

À placer À LA RACINE du monorepo (~/Desktop/ecommerce/hoolaare-shop/) puis :

    python lot4b.py
    cd frontend
    npm install        # installe @tanstack/react-query, retire zustand
    npm run build
    git add -A
    git commit -m "lot 4b: TanStack Query pour l'état serveur"
    git push

Prérequis : le Lot 4 doit déjà être appliqué (lot4.py : design system,
hooks, EnTete/PiedDePage, page catalogue).

Pourquoi TanStack Query ? Pour un projet de cette envergure on sépare les
deux natures d'état, comme dans une équipe pro :
  - ÉTAT SERVEUR (profil, catégories, produits) -> TanStack Query :
    cache par clé, invalidation après mutation, relance réseau, données
    fraîches pendant le chargement (keepPreviousData), session restaurée
    au montage sans effet manuel.
  - ÉTAT D'INTERFACE (champs de formulaire, filtres, page courante)
    -> useState, comme avant.
Zustand est RETIRÉ : le profil devient la requête ['profil'] partagée —
un seul mécanisme au lieu de deux.

Ce que le script fait (chaque fichier écrasé est gardé en .bak ; re-run
sans danger — tout ce qui est déjà à jour est ignoré) :

  NOUVEAUX FICHIERS
    src/components/Providers.tsx   QueryClientProvider (instance par
                                   navigateur, options pro : staleTime,
                                   retry 1, pas de refetch au focus)

  FICHIERS REMPLACÉS
    src/hooks/useAuth.ts           useProfil + mutations (connexion,
                                   inscription + auto-login, déconnexion,
                                   OTP) ; useAuth garde sa forme du lot 4
    src/hooks/useCatalogue.ts      useQuery ['categories'] et
                                   ['produits', filtres, page] avec
                                   keepPreviousData ; même forme de
                                   retour — la page catalogue ne bouge pas
    src/app/layout.tsx             children + EnTete/PiedDePage enveloppés
                                   dans <Providers>
    src/app/connexion/page.tsx     mutations au lieu du store + appels
                                   directs ; erreurs et états occupés
                                   viennent des mutations
    src/app/inscription/page.tsx   une seule mutation (inscription puis
                                   connexion automatique)

  SUPPRESSION
    src/stores/authStore.ts        remplacé par la requête ['profil']

  ÉDITIONS CHIRURGICALES
    src/components/layout/EnTete.tsx   commentaire Zustand -> TanStack
    frontend/package.json              +@tanstack/react-query ^5.108.4
                                       -zustand

  INTACTS (volontairement)
    src/app/vendeur/page.tsx       fetchs legacy du lot 3 — migrés au
                                   lot 6 avec la refonte de la page
    src/app/page.tsx               zéro changement (forme de retour
                                   du hook conservée)
    src/lib/api.ts                 la couche fetch reste la source des
                                   promesses ; TanStack l'enveloppe
"""
import json
import shutil
from pathlib import Path

RACINE = Path(__file__).resolve().parent
VERSION_TANSTACK = "^5.108.4"

# ---------------------------------------------------------------- contenus
PROVIDERS = r'''"use client";

// Lot 4b — fournisseurs globaux côté client.
// TanStack Query gère tout l'état serveur (profil, catalogue) : cache,
// invalidation, relances. Le QueryClient est créé dans un useState pour
// garantir UNE instance par navigateur et jamais de partage entre
// requêtes du serveur Next.js (recommandation officielle Next.js).

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState } from "react";

export default function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            // Une donnée reste "fraîche" 1 minute : les allers-retours
            // entre pages ne déclenchent pas de requête inutile.
            staleTime: 60_000,
            // Une seule relance réseau automatique, puis l'erreur est
            // affichée — pas de spinner infini quand le backend est éteint.
            retry: 1,
            // Le retour d'onglet ne revalide pas tout : le rafraîchissement
            // passe par l'invalidation explicite après mutation.
            refetchOnWindowFocus: false,
          },
        },
      })
  );

  return (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
}
'''

USE_AUTH = r'''"use client";

// Lot 4b — authentification avec TanStack Query.
// Le profil courant est de l'ÉTAT SERVEUR : une requête ['profil']
// partagée par l'en-tête et toutes les pages ; les mutations
// (connexion, inscription, OTP, déconnexion) mettent le cache à jour.
// Zustand est retiré : un seul mécanisme, spécialisé par nature de
// donnée — TanStack pour le serveur, useState pour l'interface.

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  connexion,
  deconnexion,
  demanderOtp,
  ErreurApi,
  inscription,
  obtenirAccess,
  profil,
  verifierOtp,
} from "@/lib/api";
import type { Utilisateur } from "@/types";

/** Clé de cache unique du profil — importée par les pages si besoin. */
export const CLE_PROFIL = ["profil"] as const;

export type StatutAuth = "chargement" | "connecte" | "invite";

interface DonneesInscription {
  username: string;
  password: string;
  role: string;
  email?: string;
  phone?: string;
}

/**
 * Charge /auth/me/ une seule fois : null si visiteur (aucun appel
 * réseau), l'utilisateur si connecté, et un nettoyage des tokens morts
 * si le refresh a échoué (apiFetch a déjà tenté le refresh avant).
 */
async function chargerProfil(): Promise<Utilisateur | null> {
  if (!obtenirAccess()) return null;
  try {
    return await profil();
  } catch (err) {
    if (err instanceof ErreurApi && (err.statut === 401 || err.statut === 403)) {
      deconnexion(); // access ET refresh invalides : on repart propre
      return null;
    }
    throw err; // panne réseau / backend éteint : l'état d'erreur reste visible
  }
}

/** Profil courant : requête partagée, mise à jour par les mutations. */
export function useProfil() {
  return useQuery({
    queryKey: CLE_PROFIL,
    queryFn: chargerProfil,
    staleTime: 5 * 60_000, // le profil bouge peu ; les mutations le invalident
    retry: false, // une 401 n'est pas une erreur passagère : pas de relance
  });
}

/** Connexion : stocke les tokens puis place le profil dans le cache. */
export function useConnexion() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (identifiants: { username: string; password: string }) =>
      connexion(identifiants.username, identifiants.password),
    onSuccess: (utilisateur) => {
      client.setQueryData(CLE_PROFIL, utilisateur);
    },
  });
}

/**
 * Inscription puis connexion automatique : l'utilisateur arrive
 * identifié sur sa première page (comportement du lot 4 conservé).
 */
export function useInscription() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (donnees: DonneesInscription) => {
      const utilisateur = await inscription(donnees);
      await connexion(donnees.username, donnees.password);
      return utilisateur;
    },
    onSuccess: (utilisateur) => {
      client.setQueryData(CLE_PROFIL, utilisateur);
    },
  });
}

/**
 * Déconnexion : efface les tokens puis repasse le profil à null
 * immédiatement (l'en-tête réagit sans attendre le réseau).
 */
export function useDeconnexion() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      deconnexion();
    },
    onSettled: () => {
      client.setQueryData(CLE_PROFIL, null);
      void client.invalidateQueries(); // les données dépendantes du rôle redeviennent invité
    },
  });
}

/** Demande d'un code OTP (retourne le détail + code_dev en développement). */
export function useDemandeOtp() {
  return useMutation({
    mutationFn: (identifiant: string) => demanderOtp(identifiant),
  });
}

/** Vérification du code OTP : le profil est rechargé (is_phone_verified). */
export function useVerificationOtp() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (parametres: { identifiant: string; code: string }) =>
      verifierOtp(parametres.identifiant, parametres.code),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: CLE_PROFIL });
    },
  });
}

/**
 * Point d'entrée unique des composants (même forme que le lot 4) :
 * l'en-tête et les pages lisent l'utilisateur, le statut dérivé et
 * appellent seDeconnecter sans connaître TanStack.
 */
export function useAuth() {
  const requete = useProfil();
  const deconnexionM = useDeconnexion();

  const statut: StatutAuth = requete.data
    ? "connecte"
    : requete.isPending
      ? "chargement"
      : "invite";

  return {
    utilisateur: requete.data ?? null,
    statut,
    seDeconnecter: () => deconnexionM.mutate(),
  };
}
'''

USE_CATALOGUE = r'''"use client";

// Lot 4b — catalogue public avec TanStack Query.
// Filtres et page = état d'interface (useState) ; données = état serveur
// en cache (['categories'], ['produits', filtres, page]).
// keepPreviousData garde la liste précédente affichée pendant le
// chargement de la page ou du filtre suivant — plus de flash vide.
// La forme de retour est identique au lot 4 : la page catalogue ne
// connaît ni TanStack ni le réseau.

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useCallback, useEffect, useState } from "react";
import { listerCategories, listerProduits } from "@/lib/api";
import { PRODUITS_PAR_PAGE } from "@/config";
import type { TriProduits } from "@/types";

export interface FiltresCatalogue {
  recherche: string;
  categorie: string;
  etat: "" | "neuf" | "occasion";
  tri: TriProduits;
}

const FILTRES_INITIAUX: FiltresCatalogue = {
  recherche: "",
  categorie: "",
  etat: "",
  tri: "",
};

const DELAI_FRAPPE_MS = 350;

export function useCatalogue() {
  const [filtres, setFiltres] = useState<FiltresCatalogue>(FILTRES_INITIAUX);
  const [page, setPage] = useState(1);
  const [recherche, setRecherche] = useState("");

  // Recherche temporisée : la saisie temps réel devient un filtre
  // après 350 ms de pause — évite une requête par frappe de touche.
  useEffect(() => {
    const minuteur = setTimeout(() => {
      const valeur = recherche.trim();
      setFiltres((f) =>
        f.recherche === valeur ? f : { ...f, recherche: valeur }
      );
    }, DELAI_FRAPPE_MS);
    return () => clearTimeout(minuteur);
  }, [recherche]);

  // Catégories : quasi statiques, en cache très longtemps.
  const categoriesQuery = useQuery({
    queryKey: ["categories"],
    queryFn: listerCategories,
    staleTime: 10 * 60_000,
  });

  // Produits : une entrée de cache par combinaison (filtres, page) ;
  // revenir en arrière est instantané, les anciennes valeurs servent
  // de placeholder pendant la requête suivante.
  const produitsQuery = useQuery({
    queryKey: ["produits", filtres, page],
    queryFn: () =>
      listerProduits({
        recherche: filtres.recherche,
        categorie: filtres.categorie,
        etat: filtres.etat,
        tri: filtres.tri,
        page,
      }),
    placeholderData: keepPreviousData,
  });

  const total = produitsQuery.data?.count ?? 0;
  const pagesTotales = Math.max(1, Math.ceil(total / PRODUITS_PAR_PAGE));

  const erreur =
    categoriesQuery.isError || produitsQuery.isError
      ? "Impossible de charger le catalogue (backend allumé ?)."
      : "";

  const changerPage = useCallback((nouvelle: number) => {
    setPage(nouvelle);
    if (typeof window !== "undefined") {
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  }, []);

  // Tout changement de filtre ramène à la page 1.
  const definirCategorie = useCallback((categorie: string) => {
    setPage(1);
    setFiltres((f) => ({ ...f, categorie }));
  }, []);

  const definirEtat = useCallback((etat: FiltresCatalogue["etat"]) => {
    setPage(1);
    setFiltres((f) => ({ ...f, etat }));
  }, []);

  const definirTri = useCallback((tri: TriProduits) => {
    setPage(1);
    setFiltres((f) => ({ ...f, tri }));
  }, []);

  const reinitialiser = useCallback(() => {
    setPage(1);
    setRecherche("");
    setFiltres(FILTRES_INITIAUX);
  }, []);

  return {
    categories: categoriesQuery.data ?? [],
    produits: produitsQuery.data?.results ?? [],
    total,
    page,
    pagesTotales,
    chargement: produitsQuery.isPending,
    erreur,
    filtres,
    recherche,
    setRecherche,
    changerPage,
    definirCategorie,
    definirEtat,
    definirTri,
    reinitialiser,
  };
}
'''

LAYOUT = r'''import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import EnTete from "@/components/layout/EnTete";
import PiedDePage from "@/components/layout/PiedDePage";
import Providers from "@/components/Providers";
import "./globals.css";
import "./hoolaare.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: {
    default: "Hoolaare Shop — le marché qui rapproche acheteurs et vendeurs",
    template: "%s · Hoolaare Shop",
  },
  description:
    "Achetez et vendez en toute confiance : catalogue des boutiques vérifiées, paiement sous séquestre, livraison suivie.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="fr"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col bg-fond text-texte">
        <Providers>
          <EnTete />
          <div className="flex-1">{children}</div>
          <PiedDePage />
        </Providers>
      </body>
    </html>
  );
}
'''

CONNEXION = r'''"use client";

// Lot 4b — page connexion : logique déléguée aux mutations TanStack.
// Le profil affiché vient du cache ['profil'] (partagé avec l'en-tête) ;
// aucune recopie d'état entre composants.

import Link from "next/link";
import { FormEvent, useState } from "react";
import {
  useConnexion,
  useDeconnexion,
  useDemandeOtp,
  useProfil,
  useVerificationOtp,
} from "@/hooks/useAuth";
import "../hoolaare.css";

export default function PageConnexion() {
  const { data: utilisateur } = useProfil();
  const connexionM = useConnexion();
  const deconnexionM = useDeconnexion();
  const demandeOtpM = useDemandeOtp();
  const verificationOtpM = useVerificationOtp();

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [otpCode, setOtpCode] = useState("");

  const occupe = connexionM.isPending;
  const erreur = connexionM.error?.message ?? "";

  const otpMessage = demandeOtpM.data
    ? demandeOtpM.data.detail +
      (demandeOtpM.data.code_dev
        ? " Code de développement : " + demandeOtpM.data.code_dev
        : " (code envoyé par SMS)")
    : "";
  const otpErreur = verificationOtpM.error?.message ?? "";

  function seConnecter(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    connexionM.mutate(
      { username, password },
      { onSuccess: () => setPassword("") }
    );
  }

  function recevoirCode() {
    if (!utilisateur) return;
    demandeOtpM.mutate(utilisateur.username);
  }

  function validerCode(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!utilisateur) return;
    verificationOtpM.mutate(
      { identifiant: utilisateur.username, code: otpCode },
      { onSuccess: () => setOtpCode("") }
    );
  }

  function sortir() {
    deconnexionM.mutate();
    setUsername("");
    setPassword("");
  }

  return (
    <div className="h-page">
      <h1 className="h-title">Connexion</h1>
      <p className="h-mut">Nom d&apos;utilisateur ou téléphone + mot de passe (compte OTP intégré).</p>

      {utilisateur ? (
        <div className="h-form">
          <p>
            Connecté en tant que <strong>{utilisateur.username}</strong> — rôle :{" "}
            <span className="h-badge">{utilisateur.role}</span>
          </p>
          <p className="h-row" style={{ marginBottom: 0 }}>
            Téléphone vérifié :{" "}
            {utilisateur.is_phone_verified ? (
              <span className="h-badge h-badge-verifiee">Oui</span>
            ) : (
              <span className="h-badge h-badge-en_attente">Non</span>
            )}
          </p>
          {utilisateur.role === "vendeur" ? (
            <Link className="h-btn" href="/vendeur">
              Aller à mon espace vendeur
            </Link>
          ) : null}
          {!utilisateur.is_phone_verified ? (
            <div className="h-form">
              <strong>Vérifier mon téléphone</strong>
              <button type="button" className="h-btn h-btn-sec" onClick={recevoirCode}>
                Recevoir un code OTP
              </button>
              {otpMessage ? <p className="h-succes">{otpMessage}</p> : null}
              <form onSubmit={validerCode} className="h-form" style={{ maxWidth: "100%" }}>
                <input
                  className="h-input"
                  placeholder="Code à 6 chiffres"
                  value={otpCode}
                  onChange={(e) => setOtpCode(e.target.value)}
                />
                <button className="h-btn" type="submit">
                  Vérifier
                </button>
              </form>
              {otpErreur ? <p className="h-erreur">{otpErreur}</p> : null}
            </div>
          ) : null}
          <button type="button" className="h-btn h-btn-sec" onClick={sortir}>
            Se déconnecter
          </button>
        </div>
      ) : (
        <form className="h-form" onSubmit={seConnecter}>
          {erreur ? <p className="h-erreur">{erreur}</p> : null}
          <label className="h-label">
            Nom d&apos;utilisateur
            <input
              className="h-input"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
            />
          </label>
          <label className="h-label">
            Mot de passe
            <input
              className="h-input"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </label>
          <button className="h-btn" type="submit" disabled={occupe}>
            {occupe ? "Connexion..." : "Se connecter"}
          </button>
          <p className="h-mut" style={{ marginBottom: 0 }}>
            Pas encore de compte ? <Link href="/inscription">S&apos;inscrire</Link>
          </p>
        </form>
      )}
    </div>
  );
}
'''

INSCRIPTION = r'''"use client";

// Lot 4b — page inscription : une seule mutation TanStack
// (inscription puis connexion automatique, profil placé en cache).

import Link from "next/link";
import { FormEvent, useState } from "react";
import { useInscription, useProfil } from "@/hooks/useAuth";
import "../hoolaare.css";

export default function PageInscription() {
  const inscriptionM = useInscription();
  const { data: utilisateur } = useProfil();

  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [role, setRole] = useState("acheteur");
  const [password, setPassword] = useState("");

  const occupe = inscriptionM.isPending;
  const erreur = inscriptionM.error?.message ?? "";

  function soumettre(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    inscriptionM.mutate(
      { username, password, role, email, phone },
      { onSuccess: () => setPassword("") }
    );
  }

  return (
    <div className="h-page">
      <h1 className="h-title">Inscription</h1>
      <p className="h-mut">
        Choisis ton rôle : acheteur pour commander, vendeur pour ouvrir une boutique.
        Le rôle « admin » ne s&apos;obtient que via l&apos;interface d&apos;administration.
      </p>

      {utilisateur ? (
        <div className="h-form">
          <p className="h-succes">
            Bienvenue <strong>{utilisateur.username}</strong> ! Ton compte est créé et tu es
            connecté.
          </p>
          {utilisateur.role === "vendeur" ? (
            <>
              <p className="h-mut" style={{ marginBottom: 0 }}>
                Prochaine étape : crée ta boutique.
              </p>
              <Link className="h-btn" href="/vendeur">
                Créer ma boutique
              </Link>
            </>
          ) : (
            <Link className="h-btn" href="/">
              Aller au catalogue
            </Link>
          )}
        </div>
      ) : (
        <form className="h-form" onSubmit={soumettre}>
          {erreur ? <p className="h-erreur">{erreur}</p> : null}
          <label className="h-label">
            Nom d&apos;utilisateur *
            <input
              className="h-input"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
            />
          </label>
          <label className="h-label">
            Email (facultatif)
            <input
              className="h-input"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>
          <label className="h-label">
            Téléphone (facultatif, ex. +221770000001)
            <input
              className="h-input"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
            />
          </label>
          <label className="h-label">
            Rôle *
            <select
              className="h-select"
              value={role}
              onChange={(e) => setRole(e.target.value)}
            >
              <option value="acheteur">Acheteur</option>
              <option value="vendeur">Vendeur</option>
            </select>
          </label>
          <label className="h-label">
            Mot de passe * (8 caractères minimum, majuscule + chiffre conseillés)
            <input
              className="h-input"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={8}
            />
          </label>
          <button className="h-btn" type="submit" disabled={occupe}>
            {occupe ? "Création..." : "Créer mon compte"}
          </button>
          <p className="h-mut" style={{ marginBottom: 0 }}>
            Déjà inscrit ? <Link href="/connexion">Se connecter</Link>
          </p>
        </form>
      )}
    </div>
  );
}
'''

CONTENTS_PAR_CHEMIN = {
    "components/Providers.tsx": PROVIDERS,
    "hooks/useAuth.ts": USE_AUTH,
    "hooks/useCatalogue.ts": USE_CATALOGUE,
    "app/layout.tsx": LAYOUT,
    "app/connexion/page.tsx": CONNEXION,
    "app/inscription/page.tsx": INSCRIPTION,
}

NOTE_ENTETE_ANCIENNE = (
    "// L'état d'authentification vient du store Zustand (aucune recopie)."
)
NOTE_ENTETE_NOUVELLE = (
    "// L'état d'authentification vient de la requête TanStack ['profil'] (aucune recopie)."
)

# ---------------------------------------------------------------- outils
def trouver_front():
    for nom in ("frontend", "front", "web"):
        dossier = RACINE / nom
        fichier = dossier / "package.json"
        if fichier.exists() and '"next"' in fichier.read_text(encoding="utf-8"):
            return dossier
    for dossier in sorted(RACINE.iterdir()):
        fichier = dossier / "package.json"
        if dossier.is_dir() and fichier.exists() and '"next"' in fichier.read_text(encoding="utf-8"):
            return dossier
    return None


def trouver_base_app(front):
    """Code App Router dans app/ ou src/app/."""
    if (front / "app").is_dir():
        return front
    if (front / "src" / "app").is_dir():
        return front / "src"
    return None


def ecrire(chemin, contenu):
    if chemin.exists() and chemin.read_text(encoding="utf-8") == contenu:
        print(f"[SKIP] {chemin.relative_to(RACINE)} — déjà à jour")
        return
    chemin.parent.mkdir(parents=True, exist_ok=True)
    bak = chemin.with_suffix(chemin.suffix + ".bak")
    if chemin.exists():
        if not bak.exists():
            shutil.copy2(chemin, bak)  # garde TOUJOURS la version d'origine
        note = "(ancien gardé en .bak)"
    else:
        note = "(nouveau)"
    chemin.write_text(contenu, encoding="utf-8")
    print(f"[OK] {chemin.relative_to(RACINE)} — {len(contenu)} caractères {note}")


def remplacer(chemin, ancien, nouveau):
    """Édition chirurgicale avec vérification d'ancre unique."""
    if not chemin.exists():
        print(f"[ATTENTION] {chemin.relative_to(RACINE)} absent — édition ignorée")
        return
    texte = chemin.read_text(encoding="utf-8")
    if nouveau in texte:
        print(f"[SKIP] {chemin.relative_to(RACINE)} — édition déjà appliquée")
        return
    n = texte.count(ancien)
    if n != 1:
        raise SystemExit(
            f"[ERREUR] {chemin.relative_to(RACINE)} : l'ancien bloc apparaît {n} fois"
            f" (attendu 1). Le fichier a peut-être été modifié hors lot4.py.\n"
            f"---- bloc attendu ----\n{ancien[:200]}"
        )
    chemin.write_text(texte.replace(ancien, nouveau), encoding="utf-8")
    print(f"[OK] {chemin.relative_to(RACINE)} — édition appliquée")


def supprimer(chemin):
    """Retire un fichier devenu inutile ; l'ancien est gardé en .bak."""
    if not chemin.exists():
        print(f"[SKIP] {chemin.relative_to(RACINE)} — déjà absent")
        return
    bak = chemin.with_suffix(chemin.suffix + ".bak")
    if not bak.exists():
        shutil.copy2(chemin, bak)
    chemin.unlink()
    print(f"[OK] {chemin.relative_to(RACINE)} — supprimé (ancien gardé en .bak)")
    try:
        chemin.parent.rmdir()  # stores/ devient vide
    except OSError:
        pass  # le dossier contient encore autre chose : on le garde


def maj_package_json(front):
    """+@tanstack/react-query, -zustand : le npm install fait le reste."""
    fichier = front / "package.json"
    if not fichier.exists():
        print("[ATTENTION] frontend/package.json introuvable — dépendances à ajuster à la main")
        return
    donnees = json.loads(fichier.read_text(encoding="utf-8"))
    deps = donnees.setdefault("dependencies", {})
    avant = dict(deps)
    deps["@tanstack/react-query"] = VERSION_TANSTACK
    deps.pop("zustand", None)
    if deps == avant:
        print("[SKIP] frontend/package.json — déjà à jour")
        return
    fichier.write_text(
        json.dumps(donnees, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print("[OK] frontend/package.json — @tanstack/react-query " + VERSION_TANSTACK + ", zustand retiré")


def maj_gitignore():
    """Les .bak des lots ne doivent jamais partir dans git (déjà vu au lot 3)."""
    fichier = RACINE / ".gitignore"
    if fichier.exists() and "*.bak" in fichier.read_text(encoding="utf-8"):
        print("[SKIP] .gitignore — *.bak déjà couvert")
        return
    texte = fichier.read_text(encoding="utf-8") if fichier.exists() else ""
    if texte and not texte.endswith("\n"):
        texte += "\n"
    texte += "\n# Sauvegardes des lots (*.bak gardés hors git)\n*.bak\n"
    fichier.write_text(texte, encoding="utf-8")
    print("[OK] .gitignore — *.bak ajouté (les sauvegardes restent locales)")


def main():
    print(f"Racine du monorepo : {RACINE}\n")

    front = trouver_front()
    if front is None:
        print("[ATTENTION] dossier front introuvable (package.json sans 'next').")
        raise SystemExit(1)
    base = trouver_base_app(front)
    if base is None:
        print(f"[ATTENTION] ni {front.name}/app/ ni {front.name}/src/app/ introuvables.")
        raise SystemExit(1)
    print(f"Front détecté : {front} (code App Router : {base.relative_to(front)}/)\n")

    # 1. fichiers nouveaux / remplacés
    for dest, contenu in CONTENTS_PAR_CHEMIN.items():
        ecrire(base / dest, contenu)
    print()

    # 2. suppression du store Zustand (remplacé par la requête ['profil'])
    supprimer(base / "stores/authStore.ts")
    print()

    # 3. édition chirurgicale du commentaire EnTete
    remplacer(base / "components/layout/EnTete.tsx", NOTE_ENTETE_ANCIENNE, NOTE_ENTETE_NOUVELLE)
    print()

    # 4. dépendances
    maj_package_json(front)

    # 5. les .bak restent hors git
    maj_gitignore()

    print()
    print("=" * 62)
    print("Lot 4b appliqué. Étapes suivantes :")
    print("  cd frontend")
    print("  npm install        # @tanstack/react-query ajouté, zustand retiré")
    print("  npm run build      # vérification TypeScript + build de prod")
    print("  git add -A")
    print('  git commit -m "lot 4b: TanStack Query pour l\'état serveur"')
    print("  git push")
    print("Le backend doit tourner : python manage.py runserver (port 8000)")
    print("=" * 62)


if __name__ == "__main__":
    main()