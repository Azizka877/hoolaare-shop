"use client";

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
