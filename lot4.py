# -*- coding: utf-8 -*-
"""
lot4.py — Lot 4 : design system navy/teal (CDC) + architecture frontend
(hooks, store Zustand, composants partagés) + page catalogue redessinée.

À placer À LA RACINE du monorepo (~/Desktop/ecommerce/hoolaare-shop/) puis :

    python lot4.py
    cd frontend
    npm install zustand
    npm run dev

Prérequis : le Lot 3 doit déjà être appliqué (lib/api.ts, pages, hoolaare.css).

Ce que le script fait (chaque fichier écrasé est gardé en .bak ; re-run sans
danger — tout ce qui est déjà à jour est ignoré) :

  NOUVEAUX FICHIERS (architecture, dans src/)
    config/index.ts                      URL API, clés localStorage, marque
    lib/format.ts                         formatFCFA — prix : une seule source
                                         de vérité (CDC RG-01) + formatDateFR
    types/index.ts                       types calqués sur les sérialiseurs Django
    stores/authStore.ts                  état d'authentification global (Zustand)
    hooks/useAuth.ts                     accéder à l'utilisateur connecté
    hooks/useCatalogue.ts                recherche debouncée + filtres + tri
    components/layout/EnTete.tsx         en-tête UNIQUE (remplace les 4 navs copiées)
    components/layout/PiedDePage.tsx     pied de page global
    components/produits/CarteProduit.tsx carte produit réutilisable

  FICHIERS REMPLACÉS
    src/lib/api.ts        cœur JWT du Lot 3 conservé + helpers catalogue/vendeur
                          + types déplacés vers @/types (ré-exportés)
    src/app/globals.css   tokens navy #1F3A5F / teal #0E7C7B utilisables par Tailwind
    src/app/hoolaare.css  design system complet (toutes les classes du Lot 3
                          sont conservées, recolorées navy/teal)
    src/app/layout.tsx    lang="fr", métadonnées Hoolaare, EnTete + PiedDePage
    src/app/page.tsx      catalogue : hero navy + recherche, barre de filtres
                          (catégorie / état / tri), squelettes de chargement,
                          cartes produit, état vide, pagination

  ÉDITIONS CHIRURGICALES
    src/app/connexion/page.tsx   nav dupliquée retirée + l'utilisateur est
                                 poussé dans le store (l'en-tête se met à jour)
    src/app/inscription/page.tsx idem
    src/app/vendeur/page.tsx     nav dupliquée retirée

Après le script :
  cd frontend && npm install zustand   (nouvelle dépendance, une seule fois)
  backend : python manage.py runserver -> http://localhost:8000
  front   : npm run dev                -> http://localhost:3000
"""
import re
import shutil
from pathlib import Path

RACINE = Path(__file__).resolve().parent

# ---------------------------------------------------------------- contenus
CFG = r'''// Configuration centralisée du frontend Hoolaare Shop.
// UNE seule source de vérité pour les URLs et les clés de stockage :
// aucun composant ne doit coder une URL en dur.

export const ORIGINE = "http://localhost:8000";
export const API_BASE = ORIGINE + "/api/v1";

// Clés localStorage des tokens JWT (partagées avec le lot 3).
export const CLE_ACCESS = "hoolaare_access";
export const CLE_REFRESH = "hoolaare_refresh";

// Identité de marque (en-tête, pied de page, onglet navigateur).
export const NOM_APPLICATION = "Hoolaare Shop";
export const SLOGAN = "Le marché qui rapproche acheteurs et vendeurs";

// Pagination du backend (apps/core/pagination.py : page_size = 20).
export const PRODUITS_PAR_PAGE = 20;
'''

TYP = r'''// Types partagés du domaine Hoolaare Shop.
// Miroir exact des sérialiseurs DRF (backend/apps/*/serializers.py) —
// à mettre à jour en même temps que le backend.

export interface Utilisateur {
  id: number;
  username: string;
  email: string;
  phone: string;
  role: string;
  is_phone_verified: boolean;
  date_joined: string;
}

export interface MediaProduit {
  id: number;
  file: string;
  media_type: string;
  position: number;
}

export interface Produit {
  id: number;
  title: string;
  slug: string;
  price: string;
  etat: string;
  stock: number;
  is_available: boolean;
  statut: string;
  boutique: string;
  categorie: string;
  created_at: string;
  description?: string;
  medias?: MediaProduit[];
}

export interface Categorie {
  id: number;
  name: string;
  slug: string;
  parent: number | null;
  icon: string;
  is_active: boolean;
}

export interface Boutique {
  id: number;
  name: string;
  slug: string;
  description: string;
  phone: string;
  location: string;
  logo: string | null;
  banner: string | null;
  statut: string;
  is_active: boolean;
  vendeur: string;
  created_at: string;
}

export interface ResultatProduits {
  count: number;
  next: string | null;
  previous: string | null;
  results: Produit[];
}

// Valeurs littérales utilisées par les filtres et les badges.
export type RoleUtilisateur = "acheteur" | "vendeur" | "admin";
export type EtatProduit = "neuf" | "occasion";

// Tri transmis au paramètre `ordering` de DRF (OrderingFilter).
export type TriProduits = "" | "price" | "-price";
'''

STORE = r'''"use client";

// Lot 4 — store d'authentification global (Zustand).
// Un seul endroit qui sait qui est connecté : l'en-tête, les pages
// connexion/inscription/vendeur s'y retrouvent sans se recopier d'état.

import { create } from "zustand";
import { deconnexion, obtenirAccess, profil } from "@/lib/api";
import type { Utilisateur } from "@/types";

export type StatutAuth = "chargement" | "connecte" | "invite";

interface AuthStore {
  utilisateur: Utilisateur | null;
  statut: StatutAuth;
  /** Au premier montage : lit les tokens et interroge /auth/me/. */
  initialiser: () => Promise<void>;
  /** Après une connexion réussie ; avec null, repasse en invité (déconnexion). */
  definirUtilisateur: (utilisateur: Utilisateur | null) => void;
  /** Efface les tokens et repasse en invité. */
  seDeconnecter: () => void;
}

// Garde-fou : si deux composants montent en même temps, /auth/me/
// n'est appelé qu'une seule fois.
let initialisationEnCours: Promise<void> | null = null;

export const useAuthStore = create<AuthStore>()((set) => ({
  utilisateur: null,
  statut: "chargement",

  initialiser: () => {
    if (!initialisationEnCours) {
      initialisationEnCours = (async () => {
        if (!obtenirAccess()) {
          set({ utilisateur: null, statut: "invite" });
          return;
        }
        try {
          const utilisateur = await profil();
          set({ utilisateur, statut: "connecte" });
        } catch {
          deconnexion(); // access ET refresh invalides : on repart propre
          set({ utilisateur: null, statut: "invite" });
        }
      })();
    }
    return initialisationEnCours;
  },

  definirUtilisateur: (utilisateur) =>
    set(
      utilisateur
        ? { utilisateur, statut: "connecte" }
        : { utilisateur: null, statut: "invite" }
    ),

  seDeconnecter: () => {
    deconnexion();
    set({ utilisateur: null, statut: "invite" });
  },
}));
'''

USEAUTH = r'''"use client";

// Lot 4 — hook d'authentification : point d'entrée unique des composants.
// Lance l'initialisation au premier montage et ne se rejoue pas ensuite.

import { useEffect } from "react";
import { useAuthStore } from "@/stores/authStore";

export function useAuth() {
  const utilisateur = useAuthStore((s) => s.utilisateur);
  const statut = useAuthStore((s) => s.statut);
  const initialiser = useAuthStore((s) => s.initialiser);
  const definirUtilisateur = useAuthStore((s) => s.definirUtilisateur);
  const seDeconnecter = useAuthStore((s) => s.seDeconnecter);

  useEffect(() => {
    if (statut === "chargement") void initialiser();
  }, [statut, initialiser]);

  return { utilisateur, statut, definirUtilisateur, seDeconnecter };
}
'''

USECAT = r'''"use client";

// Lot 4 — hook du catalogue public : catégories, produits, filtres,
// recherche temporisée (debounce) et pagination.
// La page ne garde plus aucun état réseau : elle appelle ce hook.

import { useCallback, useEffect, useState } from "react";
import { listerCategories, listerProduits } from "@/lib/api";
import { PRODUITS_PAR_PAGE } from "@/config";
import type { Categorie, Produit, TriProduits } from "@/types";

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
  const [categories, setCategories] = useState<Categorie[]>([]);
  const [produits, setProduits] = useState<Produit[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pagesTotales, setPagesTotales] = useState(1);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState("");
  const [filtres, setFiltres] = useState<FiltresCatalogue>(FILTRES_INITIAUX);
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

  // Catégories : une seule requête au montage.
  useEffect(() => {
    listerCategories()
      .then(setCategories)
      .catch(() => setErreur("Impossible de charger les catégories."));
  }, []);

  // Produits : à chaque changement de filtres ou de page.
  useEffect(() => {
    let ignore = false;
    setChargement(true);
    listerProduits({
      recherche: filtres.recherche,
      categorie: filtres.categorie,
      etat: filtres.etat,
      tri: filtres.tri,
      page,
    })
      .then((resultat) => {
        if (ignore) return;
        setProduits(resultat.results);
        setTotal(resultat.count);
        setPagesTotales(
          Math.max(1, Math.ceil(resultat.count / PRODUITS_PAR_PAGE))
        );
        setErreur("");
      })
      .catch(() => {
        if (!ignore) {
          setErreur("Impossible de charger le catalogue (backend allumé ?).");
        }
      })
      .finally(() => {
        if (!ignore) setChargement(false);
      });
    return () => {
      ignore = true;
    };
  }, [filtres, page]);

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
    categories,
    produits,
    total,
    page,
    pagesTotales,
    chargement,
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

ENTETE = r'''"use client";

// Lot 4 — en-tête global : marine #1F3A5F, sticky, responsive.
// Mobile-first : menu hamburger sous 768px, liens inline au-delà.
// L'état d'authentification vient du store Zustand (aucune recopie).

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import { NOM_APPLICATION } from "@/config";
import { useAuth } from "@/hooks/useAuth";
import type { RoleUtilisateur } from "@/types";

const LIBELLES_ROLE: Record<string, string> = {
  acheteur: "Acheteur",
  vendeur: "Vendeur",
  admin: "Admin",
};

function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <Link href="/" className="flex items-center gap-2.5">
      <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-sarcelle-600 text-white shadow-md shadow-sarcelle-600/30">
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={1.8}
          strokeLinecap="round"
          strokeLinejoin="round"
          className="h-5 w-5"
          aria-hidden="true"
        >
          <path d="M15.75 10.5V6a3.75 3.75 0 1 0-7.5 0v4.5" />
          <path d="M19.606 8.507l1.36 12.093A1.125 1.125 0 0 1 19.85 21.8H4.15a1.125 1.125 0 0 1-1.117-1.2l1.36-12.093A1.125 1.125 0 0 1 5.51 7.5h12.98c.576 0 1.059.435 1.117 1.007Z" />
        </svg>
      </span>
      {!compact && (
        <span className="text-lg font-extrabold tracking-tight text-white">
          Hoolaare
          <span className="text-sarcelle-400">&nbsp;Shop</span>
        </span>
      )}
    </Link>
  );
}

const CLASSES_LIEN = (actif: boolean) =>
  "rounded-lg px-3 py-1.5 text-sm font-semibold transition " +
  (actif
    ? "bg-white/15 text-white"
    : "text-white/80 hover:bg-white/10 hover:text-white");

export default function EnTete() {
  const { utilisateur, statut, seDeconnecter } = useAuth();
  const [menuOuvert, setMenuOuvert] = useState(false);
  const chemin = usePathname();
  const router = useRouter();

  const liens: { href: string; libelle: string }[] = [
    { href: "/", libelle: "Catalogue" },
  ];
  if (utilisateur?.role === "vendeur") {
    liens.push({ href: "/vendeur", libelle: "Espace vendeur" });
  }

  function deconnecter() {
    setMenuOuvert(false);
    seDeconnecter();
    router.push("/");
  }

  const estConnecte = statut === "connecte" && utilisateur !== null;

  return (
    <header className="sticky top-0 z-40 border-b border-marine-950/40 bg-marine-700 shadow-lg shadow-marine-950/20">
      <div className="mx-auto flex h-16 w-full max-w-6xl items-center justify-between gap-4 px-4 sm:px-6">
        <Logo />

        {/* Liens principaux — bureau */}
        <nav className="hidden items-center gap-1 md:flex" aria-label="Principal">
          {liens.map((lien) => (
            <Link key={lien.href} href={lien.href} className={CLASSES_LIEN(chemin === lien.href)}>
              {lien.libelle}
            </Link>
          ))}
        </nav>

        {/* Zone auth — bureau */}
        <div className="hidden items-center gap-2 md:flex">
          {statut === "chargement" ? (
            <span className="h-8 w-40 animate-pulse rounded-lg bg-white/10" aria-hidden="true" />
          ) : estConnecte ? (
            <>
              <span className="flex items-center gap-2 rounded-lg bg-white/10 py-1 pl-1 pr-3">
                <span className="flex h-7 w-7 items-center justify-center rounded-full bg-sarcelle-500 text-xs font-bold text-white">
                  {utilisateur.username.charAt(0).toUpperCase()}
                </span>
                <span className="text-sm font-semibold text-white">
                  {utilisateur.username}
                </span>
                <span className="rounded-full bg-marine-900/60 px-2 py-0.5 text-[11px] font-bold uppercase tracking-wide text-sarcelle-300">
                  {LIBELLES_ROLE[utilisateur.role] ?? utilisateur.role}
                </span>
              </span>
              <button
                onClick={deconnecter}
                className="rounded-lg px-3 py-1.5 text-sm font-semibold text-white/80 transition hover:bg-white/10 hover:text-white"
              >
                Déconnexion
              </button>
            </>
          ) : (
            <>
              <Link
                href="/connexion"
                className="rounded-lg px-3 py-1.5 text-sm font-semibold text-white/85 transition hover:bg-white/10 hover:text-white"
              >
                Se connecter
              </Link>
              <Link
                href="/inscription"
                className="rounded-lg bg-sarcelle-600 px-3.5 py-1.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/30 transition hover:bg-sarcelle-500"
              >
                Créer un compte
              </Link>
            </>
          )}
        </div>

        {/* Bouton hamburger — mobile */}
        <button
          onClick={() => setMenuOuvert((o) => !o)}
          className="flex h-10 w-10 items-center justify-center rounded-lg text-white transition hover:bg-white/10 md:hidden"
          aria-expanded={menuOuvert}
          aria-label="Ouvrir le menu"
        >
          {menuOuvert ? (
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" className="h-6 w-6" aria-hidden="true">
              <path d="M6 6l12 12M6 18L18 6" />
            </svg>
          ) : (
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" className="h-6 w-6" aria-hidden="true">
              <path d="M4 7h16M4 12h16M4 17h16" />
            </svg>
          )}
        </button>
      </div>

      {/* Menu mobile */}
      {menuOuvert ? (
        <div className="border-t border-white/10 bg-marine-800 px-4 pb-4 pt-2 md:hidden">
          <nav className="flex flex-col gap-1" aria-label="Menu mobile">
            {liens.map((lien) => (
              <Link
                key={lien.href}
                href={lien.href}
                onClick={() => setMenuOuvert(false)}
                className={CLASSES_LIEN(chemin === lien.href)}
              >
                {lien.libelle}
              </Link>
            ))}
          </nav>
          <div className="mt-3 flex flex-col gap-2 border-t border-white/10 pt-3">
            {estConnecte ? (
              <>
                <p className="text-sm font-semibold text-white">
                  {utilisateur.username}{" "}
                  <span className="ml-1 rounded-full bg-marine-900/60 px-2 py-0.5 text-[11px] font-bold uppercase tracking-wide text-sarcelle-300">
                    {LIBELLES_ROLE[utilisateur.role as RoleUtilisateur] ?? utilisateur.role}
                  </span>
                </p>
                <button
                  onClick={deconnecter}
                  className="rounded-lg bg-white/10 px-3 py-2 text-sm font-semibold text-white transition hover:bg-white/20"
                >
                  Déconnexion
                </button>
              </>
            ) : (
              <>
                <Link
                  href="/connexion"
                  onClick={() => setMenuOuvert(false)}
                  className="rounded-lg bg-white/10 px-3 py-2 text-sm font-semibold text-white transition hover:bg-white/20"
                >
                  Se connecter
                </Link>
                <Link
                  href="/inscription"
                  onClick={() => setMenuOuvert(false)}
                  className="rounded-lg bg-sarcelle-600 px-3 py-2 text-sm font-bold text-white transition hover:bg-sarcelle-500"
                >
                  Créer un compte
                </Link>
              </>
            )}
          </div>
        </div>
      ) : null}
    </header>
  );
}
'''

ANNEE = r'''"use client";

// Lot 4 — îlot client minimal : l'année du copyright.
// Next 16 (cacheComponents) interdit new Date() au prerender d'un
// composant serveur ; le calcul se fait donc côté client après montage.

import { useEffect, useState } from "react";

export function AnneeCourante() {
  const [annee, setAnnee] = useState<number | null>(null);
  useEffect(() => setAnnee(new Date().getFullYear()), []);
  return <>{annee ?? ""}</>;
}
'''

PIED = r'''// Lot 4 — pied de page global : marine profond, 3 colonnes responsive.
// Composant serveur : aucune dépendance à l'état client.

import Link from "next/link";
import { NOM_APPLICATION, SLOGAN } from "@/config";
import { AnneeCourante } from "./AnneeCourante";

const POINTS_CONFIANCE = [
  "Paiement sous séquestre",
  "Vendeurs vérifiés",
  "Livraison suivie",
];

const LIENS_NAVIGATION = [
  { href: "/", libelle: "Catalogue" },
  { href: "/inscription", libelle: "Créer un compte" },
  { href: "/connexion", libelle: "Se connecter" },
  { href: "/vendeur", libelle: "Espace vendeur" },
];

export default function PiedDePage() {
  return (
    <footer className="bg-marine-900 text-white/80">
      <div className="mx-auto grid w-full max-w-6xl gap-10 px-4 py-12 sm:grid-cols-2 sm:px-6 lg:grid-cols-3">
        {/* Marque */}
        <div>
          <p className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-sarcelle-600 text-white">
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth={1.8}
                strokeLinecap="round"
                strokeLinejoin="round"
                className="h-5 w-5"
                aria-hidden="true"
              >
                <path d="M15.75 10.5V6a3.75 3.75 0 1 0-7.5 0v4.5" />
                <path d="M19.606 8.507l1.36 12.093A1.125 1.125 0 0 1 19.85 21.8H4.15a1.125 1.125 0 0 1-1.117-1.2l1.36-12.093A1.125 1.125 0 0 1 5.51 7.5h12.98c.576 0 1.059.435 1.117 1.007Z" />
              </svg>
            </span>
            <span className="text-lg font-extrabold tracking-tight text-white">
              Hoolaare<span className="text-sarcelle-400">&nbsp;Shop</span>
            </span>
          </p>
          <p className="mt-3 max-w-xs text-sm leading-relaxed">
            {SLOGAN}. Publiez, vendez et achetez en toute confiance — le
            paiement est protégé jusqu&apos;à la livraison.
          </p>
        </div>

        {/* Navigation */}
        <div>
          <p className="text-sm font-bold uppercase tracking-wider text-white">
            Navigation
          </p>
          <ul className="mt-3 space-y-2 text-sm">
            {LIENS_NAVIGATION.map((lien) => (
              <li key={lien.href}>
                <Link href={lien.href} className="transition hover:text-sarcelle-300">
                  {lien.libelle}
                </Link>
              </li>
            ))}
          </ul>
        </div>

        {/* Confiance */}
        <div>
          <p className="text-sm font-bold uppercase tracking-wider text-white">
            La confiance Hoolaare
          </p>
          <ul className="mt-3 space-y-2 text-sm">
            {POINTS_CONFIANCE.map((point) => (
              <li key={point} className="flex items-center gap-2">
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={2}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="h-4 w-4 shrink-0 text-sarcelle-400"
                  aria-hidden="true"
                >
                  <path d="M4.5 12.75l6 6 9-13.5" />
                </svg>
                {point}
              </li>
            ))}
          </ul>
        </div>
      </div>

      <div className="border-t border-white/10">
        <p className="mx-auto w-full max-w-6xl px-4 py-4 text-xs text-white/50 sm:px-6">
          © <AnneeCourante /> {NOM_APPLICATION} — Tous droits réservés.
        </p>
      </div>
    </footer>
  );
}
'''

CARTE = r'''/* eslint-disable @next/next/no-img-element */
"use client";

// Lot 4 — carte produit du catalogue : image, badge état, prix FCFA
// (via formatFCFA, une seule source de vérité), boutique et catégorie.

import { urlMedia } from "@/lib/api";
import { formatFCFA } from "@/lib/format";
import type { MediaProduit, Produit } from "@/types";

function premiereImage(medias?: MediaProduit[]): string | null {
  if (!medias || medias.length === 0) return null;
  const image = medias.find((m) => m.media_type === "image");
  return urlMedia(image ? image.file : null);
}

export default function CarteProduit({ produit }: { produit: Produit }) {
  const image = premiereImage(produit.medias);
  const epuise = !produit.is_available || produit.stock === 0;

  return (
    <article className="group flex flex-col overflow-hidden rounded-2xl border border-bordure bg-white shadow-sm transition duration-200 hover:-translate-y-1 hover:shadow-xl hover:shadow-marine-900/10">
      <div className="relative aspect-[4/3] w-full overflow-hidden bg-marine-50">
        {image ? (
          <img
            src={image}
            alt={produit.title}
            loading="lazy"
            className="h-full w-full object-cover transition duration-300 group-hover:scale-105"
          />
        ) : (
          <div className="flex h-full w-full items-center justify-center bg-gradient-to-br from-marine-100 via-marine-50 to-sarcelle-50">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={1.5}
              strokeLinecap="round"
              strokeLinejoin="round"
              className="h-12 w-12 text-marine-300"
              aria-hidden="true"
            >
              <path
                d="M2.25 15.75l5.159-5.159a2.25 2.25 0 013.182 0l5.159 5.159m-1.5-1.5l1.409-1.409a2.25 2.25 0 013.182 0l2.909 2.909M3.75 21h16.5A1.5 1.5 0 0021.75 19.5V4.5A1.5 1.5 0 0020.25 3H3.75A1.5 1.5 0 002.25 4.5v15A1.5 1.5 0 003.75 21z"
              />
            </svg>
          </div>
        )}
        <span className="absolute left-3 top-3 rounded-full bg-white/95 px-2.5 py-1 text-xs font-bold text-marine-700 shadow-sm">
          {produit.etat === "neuf" ? "Neuf" : "Occasion"}
        </span>
        {epuise ? (
          <span className="absolute right-3 top-3 rounded-full bg-marine-900/85 px-2.5 py-1 text-xs font-bold text-white">
            Épuisé
          </span>
        ) : null}
      </div>

      <div className="flex flex-1 flex-col gap-1.5 p-4">
        <p className="text-xs font-bold uppercase tracking-wide text-sarcelle-600">
          {produit.categorie}
        </p>
        <h3 className="line-clamp-2 text-sm font-bold leading-snug text-marine-900">
          {produit.title}
        </h3>
        <p className="pt-1 text-lg font-extrabold text-marine-700">
          {formatFCFA(produit.price)}
        </p>
        <p className="mt-auto flex items-center gap-1.5 text-xs text-texte-doux">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth={1.8}
            strokeLinecap="round"
            strokeLinejoin="round"
            className="h-3.5 w-3.5 shrink-0"
            aria-hidden="true"
          >
            <path d="M13.5 21v-7.5a.75.75 0 01.75-.75h3a.75.75 0 01.75.75V21m-4.5 0H2.36m11.14 0H18m0 0h3.64m-1.39 0V9.349m-16.5 11.65V9.35m0 0a3.001 3.001 0 003.75-.615A3.001 3.001 0 009.75 9.75c.896 0 1.7-.393 2.25-1.016a3.001 3.001 0 002.25 1.016c.896 0 1.7-.393 2.25-1.016a3.001 3.001 0 003.75.614m-16.5 0a3.004 3.004 0 01-.621-4.72L4.318 3.44A1.5 1.5 0 015.378 3h13.243a1.5 1.5 0 011.06.44l1.19 1.189a3 3 0 01-.621 4.72" />
          </svg>
          <span className="truncate">{produit.boutique}</span>
        </p>
      </div>
    </article>
  );
}
'''

API = r'''"use client";

// Lot 4 — client HTTP de l'API Hoolaare Shop.
// Tokens JWT dans localStorage ; en cas de 401, tentative de refresh
// puis la requête est rejouée une seule fois.
// Les URLs vivent dans @/config, les types dans @/types.

import { API_BASE, CLE_ACCESS, CLE_REFRESH, ORIGINE } from "@/config";
import type {
  Boutique,
  Categorie,
  Produit,
  ResultatProduits,
  Utilisateur,
} from "@/types";

// Ré-exports : les pages des lots précédents importent encore
// `Produit` etc. depuis "@/lib/api" — la compatibilité est gardée.
export type { Boutique, Categorie, Produit, ResultatProduits, Utilisateur } from "@/types";

export class ErreurApi extends Error {
  statut: number;
  constructor(statut: number, message: string) {
    super(message);
    this.statut = statut;
  }
}

export function obtenirAccess(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(CLE_ACCESS);
}

export function stockerTokens(access: string, refresh: string): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(CLE_ACCESS, access);
  window.localStorage.setItem(CLE_REFRESH, refresh);
}

export function effacerTokens(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(CLE_ACCESS);
  window.localStorage.removeItem(CLE_REFRESH);
}

// Le backend renvoie "/media/produits/..." (avec ou sans / initial).
export function urlMedia(chemin: string | null): string | null {
  if (!chemin) return null;
  if (chemin.startsWith("http")) return chemin;
  return ORIGINE + "/" + chemin.replace(/^\//, "");
}

async function rafraichirToken(): Promise<boolean> {
  if (typeof window === "undefined") return false;
  const refresh = window.localStorage.getItem(CLE_REFRESH);
  if (!refresh) return false;
  try {
    const reponse = await fetch(API_BASE + "/auth/token/refresh/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh: refresh }),
    });
    if (!reponse.ok) return false;
    const donnees: { access: string } = await reponse.json();
    window.localStorage.setItem(CLE_ACCESS, donnees.access);
    return true;
  } catch {
    return false;
  }
}

export async function apiFetch(
  chemin: string,
  options: RequestInit = {}
): Promise<Response> {
  const entetes = new Headers(options.headers);
  const access = obtenirAccess();
  if (access) entetes.set("Authorization", "Bearer " + access);
  const corps = options.body;
  if (corps && !(corps instanceof FormData) && !entetes.has("Content-Type")) {
    entetes.set("Content-Type", "application/json");
  }
  let reponse = await fetch(API_BASE + chemin, { ...options, headers: entetes });
  if (reponse.status === 401 && access && (await rafraichirToken())) {
    const nouveau = obtenirAccess();
    if (nouveau) entetes.set("Authorization", "Bearer " + nouveau);
    reponse = await fetch(API_BASE + chemin, { ...options, headers: entetes });
  }
  return reponse;
}

export async function apiJson<T>(
  chemin: string,
  options: RequestInit = {}
): Promise<T> {
  const reponse = await apiFetch(chemin, options);
  if (!reponse.ok) {
    let detail = "Erreur " + reponse.status;
    try {
      const corps = await reponse.json();
      if (typeof corps.detail === "string") detail = corps.detail;
      else detail = JSON.stringify(corps);
    } catch {
      // corps non JSON — on garde le message générique
    }
    throw new ErreurApi(reponse.status, detail);
  }
  if (reponse.status === 204) return undefined as T;
  return (await reponse.json()) as T;
}

// --- Authentification -----------------------------------------------------

export async function profil(): Promise<Utilisateur> {
  return apiJson<Utilisateur>("/auth/me/");
}

export async function connexion(
  username: string,
  password: string
): Promise<Utilisateur> {
  const donnees = await apiJson<{ access: string; refresh: string }>(
    "/auth/token/",
    {
      method: "POST",
      body: JSON.stringify({ username: username, password: password }),
    }
  );
  stockerTokens(donnees.access, donnees.refresh);
  return profil();
}

export async function inscription(donnees: {
  username: string;
  password: string;
  role: string;
  email?: string;
  phone?: string;
}): Promise<Utilisateur> {
  return apiJson<Utilisateur>("/auth/register/", {
    method: "POST",
    body: JSON.stringify(donnees),
  });
}

export async function demanderOtp(
  identifiant: string
): Promise<{ detail: string; code_dev?: string }> {
  return apiJson<{ detail: string; code_dev?: string }>("/auth/otp/request/", {
    method: "POST",
    body: JSON.stringify({ identifiant: identifiant }),
  });
}

export async function verifierOtp(
  identifiant: string,
  code: string
): Promise<string> {
  const donnees = await apiJson<{ detail: string }>("/auth/otp/verify/", {
    method: "POST",
    body: JSON.stringify({ identifiant: identifiant, code: code }),
  });
  return donnees.detail;
}

export function deconnexion(): void {
  effacerTokens();
}

// --- Catalogue (lot 4) ----------------------------------------------------

export async function listerCategories(): Promise<Categorie[]> {
  return apiJson<Categorie[]>("/catalog/categories/");
}

export interface FiltresProduits {
  recherche?: string;
  categorie?: string;
  etat?: string;
  tri?: string;
  page?: number;
}

export async function listerProduits(
  filtres: FiltresProduits = {}
): Promise<ResultatProduits> {
  const params = new URLSearchParams();
  if (filtres.recherche) params.set("search", filtres.recherche);
  if (filtres.categorie) params.set("category", filtres.categorie);
  if (filtres.etat) params.set("etat", filtres.etat);
  if (filtres.tri) params.set("ordering", filtres.tri);
  if (filtres.page && filtres.page > 1) params.set("page", String(filtres.page));
  const suffixe = params.toString() ? "?" + params.toString() : "";
  return apiJson<ResultatProduits>("/catalog/products/" + suffixe);
}
'''

FORMAT = r'''// Formatage des valeurs affichées.
// RG-01 (CDC) : le prix affiché provient uniquement du backend et passe
// TOUJOURS par formatFCFA() — une seule source de vérité.

export function formatFCFA(valeur: string | number): string {
  const nombre = typeof valeur === "string" ? Number(valeur) : valeur;
  if (!Number.isFinite(nombre)) return "— FCFA";
  return nombre.toLocaleString("fr-FR", { maximumFractionDigits: 0 }) + " FCFA";
}

export function formatDateFR(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString("fr-FR", {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  } catch {
    return iso;
  }
}
'''

GLOBALS = r'''@import "tailwindcss";

/* ============================================================
   Design system Hoolaare Shop (CDC §15 : Tailwind, responsive)
   Palette de marque : marine #1F3A5F · sarcelle #0E7C7B
   Chaque token génère les utilitaires Tailwind 4 :
   bg-marine-700, text-sarcelle-600, border-bordure…
   ============================================================ */

@theme {
  /* Marine — couleur primaire (en-tête, titres, prix) */
  --color-marine-50: #f2f5f9;
  --color-marine-100: #e3eaf3;
  --color-marine-200: #c5d3e5;
  --color-marine-300: #95b0cd;
  --color-marine-400: #5f83ab;
  --color-marine-500: #406489;
  --color-marine-600: #2d4d6d;
  --color-marine-700: #1f3a5f;
  --color-marine-800: #182e4b;
  --color-marine-900: #122339;
  --color-marine-950: #0b1626;

  /* Sarcelle — couleur d'accent (actions, liens, badges) */
  --color-sarcelle-50: #effaf9;
  --color-sarcelle-100: #d7f2f0;
  --color-sarcelle-200: #b0e5e2;
  --color-sarcelle-300: #7bd1cd;
  --color-sarcelle-400: #43b3b0;
  --color-sarcelle-500: #189a97;
  --color-sarcelle-600: #0e7c7b;
  --color-sarcelle-700: #0c6463;
  --color-sarcelle-800: #0b504f;
  --color-sarcelle-900: #0a4141;
  --color-sarcelle-950: #052525;

  /* Neutres fonctionnels */
  --color-fond: #f4f6fa;
  --color-texte: #1e293b;
  --color-texte-doux: #64748b;
  --color-bordure: #e2e8f0;

  /* Typographie (variables fournies par les polices Geist du layout) */
  --font-sans: var(--font-geist-sans), ui-sans-serif, system-ui, sans-serif;
  --font-mono: var(--font-geist-mono), ui-monospace, monospace;
}

:root {
  --background: #f4f6fa;
  --foreground: #1e293b;
}

body {
  background: var(--background);
  color: var(--foreground);
  font-family: var(--font-sans);
  -webkit-font-smoothing: antialiased;
}

/* Sélection de texte aux couleurs de marque */
::selection {
  background: #0e7c7b;
  color: #ffffff;
}
'''

HOOLAARE = r'''/* ============================================================
   Hoolaare Shop — styles partagés des pages métier
   (connexion · inscription · espace vendeur)
   Lot 4 : palette recalée sur le design system CDC
   marine #1F3A5F · sarcelle #0E7C7B (l'ancien vert est retiré).
   Le catalogue (page.tsx) et les composants utilisent désormais
   les tokens Tailwind de globals.css ; ces classes restent pour
   les pages pas encore migrées (lots 5 et 6).
   ============================================================ */

/* --- Conteneur de page --- */
.h-page {
  max-width: 1152px;
  margin: 0 auto;
  padding: 24px 16px 56px;
  color: #1e293b;
}

/* --- Titres --- */
.h-title {
  font-size: 26px;
  font-weight: 800;
  color: #122339;
  margin: 0 0 6px;
  letter-spacing: -0.02em;
}

.h-mut {
  color: #64748b;
  font-size: 14px;
  margin: 0 0 20px;
}

/* --- Rangée flexible --- */
.h-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

/* --- Formulaire --- */
.h-form {
  display: flex;
  flex-direction: column;
  gap: 12px;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 16px;
  padding: 20px;
  box-shadow: 0 1px 3px rgba(18, 35, 57, 0.08);
  max-width: 460px;
  margin-bottom: 20px;
}

.h-label {
  font-size: 13px;
  font-weight: 700;
  color: #1e293b;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.h-input,
.h-select,
.h-textarea {
  padding: 10px 12px;
  border: 1px solid #cbd5e1;
  border-radius: 10px;
  font-size: 14px;
  font-family: inherit;
  color: #1e293b;
  background: #ffffff;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.h-input:focus,
.h-select:focus,
.h-textarea:focus {
  outline: none;
  border-color: #0e7c7b;
  box-shadow: 0 0 0 3px rgba(14, 124, 123, 0.18);
}

/* --- Boutons --- */
.h-btn {
  background: #0e7c7b;
  color: #ffffff;
  border: none;
  border-radius: 10px;
  padding: 10px 18px;
  font-size: 14px;
  font-weight: 700;
  cursor: pointer;
  text-decoration: none;
  display: inline-block;
  width: fit-content;
  transition: background 0.15s ease;
}

.h-btn:hover {
  background: #0c6463;
}

.h-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.h-btn-sec {
  background: #ffffff;
  color: #1f3a5f;
  border: 1px solid #cbd5e1;
}

.h-btn-sec:hover {
  background: #f2f5f9;
}

/* --- Badges de statut --- */
.h-badge {
  display: inline-block;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  background: #e2e8f0;
  color: #334155;
  width: fit-content;
}

.h-badge-publie,
.h-badge-verifiee {
  background: #d7f2f0;
  color: #0c6463;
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

.h-badge-neuf {
  background: #d7f2f0;
  color: #0c6463;
}

/* --- Alertes --- */
.h-erreur {
  background: #fee2e2;
  color: #991b1b;
  border-radius: 10px;
  padding: 10px 14px;
  font-size: 14px;
  margin-bottom: 16px;
}

.h-succes {
  background: #d7f2f0;
  color: #0c6463;
  border-radius: 10px;
  padding: 10px 14px;
  font-size: 14px;
  margin-bottom: 16px;
}

/* --- Listes (produits du vendeur…) --- */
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
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 12px 16px;
  box-shadow: 0 1px 2px rgba(18, 35, 57, 0.06);
  flex-wrap: wrap;
}
'''

LAYOUT = r'''import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import EnTete from "@/components/layout/EnTete";
import PiedDePage from "@/components/layout/PiedDePage";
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
        <EnTete />
        <div className="flex-1">{children}</div>
        <PiedDePage />
      </body>
    </html>
  );
}
'''

PAGE = r'''"use client";

// Lot 4 — page catalogue redessinée : hero marine, barre de filtres,
// grille de cartes produits, squelettes de chargement, état vide,
// bannière d'erreur et pagination. Aucun état réseau ici : tout
// vient du hook useCatalogue.

import CarteProduit from "@/components/produits/CarteProduit";
import { useCatalogue } from "@/hooks/useCatalogue";

const CLASSES_SELECT =
  "rounded-lg border border-bordure bg-white px-3 py-2 text-sm font-medium text-texte transition focus:border-sarcelle-600 focus:outline-none focus:ring-2 focus:ring-sarcelle-600/25";

function SqueletteCarte() {
  return (
    <div className="animate-pulse overflow-hidden rounded-2xl border border-bordure bg-white shadow-sm">
      <div className="aspect-[4/3] w-full bg-marine-50" />
      <div className="space-y-2.5 p-4">
        <div className="h-2.5 w-1/3 rounded-full bg-sarcelle-100" />
        <div className="h-3.5 w-3/4 rounded-full bg-marine-100" />
        <div className="h-5 w-1/2 rounded-full bg-marine-100" />
        <div className="h-3 w-2/5 rounded-full bg-marine-50" />
      </div>
    </div>
  );
}

export default function PageCatalogue() {
  const {
    categories,
    produits,
    total,
    page,
    pagesTotales,
    chargement,
    erreur,
    recherche,
    setRecherche,
    changerPage,
    definirCategorie,
    definirEtat,
    definirTri,
    reinitialiser,
  } = useCatalogue();

  return (
    <>
      {/* --- Hero : recherche principale --- */}
      <section className="bg-gradient-to-br from-marine-900 via-marine-700 to-marine-600 text-white">
        <div className="mx-auto w-full max-w-6xl px-4 pb-14 pt-10 sm:px-6 sm:pb-16 sm:pt-14">
          <p className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1 text-xs font-semibold text-sarcelle-300">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={2}
              strokeLinecap="round"
              strokeLinejoin="round"
              className="h-3.5 w-3.5"
              aria-hidden="true"
            >
              <path d="M4.5 12.75l6 6 9-13.5" />
            </svg>
            Paiement sous séquestre · Vendeurs vérifiés
          </p>
          <h1 className="mt-4 max-w-2xl text-3xl font-extrabold tracking-tight sm:text-4xl">
            Ce que vous cherchez est déjà{" "}
            <span className="text-sarcelle-300">ici</span>.
          </h1>
          <p className="mt-3 max-w-xl text-sm leading-relaxed text-white/80 sm:text-base">
            Parcourez les produits publiés par les boutiques de la plateforme —
            neuf ou occasion, au juste prix, en francs CFA.
          </p>
          <div className="relative mt-6 max-w-xl">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={2}
              strokeLinecap="round"
              strokeLinejoin="round"
              className="pointer-events-none absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-marine-400"
              aria-hidden="true"
            >
              <path d="M21 21l-5.197-5.197m0 0A7.5 7.5 0 105.196 5.196a7.5 7.5 0 0010.607 10.607z" />
            </svg>
            <input
              type="search"
              value={recherche}
              onChange={(e) => setRecherche(e.target.value)}
              placeholder="Rechercher un produit…"
              aria-label="Rechercher un produit"
              className="w-full rounded-xl border-0 bg-white py-3.5 pl-11 pr-4 text-sm text-marine-900 shadow-xl shadow-marine-950/30 placeholder:text-texte-doux focus:outline-none focus:ring-2 focus:ring-sarcelle-500"
            />
          </div>
        </div>
      </section>

      {/* --- Barre de filtres (chevauche le bas du hero) --- */}
      <section className="relative z-10 mx-auto -mt-7 w-full max-w-6xl px-4 sm:px-6">
        <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-bordure bg-white p-3 shadow-lg shadow-marine-900/5 sm:gap-4 sm:p-4">
          <label className="flex items-center gap-2 text-sm font-semibold text-texte-doux">
            <span className="hidden sm:inline">Catégorie</span>
            <select
              className={CLASSES_SELECT}
              onChange={(e) => definirCategorie(e.target.value)}
              aria-label="Filtrer par catégorie"
            >
              <option value="">Toutes</option>
              {categories.map((c) => (
                <option key={c.id} value={c.slug}>
                  {c.parent ? "— " : ""}
                  {c.name}
                </option>
              ))}
            </select>
          </label>
          <label className="flex items-center gap-2 text-sm font-semibold text-texte-doux">
            <span className="hidden sm:inline">État</span>
            <select
              className={CLASSES_SELECT}
              onChange={(e) => definirEtat(e.target.value as "" | "neuf" | "occasion")}
              aria-label="Filtrer par état"
            >
              <option value="">Neuf et occasion</option>
              <option value="neuf">Neuf</option>
              <option value="occasion">Occasion</option>
            </select>
          </label>
          <label className="flex items-center gap-2 text-sm font-semibold text-texte-doux">
            <span className="hidden sm:inline">Trier par</span>
            <select
              className={CLASSES_SELECT}
              onChange={(e) => definirTri(e.target.value as "" | "price" | "-price")}
              aria-label="Trier les produits"
            >
              <option value="">Plus récents</option>
              <option value="price">Prix croissant</option>
              <option value="-price">Prix décroissant</option>
            </select>
          </label>
          <span className="ml-auto text-sm font-semibold text-texte-doux">
            {chargement ? "…" : `${total} produit${total > 1 ? "s" : ""}`}
          </span>
        </div>
      </section>

      {/* --- Résultats --- */}
      <main className="mx-auto w-full max-w-6xl px-4 pb-16 pt-8 sm:px-6">
        {erreur ? (
          <p className="mb-6 rounded-xl bg-red-50 px-4 py-3 text-sm font-medium text-red-700">
            {erreur}
          </p>
        ) : null}

        {chargement ? (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {Array.from({ length: 8 }, (_, i) => (
              <SqueletteCarte key={i} />
            ))}
          </div>
        ) : produits.length === 0 && !erreur ? (
          <div className="flex flex-col items-center rounded-2xl border border-dashed border-marine-200 bg-white px-6 py-16 text-center">
            <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-marine-50">
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth={1.8}
                strokeLinecap="round"
                strokeLinejoin="round"
                className="h-7 w-7 text-marine-400"
                aria-hidden="true"
              >
                <path d="M21 21l-5.197-5.197m0 0A7.5 7.5 0 105.196 5.196a7.5 7.5 0 0010.607 10.607z" />
              </svg>
            </span>
            <h2 className="mt-4 text-base font-bold text-marine-900">
              Aucun produit trouvé
            </h2>
            <p className="mt-1 max-w-sm text-sm text-texte-doux">
              Essayez d&apos;élargir vos critères — ou revenez plus tard, les
              vendeurs publient chaque jour.
            </p>
            <button
              onClick={reinitialiser}
              className="mt-5 rounded-lg bg-marine-700 px-4 py-2 text-sm font-bold text-white transition hover:bg-marine-600"
            >
              Réinitialiser les filtres
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {produits.map((p) => (
              <CarteProduit key={p.id} produit={p} />
            ))}
          </div>
        )}

        {/* --- Pagination --- */}
        {!chargement && pagesTotales > 1 ? (
          <nav
            className="mt-10 flex items-center justify-center gap-4"
            aria-label="Pagination"
          >
            <button
              onClick={() => changerPage(page - 1)}
              disabled={page <= 1}
              className="rounded-lg border border-bordure bg-white px-4 py-2 text-sm font-semibold text-marine-700 transition hover:bg-marine-50 disabled:cursor-not-allowed disabled:opacity-40"
            >
              ← Précédent
            </button>
            <span className="text-sm font-medium text-texte-doux">
              Page {page} sur {pagesTotales}
            </span>
            <button
              onClick={() => changerPage(page + 1)}
              disabled={page >= pagesTotales}
              className="rounded-lg border border-bordure bg-white px-4 py-2 text-sm font-semibold text-marine-700 transition hover:bg-marine-50 disabled:cursor-not-allowed disabled:opacity-40"
            >
              Suivant →
            </button>
          </nav>
        ) : null}
      </main>
    </>
  );
}
'''

# ---------------------------------------------------------------- éditions
EDITS_CONNEXION = [('} from "../../lib/api";\nimport "../hoolaare.css";', '} from "../../lib/api";\nimport { useAuthStore } from "@/stores/authStore";\nimport "../hoolaare.css";'), ('export default function PageConnexion() {\n  const [utilisateur,', 'export default function PageConnexion() {\n  const definirUtilisateur = useAuthStore((s) => s.definirUtilisateur);\n  const [utilisateur,'), ('  useEffect(() => {\n    profil()\n      .then((u) => setUtilisateur(u))\n      .catch(() => setUtilisateur(null));\n  }, []);', '  useEffect(() => {\n    profil()\n      .then((u) => {\n        setUtilisateur(u);\n        definirUtilisateur(u);\n      })\n      .catch(() => setUtilisateur(null));\n    // eslint-disable-next-line react-hooks/exhaustive-deps\n  }, []);'), ('const u = await connexion(username, password);\n      setUtilisateur(u);', "const u = await connexion(username, password);\n      setUtilisateur(u);\n      definirUtilisateur(u); // l'EnTete se met à jour immédiatement"), ('const u = await profil();\n      setUtilisateur(u);\n      setOtpMessage(detail);', 'const u = await profil();\n      setUtilisateur(u);\n      definirUtilisateur(u);\n      setOtpMessage(detail);'), ('deconnexion();\n    setUtilisateur(null);', "deconnexion();\n    definirUtilisateur(null); // l'EnTete repasse en mode visiteur\n    setUtilisateur(null);")]

EDITS_INSCRIPTION = [('import { connexion, inscription, Utilisateur } from "../../lib/api";\nimport "../hoolaare.css";', 'import { connexion, inscription, Utilisateur } from "../../lib/api";\nimport { useAuthStore } from "@/stores/authStore";\nimport "../hoolaare.css";'), ('export default function PageInscription() {', 'export default function PageInscription() {\n  const definirUtilisateur = useAuthStore((s) => s.definirUtilisateur);'), ("// connexion automatique après l'inscription\n      setUtilisateur(u);", "// connexion automatique après l'inscription\n      setUtilisateur(u);\n      definirUtilisateur(u); // l'EnTete se met à jour immédiatement")]

MOTIF_NAV = re.compile(r'[ \t]*<nav className="h-nav">.*?</nav>\n\n', re.DOTALL)

CONTENTS_PAR_CHEMIN = {
    "config/index.ts": CFG,
    "types/index.ts": TYP,
    "stores/authStore.ts": STORE,
    "hooks/useAuth.ts": USEAUTH,
    "hooks/useCatalogue.ts": USECAT,
    "components/layout/EnTete.tsx": ENTETE,
    "components/layout/AnneeCourante.tsx": ANNEE,
    "components/layout/PiedDePage.tsx": PIED,
    "components/produits/CarteProduit.tsx": CARTE,
    "lib/api.ts": API,
    "lib/format.ts": FORMAT,
    "app/globals.css": GLOBALS,
    "app/hoolaare.css": HOOLAARE,
    "app/layout.tsx": LAYOUT,
    "app/page.tsx": PAGE,
}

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


def retirer_nav(chemin):
    texte = chemin.read_text(encoding="utf-8")
    nouveau, n = MOTIF_NAV.subn("", texte)
    if n == 0:
        print(f"[SKIP] {chemin.relative_to(RACINE)} — nav déjà retirée")
        return
    if n > 1:
        raise SystemExit(f"[ERREUR] {chemin.relative_to(RACINE)} : {n} nav trouvées")
    chemin.write_text(nouveau, encoding="utf-8")
    print(f"[OK] {chemin.relative_to(RACINE)} — nav dupliquée retirée")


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

    # 1. vérification de l'alias @/ (requis par les imports @/config etc.)
    tsconfig = front / "tsconfig.json"
    if tsconfig.exists() and '"@/*"' not in tsconfig.read_text(encoding="utf-8"):
        print("[ATTENTION] l'alias '@/*' est absent de tsconfig.json —")
        print("           ajoute \"paths\": { \"@/*\": [\"./src/*\"] } ou dis-le-moi.")
        raise SystemExit(1)

    # 2. nouveaux fichiers + fichiers remplacés
    for dest, contenu in CONTENTS_PAR_CHEMIN.items():
        ecrire(base / dest, contenu)
    print()

    # 3. éditions chirurgicales
    connexion = base / "app/connexion/page.tsx"
    inscription = base / "app/inscription/page.tsx"
    vendeur = base / "app/vendeur/page.tsx"

    if connexion.exists():
        for ancien, nouveau in EDITS_CONNEXION:
            remplacer(connexion, ancien, nouveau)
        retirer_nav(connexion)
    else:
        print("[ATTENTION] app/connexion/page.tsx absent — éditions ignorées")

    if inscription.exists():
        for ancien, nouveau in EDITS_INSCRIPTION:
            remplacer(inscription, ancien, nouveau)
        retirer_nav(inscription)
    else:
        print("[ATTENTION] app/inscription/page.tsx absent — éditions ignorées")

    if vendeur.exists():
        retirer_nav(vendeur)
    else:
        print("[ATTENTION] app/vendeur/page.tsx absent — éditions ignorées")

    print()
    print("=" * 62)
    print("Lot 4 appliqué. Étapes suivantes :")
    print("  cd frontend")
    print("  npm install zustand      # nouvelle dépendance (1 fois)")
    print("  npm run dev              # http://localhost:3000")
    print("Le backend doit tourner : python manage.py runserver (port 8000)")
    print("=" * 62)


if __name__ == "__main__":
    main()