"use client";

// Lot 3 — client HTTP de l'API Hoolaare Shop.
// Tokens JWT dans localStorage ; en cas de 401, tentative de refresh
// puis la requête est rejouée une seule fois.

const API_BASE = "http://localhost:8000/api/v1";
const ORIGINE = "http://localhost:8000";
const CLE_ACCESS = "hoolaare_access";
const CLE_REFRESH = "hoolaare_refresh";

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
