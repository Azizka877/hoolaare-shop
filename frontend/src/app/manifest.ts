import type { MetadataRoute } from "next";

// Niveau 2, item 5 — PWA installable : le manifeste déclare l'identité
// de l'app, ses icônes et son mode d'affichage autonome. Next sert ce
// fichier sur /manifest.webmanifest (Content-Type correct) et injecte
// tout seul <link rel="manifest"> dans le <head> : ne pas l'ajouter
// aussi côté metadata, sinon le lien serait dupliqué.
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Hoolaare Shop — le marché qui rapproche acheteurs et vendeurs",
    short_name: "Hoolaare Shop",
    description:
      "Achetez et vendez en toute confiance : boutiques vérifiées, paiement sous séquestre, livraison suivie.",
    lang: "fr",
    start_url: "/",
    scope: "/",
    display: "standalone",
    orientation: "portrait-primary",
    background_color: "#122339", // marine-900 : fond du splash Android
    theme_color: "#0e7c7b", // sarcelle-600 : barre du navigateur mobile
    categories: ["shopping"],
    icons: [
      {
        src: "/icons/icon-192.png",
        sizes: "192x192",
        type: "image/png",
        purpose: "any",
      },
      {
        src: "/icons/icon-512.png",
        sizes: "512x512",
        type: "image/png",
        purpose: "any",
      },
      {
        src: "/icons/icon-maskable-512.png",
        sizes: "512x512",
        type: "image/png",
        purpose: "maskable",
      },
    ],
  };
}
