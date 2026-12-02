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

// --- Panier et commande (lot 7, CDC §6 : panier + commande récapitulée) ----

/** Ligne du panier : titre, prix et image sont LUS du produit par le
 * backend — le front n'invente jamais un prix ni une photo. */
export interface ArticlePanier {
  id: number;
  produit_id: number;
  titre: string;
  prix_unitaire: number;
  quantite: number;
  sous_total: number;
  stock_disponible: number;
  boutique: string;
  boutique_slug: string;
  image: string | null;
}

export interface Panier {
  id: number;
  articles: ArticlePanier[];
  total: number;
  nb_articles: number;
  detail?: string;
}

/** Ligne de commande : INSTANTANÉ RG-01 — ce qui a été vendu au moment
 * de l'achat, même si la fiche produit a changé depuis (RG-03). */
export interface LigneCommande {
  id: number;
  titre: string;
  description: string;
  prix_unitaire: number;
  quantite: number;
  sous_total: number;
}

export interface Commande {
  id: number;
  reference: string;
  statut: string;
  statut_affiche: string;
  adresse: string;
  telephone: string;
  note: string;
  total: number;
  created_at: string;
  lignes: LigneCommande[];
}

// Valeurs littérales utilisées par les filtres et les badges.
export type RoleUtilisateur = "acheteur" | "vendeur" | "admin";
export type EtatProduit = "neuf" | "occasion";

// Tri transmis au paramètre `ordering` de DRF (OrderingFilter).
export type TriProduits = "" | "price" | "-price";
