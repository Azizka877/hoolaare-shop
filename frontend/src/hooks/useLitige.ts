"use client";

// Lot 10 — litiges protégés avec TanStack Query (CDC §9, RG-05/06/08/10).
// ['litige', ref] est de l'ÉTAT SERVEUR : polling 10 s tant que le dossier
// n'est ni clos ni remboursé — l'acheteur, le vendeur et le support
// travaillent sur le même dossier vivant ; tous les statuts affichés
// viennent du backend, jamais déduits côté front.
// Le dépôt de preuves passe par un FormData : le backend valide l'extension,
// la taille et la SIGNATURE BINAIRE du fichier — le front ne peut rien
// contourner, il ne fait que présenter.

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ajouterPieceLitige,
  confirmerRetourRecu,
  litigeCommande,
  litigesVendeur,
  mesLitiges,
  ouvrirLitige,
  repondreLitige,
  type Litige,
  type LitigeListe,
} from "@/lib/api";

/** Clés de cache du litige — exportées pour les pages. */
export const CLE_LITIGE = (reference: string) => ["litige", reference] as const;
export const CLE_MES_LITIGES = ["mes-litiges"] as const;
export const CLE_LITIGES_VENDEUR = ["litiges-vendeur"] as const;

/** Le litige d'une commande (ou 404 sans litige) ; polling 10 s tant que
 * le dossier est actif — la réponse vendeur et la décision support
 * arrivent en direct sur la page de suivi. */
export function useLitige(reference: string, active = true) {
  return useQuery({
    queryKey: CLE_LITIGE(reference),
    queryFn: () => litigeCommande(reference),
    enabled: active && reference !== "",
    refetchInterval: (requete) => {
      const litige = requete.state.data;
      if (!litige) return false;
      const clos = litige.statut === "clos" || litige.statut === "rembourse";
      return clos ? false : 10_000;
    },
    retry: false,
  });
}

/** ACHETEUR : les litiges qu'il a ouverts (admin : tous, RG-10). */
export function useMesLitiges() {
  return useQuery({
    queryKey: CLE_MES_LITIGES,
    queryFn: mesLitiges,
    staleTime: 5_000,
  });
}

/** VENDEUR : les litiges des commandes de ses boutiques. */
export function useLitigesVendeur() {
  return useQuery({
    queryKey: CLE_LITIGES_VENDEUR,
    queryFn: litigesVendeur,
    staleTime: 5_000,
  });
}

function invalidations(
  client: ReturnType<typeof useQueryClient>,
  reference: string
) {
  void client.invalidateQueries({ queryKey: CLE_LITIGE(reference) });
  void client.invalidateQueries({ queryKey: CLE_MES_LITIGES });
  void client.invalidateQueries({ queryKey: CLE_LITIGES_VENDEUR });
  void client.invalidateQueries({ queryKey: ["livraison", reference] });
  void client.invalidateQueries({ queryKey: ["commande"] });
  void client.invalidateQueries({ queryKey: ["commandes"] });
}

/** ACHETEUR : ouvre le litige dans les délais (RG-05) → commande
 * « en_litige », reversement verrouillé — tout est côté backend. */
export function useOuvrirLitige() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({
      reference,
      motif,
      description,
    }: {
      reference: string;
      motif: string;
      description: string;
    }) => ouvrirLitige(reference, motif, description),
    onSuccess: (litige: Litige) => invalidations(client, litige.commande_reference),
  });
}

/** ACHETEUR ou VENDEUR : dépose une preuve sur le dossier. */
export function useAjouterPieceLitige() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({
      reference,
      fichier,
      legende,
    }: {
      reference: string;
      fichier: File;
      legende: string;
    }) => ajouterPieceLitige(reference, fichier, legende),
    onSettled: (_piece, _erreur, variables) => {
      invalidations(client, variables.reference);
    },
  });
}

/** VENDEUR : répond au litige (texte) → statut « en examen ». */
export function useRepondreLitige() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({
      reference,
      texte,
    }: {
      reference: string;
      texte: string;
    }) => repondreLitige(reference, texte),
    onSuccess: (litige: Litige) => invalidations(client, litige.commande_reference),
  });
}

/** VENDEUR : confirme la réception du colis retourné → remboursement
 * confirmé (simulation) puis litige clos — idempotent côté backend. */
export function useConfirmerRetourRecu() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ reference }: { reference: string }) =>
      confirmerRetourRecu(reference),
    onSuccess: (litige: Litige) => invalidations(client, litige.commande_reference),
  });
}

export type { LitigeListe };
