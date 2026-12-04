"use client";

// Lot 9 — livraison protégée avec TanStack Query (CDC §8, RG-06/07/08).
// ['livraison', ref] est de l'ÉTAT SERVEUR : tant que le colis n'est pas
// remis ni terminé, le hook re-interroge toutes les 8 s — le vendeur peut
// faire avancer la livraison pendant que l'acheteur regarde sa page, et
// les statuts affichés restent ceux du backend (jamais déduits côté front).
// Le code de remise, lui, n'est PAS mis en cache : il n'est renvoyé qu'une
// fois par le backend (comme un SMS) et vit dans l'état d'interface.

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  commandesAExpedier,
  confirmerInspection,
  expedierLivraison,
  livraisonCommande,
  mesLivraisons,
  regenererCodeRemise,
  transitionLivraison,
  verifierCodeRemise,
  type CodeRemise,
  type EtapeLivraison,
} from "@/lib/api";

/** Clés de cache de la livraison — exportées pour les pages. */
export const CLE_LIVRAISON = (reference: string) =>
  ["livraison", reference] as const;
export const CLE_LIVRAISONS_VENDEUR = ["livraisons-vendeur"] as const;
export const CLE_A_EXPEDIER = ["commandes-a-expedier"] as const;

/** La livraison d'une commande ; polling 8 s tant que le colis n'est ni
 * livré ni terminé (l'acheteur voit les transitions du vendeur en direct). */
export function useLivraison(reference: string, active = true) {
  return useQuery({
    queryKey: CLE_LIVRAISON(reference),
    queryFn: () => livraisonCommande(reference),
    enabled: active && reference !== "",
    refetchInterval: (requete) => {
      const livraison = requete.state.data;
      if (!livraison) return false;
      const fini =
        livraison.statut === "livree" &&
        livraison.statut_reversement !== "aucun";
      const abandon =
        livraison.statut === "echec" ||
        livraison.statut === "refusee" ||
        livraison.statut === "retour_expediteur";
      return fini || abandon ? false : 8_000;
    },
    retry: false,
  });
}

/** Les livraisons portées par le vendeur connecté (espace vendeur). */
export function useLivraisonsVendeur() {
  return useQuery({
    queryKey: CLE_LIVRAISONS_VENDEUR,
    queryFn: mesLivraisons,
    staleTime: 5_000,
  });
}

/** Les commandes payées à expédier du vendeur (file de travail). */
export function useCommandesAExpedier() {
  return useQuery({
    queryKey: CLE_A_EXPEDIER,
    queryFn: commandesAExpedier,
    staleTime: 5_000,
  });
}

function invalidations(client: ReturnType<typeof useQueryClient>, reference: string) {
  void client.invalidateQueries({ queryKey: CLE_LIVRAISON(reference) });
  void client.invalidateQueries({ queryKey: CLE_LIVRAISONS_VENDEUR });
  void client.invalidateQueries({ queryKey: CLE_A_EXPEDIER });
  void client.invalidateQueries({ queryKey: ["commande"] });
  void client.invalidateQueries({ queryKey: ["commandes"] });
}

/** VENDEUR : expédie une commande payée (idempotent côté backend). */
export function useExpedierLivraison() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ reference }: { reference: string }) =>
      expedierLivraison(reference),
    onSettled: (livraison) => {
      if (livraison) {
        invalidations(client, livraison.commande_reference);
      }
    },
  });
}

/** VENDEUR : fait avancer la livraison (transit → arrivée → présentée…). */
export function useTransitionLivraison() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({
      reference,
      statut,
    }: {
      reference: string;
      statut: EtapeLivraison;
    }) => transitionLivraison(reference, statut),
    onSettled: (livraison) => {
      if (livraison) {
        invalidations(client, livraison.commande_reference);
      }
    },
  });
}

/** VENDEUR : vérifie le code de remise de l'acheteur → colis « livré ».
 * Après 5 codes faux, le backend verrouille 15 min (journalisé) — le
 * message d'erreur est affiché tel quel, la sécurité reste côté serveur. */
export function useVerifierCodeRemise() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ reference, code }: { reference: string; code: string }) =>
      verifierCodeRemise(reference, code),
    onSettled: (livraison) => {
      if (livraison) {
        invalidations(client, livraison.commande_reference);
      }
    },
  });
}

/** ACHETEUR : (re)génère le code de remise. Le code vit dans l'état de
 * la page (retourné par onSuccess) — JAMAIS en cache TanStack. */
export function useRegenererCodeRemise() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({
      reference,
    }: {
      reference: string;
    }) => regenererCodeRemise(reference),
    onSettled: (codeRemise: CodeRemise | undefined) => {
      if (codeRemise) {
        void client.invalidateQueries({
          queryKey: CLE_LIVRAISON(codeRemise.reference),
        });
      }
    },
  });
}

/** ACHETEUR : confirme la conformité pendant la fenêtre d'inspection →
 * le reversement est demandé immédiatement (CDC §5.1). */
export function useConfirmerInspection() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ reference }: { reference: string }) =>
      confirmerInspection(reference),
    onSettled: (livraison) => {
      if (livraison) {
        invalidations(client, livraison.commande_reference);
      }
    },
  });
}
