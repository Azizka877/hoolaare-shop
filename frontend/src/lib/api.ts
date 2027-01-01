"use client";


import { API_BASE, CLE_ACCESS, CLE_REFRESH, ORIGINE } from "@/config";
import type {
  AbonnementItem,
  AvisItem,
  Boutique,
  BoutiqueSuivie,
  BoutiquePublique,
  Categorie,
  CibleSignalement,
  CodeRemise,
  Commande,
  CommandeAExpedier,
  Conversation,
  EligibiliteAvis,
  FavoriItem,
  PalierFidelite,
  BoutiqueAdmin,
  DemandeVerificationAdmin,
  StatistiquesAdmin,
  RegleGamification,
  TopVendeursMois,
  VueBadgesBoutique,
  VueBadgesVendeur,
  VueParrainage,
  VuePoints,
  Litige,
  LitigeListe,
  Livraison,
  MessageChat,
  MotifSignalement,
  NotificationItem,
  ApercuCoupon,
  Coupon,
  OffreBarga,
  VarianteProduitGestion,
  ZoneLivraison,
  Paiement,
  Panier,
  PieceLitige,
  Produit,
  ResultatSignalements,
  ResumeFavoris,
  ResultatAvis,
  ResultatBoutiques,
  ResultatProduits,
  Signalement,
  SignalementAdmin,
  NouvelleRegleCommission,
  RegleCommission,
  RevenusPlateforme,
  ArticleCommandeInvite,
  ResultatFinalisation,
  Utilisateur,
  VueEnsembleAdmin,
} from "@/types";


export type {
  AbonnementItem,
  ArticleCommandeInvite,
  ApercuCoupon,
  ResultatFinalisation,
  AvisItem,
  Boutique,
  BoutiqueSuivie,
  Categorie,
  CibleSignalement,
  CodeRemise,
  Coupon,
  Commande,
  CommandeAExpedier,
  Conversation,
  EligibiliteAvis,
  FavoriItem,
  BadgeVendeur,
  BoutiqueAdmin,
  DemandeVerificationAdmin,
  MouvementPoints,
  PalierFidelite,
  StatistiquesAdmin,
  RegleGamification,
  TopVendeursMois,
  VueBadgesBoutique,
  VueBadgesVendeur,
  VueParrainage,
  VuePoints,
  Litige,
  LitigeListe,
  Livraison,
  MessageChat,
  MotifSignalement,
  NotificationItem,
  Paiement,
  Panier,
  PieceLitige,
  Produit,
  ResultatSignalements,
  ResumeFavoris,
  ResultatAvis,
  ResultatProduits,
  Signalement,
  NouvelleRegleCommission,
  RegleCommission,
  RevenusPlateforme,
  SignalementAdmin,
  Utilisateur,
} from "@/types";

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
    // SEC-006 : refresh révoqué (blacklist) ou expiré → reconnexion propre.
    if (reponse.status === 401) {
      effacerTokens();
      return false;
    }
    if (!reponse.ok) return false;
    
    const donnees: { access: string; refresh?: string } = await reponse.json();
    window.localStorage.setItem(CLE_ACCESS, donnees.access);
    if (donnees.refresh) {
      window.localStorage.setItem(CLE_REFRESH, donnees.refresh);
    }
    return true;
  } catch {
    return false;
  }
}

export async function apiFetch(
  chemin: string,
  options: RequestInit = {},
): Promise<Response> {
  const entetes = new Headers(options.headers);
  const access = obtenirAccess();
  if (access) entetes.set("Authorization", "Bearer " + access);
  const corps = options.body;
  if (corps && !(corps instanceof FormData) && !entetes.has("Content-Type")) {
    entetes.set("Content-Type", "application/json");
  }
  let reponse = await fetch(API_BASE + chemin, {
    ...options,
    headers: entetes,
  });
  if (reponse.status === 401 && access && (await rafraichirToken())) {
    const nouveau = obtenirAccess();
    if (nouveau) entetes.set("Authorization", "Bearer " + nouveau);
    reponse = await fetch(API_BASE + chemin, { ...options, headers: entetes });
  }
  return reponse;
}

export async function apiJson<T>(
  chemin: string,
  options: RequestInit = {},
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
  password: string,
): Promise<Utilisateur> {
  const donnees = await apiJson<{ access: string; refresh: string }>(
    "/auth/token/",
    {
      method: "POST",
      body: JSON.stringify({ username: username, password: password }),
    },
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
  identifiant: string,
): Promise<{ detail: string; code_dev?: string }> {
  return apiJson<{ detail: string; code_dev?: string }>("/auth/otp/request/", {
    method: "POST",
    body: JSON.stringify({ identifiant: identifiant }),
  });
}

export async function verifierOtp(
  identifiant: string,
  code: string,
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

// --- Feuille de route 3.3 : achat sans compte avec OTP SMS --------------

/** Étape 1 : numéro + articles → code OTP envoyé par SMS. La réponse
 * ne révèle jamais si le numéro est connu (code_dev seulement en dev). */
export async function demanderCodeAchat(donnees: {
  telephone: string;
  articles: ArticleCommandeInvite[];
}): Promise<{ detail: string; telephone: string; code_dev?: string }> {
  return apiJson<{ detail: string; telephone: string; code_dev?: string }>(
    "/guest/achat/demander-code/",
    { method: "POST", body: JSON.stringify(donnees) },
  );
}

/** Étape 2 : le code vérifié émet la session JWT et la commande —
 * le front range les tokens comme une connexion normale. */
export async function finaliserAchatInvite(donnees: {
  telephone: string;
  code: string;
  articles: ArticleCommandeInvite[];
  adresse: string;
  telephone_contact: string;
  note?: string;
  zone_id?: number | null;
  point_retrait_id?: number | null;
}): Promise<ResultatFinalisation> {
  return apiJson<ResultatFinalisation>("/guest/achat/verifier-code/", {
    method: "POST",
    body: JSON.stringify(donnees),
  });
}

/** Après l'achat : le compte OTP devient un compte complet. */
export async function definirMotDePasse(password: string): Promise<string> {
  const donnees = await apiJson<{ detail: string }>("/guest/mot-de-passe/", {
    method: "POST",
    body: JSON.stringify({ password }),
  });
  return donnees.detail;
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
 
  prixMin?: string;
  prixMax?: string;
  localisation?: string;
  disponible?: boolean;
  verifies?: boolean;
  page?: number;
}

export async function listerProduits(
  filtres: FiltresProduits = {},
): Promise<ResultatProduits> {
  const params = new URLSearchParams();
  if (filtres.recherche) params.set("search", filtres.recherche);
  if (filtres.categorie) params.set("category", filtres.categorie);
  if (filtres.etat) params.set("etat", filtres.etat);
  if (filtres.tri) params.set("ordering", filtres.tri);
  // Lot 20 — filtres avancés : n'envoie JAMAIS les valeurs vides,
  // le filtre par défaut doit rester « tout afficher ».
  if (filtres.prixMin) params.set("prix_min", filtres.prixMin);
  if (filtres.prixMax) params.set("prix_max", filtres.prixMax);
  if (filtres.localisation) params.set("localisation", filtres.localisation);
  if (filtres.disponible) params.set("disponible", "1");
  if (filtres.verifies) params.set("verifies", "1");
  if (filtres.page && filtres.page > 1)
    params.set("page", String(filtres.page));
  const suffixe = params.toString() ? "?" + params.toString() : "";
  return apiJson<ResultatProduits>("/catalog/products/" + suffixe);
}


export async function listerLocalisations(): Promise<string[]> {
  const donnees = await apiJson<{ localisations: string[] }>(
    "/catalog/localisations/",
  );
  return donnees.localisations;
}



export interface FiltresAnnuaire {
  recherche?: string;
  page?: number;
}

/** Annuaire public des boutiques visibles (vérifiées + en attente). */
export async function annuaireBoutiques(
  filtres: FiltresAnnuaire = {},
): Promise<ResultatBoutiques> {
  const params = new URLSearchParams();
  if (filtres.recherche) params.set("search", filtres.recherche);
  if (filtres.page && filtres.page > 1)
    params.set("page", String(filtres.page));
  const suffixe = params.toString() ? "?" + params.toString() : "";
  return apiJson<ResultatBoutiques>("/stores/annuaire/" + suffixe);
}

/** Profil vendeur public par slug ; null si la boutique est inconnue
 * ou fermée (404) — une panne réseau reste une erreur. */
export async function boutiquePublique(
  slug: string,
): Promise<BoutiquePublique | null> {
  try {
    return await apiJson<BoutiquePublique>("/stores/publiques/" + slug + "/");
  } catch (erreur) {
    if (erreur instanceof ErreurApi && erreur.statut === 404) return null;
    throw erreur;
  }
}


export async function produitsBoutique(
  slug: string,
  page = 1,
): Promise<ResultatProduits> {
  const params = new URLSearchParams({ store: slug });
  if (page > 1) params.set("page", String(page));
  return apiJson<ResultatProduits>("/catalog/products/?" + params.toString());
}

// --- Espace vendeur (lot 6) -----------------------------------------------

export interface DonneesBoutique {
  name: string;
  description?: string;
  phone?: string;
  location?: string;
  logo?: File | null;
  banner?: File | null;
}

function formDataBoutique(donnees: DonneesBoutique): FormData {
  const corps = new FormData();
  corps.append("name", donnees.name);
  if (donnees.description) corps.append("description", donnees.description);
  if (donnees.phone) corps.append("phone", donnees.phone);
  if (donnees.location) corps.append("location", donnees.location);
  if (donnees.logo) corps.append("logo", donnees.logo);
  if (donnees.banner) corps.append("banner", donnees.banner);
  return corps;
}

/** La boutique du vendeur connecté ; null s'il n'en a pas encore (404)
 * ou s'il n'est pas connecté (401/403). Une panne réseau reste une erreur. */
export async function maBoutique(): Promise<Boutique | null> {
  try {
    return await apiJson<Boutique>("/stores/mine/");
  } catch (erreur) {
    if (
      erreur instanceof ErreurApi &&
      [401, 403, 404].includes(erreur.statut)
    ) {
      return null;
    }
    throw erreur;
  }
}

/** Création (multipart pour le logo et la bannière, CDC §7). */
export async function creerBoutique(
  donnees: DonneesBoutique,
): Promise<Boutique> {
  return apiJson<Boutique>("/stores/", {
    method: "POST",
    body: formDataBoutique(donnees),
  });
}

/** Modification partielle des informations de sa boutique. */
export async function modifierBoutique(
  donnees: DonneesBoutique,
): Promise<Boutique> {
  return apiJson<Boutique>("/stores/mine/", {
    method: "PATCH",
    body: formDataBoutique(donnees),
  });
}

/** Tous les produits du vendeur (brouillons inclus) — liste brute. */
export async function mesProduits(): Promise<Produit[]> {
  return apiJson<Produit[]>("/catalog/products/mine/");
}

// --- Tableau de bord vendeur (lot 21, CDC §7) -------------------------------

export interface VenteJour {
  date: string;
  total: string;
  commandes: number;
}

export interface TopProduit {
  id: number;
  titre: string;
  statut: string;
  vues: number;
  quantite: number;
  total: string;
}

export interface TableauDeBord {
  kpi: {
    nb_commandes: number;
    chiffre_affaires: string;
    produits_actifs: number;
    taux_annulation: number;
    nb_litiges_ouverts: number;
    note_moyenne: string | null;
    nb_avis: number;
  };
  /** Fonctionnalité n°5 — analytics (CDC §7), agrégats backend (RG-01). */
  analytics: {
    panier_moyen: string;
    taux_litiges: number;
    ventes_14_jours: VenteJour[];
    top_produits: TopProduit[];
    total_vues: number;
  };
  paiements: {
    attente: string;
    protege: string;
    litige: string;
    libere: string;
    rembourse: string;
  };
}


export async function tableauDeBord(): Promise<TableauDeBord> {
  return apiJson<TableauDeBord>("/stores/tableau-bord/");
}

export interface DonneesProduit {
  category: number;
  title: string;
  price: string;
  description?: string;
  mots_cles?: string;
  etat: "neuf" | "occasion";
  stock: number;
  statut: "brouillon" | "publie";
  /** Ventes flash : prix barré (null = pas de promo). */
  prix_promo?: string | null;
  /** Ventes flash : fin de la promo (ISO) — null = sans échéance. */
  fin_promo?: string | null;
}

export async function creerProduit(donnees: DonneesProduit): Promise<Produit> {
  return apiJson<Produit>("/catalog/products/", {
    method: "POST",
    body: JSON.stringify(donnees),
  });
}

/** Publication, remise en brouillon… (PATCH réservé au propriétaire). */
export async function changerStatutProduit(
  id: number,
  statut: "brouillon" | "publie" | "archive",
): Promise<Produit> {
  return apiJson<Produit>("/catalog/products/" + id + "/", {
    method: "PATCH",
    body: JSON.stringify({ statut }),
  });
}

/** Archivage : le backend fait un soft delete (trace conservée, CDC §8). */
export async function archiverProduit(id: number): Promise<void> {
  await apiJson<void>("/catalog/products/" + id + "/", { method: "DELETE" });
}

/** Feuille de route 2.7 — métadonnées de lecture d'une vidéo, captées
 * par le navigateur au moment du choix du fichier et stockées côté
 * backend (liste blanche : le serveur filtre ce qu'il accepte). */
export interface MetadataVideo {
  duree_s?: number;
  largeur?: number;
  hauteur?: number;
}

/** Ajout d'un média (photo ou vidéo) à la fiche produit (CDC §7).
 * `metadata` est optionnel et ne concerne en pratique que les vidéos. */
export async function ajouterMediaProduit(
  produitId: number,
  fichier: File,
  position: number,
  mediaType: "image" | "video" = "image",
  metadata?: MetadataVideo,
): Promise<void> {
  const corps = new FormData();
  corps.append("file", fichier);
  corps.append("media_type", mediaType);
  corps.append("position", String(position));
  if (metadata && Object.keys(metadata).length > 0) {
    corps.append("metadata", JSON.stringify(metadata));
  }
  await apiJson("/catalog/products/" + produitId + "/media/", {
    method: "POST",
    body: corps,
  });
}
// --- Panier et commandes (lot 7, CDC §6) ----------------------------------

/** Le panier du compte connecté ; null si visiteur (aucun appel réseau). */
export async function monPanier(): Promise<Panier | null> {
  if (!obtenirAccess()) return null;
  return apiJson<Panier>("/orders/panier/");
}

/** Ajoute (ou cumule) un produit ; le backend renvoie le panier à jour. */
export async function ajouterAuPanier(
  produitId: number,
  quantite = 1,
  varianteId?: number,
): Promise<Panier> {
  return apiJson<Panier>("/orders/panier/articles/", {
    method: "POST",
    body: JSON.stringify({
      produit_id: produitId,
      quantite: quantite,
      ...(varianteId ? { variante: varianteId } : {}),
    }),
  });
}

/** Change la quantité d'une ligne (renvoie le panier à jour). */
export async function changerQuantitePanier(
  articleId: number,
  quantite: number,
): Promise<Panier> {
  return apiJson<Panier>("/orders/panier/articles/" + articleId + "/", {
    method: "PATCH",
    body: JSON.stringify({ quantite: quantite }),
  });
}

/** Retire une ligne du panier (renvoie le panier à jour). */
export async function retirerArticlePanier(articleId: number): Promise<Panier> {
  return apiJson<Panier>("/orders/panier/articles/" + articleId + "/", {
    method: "DELETE",
  });
}

export interface DonneesCommande {
  adresse: string;
  telephone: string;
  note?: string;
  /** Coupons : intention seulement — le backend revalide tout (RG-01). */
  code_coupon?: string;
  /** Transporteurs (3.5) : zone ou relais choisi — le backend
   * revalide et calcule les frais serveur (RG-01). */
  zone_id?: number;
  point_retrait_id?: number;
}

/** RG-01 : le contenu de la commande vient du panier côté backend —
 * le front n'envoie que la livraison souhaitée (adresse, téléphone). */
export async function passerCommande(
  donnees: DonneesCommande,
): Promise<Commande> {
  return apiJson<Commande>("/orders/commandes/", {
    method: "POST",
    body: JSON.stringify(donnees),
  });
}

/** Mes commandes, la plus récente d'abord. */
export async function mesCommandes(): Promise<Commande[]> {
  return apiJson<Commande[]>("/orders/commandes/");
}

// --- Paiement protégé (lot 8, CDC §6 + RG-02) ------------------------------

export type CanalPaiement = "wave" | "orange_money" | "auto";

/** Une commande du compte connecté, par référence (page /paiement/<ref>). */
export async function commandeParReference(
  reference: string,
): Promise<Commande> {
  return apiJson<Commande>(
    "/orders/commandes/reference/" + encodeURIComponent(reference) + "/",
  );
}

/** Niveau 2.6 — télécharge la facture PDF d'une commande payée et
 * déclenche l'enregistrement dans le navigateur. On passe par apiFetch
 * (JWT + refresh automatique) : une facture est un binaire, pas du
 * JSON, et le lien direct sans en-tête Authorization serait refusé. */
export async function telechargerFacture(reference: string): Promise<void> {
  const reponse = await apiFetch(
    "/orders/commandes/reference/" +
      encodeURIComponent(reference) +
      "/facture/",
  );
  if (!reponse.ok) {
    let detail = "Erreur " + reponse.status;
    try {
      const corps = await reponse.json();
      if (typeof corps.detail === "string") detail = corps.detail;
    } catch {
      // corps non JSON — on garde le message générique
    }
    throw new ErreurApi(reponse.status, detail);
  }
  const blob = await reponse.blob();
  const url = URL.createObjectURL(blob);
  const lien = document.createElement("a");
  lien.href = url;
  lien.download = "facture-" + reference + ".pdf";
  document.body.appendChild(lien);
  lien.click();
  lien.remove();
  // Le navigateur a copié le blob : on libère la mémoire après coup.
  window.setTimeout(() => URL.revokeObjectURL(url), 1_000);
}

/** Crée (ou reprend) le paiement d'une commande ; montant relu côté backend.
 * En mode simulation l'URL est interne, sinon c'est la page PayDunya. */
export async function initierPaiement(
  commandeId: number,
  canal: CanalPaiement,
): Promise<Paiement> {
  return apiJson<Paiement>("/payments/initier/", {
    method: "POST",
    body: JSON.stringify({ commande: commandeId, canal: canal }),
  });
}

/** Statut d'UN paiement — le backend re-lit le prestataire serveur-à-
 * serveur avant de répondre (RG-02 : jamais le seul retour navigateur). */
export async function statutPaiement(paiementId: number): Promise<Paiement> {
  return apiJson<Paiement>("/payments/" + paiementId + "/");
}

/** Sandbox local uniquement (mode simulation) : confirme ou fait échouer
 * un paiement sans prestataire réel — verrouillé côté backend. */
export async function simulerPaiement(
  paiementId: number,
  resultat: "succes" | "echec",
): Promise<Paiement> {
  return apiJson<Paiement>("/payments/" + paiementId + "/simulation/", {
    method: "POST",
    body: JSON.stringify({ resultat: resultat }),
  });
}

// --- Livraison protégée (lot 9, CDC §8 + RG-07/08) -------------------------

/** La livraison d'une commande par sa référence (acheteur OU vendeur).
 * 400 si la commande n'est pas encore expédiée — null si 404 (étranger). */
export async function livraisonCommande(reference: string): Promise<Livraison> {
  return apiJson<Livraison>(
    "/shipments/commande/" + encodeURIComponent(reference) + "/",
  );
}

/** Les livraisons portées par le vendeur connecté (espace vendeur). */
export async function mesLivraisons(): Promise<Livraison[]> {
  return apiJson<Livraison[]>("/shipments/vendeur/");
}

/** VENDEUR : commandes payées de ses boutiques, pas encore expédiées —
 * avec l'adresse de remise (exposée au seul vendeur concerné). */
export async function commandesAExpedier(): Promise<CommandeAExpedier[]> {
  return apiJson<CommandeAExpedier[]>("/shipments/a-expedier/");
}

/** VENDEUR : prend en charge une commande payée (naît la livraison +
 * le premier code de remise, visible par l'ACHETEUR seul). Idempotent. */
export async function expedierLivraison(reference: string): Promise<Livraison> {
  return apiJson<Livraison>(
    "/shipments/commande/" + encodeURIComponent(reference) + "/expedier/",
    { method: "POST" },
  );
}

export type EtapeLivraison =
  | "en_transit"
  | "arrivee"
  | "presentee"
  | "echec"
  | "refusee"
  | "retour_expediteur";

/** VENDEUR : fait avancer la livraison le long de la chaîne CDC §11.
 * « Livrée » n'est PAS possible ici : elle exige le code de remise. */
export async function transitionLivraison(
  reference: string,
  statut: EtapeLivraison,
): Promise<Livraison> {
  return apiJson<Livraison>(
    "/shipments/commande/" + encodeURIComponent(reference) + "/transition/",
    { method: "POST", body: JSON.stringify({ statut: statut }) },
  );
}

/** VENDEUR : vérifie le code de remise communiqué par l'acheteur —
 * seule route qui peut marquer le colis « livré » (RG-07). */
export async function verifierCodeRemise(
  reference: string,
  code: string,
): Promise<Livraison> {
  return apiJson<Livraison>(
    "/shipments/commande/" + encodeURIComponent(reference) + "/otp/verifier/",
    { method: "POST", body: JSON.stringify({ code: code }) },
  );
}

/** ACHETEUR : (re)génère son code de remise — renvoyé UNE fois, comme un
 * SMS ; l'ancien code est invalidé et le verrou anti brute force levé. */
export async function regenererCodeRemise(
  reference: string,
): Promise<CodeRemise> {
  return apiJson<CodeRemise>(
    "/shipments/commande/" + encodeURIComponent(reference) + "/otp/regenerer/",
    { method: "POST" },
  );
}

/** ACHETEUR : confirme la conformité pendant la fenêtre d'inspection →
 * le reversement des fonds est demandé immédiatement (CDC §5.1). */
export async function confirmerInspection(
  reference: string,
): Promise<Livraison> {
  return apiJson<Livraison>(
    "/shipments/commande/" +
      encodeURIComponent(reference) +
      "/inspection/confirmer/",
    { method: "POST" },
  );
}

// --- Litiges protégés (lot 10, CDC §9 + RG-05/06/10) -------------------------

/** Le détail du litige d'une commande — acheteur et vendeur lisent le
 * même dossier (transparence CDC §3 « Neutralité »). */
export async function litigeCommande(reference: string): Promise<Litige> {
  return apiJson<Litige>(
    "/disputes/commande/" + encodeURIComponent(reference) + "/",
  );
}

/** ACHETEUR : ses litiges (admin : centre de résolution complet). */
export async function mesLitiges(): Promise<LitigeListe[]> {
  return apiJson<LitigeListe[]>("/disputes/mes-litiges/");
}

/** VENDEUR : les litiges des commandes de ses boutiques. */
export async function litigesVendeur(): Promise<LitigeListe[]> {
  return apiJson<LitigeListe[]>("/disputes/vendeur/");
}


export async function ouvrirLitige(
  reference: string,
  motif: string,
  description: string,
): Promise<Litige> {
  return apiJson<Litige>(
    "/disputes/commande/" + encodeURIComponent(reference) + "/ouvrir/",
    { method: "POST", body: JSON.stringify({ motif, description }) },
  );
}

/** ACHETEUR ou VENDEUR : dépose une preuve (multipart). Le front envoie
 * le fichier brut : extension, taille, signature binaire sont vérifiées
 * par le backend — un fichier renommé ne passe pas. */
export async function ajouterPieceLitige(
  reference: string,
  fichier: File,
  legende: string,
): Promise<PieceLitige> {
  const corps = new FormData();
  corps.append("fichier", fichier);
  corps.append("legende", legende);
  return apiJson<PieceLitige>(
    "/disputes/commande/" + encodeURIComponent(reference) + "/pieces/",
    { method: "POST", body: corps },
  );
}

/** VENDEUR : répond au litige (texte) → passe en examen. */
export async function repondreLitige(
  reference: string,
  texte: string,
): Promise<Litige> {
  return apiJson<Litige>(
    "/disputes/commande/" + encodeURIComponent(reference) + "/repondre/",
    { method: "POST", body: JSON.stringify({ texte }) },
  );
}

/** VENDEUR : confirme la réception du colis retourné → remboursement
 * confirmé puis litige clos (idempotent côté backend, RG-06). */
export async function confirmerRetourRecu(reference: string): Promise<Litige> {
  return apiJson<Litige>(
    "/disputes/commande/" + encodeURIComponent(reference) + "/retour-recu/",
    { method: "POST" },
  );
}

// --- Console d'administration (lot 15, CDC §9 + RG-10) -----------------------

/** Tableau de bord global (RG-10) : compteurs calculés côté backend. */
export async function vueEnsembleAdmin(): Promise<VueEnsembleAdmin> {
  return apiJson<VueEnsembleAdmin>("/admin/overview/");
}

/** ADMIN : centre de résolution — tous les litiges (RG-10). */
export async function litigesAdmin(): Promise<LitigeListe[]> {
  return apiJson<LitigeListe[]>("/disputes/admin/");
}

// --- Commissions de la plateforme (feuille de route 4.1, RG-10) --------------

/** ADMIN : toutes les règles de commission (actives et désactivées). */
export async function reglesCommission(): Promise<RegleCommission[]> {
  return apiJson<RegleCommission[]>("/admin/commissions/");
}

/** ADMIN : crée une règle de commission (pourcentage et/ou montant fixe). */
export async function creerRegleCommission(
  donnees: NouvelleRegleCommission,
): Promise<RegleCommission> {
  return apiJson<RegleCommission>("/admin/commissions/", {
    method: "POST",
    body: JSON.stringify(donnees),
  });
}

/** ADMIN : active ou désactive une règle (idempotent). Les reversements
 * déjà écrits gardent leurs montants figés — seuls les futurs changent. */
export async function basculerRegleCommission(
  id: number,
  is_active: boolean,
): Promise<{ id: number; is_active: boolean }> {
  return apiJson<{ id: number; is_active: boolean }>(
    "/admin/commissions/" + id + "/etat/",
    {
      method: "POST",
      body: JSON.stringify({ is_active }),
    },
  );
}

/** ADMIN : revenus de la plateforme (reversements confirmés) — GMV,
 * brut produits, commissions plateforme et net vendeurs, en FCFA. */
export async function revenusPlateforme(): Promise<RevenusPlateforme> {
  return apiJson<RevenusPlateforme>("/admin/commissions/revenus/");
}

// --- Gamification (feuille de route 3.7) -------------------------------------

/** ADMIN : le réglage global du programme de fidélité (défauts auto). */
export async function regleGamification(): Promise<RegleGamification> {
  return apiJson<RegleGamification>("/admin/gamification/regle/");
}

/** ADMIN : met à jour le réglage global (champs fournis seulement). */
export async function majRegleGamification(
  donnees: Partial<RegleGamification>,
): Promise<RegleGamification> {
  return apiJson<RegleGamification>("/admin/gamification/regle/", {
    method: "POST",
    body: JSON.stringify(donnees),
  });
}

/** ADMIN : tous les paliers de fidélité (dont désactivés). */
export async function paliersFidelite(): Promise<PalierFidelite[]> {
  return apiJson<PalierFidelite[]>("/admin/gamification/paliers/");
}

/** ADMIN : crée un palier — le N-ième achat terminé débloque un bonus. */
export async function creerPalierFidelite(donnees: {
  nb_achats: number;
  points_bonus: number;
}): Promise<PalierFidelite> {
  return apiJson<PalierFidelite>("/admin/gamification/paliers/", {
    method: "POST",
    body: JSON.stringify(donnees),
  });
}

/** ADMIN : active ou désactive un palier (idempotent) — les bonus déjà
 * gagnés restent dans le ledger (RG-03). */
export async function basculerPalierFidelite(
  id: number,
  is_active: boolean,
): Promise<{ id: number; is_active: boolean }> {
  return apiJson<{ id: number; is_active: boolean }>(
    "/admin/gamification/paliers/" + id + "/etat/",
    { method: "POST", body: JSON.stringify({ is_active }) },
  );
}

/** ADMIN : classement « Top vendeur du mois » (mois civil précédent). */
export async function topVendeursMois(): Promise<TopVendeursMois> {
  return apiJson<TopVendeursMois>("/admin/gamification/top-vendeurs/");
}

// --- Console enrichie (feuille de route 4.2, RG-10) --------------------------

/** ADMIN : statistiques globales — GMV, séries 30 jours, actifs,
 * panier moyen, taux de litiges. Tout est calculé côté backend. */
export async function statistiquesAdmin(): Promise<StatistiquesAdmin> {
  return apiJson<StatistiquesAdmin>("/admin/statistiques/");
}

/** ADMIN : suivi des boutiques (vendeur, statut, produits publiés). */
export async function boutiquesAdmin(
  statut?: string,
): Promise<BoutiqueAdmin[]> {
  const suffixe = statut ? "?statut=" + encodeURIComponent(statut) : "";
  return apiJson<BoutiqueAdmin[]>("/admin/boutiques/" + suffixe);
}

/** ADMIN : suspend (masque du catalogue) ou réactive une boutique —
 * idempotent côté backend (RG-06), le vendeur est notifié. */
export async function statutBoutiqueAdmin(
  id: number,
  action: "suspendre" | "reactiver",
): Promise<{ detail: string; id: number; statut: string }> {
  return apiJson<{ detail: string; id: number; statut: string }>(
    "/admin/boutiques/" + id + "/statut/",
    { method: "POST", body: JSON.stringify({ action }) },
  );
}

/** ADMIN : file de vérification vendeurs (apps.accounts — point
 * d'entrée existant, branché ici sans duplication). */
export async function demandesVerificationAdmin(): Promise<
  DemandeVerificationAdmin[]
> {
  const reponse = await apiJson<{ demandes: DemandeVerificationAdmin[] }>(
    "/auth/admin/demandes-verification/",
  );
  return reponse.demandes;
}

/** ADMIN : décision sur une demande — valider_identite (niveau 2),
 * valider_boutique (niveau 3 + boutique vérifiée) ou rejeter (motif). */
export async function deciderVerificationAdmin(donnees: {
  vendeurId: number;
  action: "valider_identite" | "valider_boutique" | "rejeter";
  motif?: string;
}): Promise<{ detail: string }> {
  return apiJson<{ detail: string }>(
    "/auth/admin/demandes-verification/",
    {
      method: "POST",
      body: JSON.stringify({
        vendeur_id: donnees.vendeurId,
        action: donnees.action,
        motif: donnees.motif ?? "",
      }),
    },
  );
}

/** ACHETEUR : solde, valeur et historique des points de fidélité. */
export async function mesPoints(): Promise<VuePoints> {
  return apiJson<VuePoints>("/gamification/points/");
}

/** ACHETEUR : mon code ami, mon parrain et mes filleuls. */
export async function monParrainage(): Promise<VueParrainage> {
  return apiJson<VueParrainage>("/gamification/parrainage/");
}

/** ACHETEUR : lie son compte au code ami d'un ami (une seule fois). */
export async function lierParrainage(
  code_ami: string,
): Promise<{ parrain: string; statut: string }> {
  return apiJson<{ parrain: string; statut: string }>(
    "/gamification/parrainage/lier/",
    { method: "POST", body: JSON.stringify({ code_ami }) },
  );
}

/** VENDEUR : badges du vendeur connecté (progression complète). */
export async function mesBadgesVendeur(): Promise<VueBadgesVendeur> {
  return apiJson<VueBadgesVendeur>("/gamification/badges/");
}

/** PUBLIC : badges mérités d'une boutique (vitrine, 404 → null). */
export async function badgesBoutique(
  slug: string,
): Promise<VueBadgesBoutique | null> {
  try {
    return await apiJson<VueBadgesBoutique>(
      "/gamification/boutiques/" + encodeURIComponent(slug) + "/badges/",
    );
  } catch (erreur) {
    if (
      erreur instanceof ErreurApi &&
      (erreur.statut === 404 || erreur.statut === 401)
    ) {
      return null;
    }
    throw erreur;
  }
}

/** ADMIN : passe le litige en examen (idempotent côté backend, RG-06). */
export async function examenLitige(reference: string): Promise<Litige> {
  return apiJson<Litige>(
    "/disputes/commande/" + encodeURIComponent(reference) + "/examen/",
    { method: "POST" },
  );
}

/** ADMIN : tranche le litige — issue fermée + décision MOTIVÉE (RG-10).
 * L'effet financier (remboursement ou reversement) est exécuté et
 * journalisé côté backend de façon idempotente (RG-06). */
export async function trancherLitige(
  reference: string,
  issue: string,
  decision: string,
): Promise<Litige> {
  return apiJson<Litige>(
    "/disputes/commande/" + encodeURIComponent(reference) + "/trancher/",
    {
      method: "POST",
      body: JSON.stringify({ issue, decision }),
    },
  );
}


export async function listerMessages(
  produitId: number,
  avecId?: number,
): Promise<MessageChat[]> {
  const params = new URLSearchParams({ produit: String(produitId) });
  if (avecId) params.set("avec", String(avecId));
  return apiJson<MessageChat[]>("/chat/messages/?" + params.toString());
}


export async function envoyerMessage(
  produitId: number,
  content: string,
): Promise<MessageChat> {
  return apiJson<MessageChat>("/chat/messages/", {
    method: "POST",
    body: JSON.stringify({ produit: produitId, content: content }),
  });
}

/** Envoie un message VOCAL (multipart). Extension, taille et signature
 * binaire sont validées par le backend — un fichier renommé ne passe pas. */
export async function envoyerVocal(
  produitId: number,
  fichier: File,
  duree: number,
): Promise<MessageChat> {
  const corps = new FormData();
  corps.append("produit", String(produitId));
  corps.append("fichier_audio", fichier);
  corps.append("duree", String(Math.round(duree)));
  return apiJson<MessageChat>("/chat/messages/", {
    method: "POST",
    body: corps,
  });
}

/** Corrige son propre message texte (C-5) — les vocaux ne se modifient pas. */
export async function modifierMessage(
  id: number,
  content: string,
): Promise<MessageChat> {
  return apiJson<MessageChat>("/chat/messages/" + id + "/", {
    method: "PATCH",
    body: JSON.stringify({ content: content }),
  });
}

/** Supprime son propre message (texte ou vocal, C-5). */
export async function supprimerMessage(id: number): Promise<void> {
  await apiJson<void>("/chat/messages/" + id + "/", { method: "DELETE" });
}

/** Toutes les conversations du compte connecté (acheteur comme vendeur). */
export async function mesConversations(): Promise<Conversation[]> {
  return apiJson<Conversation[]>("/chat/conversations/");
}

// --- Notifications du compte (lot 13) ---------------------------------------

/** Les 50 dernières notifications du compte connecté (cloche). */
export async function listerNotifications(): Promise<NotificationItem[]> {
  const data = await apiJson<
    NotificationItem[] | { results?: NotificationItem[] }
  >("/notifications/");
  return Array.isArray(data) ? data : (data.results ?? []);
}

/** Marque une notification lue (PATCH {"lu": true}). */
export async function marquerNotificationLue(
  id: number,
): Promise<NotificationItem> {
  return apiJson<NotificationItem>("/notifications/" + id + "/", {
    method: "PATCH",
    body: JSON.stringify({ lu: true }),
  });
}

/** Tout marquer lu — renvoie le nombre de notifications passées à « lu ». */
export async function toutMarquerLu(): Promise<{ marquees: number }> {
  return apiJson<{ marquees: number }>("/notifications/tout_marquer_lu/", {
    method: "POST",
  });
}

// --- Lot 19 — avis vérifiés (RG-09) -------------------------------------

/** Liste publique et paginée des avis d'un produit (RG-01). */
export async function listerAvis(
  produitId: number,
  page = 1,
): Promise<ResultatAvis> {
  return apiJson<ResultatAvis>(
    "/catalog/products/" + produitId + "/avis/?page=" + page,
  );
}

/** RG-09 : cet utilisateur peut-il évaluer ce produit, et avec quelle
 * commande ? (endpoint authentifié ; ne sonde que si connecté). */
export async function eligibiliteAvis(
  produitId: number,
): Promise<EligibiliteAvis> {
  return apiJson<EligibiliteAvis>(
    "/catalog/products/" + produitId + "/avis/eligibilite/",
  );
}

/** Publie un avis vérifié — le backend refuse toute commande non
 * réalisée (RG-09) avec une ErreurApi 400 explicite. */
export async function publierAvis(
  produitId: number,
  corps: { reference: string; note: number; commentaire?: string },
): Promise<AvisItem> {
  return apiJson<AvisItem>("/catalog/products/" + produitId + "/avis/", {
    method: "POST",
    body: JSON.stringify(corps),
  });
}

// --- Lot 34 : vérification plateforme (numéro + vendeur) ---------------------

export interface NiveauVerification {
  verifie: boolean;
  libelle: string;
  explication: string;
}

export interface StatutVerification {
  role: string;
  telephone: NiveauVerification;
  identite: NiveauVerification;
  boutique_controlee: NiveauVerification;
  vendeur_verifie: boolean;
  statut_demande: string;
  motif_rejet: string;
  id_type: string;
  a_document: boolean;
  boutique_statut: string | null;
  boutique_nom: string;
}

// Code OTP pour SON propre numéro (endpoint authentifié — Lot 34).
export async function envoyerCodeTelephone(): Promise<{
  detail: string;
  code_dev?: string;
}> {
  return apiJson<{ detail: string; code_dev?: string }>(
    "/auth/verifier-telephone/envoyer/",
    { method: "POST" },
  );
}

export async function verifierCodeTelephone(code: string): Promise<string> {
  const donnees = await apiJson<{ detail: string }>(
    "/auth/verifier-telephone/verifier/",
    { method: "POST", body: JSON.stringify({ code: code }) },
  );
  return donnees.detail;
}

export async function statutVerification(): Promise<StatutVerification> {
  return apiJson<StatutVerification>("/auth/statut-verification/");
}

// Dépôt de la demande de vérification vendeur (multipart : pièce justificative).
export async function demanderVerificationVendeur(
  idType: string,
  fichier: File,
): Promise<StatutVerification> {
  const formulaire = new FormData();
  formulaire.append("id_type", idType);
  formulaire.append("id_document", fichier);
  return apiJson<StatutVerification>("/auth/vendeur/verification/", {
    method: "POST",
    body: formulaire,
  });
}


// --- Favoris et abonnements boutique (lot 40) ------------------------------
// --- Favoris et abonnements boutique (lot 40) ------------------------------

/** La wishlist du compte connecté (produits complets, gabarit catalogue). */
export async function listerFavoris(): Promise<FavoriItem[]> {
  return apiJson<FavoriItem[]>("/favorites/products/");
}

/** Bascule un produit en favori : ajoute s'il est absent, retire sinon.
 * La valeur de retour est l'ÉTAT FINAL (true = maintenant favori). */
export async function basculerFavori(
  produitId: number,
): Promise<{ favori: boolean }> {
  const donnees = await apiJson<{ favori: boolean; produit: number }>(
    "/favorites/products/",
    { method: "POST", body: JSON.stringify({ produit: produitId }) },
  );
  return { favori: donnees.favori };
}

/** Les boutiques suivies (gabarit public, sans téléphone du vendeur). */
export async function listerAbonnements(): Promise<AbonnementItem[]> {
  return apiJson<AbonnementItem[]>("/favorites/stores/");
}

/** Les deux listes d'identifiants (cœurs + boutons « S'abonner »). */
export async function resumeFavoris(): Promise<ResumeFavoris> {
  return apiJson<ResumeFavoris>("/favorites/resume/");
}

/** Mes produits favoris, les plus récents d'abord (null si visiteur). */
export async function mesFavoris(): Promise<FavoriItem[]> {
  return apiJson<FavoriItem[]>("/favorites/products/");
}

/** Le produit est-il dans mes favoris ? (peinture du cœur de fiche). */
export async function statutFavori(
  produitId: number,
): Promise<{ favori: boolean }> {
  const resume = await apiJson<ResumeFavoris>("/favorites/resume/");
  return { favori: resume.produits.includes(produitId) };
}

/** Mes boutiques suivies (null si visiteur). */
export async function mesBoutiquesSuivies(): Promise<BoutiqueSuivie[]> {
  return apiJson<BoutiqueSuivie[]>("/favorites/stores/");
}

/** Suivre / ne plus suivre une boutique (bascule idempotente). */
export async function basculerAbonnement(
  boutiqueId: number,
): Promise<{ suivie: boolean }> {
  const donnees = await apiJson<{ abonne: boolean; boutique: number }>(
    "/favorites/stores/",
    { method: "POST", body: JSON.stringify({ boutique: boutiqueId }) },
  );
  return { suivie: donnees.abonne };
}

// --- Signalements (fonctionnalité n°2) --------------------------------------

/** Dépose un signalement (S-1/S-2 vérifiés côté backend → 400 lisible). */
export async function creerSignalement(
  cible: CibleSignalement,
  cibleId: number,
  motif: MotifSignalement,
  details = "",
): Promise<Signalement> {
  return apiJson<Signalement>("/reports/", {
    method: "POST",
    body: JSON.stringify({ cible, cible_id: cibleId, motif, details }),
  });
}

/** Mon historique de signalements (S-5 : page « mes »). */
export async function mesSignalements(
  page = 1,
): Promise<ResultatSignalements> {
  return apiJson<ResultatSignalements>(
    "/reports/mes/?page=" + page,
  );
}

/** File de modération (RG-10, admin) — filtres optionnels. */
export async function fileSignalements(
  filtres: { statut?: string; cible?: string; motif?: string; page?: number } = {},
): Promise<ResultatSignalements> {
  const parametres = new URLSearchParams();
  if (filtres.statut) parametres.set("statut", filtres.statut);
  if (filtres.cible) parametres.set("cible", filtres.cible);
  if (filtres.motif) parametres.set("motif", filtres.motif);
  parametres.set("page", String(filtres.page ?? 1));
  return apiJson<ResultatSignalements>("/reports/file/?" + parametres);
}

/** Trancher un signalement (RG-10 : action + décision MOTIVÉE). */
export async function trancherSignalement(
  id: number,
  action: "traiter" | "rejeter",
  decisionMotif: string,
): Promise<SignalementAdmin> {
  return apiJson<SignalementAdmin>(`/reports/${id}/decision/`, {
    method: "POST",
    body: JSON.stringify({ action, decision_motif: decisionMotif }),
  });
}
// --- Coupons & ventes flash (feuille de route Niveau 2) ----------------------

/** Aperçu de la remise d'un code sur MON panier actuel (RG-01 : la
 * commande revalide tout — ceci n'est qu'un affichage). */
export async function verifierCoupon(code: string): Promise<ApercuCoupon> {
  return apiJson<ApercuCoupon>("/coupons/verifier/", {
    method: "POST",
    body: JSON.stringify({ code }),
  });
}

/** Mes codes promo boutique (vendeur émetteur). */
export async function mesCoupons(): Promise<Coupon[]> {
  return apiJson<Coupon[]>("/coupons/");
}

/** Crée un code pour MA boutique (le backend impose la boutique,
 * jamais confiance au client). */
export async function creerCoupon(donnees: {
  code: string;
  remise_percent: number;
  plafond_fcfa?: string | null;
  expire_le: string;
  limite_globale?: number | null;
  limite_par_utilisateur?: number;
}): Promise<Coupon> {
  return apiJson<Coupon>("/coupons/", {
    method: "POST",
    body: JSON.stringify(donnees),
  });
}

/** Stoppe un code (idempotent — réservé à l'émetteur ou à un admin). */
export async function desactiverCoupon(id: number): Promise<Coupon> {
  return apiJson<Coupon>(`/coupons/${id}/desactiver/`, { method: "POST" });
}

// --- Variantes produit (feuille de route Niveau 2) ----------------------------

/** Les déclinaisons de MA fiche — toutes, même inactives (gestion). */
export async function listerVariantes(produitId: number): Promise<VarianteProduitGestion[]> {
  return apiJson<VarianteProduitGestion[]>(
    `/catalog/products/${produitId}/variantes/`,
  );
}

/** Crée une déclinaison (nom + stock ; prix et attributs optionnels). */
export async function creerVariante(
  produitId: number,
  donnees: { nom: string; stock: number; prix?: string | null; attributs?: Record<string, string> },
): Promise<VarianteProduitGestion> {
  return apiJson<VarianteProduitGestion>(`/catalog/products/${produitId}/variantes/`, {
    method: "POST",
    body: JSON.stringify(donnees),
  });
}

/** Modifie une déclinaison (stock, prix, nom, active). */
export async function modifierVariante(
  varianteId: number,
  donnees: Partial<{ nom: string; stock: number; prix: string | null; is_active: boolean }>,
): Promise<VarianteProduitGestion> {
  return apiJson<VarianteProduitGestion>(`/catalog/variantes/${varianteId}/`, {
    method: "PATCH",
    body: JSON.stringify(donnees),
  });
}

/** Désactive une déclinaison (R-4 : jamais de suppression dure). */
export async function desactiverVariante(varianteId: number): Promise<void> {
  await apiJson<void>(`/catalog/variantes/${varianteId}/`, { method: "DELETE" });
}

// --- Barga : négociation de prix (Niveau 3.1) ---------------------------------

export async function faireOffre(
  produitId: number,
  montant: string,
  varianteId?: number,
): Promise<OffreBarga> {
  return apiJson<OffreBarga>("/barga/", {
    method: "POST",
    body: JSON.stringify({
      produit: produitId,
      montant,
      ...(varianteId ? { variante: varianteId } : {}),
    }),
  });
}

export async function mesOffres(): Promise<OffreBarga[]> {
  return apiJson<OffreBarga[]>("/barga/");
}

export async function offresRecues(): Promise<OffreBarga[]> {
  return apiJson<OffreBarga[]>("/barga/recues/");
}

export async function repondreOffre(
  offreId: number,
  action: "accepter" | "refuser" | "contre_offre",
  montant?: string,
): Promise<OffreBarga> {
  return apiJson<OffreBarga>(`/barga/${offreId}/repondre/`, {
    method: "POST",
    body: JSON.stringify({ action, ...(montant ? { montant } : {}) }),
  });
}

// --- Transporteurs : zones tarifaires + relais (Niveau 3.5) -------------------

export async function listerZones(): Promise<ZoneLivraison[]> {
  return apiJson<ZoneLivraison[]>("/orders/zones/");
}
