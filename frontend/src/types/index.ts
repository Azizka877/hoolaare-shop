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
  note_moyenne?: number | null;
  nb_avis?: number;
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
  /** Lot 8 : le paiement en cours de cette commande (ou null). */
  paiement_actif?: PaiementActif | null;
}

/** Lot 8 — paiement protégé (CDC §6 : « Paiement protégé via prestataire »).
 * Le montant affiché vient de la commande (RG-01) ; les statuts suivent
 * le CDC §11 : initiée / en attente / confirmée — fonds protégés /
 * échouée / annulée. */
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

/** Paiement en cours attaché à une commande (CommandeSerializer). */
export interface PaiementActif {
  id: number;
  statut: string;
  canal: string;
  mode: string;
  url_facture: string;
}

// Valeurs littérales utilisées par les filtres et les badges.
export type RoleUtilisateur = "acheteur" | "vendeur" | "admin";
export type EtatProduit = "neuf" | "occasion";

// Tri transmis au paramètre `ordering` de DRF (OrderingFilter).
export type TriProduits = "" | "price" | "-price";

// --- Livraison protégée (lot 9, CDC §8 : expédition, OTP, inspection) ------

/** Événement de suivi (CDC §8 : date, acteur, preuve — journal RG-06). */
export interface EvenementSuivi {
  type: string;
  type_affiche: string;
  acteur: string | null;
  preuve: Record<string, unknown>;
  created_at: string;
}

/** Reversement des fonds protégés au vendeur (CDC §12 : Payout, RG-04/05). */
export interface Reversement {
  reference: string;
  montant: number;
  devise: string;
  prestataire: string;
  mode: string;
  statut: string;
  statut_affiche: string;
  created_at: string;
}

/** Livraison d'une commande (RG-08 : statut DISTINCT commande/paiement).
 * L'OTP n'y figure JAMAIS : seulement son état (aucun / émis / vérifié) —
 * le code est renvoyé une seule fois par la route de régénération. */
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

/** Code de remise — renvoyé UNE fois par POST …/otp/regenerer/ (acheteur). */
export interface CodeRemise {
  reference: string;
  code: string;
  expire_le: string | null;
}

/** Commande payée du vendeur, pas encore expédiée (file de travail
 * espace vendeur — l'adresse est exposée au seul vendeur concerné). */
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

// --- Litiges protégés (lot 10, CDC §5.3/§9/§11/§16.1 + RG-05/06/08/10) ------

/** Motifs fermés du CDC §5.3 — leurs conséquences diffèrent. */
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

/** Preuve déposée (CDC §6 : photos, vidéos) — validée en profondeur côté
 * backend (extension, taille, signature binaire) ; le front n'accepte que
 * les mêmes formats et affiche le fichier servi par le backend. */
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

/** Journal immuable du litige (RG-06 : empreinte dédupliquée). */
export interface EvenementLitige {
  type: string;
  acteur: string | null;
  detail: Record<string, unknown>;
  created_at: string;
}

/** Remboursement de l'acheteur (CDC §12 : Refund) — issue « réclamation
 * fondée » ; montant relu de la commande (RG-01), idempotent (RG-06). */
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

/** Litige d'une commande (CDC §11 : ouvert → preuves attendues → en
 * examen → décision prise → retour en cours → remboursé → clos). */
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

/** Version compacte pour les listes (mes litiges, panneau vendeur). */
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

// --- Console d'administration (lot 15, CDC §9 + RG-10) ----------------------

/** Compteurs du tableau de bord global (GET /api/v1/admin/overview/).
 * Tous les nombres viennent d'agrégats SQL du backend (RG-01) — le front
 * n'en déduit RIEN tout seul ; il affiche (RG-08 : statuts distincts). */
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
  remboursements: { total: number; par_statut: Record<string, number> };
  reversements: { par_statut: Record<string, number> };
}

// --- Chat acheteur ↔ vendeur (lot 12, CDC §12 : « échanges internes ») ------

/** Un message du chat : texte OU vocal (jamais les deux, C-3). Le
 * destinataire est dérivé côté serveur (le vendeur du produit, C-2) —
 * il n'apparaît ici que pour l'affichage. `is_read` est posé par le
 * backend quand le destinataire charge la conversation (C-6). */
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

/** Résumé d'une conversation (GET /chat/conversations/) : le vendeur y
 * voit ses acheteurs, l'acheteur ses vendeurs — toujours par produit. */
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

// --- Notifications du compte (lot 13, CDC §12 : « Notification ») ----------

/** Une alerte de la cloche de l'en-tête : titre, corps, lien relatif du
 * front et drapeau « lu ». La liste vient du backend (GET /notifications/
 * plafonné à 50) — le compteur de non-lues est calculé côté client. Le nom
 * est « NotificationItem » : « Notification » existe déjà dans le DOM TS. */
export interface NotificationItem {
  id: number;
  type_notification: string;
  titre: string;
  corps: string;
  url: string;
  lu: boolean;
  cree_le: string;
}

// --- Pages publiques (lot 17, CDC §15 : annuaire + profil vendeur) ------

/** Boutique telle que la voit un VISITEUR : indicateurs de confiance
 * (badges à plusieurs niveaux, CDC §17) et nb_produits publiés —
 * calculés côté backend (RG-01). Sans téléphone ni e-mail (vie
 * privée) ; les avis vérifiés (RG-09) arriveront avec le lot 18. */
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
