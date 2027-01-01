// Types partagés du domaine Hoolaare Shop.
// Miroir exact des sérialiseurs DRF (backend/apps/*/serializers.py) —
// à mettre à jour en même temps que le backend.

export interface Utilisateur {
  first_name: string;
  last_name: string;
  id: number;
  username: string;
  email: string;
  phone: string;
  role: string;
  is_phone_verified: boolean;
  date_joined: string;
  /** Feuille de route 3.3 : false = compte créé par achat sans compte
   * (OTP) — le front propose de définir un mot de passe après l'achat. */
  a_mot_de_passe?: boolean;
}

export interface MediaProduit {
  id: number;
  file: string;
  media_type: string;
  position: number;
  /** Feuille de route 2.7 : durée/résolution d'une vidéo, posées par le
   * backend au moment du stockage — absentes des anciennes fiches. */
  metadata?: {
    duree_s?: number;
    largeur?: number;
    hauteur?: number;
    taille_octets?: number;
  } | null;
}

export interface Produit {
  id: number;
  title: string;
  slug: string;
  price: string;
  /** Ventes flash : prix barré actif (null = pas de promo). */
  prix_promo?: string | null;
  /** Ventes flash : fin de la promo (null = sans échéance). */
  fin_promo?: string | null;
  etat: string;
  stock: number;
  is_available: boolean;
  statut: string;
  boutique: string;
  categorie: string;
  created_at: string;
  description?: string;
  medias?: MediaProduit[];
  note_moyenne?: number | null;
  nb_avis?: number;
  /** Fonctionnalité n°4 : compteur de vues de la fiche (preuve sociale). */
  nb_vues?: number;
  /** Variantes (Niveau 2) : déclinaisons actives de la fiche. */
  variantes?: VarianteProduit[];
}

/** Lot 19 — avis vérifié d'un produit (RG-09 : adossé à une
 * commande réalisée ; achat_verifie est toujours true). */
export interface AvisItem {
  id: number;
  note: number;
  commentaire: string;
  acheteur: string;
  achat_verifie: boolean;
  created_at: string;
}

/** Lot 19 — éligibilité RG-09 : les commandes proposables au
 * formulaire (réalisées, contenant le produit, non évaluées). */
export interface EligibiliteAvis {
  peut_laisser: boolean;
  commandes: { reference: string; libelle: string }[];
}

/** Lot 19 — réponse paginée de la liste d'avis (RG-01). */
export interface ResultatAvis {
  count: number;
  next: string | null;
  previous: string | null;
  results: AvisItem[];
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


/** Une déclinaison de produit (taille, couleur…). */
export interface VarianteProduit {
  id: number;
  nom: string;
  attributs: Record<string, string>;
  prix: string | null;
  stock: number;
  is_active: boolean;
}

export interface ArticlePanier {
  id: number;
  produit_id: number;
  titre: string;
  variante_id: number | null;
  variante_nom: string;
  prix_unitaire: number;
  /** Ventes flash : le prix normal, affiché barré (null si pas de promo). */
  prix_barre: number | null;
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

// --- Feuille de route 3.3 : achat sans compte avec OTP SMS -------------

/** Une ligne envoyée au backend : identifiants + quantité SEULEMENT —
 * le prix et le stock sont relus du produit au moment T (RG-01). */
export interface ArticleCommandeInvite {
  produit_id: number;
  variante_id?: number | null;
  quantite: number;
}

export interface ResultatFinalisation {
  access: string;
  refresh: string;
  utilisateur: Utilisateur;
  a_mot_de_passe: boolean;
  commande: Commande;
}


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
  /** Coupons : trace lisible de la remise appliquée (Niveau 2). */
  coupon_code?: string | null;
  remise?: number | string;
  created_at: string;
  lignes: LigneCommande[];

  paiement_actif?: PaiementActif | null;
}


export interface Paiement {
  id: number;
  reference: string;
  commande: number;
  commande_reference: string;
  montant: number;
  devise: string;
  canal: string;
  canal_affiche: string;
  prestataire: string;
  mode: string;
  statut: string;
  statut_affiche: string;
  statut_prestataire: string;
  url_facture: string;
  recu_url: string;
  created_at: string;
}


export interface PaiementActif {
  id: number;
  statut: string;
  canal: string;
  mode: string;
  url_facture: string;
}


export type RoleUtilisateur = "acheteur" | "vendeur" | "admin";
export type EtatProduit = "neuf" | "occasion";


export type TriProduits = "" | "price" | "-price";
 
export interface EvenementSuivi {
  type: string;
  type_affiche: string;
  acteur: string | null;
  preuve: Record<string, unknown>;
  created_at: string;
}

/** Détail figé d'une ligne de reversement (feuille de route 4.1). */
export interface LigneCommissionDetail {
  ligne_id: number;
  titre: string;
  categorie_id: number | null;
  brut: string;
  regle_id: number | null;
  regle_nom: string | null;
  pourcentage: string | null;
  montant_fixe: string | null;
  commission: string;
}

/** Reversement des fonds protégés au vendeur (CDC §12 : Payout, RG-04/05).
 * Feuille de route 4.1 : séparation claire des revenus — montant_brut
 * (lignes produits remisées), commission_montant (plateforme) et
 * montant_net (vendeur). */
export interface Reversement {
  reference: string;
  montant: number;
  montant_brut: number;
  commission_montant: number;
  montant_net: number;
  commission_appliquee: boolean;
  commission_detail: LigneCommissionDetail[];
  devise: string;
  prestataire: string;
  mode: string;
  statut: string;
  statut_affiche: string;
  created_at: string;
}

/** Règle de commission (feuille de route 4.1, console admin). */
export interface RegleCommission {
  id: number;
  nom: string;
  categorie_id: number | null;
  categorie_nom: string | null;
  niveau_vendeur: number | null;
  pourcentage: string;
  montant_fixe: string;
  plafond: string | null;
  minimum: string | null;
  is_active: boolean;
  note: string;
  created_at: string;
}

/** Création d'une règle de commission (champs optionnels tolérés). */
export interface NouvelleRegleCommission {
  nom: string;
  pourcentage?: string;
  montant_fixe?: string;
  categorie_id?: number | null;
  niveau_vendeur?: number | null;
  plafond?: string | null;
  minimum?: string | null;
  note?: string;
}

/** Revenus de la plateforme (reversements CONFIRMÉS, 4.1). */
export interface RevenusPlateforme {
  totaux: {
    nombre: number;
    gmv: number;
    brut: number;
    commission: number;
    net: number;
  };
  par_mois: {
    mois: string;
    nombre: number;
    brut: number;
    commission: number;
    net: number;
  }[];
}


export interface Livraison {
  reference: string;
  commande_reference: string;
  commande_statut: string;
  mode: string;
  nom_transporteur: string;
  vendeur: string;
  statut: string;
  statut_affiche: string;
  otp_statut: "aucun" | "emis" | "verifie";
  otp_emis_le: string | null;
  otp_expire_le: string | null;
  otp_verrouille_le: string | null;
  fenetre_heures: number;
  fenetre_expire_le: string | null;
  fenetre_restante_secondes: number | null;
  inspection_confirmee_le: string | null;
  statut_reversement: string;
  statut_reversement_affiche: string;
  evenements: EvenementSuivi[];
  reversement: Reversement | null;
  created_at: string;
}


export interface CodeRemise {
  reference: string;
  code: string;
  expire_le: string | null;
}


export interface CommandeAExpedier {
  reference: string;
  statut_affiche: string;
  total: number;
  adresse: string;
  telephone: string;
  note: string;
  created_at: string;
  lignes: { titre: string; quantite: number; prix_unitaire: number }[];
}


export type MotifLitige =
  | "produit_non_recu"
  | "colis_endommage"
  | "produit_different"
  | "quantite_manquante"
  | "defaut_non_annonce"
  | "changement_davis";

export const MOTIFS_LITIGE: { valeur: MotifLitige; libelle: string }[] = [
  { valeur: "produit_non_recu", libelle: "Produit jamais reçu" },
  { valeur: "colis_endommage", libelle: "Colis endommagé" },
  { valeur: "produit_different", libelle: "Produit différent de l'annonce" },
  { valeur: "quantite_manquante", libelle: "Quantité manquante" },
  { valeur: "defaut_non_annonce", libelle: "Défaut non annoncé" },
  { valeur: "changement_davis", libelle: "Simple changement d'avis" },
];


export interface PieceLitige {
  id: number;
  nom_original: string;
  fichier: string;
  media_type: "image" | "video";
  taille_octets: number;
  legende: string;
  depot_par: string | null;
  depot_role: "acheteur" | "vendeur";
  created_at: string;
}


export interface EvenementLitige {
  type: string;
  acteur: string | null;
  detail: Record<string, unknown>;
  created_at: string;
}


export interface RemboursementLitige {
  reference: string;
  montant: number;
  devise: string;
  prestataire: string;
  mode: string;
  statut: string;
  statut_affiche: string;
  created_at: string;
}


export interface Litige {
  reference: string;
  commande_reference: string;
  commande_statut: string;
  commande_statut_affiche: string;
  commande_total: number;
  acheteur: string | null;
  vendeur: string | null;
  motif: MotifLitige;
  motif_affiche: string;
  description: string;
  statut: string;
  statut_affiche: string;
  issue: string | null;
  issue_affiche: string | null;
  decision: string;
  tranche_le: string | null;
  delai_reponse_heures: number;
  delai_reponse_expire_le: string;
  pieces: PieceLitige[];
  evenements: EvenementLitige[];
  remboursement: RemboursementLitige | null;
  created_at: string;
}


export interface LitigeListe {
  reference: string;
  commande_reference: string;
  commande_total: number;
  acheteur: string | null;
  vendeur: string | null;
  motif: MotifLitige;
  motif_affiche: string;
  statut: string;
  statut_affiche: string;
  issue: string | null;
  issue_affiche: string | null;
  created_at: string;
}


export interface VueEnsembleAdmin {
  generes_le: string;
  utilisateurs: {
    total: number;
    acheteurs: number;
    vendeurs: number;
    admins: number;
  };
  boutiques: {
    total: number;
    en_attente: number;
    verifiees: number;
    rejetees: number;
    suspendues: number;
  };
  commandes: { total: number; par_statut: Record<string, number> };
  montants: {
    total_encaisse: number;
    en_attente_reversement: number;
    bloques_litige: number;
    total_reverses: number;
    total_remboursements: number;
  };
  litiges: {
    total: number;
    actifs: number;
    par_statut: Record<string, number>;
  };
  signalements: {
    total: number;
    en_attente: number;
    traites: number;
    rejetes: number;
  };
  remboursements: { total: number; par_statut: Record<string, number> };
  reversements: { par_statut: Record<string, number> };
}


export interface MessageChat {
  id: number;
  produit: number;
  produit_titre: string;
  sender: number;
  sender_nom: string;
  receiver: number;
  receiver_nom: string;
  content: string;
  audio: string | null;
  duree: number | null;
  is_read: boolean;
  est_modifie: boolean;
  created_at: string;
}


export interface Conversation {
  produit_id: number;
  produit_titre: string;
  boutique: string;
  interlocuteur_id: number;
  interlocuteur_nom: string;
  dernier_extrait: string;
  dernier_vocal: boolean;
  dernier_mien: boolean;
  non_lus: number;
  dernier_le: string;
}


export interface NotificationItem {
  id: number;
  type_notification: string;
  titre: string;
  corps: string;
  url: string;
  lu: boolean;
  cree_le: string;
}


export interface BoutiquePublique {
  id: number;
  name: string;
  slug: string;
  description: string;
  location: string;
  logo: string | null;
  banner: string | null;
  statut: string;
  vendeur: string;
  created_at: string;
  telephone_verifie: boolean;
  identite_verifiee: boolean;
  boutique_controlee: boolean;
  nb_produits: number;
}

export interface ResultatBoutiques {
  count: number;
  next: string | null;
  previous: string | null;
  results: BoutiquePublique[];
}



export interface FavoriItem {
  id: number;
  produit: Produit;
  created_at: string;
}


export interface AbonnementItem {
  id: number;
  boutique: BoutiquePublique;
  created_at: string;
}


export interface ResumeFavoris {
  produits: number[];
  boutiques: number[];
}


// --- Favoris et boutiques suivies (fonctionnalité n°1) ----------------------



/** Boutique compacte embarquée dans un abonnement — champs publics
 * uniquement (sans téléphone ni e-mail, vie privée). */
export interface BoutiqueSuivieCompacte {
  id: number;
  name: string;
  slug: string;
  location: string;
  logo: string | null;
  banner: string | null;
  statut: string;
}

/** Une boutique « suivie » : fiche publique + nombre de produits
 * publiés (agrégat backend) pour l'onglet Boutiques de /favoris. */
export interface BoutiqueSuivie {
  id: number;
  boutique: BoutiqueSuivieCompacte;
  nb_produits: number;
  created_at: string;
}

// --- Signalements (fonctionnalité n°2) --------------------------------------

/** Cible possible d'un signalement (S-3 : exactement une). */
export type CibleSignalement = "produit" | "boutique" | "avis";

/** Motifs de signalement (CDC §9 « contenus interdits » élargi). */
export type MotifSignalement =
  | "arnaque"
  | "non_conforme"
  | "contenu_interdit"
  | "contrefacon"
  | "spam"
  | "autre";

/** Statut de traitement d'un signalement (S-4). */
export type StatutSignalement = "en_attente" | "traite" | "rejete";

/** Un signalement tel que le voit son auteur (S-5 : historique « mes »). */
export interface Signalement {
  id: number;
  cible: CibleSignalement;
  cible_libelle: string;
  motif: MotifSignalement;
  details: string;
  statut: StatutSignalement;
  decision_motif: string;
  date_decision: string | null;
  created_at: string;
}

/** Résumé de la cible — assez pour décider sans quitter la file. */
export interface ResumeCibleSignalement {
  titre?: string;
  prix?: string;
  statut?: string;
  boutique?: string;
  nom?: string;
  vendeur?: string;
  note?: number;
  commentaire?: string;
  produit?: string;
  acheteur?: string;
}

/** Un signalement dans la file de modération (RG-10). */
export interface SignalementAdmin extends Signalement {
  signaleur: string;
  cible_resume: ResumeCibleSignalement | null;
}

/** Page paginée de la file (HoolaarePagination). */
export interface ResultatSignalements {
  count: number;
  next: string | null;
  previous: string | null;
  results: SignalementAdmin[];
}


// --- Coupons & ventes flash (feuille de route Niveau 2) ----------------------

/** Un coupon, vu par son émetteur (vendeur / admin). */
export interface Coupon {
  id: number;
  code: string;
  remise_percent: number;
  plafond_fcfa: string | null;
  expire_le: string;
  limite_globale: number | null;
  limite_par_utilisateur: number;
  nb_utilisations: number;
  is_active: boolean;
  boutique: number | null;
  boutique_nom: string | null;
  created_at: string;
}

/** Aperçu de remise renvoyé par POST /coupons/verifier/. */
export interface ApercuCoupon {
  code: string;
  boutique: string | null;
  remise_percent: number;
  remise: string;
  sous_total: string;
  total_apres: string;
}

/** Une déclinaison côté gestion vendeur (is_active pilotable). */
export interface VarianteProduitGestion {
  id: number;
  nom: string;
  attributs: Record<string, string>;
  prix: string | null;
  stock: number;
  is_active: boolean;
}

// --- Barga : négociation de prix (feuille de route Niveau 3.1) -----------------

export type StatutOffre =
  | "en_attente"
  | "acceptee"
  | "refusee"
  | "depassee"
  | "expiree"
  | "utilisee";

export interface OffreBarga {
  id: number;
  produit: number;
  produit_titre: string;
  produit_prix: string;
  variante: number | null;
  variante_nom: string;
  acheteur_nom: string;
  montant: string;
  statut: StatutOffre;
  statut_affiche: string;
  provenance: "acheteur" | "vendeur";
  reponse_a: number | null;
  expire_le: string;
  expire_dans: number | null;
  created_at: string;
}

// --- Transporteurs : zones + relais (feuille de route 3.5) ------------------

export interface PointRetraitItem {
  id: number;
  nom: string;
  adresse: string;
  contact: string;
}

export interface ZoneLivraison {
  id: number;
  nom: string;
  cout: string;
  delai_indicatif: string;
  points_retrait: PointRetraitItem[];
}

// --- Gamification : points, paliers, parrainage, badges (feuille de route 3.7) ---

/** Réglage global du programme de fidélité (console admin). */
export interface RegleGamification {
  id: number;
  is_active: boolean;
  points_par_1000_fcfa: number;
  valeur_point_fcfa: number;
  points_parrainage_parrain: number;
  points_parrainage_filleul: number;
  seuil_reponse_minutes: number;
  nb_achats_mois_regulier: number;
  points_regulier_mois: number;
  updated_at: string;
}

/** Palier de fidélité : bonus au N-ième achat terminé. */
export interface PalierFidelite {
  id: number;
  nb_achats: number;
  points_bonus: number;
  is_active: boolean;
}

/** Une écriture du ledger de points (jamais modifiée, RG-03). */
export interface MouvementPoints {
  id: number;
  type: string;
  type_affiche: string;
  points: number;
  note: string;
  commande_reference: string | null;
  created_at: string;
}

/** Vue points de l'acheteur connecté : solde + historique. */
export interface VuePoints {
  programme_actif: boolean;
  solde: number;
  valeur_point_fcfa: number;
  points_par_1000_fcfa: number;
  mouvements: MouvementPoints[];
}

/** Vue parrainage : mon code ami, mon parrain, mes filleuls. */
export interface VueParrainage {
  code_ami: string;
  parrain: string | null;
  statut_parrainage: string | null;
  points_parrainage_parrain: number;
  points_parrainage_filleul: number;
  filleuls: {
    filleul: string;
    statut: string;
    points_parrain: number;
    created_at: string;
  }[];
}

/** Un badge vendeur (progression complète côté vendeur connecté). */
export interface BadgeVendeur {
  code: string;
  nom: string;
  obtenu: boolean;
  niveau: string | null;
  description: string;
  progression: {
    ventes?: number;
    libelle?: string;
    prochain_palier?: number | null;
    delai_moyen_minutes?: number | null;
    nb_reponses?: number;
    seuil_minutes?: number;
    mois?: string;
    ventes_mois?: number;
    rang?: number | null;
  };
}

/** Réponse /gamification/badges/ : badges + niveaux de vérification (CDC §14). */
export interface VueBadgesVendeur {
  niveau_verification: number;
  badges: BadgeVendeur[];
}

/** Version vitrine (page boutique publique) : badges mérités seulement. */
export interface VueBadgesBoutique {
  boutique: string;
  niveau_verification: number;
  badges: { code: string; nom: string; niveau: string | null }[];
}

/** Classement « Top vendeur du mois » (mois civil précédent, console admin). */
export interface TopVendeursMois {
  annee: number;
  mois: number;
  gagnant_id: number | null;
  classement: { vendeur_id: number; vendeur: string; ventes: number }[];
}


// --- Console admin enrichie (feuille de route 4.2) ---------------------------

/** Un jour de la série : commandes créées vs payées (ventes réelles). */
export interface JourStatistiques {
  date: string;
  commandes: number;
  commandes_payees: number;
  ventes_fcfa: number;
}

/** GET /admin/statistiques/ — GMV, actifs 30 j, taux de litiges, séries. */
export interface StatistiquesAdmin {
  generes_le: string;
  periode: { jours: number; depuis: string };
  series: JourStatistiques[];
  gmv: { total: number; trente_jours: number };
  panier_moyen_30j: number;
  commandes_payees_30j: number;
  actifs: { vendeurs_30j: number; acheteurs_30j: number };
  litiges: {
    taux_30j: number;
    taux_global: number;
    ouverts_30j: number;
    total: number;
  };
}

/** Une boutique dans le suivi admin (4.2). */
export interface BoutiqueAdmin {
  id: number;
  slug: string;
  nom: string;
  statut: "en_attente" | "verifiee" | "rejetee" | "suspendue";
  vendeur: string;
  telephone_verifie: boolean;
  produits_publies: number;
  cree_le: string;
}

/** Une demande de vérification vendeur en attente (apps.accounts). */
export interface DemandeVerificationAdmin {
  vendeur_id: number;
  username: string;
  id_type: string | null;
  a_document: boolean;
  telephone_verifie: boolean;
  boutique: string;
}
