"use client";

// Lot 8 — paiement protégé avec TanStack Query.
// ['paiement', id] est de l'ÉTAT SERVEUR : pendant qu'un paiement n'est
// pas terminal, le hook RE-INTERROGE toutes les 3 s — le backend relit
// alors le prestataire serveur-à-serveur avant de répondre (RG-02 : la
// vérité reste côté serveur, le front n'affiche que ce qu'il confirme).
// useState reste réservé aux choix d'UI (canal sélectionné).

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  initierPaiement,
  simulerPaiement,
  statutPaiement,
  type CanalPaiement,
} from "@/lib/api";
import { commandeParReference } from "@/lib/api";

/** Clés de cache du paiement — exportées pour les pages. */
export const CLE_PAIEMENT = (id: number) => ["paiement", id] as const;
export const CLE_COMMANDE_REF = (reference: string) =>
  ["commande", reference] as const;

/** La commande par référence (page /paiement/<reference>). */
export function useCommandeParReference(reference: string) {
  return useQuery({
    queryKey: CLE_COMMANDE_REF(reference),
    queryFn: () => commandeParReference(reference),
    enabled: reference !== "",
    staleTime: 5_000,
    retry: false,
  });
}

/** Le statut d'un paiement ; polling 3 s tant que non terminal (RG-02).
 * Le backend relit le prestataire à chaque appel — pas d'optimisme ici. */
export function usePaiement(paiementId: number | null) {
  return useQuery({
    queryKey: CLE_PAIEMENT(paiementId ?? 0),
    queryFn: () => statutPaiement(paiementId as number),
    enabled: paiementId !== null,
    refetchInterval: (requete) => {
      const statut = requete.state.data?.statut;
      if (
        statut === "confirmee" ||
        statut === "echouee" ||
        statut === "annulee"
      ) {
        return false; // terminal : on arrête le polling
      }
      return 3_000;
    },
    retry: false,
  });
}

/** Initie (ou reprend) le paiement d'une commande ; le backend renvoie
 * le Paiement complet avec son url_facture. Après succès : les caches
 * commande/commandes sont invalidés (paiement_actif a changé). */
export function useInitierPaiement() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({
      commandeId,
      canal,
    }: {
      commandeId: number;
      canal: CanalPaiement;
    }) => initierPaiement(commandeId, canal),
    onSettled: () => {
      void client.invalidateQueries({ queryKey: ["commande"] });
      void client.invalidateQueries({ queryKey: ["commandes"] });
    },
  });
}

/** Sandbox local : confirme (ou fait échouer) un paiement simulé. */
export function useSimulerPaiement() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({
      paiementId,
      resultat,
    }: {
      paiementId: number;
      resultat: "succes" | "echec";
    }) => simulerPaiement(paiementId, resultat),
    onSettled: (paiement) => {
      if (paiement) {
        client.setQueryData(CLE_PAIEMENT(paiement.id), paiement);
      }
      void client.invalidateQueries({ queryKey: ["commande"] });
      void client.invalidateQueries({ queryKey: ["commandes"] });
    },
  });
}
