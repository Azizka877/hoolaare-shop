"use client";

// Lot 7 — panier et commandes avec TanStack Query.
// Le panier ['panier'] et les commandes ['commandes'] sont de l'ÉTAT
// SERVEUR : le backend renvoie le panier complet après chaque mutation,
// donc chaque onSuccess REMPLACE le cache — aucune liste à invalider à
// l'aveugle. useState reste réservé aux champs de formulaire.
// Visiteur : queryFn renvoie null sans appel réseau (même contrat que
// ['profil'] dans useAuth).

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ajouterAuPanier,
  changerQuantitePanier,
  ErreurApi,
  mesCommandes,
  monPanier,
  obtenirAccess,
  passerCommande,
  retirerArticlePanier,
} from "@/lib/api";
import type { DonneesCommande } from "@/lib/api";

/** Clés de cache de l'espace acheteur — exportées pour les pages. */
export const CLE_PANIER = ["panier"] as const;
export const CLE_COMMANDES = ["commandes"] as const;

/** Le panier du compte connecté ; null si visiteur (aucun appel réseau). */
export function usePanier() {
  return useQuery({
    queryKey: CLE_PANIER,
    queryFn: monPanier,
    staleTime: 30_000,
    retry: false,
  });
}

/** Mes commandes, la plus récente d'abord ; null si visiteur. */
export function useCommandes() {
  return useQuery({
    queryKey: CLE_COMMANDES,
    queryFn: async () => {
      if (!obtenirAccess()) return null;
      return mesCommandes();
    },
    staleTime: 30_000,
    retry: false,
  });
}

/** Ajout au panier : le backend renvoie le panier à jour, on le place
 * directement dans le cache (le badge de l'en-tête réagit tout de suite). */
export function useAjouterAuPanier() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({
      produitId,
      quantite,
      varianteId,
    }: {
      produitId: number;
      quantite: number;
      varianteId?: number;
    }) => ajouterAuPanier(produitId, quantite, varianteId),
    onSuccess: (panier) => {
      client.setQueryData(CLE_PANIER, panier);
    },
  });
}

/** Quantité d'une ligne ; le backend revalide le stock et renvoie le
 * panier à jour (ou une erreur « Stock insuffisant » dans le cache). */
export function useChangerQuantitePanier() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({
      articleId,
      quantite,
    }: {
      articleId: number;
      quantite: number;
    }) => changerQuantitePanier(articleId, quantite),
    onSuccess: (panier) => {
      client.setQueryData(CLE_PANIER, panier);
    },
  });
}

/** Suppression d'une ligne : panier à jour renvoyé par le backend. */
export function useRetirerArticlePanier() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (articleId: number) => retirerArticlePanier(articleId),
    onSuccess: (panier) => {
      client.setQueryData(CLE_PANIER, panier);
    },
  });
}

/**
 * Passe la commande : le panier est converti côté backend (instantanés
 * RG-01, stock décrémenté, panier vidé). On invalide ['panier'] (le
 * backend a déjà vidé le panier) ET ['commandes'] — la nouvelle
 * commande doit apparaître dans la liste.
 */
export function usePasserCommande() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (donnees: DonneesCommande) => passerCommande(donnees),
    onSettled: () => {
      void client.invalidateQueries({ queryKey: CLE_PANIER });
      void client.invalidateQueries({ queryKey: CLE_COMMANDES });
    },
  });
}

/** Message d'erreur lisible pour les bannières des pages acheteur. */
export function messageErreur(erreur: unknown): string {
  if (erreur instanceof ErreurApi) return erreur.message;
  if (erreur instanceof Error && erreur.message) return erreur.message;
  return "Une erreur est survenue. Réessaie dans un instant.";
}
