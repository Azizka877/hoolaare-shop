"use client";

// Lot 4 — store d'authentification global (Zustand).
// Un seul endroit qui sait qui est connecté : l'en-tête, les pages
// connexion/inscription/vendeur s'y retrouvent sans se recopier d'état.

import { create } from "zustand";
import { deconnexion, obtenirAccess, profil } from "@/lib/api";
import type { Utilisateur } from "@/types";

export type StatutAuth = "chargement" | "connecte" | "invite";

interface AuthStore {
  utilisateur: Utilisateur | null;
  statut: StatutAuth;
  /** Au premier montage : lit les tokens et interroge /auth/me/. */
  initialiser: () => Promise<void>;
  /** Après une connexion réussie ; avec null, repasse en invité (déconnexion). */
  definirUtilisateur: (utilisateur: Utilisateur | null) => void;
  /** Efface les tokens et repasse en invité. */
  seDeconnecter: () => void;
}

// Garde-fou : si deux composants montent en même temps, /auth/me/
// n'est appelé qu'une seule fois.
let initialisationEnCours: Promise<void> | null = null;

export const useAuthStore = create<AuthStore>()((set) => ({
  utilisateur: null,
  statut: "chargement",

  initialiser: () => {
    if (!initialisationEnCours) {
      initialisationEnCours = (async () => {
        if (!obtenirAccess()) {
          set({ utilisateur: null, statut: "invite" });
          return;
        }
        try {
          const utilisateur = await profil();
          set({ utilisateur, statut: "connecte" });
        } catch {
          deconnexion(); // access ET refresh invalides : on repart propre
          set({ utilisateur: null, statut: "invite" });
        }
      })();
    }
    return initialisationEnCours;
  },

  definirUtilisateur: (utilisateur) =>
    set(
      utilisateur
        ? { utilisateur, statut: "connecte" }
        : { utilisateur: null, statut: "invite" }
    ),

  seDeconnecter: () => {
    deconnexion();
    set({ utilisateur: null, statut: "invite" });
  },
}));
