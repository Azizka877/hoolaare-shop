"use client";

// Lot 4 — îlot client minimal : l'année du copyright.
// Next 16 (cacheComponents) interdit new Date() au prerender d'un
// composant serveur ; le calcul se fait donc côté client après montage.

import { useEffect, useState } from "react";

export function AnneeCourante() {
  const [annee, setAnnee] = useState<number | null>(null);
  useEffect(() => {
    // Une frame d'attente : eslint react-hooks v6 interdit le
    // setState synchrone dans un effet (set-state-in-effect).
    const id = requestAnimationFrame(() =>
      setAnnee(new Date().getFullYear())
    );
    return () => cancelAnimationFrame(id);
  }, []);
  return <>{annee ?? ""}</>;
}
