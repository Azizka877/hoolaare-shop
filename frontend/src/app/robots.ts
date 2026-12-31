// robots.txt (feuille de route Niveau 2 — SEO).
// Les espaces PRIVÉS sont exclus : comptes, paiements, messagerie,
// console admin, panier — ils n'ont rien à faire dans un index Google.

import type { MetadataRoute } from "next";
import { URL_SITE } from "@/config";

export default function robots(): MetadataRoute.Robots {
  return {
    rules: {
      userAgent: "*",
      allow: "/",
      disallow: [
        "/admin",
        "/profile",
        "/vendeur",
        "/messages",
        "/commandes",
        "/paiement",
        "/panier",
        "/favoris",
      ],
    },
    sitemap: URL_SITE + "/sitemap.xml",
  };
}
