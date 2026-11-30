// Types partagés du domaine Hoolaare Shop.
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
