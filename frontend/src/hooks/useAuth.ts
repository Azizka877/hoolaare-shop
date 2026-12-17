"use client";

// Lot 4b — authentification avec TanStack Query.
// Le profil courant est de l'ÉTAT SERVEUR : une requête ['profil']
// partagée par l'en-tête et toutes les pages ; les mutations
// (connexion, inscription, OTP, déconnexion) mettent le cache à jour.
// Zustand est retiré : un seul mécanisme, spécialisé par nature de
// donnée — TanStack pour le serveur, useState pour l'interface.

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  connexion,
  deconnexion,
  demanderOtp,
  ErreurApi,
  inscription,
  obtenirAccess,
  profil,
  verifierOtp,
} from "@/lib/api";
import type { Utilisateur } from "@/types";

/** Clé de cache unique du profil — importée par les pages si besoin. */
export const CLE_PROFIL = ["profil"] as const;

export type StatutAuth = "chargement" | "connecte" | "invite";

interface DonneesInscription {
  username: string;
  password: string;
  role: string;
  email?: string;
  phone?: string;
}

/**
 * Charge /auth/me/ une seule fois : null si visiteur (aucun appel
 * réseau), l'utilisateur si connecté, et un nettoyage des tokens morts
 * si le refresh a échoué (apiFetch a déjà tenté le refresh avant).
 */
async function chargerProfil(): Promise<Utilisateur | null> {
  if (!obtenirAccess()) return null;
  try {
    return await profil();
  } catch (err) {
    if (
      err instanceof ErreurApi &&
      (err.statut === 401 || err.statut === 403)
    ) {
      deconnexion(); // access ET refresh invalides : on repart propre
      return null;
    }
    throw err; // panne réseau / backend éteint : l'état d'erreur reste visible
  }
}

/** Profil courant : requête partagée, mise à jour par les mutations. */
export function useProfil() {
  return useQuery({
    queryKey: CLE_PROFIL,
    queryFn: chargerProfil,
    staleTime: 5 * 60_000, // le profil bouge peu ; les mutations le invalident
    retry: false, // une 401 n'est pas une erreur passagère : pas de relance
  });
}

/** Connexion : stocke les tokens puis place le profil dans le cache. */
export function useConnexion() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (identifiants: { username: string; password: string }) =>
      connexion(identifiants.username, identifiants.password),
    onSuccess: (utilisateur) => {
      client.setQueryData(CLE_PROFIL, utilisateur);
    },
  });
}

/**
 * Inscription puis connexion automatique : l'utilisateur arrive
 * identifié sur sa première page (comportement du lot 4 conservé).
 */
export function useInscription() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (donnees: DonneesInscription) => {
      const utilisateur = await inscription(donnees);
      await connexion(donnees.username, donnees.password);
      return utilisateur;
    },
    onSuccess: (utilisateur) => {
      client.setQueryData(CLE_PROFIL, utilisateur);
    },
  });
}

/**
 * Déconnexion : efface les tokens puis repasse le profil à null
 * immédiatement (l'en-tête réagit sans attendre le réseau).
 */
export function useDeconnexion() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      deconnexion();
    },
    onSettled: () => {
      client.setQueryData(CLE_PROFIL, null);
      void client.invalidateQueries(); // les données dépendantes du rôle redeviennent invité
    },
  });
}

/** Demande d'un code OTP (retourne le détail + code_dev en développement). */
export function useDemandeOtp() {
  return useMutation({
    mutationFn: (identifiant: string) => demanderOtp(identifiant),
  });
}

/** Vérification du code OTP : le profil est rechargé (is_phone_verified). */
export function useVerificationOtp() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (parametres: { identifiant: string; code: string }) =>
      verifierOtp(parametres.identifiant, parametres.code),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: CLE_PROFIL });
    },
  });
}

/**
 * Point d'entrée unique des composants (même forme que le lot 4) :
 * l'en-tête et les pages lisent l'utilisateur, le statut dérivé et
 * appellent seDeconnecter sans connaître TanStack.
 */
export function useAuth() {
  const requete = useProfil();
  const deconnexionM = useDeconnexion();

  const statut: StatutAuth = requete.data
    ? "connecte"
    : requete.isPending
      ? "chargement"
      : "invite";

  return {
    utilisateur: requete.data ?? null,
    statut,
    seDeconnecter: () => deconnexionM.mutate(),
  };
}
