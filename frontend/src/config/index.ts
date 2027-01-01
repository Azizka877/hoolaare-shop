// Configuration centralisée du frontend Hoolaare Shop.
// UNE seule source de vérité pour les URLs et les clés de stockage :
// aucun composant ne doit coder une URL en dur.

// Lot 37 : l'origine de l'API est configurable pour la production.
// En dev, la valeur par défaut reste localhost:8000 ; en production on
// définit NEXT_PUBLIC_API_ORIGINE à la génération du build, par ex. :
//   NEXT_PUBLIC_API_ORIGINE=https://api.hoolaare.com npm run build
export const ORIGINE =
  process.env.NEXT_PUBLIC_API_ORIGINE ?? "http://localhost:8000";
export const API_BASE = ORIGINE + "/api/v1";

// SEO (feuille de route Niveau 2) : l'URL PUBLIQUE du front — canonical,
// sitemap.xml, robots.txt et balises Open Graph. Configurable au build :
//   NEXT_PUBLIC_URL_SITE=https://hoolaare-shop.vercel.app npm run build
export const URL_SITE =
  process.env.NEXT_PUBLIC_URL_SITE ?? "https://hoolaare-shop.vercel.app";

// WhatsApp (feuille de route 3.2) : le NUMÉRO BUSINESS de la boutique
// (format international, chiffres uniquement : 221771234567). Bouton
// « Commander via WhatsApp » sur les fiches produit — vide = masqué.
//   NEXT_PUBLIC_WHATSAPP_NUMERO=221771234567 npm run build
export const NUMERO_WHATSAPP = (
  process.env.NEXT_PUBLIC_WHATSAPP_NUMERO ?? ""
).replace(/\D/g, "");

// Clés localStorage des tokens JWT (partagées avec le lot 3).
export const CLE_ACCESS = "hoolaare_access";
export const CLE_REFRESH = "hoolaare_refresh";

// Identité de marque (en-tête, pied de page, onglet navigateur).
export const NOM_APPLICATION = "Hoolaare Shop";
export const SLOGAN = "Le marché qui rapproche acheteurs et vendeurs";

// Pagination du backend (apps/core/pagination.py : page_size = 20).
export const PRODUITS_PAR_PAGE = 20;
