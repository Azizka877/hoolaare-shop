"use client";

// Lot 4 — hook d'authentification : point d'entrée unique des composants.
// Lance l'initialisation au premier montage et ne se rejoue pas ensuite.

import { useEffect } from "react";
import { useAuthStore } from "@/stores/authStore";

export function useAuth() {
  const utilisateur = useAuthStore((s) => s.utilisateur);
  const statut = useAuthStore((s) => s.statut);
  const initialiser = useAuthStore((s) => s.initialiser);
  const definirUtilisateur = useAuthStore((s) => s.definirUtilisateur);
  const seDeconnecter = useAuthStore((s) => s.seDeconnecter);

  useEffect(() => {
    if (statut === "chargement") void initialiser();
  }, [statut, initialiser]);

  return { utilisateur, statut, definirUtilisateur, seDeconnecter };
}
