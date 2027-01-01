"use client";

// Feuille de route 3.3 — panier d'INVITÉ (achat sans compte).
// Le visiteur n'a pas de panier serveur (il exige une session JWT) :
// ses articles vivent dans localStorage, sous une forme MINIMALE —
// identifiants + quantité (ce que le backend revalide, RG-01) + un
// peu d'affichage (titre, prix INDICATIF, image). Le prix affiché est
// informatif : c'est passer_commande() qui fait foi au moment T.

import { useSyncExternalStore } from "react";

const CLE = "hoolaare-panier-invite";
const EVENEMENT = "hoolaare:panier-invite";

export interface ArticleInvite {
  produit_id: number;
  variante_id?: number;
  quantite: number;
  titre: string;
  /** Prix INDICATIF d'affichage — le backend revalide (RG-01). */
  prix: number;
  image?: string | null;
  boutique?: string;
}

function lire(): ArticleInvite[] {
  if (typeof window === "undefined") return [];
  try {
    const brut = window.localStorage.getItem(CLE);
    if (!brut) return [];
    const valeurs = JSON.parse(brut);
    if (!Array.isArray(valeurs)) return [];
    return valeurs.filter(
      (v) => v && typeof v.produit_id === "number" && typeof v.quantite === "number",
    );
  } catch {
    return [];
  }
}

function ecrire(articles: ArticleInvite[]): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(CLE, JSON.stringify(articles));
  // Prévient les hooks abonnés (même onglet) et les autres onglets.
  window.dispatchEvent(new Event(EVENEMENT));
}

/** Clef d'unicité d'une ligne : produit + déclinaison (comme le socle). */
function cleArticle(a: Pick<ArticleInvite, "produit_id" | "variante_id">): string {
  return a.produit_id + ":" + (a.variante_id ?? 0);
}

export function ajouterInvite(article: ArticleInvite): void {
  const articles = lire();
  const cle = cleArticle(article);
  const existant = articles.find((a) => cleArticle(a) === cle);
  if (existant) {
    existant.quantite = Math.min(existant.quantite + article.quantite, 99);
    ecrire(articles);
    return;
  }
  ecrire([...articles, article]);
}

export function changerQuantiteInvite(
  produitId: number,
  varianteId: number | undefined,
  quantite: number,
): void {
  const articles = lire();
  const cle = produitId + ":" + (varianteId ?? 0);
  const cible = articles.find((a) => cleArticle(a) === cle);
  if (!cible) return;
  if (quantite <= 0) {
    ecrire(articles.filter((a) => cleArticle(a) !== cle));
    return;
  }
  cible.quantite = Math.min(quantite, 99);
  ecrire(articles);
}

export function supprimerInvite(produitId: number, varianteId?: number): void {
  const cle = produitId + ":" + (varianteId ?? 0);
  ecrire(lire().filter((a) => cleArticle(a) !== cle));
}

export function viderPanierInvite(): void {
  ecrire([]);
}

export function nbArticlesInvite(): number {
  return lire().reduce((total, a) => total + a.quantite, 0);
}

export function totalIndicatifInvite(articles: ArticleInvite[]): number {
  return articles.reduce((total, a) => total + a.prix * a.quantite, 0);
}

// --- Hook : les pages réagissent aux changements du panier local -----

// Cache module : getSnapshot doit renvoyer une référence STABLE (React
// s'en sert pour détecter les re-rendus) — on ne reparse que si le
// contenu brut de localStorage a vraiment changé.
let cacheBrut: string | null = null;
let cacheArticles: ArticleInvite[] = [];

function getSnapshot(): ArticleInvite[] {
  const brut = typeof window === "undefined" ? null : window.localStorage.getItem(CLE);
  if (brut !== cacheBrut) {
    cacheBrut = brut;
    cacheArticles = lire();
  }
  return cacheArticles;
}

function sAbonner(notifier: () => void): () => void {
  const handler = () => notifier();
  window.addEventListener(EVENEMENT, handler);
  window.addEventListener("storage", handler);
  return () => {
    window.removeEventListener(EVENEMENT, handler);
    window.removeEventListener("storage", handler);
  };
}

function getServeur(): ArticleInvite[] {
  return []; // SSR : aucun panier local avant l'hydratation
}

/** Les articles du panier d'invité, synchronisés entre onglets. */
export function usePanierInvite(): ArticleInvite[] {
  return useSyncExternalStore(sAbonner, getSnapshot, getServeur);
}

/** Le détail d'une ligne du panier local (pages d'édition). */
export function useArticleInvite(produitId: number, varianteId?: number): ArticleInvite | null {
  const articles = usePanierInvite();
  const cle = produitId + ":" + (varianteId ?? 0);
  return articles.find((a) => cleArticle(a) === cle) ?? null;
}
