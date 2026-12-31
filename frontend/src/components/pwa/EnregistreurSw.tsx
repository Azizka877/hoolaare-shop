"use client";

import { useEffect } from "react";

// Niveau 2, item 5 — enregistre le service worker au chargement.
// En production uniquement : avec `next dev` le SW mettrait le HMR et
// les pages fraîches en cache et masquerait les changements pendant le
// développement. Composant invisible monté dans le RootLayout.
export default function EnregistreurSw() {
  useEffect(() => {
    if (process.env.NODE_ENV !== "production") return;
    if (!("serviceWorker" in navigator)) return;

    const enregistrer = () => {
      navigator.serviceWorker
        .register("/sw.js")
        .catch((erreur) => {
          // Non bloquant : sans SW l'app reste une web app classique.
          console.warn("Service worker non enregistré :", erreur);
        });
    };

    // On attend le chargement complet : l'enregistrement ne doit pas
    // concurrencer les requêtes critiques du premier rendu.
    if (document.readyState === "complete") {
      enregistrer();
      return;
    }
    window.addEventListener("load", enregistrer, { once: true });
    return () => window.removeEventListener("load", enregistrer);
  }, []);

  return null;
}
