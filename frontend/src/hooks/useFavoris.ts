"use client";



import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  basculerAbonnement,
  basculerFavori,
  ErreurApi,
  listerAbonnements,
  listerFavoris,
  resumeFavoris,
  mesBoutiquesSuivies,
  mesFavoris,
  obtenirAccess,
} from "@/lib/api";



/** Clé du résumé — partagée par toutes les pages (cartes, boutiques). */
export const CLE_RESUME_FAVORIS = ["favoris", "resume"] as const;
export const CLE_LISTE_FAVORIS = ["favoris", "liste"] as const;
export const CLE_LISTE_ABONNEMENTS = ["favoris", "abonnements"] as const;

/** Deux listes d'identifiants : produits favoris + boutiques suivies.
 * `actif` évite toute requête pour les visiteurs (comme l'auth). */
export function useResumeFavoris(actif: boolean) {
  return useQuery({
    queryKey: CLE_RESUME_FAVORIS,
    queryFn: resumeFavoris,
    enabled: actif,
    retry: false,
  });
}



/** Les boutiques suivies (page /favoris). */
export function useAbonnements(actif: boolean) {
  return useQuery({
    queryKey: CLE_LISTE_ABONNEMENTS,
    queryFn: listerAbonnements,
    enabled: actif,
    retry: false,
  });
}



/** Bascule l'abonnement à une boutique (même mécanique optimiste). */
export function useBasculerAbonnement() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (boutiqueId: number) => basculerAbonnement(boutiqueId),
    onMutate: async (boutiqueId) => {
      await client.cancelQueries({ queryKey: CLE_RESUME_FAVORIS });
      const precedent = client.getQueryData<{ produits: number[]; boutiques: number[] }>(
        CLE_RESUME_FAVORIS,
      );
      if (precedent) {
        const presence = precedent.boutiques.includes(boutiqueId);
        const boutiques = presence
          ? precedent.boutiques.filter((id) => id !== boutiqueId)
          : [...precedent.boutiques, boutiqueId];
        client.setQueryData(CLE_RESUME_FAVORIS, { ...precedent, boutiques });
        return { precedent };
      }
      return undefined;
    },
    onError: (_erreur, _boutiqueId, contexte) => {
      if (contexte?.precedent) {
        client.setQueryData(CLE_RESUME_FAVORIS, contexte.precedent);
      }
    },
    onSettled: () => {
      void client.invalidateQueries({ queryKey: CLE_RESUME_FAVORIS });
      void client.invalidateQueries({ queryKey: CLE_LISTE_ABONNEMENTS });
    },
  });
}

/** Le message d'erreur lisible d'une mutation favori (400 vendeur). */
export function messageErreurFavori(erreur: unknown): string {
  if (erreur instanceof ErreurApi) return erreur.message;
  return "Une erreur est survenue — réessayez.";
}



"use client";





/** Clés de cache des favoris — exportées pour les pages. */
export const CLE_FAVORIS = ["favoris"] as const;
export const CLE_BOUTIQUES_SUIVIES = ["boutiques-suivies"] as const;

/** Mes favoris ; null si visiteur (aucun appel réseau). */
export function useFavoris() {
  return useQuery({
    queryKey: CLE_FAVORIS,
    queryFn: async () => {
      if (!obtenirAccess()) return null;
      return mesFavoris();
    },
    staleTime: 30_000,
    retry: false,
  });
}

/** Mes boutiques suivies ; null si visiteur. */
export function useBoutiquesSuivies() {
  return useQuery({
    queryKey: CLE_BOUTIQUES_SUIVIES,
    queryFn: async () => {
      if (!obtenirAccess()) return null;
      return mesBoutiquesSuivies();
    },
    staleTime: 30_000,
    retry: false,
  });
}

/** Cœur on/off : on invalide ['favoris'] — la page /favoris, la fiche
 * produit et les cartes produit re-tombent d'accord tout seuls. */
export function useBasculerFavori() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (produitId: number) => basculerFavori(produitId),
    onSettled: () => {
      void client.invalidateQueries({ queryKey: CLE_FAVORIS });
    },
  });
}


