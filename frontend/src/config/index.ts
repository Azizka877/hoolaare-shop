// Configuration centralisée du frontend Hoolaare Shop.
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
