"use client";

// Lot 15 — console d'administration (CDC §9, RG-10) : état serveur via
// TanStack Query. ['admin','overview'] rafraîchit toutes les 30 s
// (compteurs vivants du tableau de bord) et ['admin','litiges'] toutes
// les 15 s (centre de résolution). Les mutations réutilisent le cache du
// lot 10 : trancher invalide le dossier litige, la livraison, la
// commande et les listes — l'acheteur et le vendeur voient la décision
// arriver en direct sur leur page de suivi.
// Le backend reste l'autorité : chaque appel est re-contrôlé RG-10, et
// l'effet financier du tranchement est idempotent côté serveur (RG-06).

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  basculerRegleCommission,
  creerRegleCommission,
  examenLitige,
  fileSignalements,
  litigesAdmin,
  reglesCommission,
  revenusPlateforme,
  trancherLitige,
  trancherSignalement,
  vueEnsembleAdmin,
  type Litige,
  type NouvelleRegleCommission,
} from "@/lib/api";
import {
  CLE_LITIGE,
  CLE_LITIGES_VENDEUR,
  CLE_MES_LITIGES,
} from "@/hooks/useLitige";

export const CLE_VUE_ENSEMBLE = ["admin", "overview"] as const;
export const CLE_LITIGES_ADMIN = ["admin", "litiges"] as const;

/** Compteurs du tableau de bord global (RG-10) — refetch 30 s. */
export function useVueEnsemble(active = true) {
  return useQuery({
    queryKey: CLE_VUE_ENSEMBLE,
    queryFn: vueEnsembleAdmin,
    enabled: active,
    refetchInterval: 30_000,
    retry: false,
  });
}

/** Centre de résolution : tous les litiges (RG-10) — refetch 15 s. */
export function useLitigesAdmin(active = true) {
  return useQuery({
    queryKey: CLE_LITIGES_ADMIN,
    queryFn: litigesAdmin,
    enabled: active,
    refetchInterval: 15_000,
    retry: false,
  });
}

function invalider(
  client: ReturnType<typeof useQueryClient>,
  reference: string,
) {
  void client.invalidateQueries({ queryKey: CLE_LITIGE(reference) });
  void client.invalidateQueries({ queryKey: CLE_MES_LITIGES });
  void client.invalidateQueries({ queryKey: CLE_LITIGES_VENDEUR });
  void client.invalidateQueries({ queryKey: CLE_LITIGES_ADMIN });
  void client.invalidateQueries({ queryKey: ["livraison", reference] });
  void client.invalidateQueries({ queryKey: ["commande"] });
  void client.invalidateQueries({ queryKey: ["commandes"] });
}

/** ADMIN : passe un litige en examen (idempotent RG-06 côté backend). */
export function useExamenLitige() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ reference }: { reference: string }) =>
      examenLitige(reference),
    onSuccess: (litige: Litige) => invalider(client, litige.commande_reference),
  });
}

/** ADMIN : tranche avec une issue fermée + décision MOTIVÉE (RG-10).
 * Re-cliquer sur Trancher après une réussite identique est un no-op
 * serveur propre (RG-06) : le front ne déduit jamais l'effet financier. */
export function useTrancherLitige() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({
      reference,
      issue,
      decision,
    }: {
      reference: string;
      issue: string;
      decision: string;
    }) => trancherLitige(reference, issue, decision),
    onSuccess: (litige: Litige) => invalider(client, litige.commande_reference),
  });
}

// --- Fonctionnalité n°2 : file de modération des signalements (RG-10) -------

export const CLE_SIGNALEMENTS_ADMIN = ["admin", "signalements"] as const;

/** File de modération (RG-10) — refetch 15 s comme les litiges. */
export function useSignalementsAdmin(
  active = true,
  filtres: { statut?: string; cible?: string; motif?: string } = {},
) {
  return useQuery({
    queryKey: [...CLE_SIGNALEMENTS_ADMIN, filtres],
    queryFn: () => fileSignalements(filtres),
    enabled: active,
    refetchInterval: 15_000,
    retry: false,
  });
}

/** ADMIN : trancher un signalement (traiter / rejeter, décision motivée).
 * Un rejeu identique est un no-op côté backend (RG-06) ; le front
 * invalide simplement la file et les compteurs du tableau de bord. */
export function useTrancherSignalement() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({
      id,
      action,
      decisionMotif,
    }: {
      id: number;
      action: "traiter" | "rejeter";
      decisionMotif: string;
    }) => trancherSignalement(id, action, decisionMotif),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: CLE_SIGNALEMENTS_ADMIN });
      void client.invalidateQueries({ queryKey: CLE_VUE_ENSEMBLE });
    },
  });
}

// --- Commissions de la plateforme (feuille de route 4.1, RG-10) -------------

export const CLE_REGLES_COMMISSION = ["admin", "commissions"] as const;
export const CLE_REVENUS_PLATEFORME = ["admin", "commissions", "revenus"] as const;

/** ADMIN : règles de commission (refetch 60 s — tarification, pas de
 * file de travail vivante). */
export function useReglesCommission(active = true) {
  return useQuery({
    queryKey: CLE_REGLES_COMMISSION,
    queryFn: reglesCommission,
    enabled: active,
    refetchInterval: 60_000,
    retry: false,
  });
}

/** ADMIN : revenus de la plateforme — commissions et net vendeurs,
 * calculés côté backend sur les reversements confirmés (refetch 30 s). */
export function useRevenusPlateforme(active = true) {
  return useQuery({
    queryKey: CLE_REVENUS_PLATEFORME,
    queryFn: revenusPlateforme,
    enabled: active,
    refetchInterval: 30_000,
    retry: false,
  });
}

/** ADMIN : créer une règle de commission. Invalide les règles ET les
 * revenus (les futurs reversements utiliseront le nouveau tarif). */
export function useCreerRegleCommission() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (donnees: NouvelleRegleCommission) =>
      creerRegleCommission(donnees),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: CLE_REGLES_COMMISSION });
      void client.invalidateQueries({ queryKey: CLE_REVENUS_PLATEFORME });
    },
  });
}

/** ADMIN : activer / désactiver une règle (idempotent côté backend). */
export function useBasculerRegleCommission() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, is_active }: { id: number; is_active: boolean }) =>
      basculerRegleCommission(id, is_active),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: CLE_REGLES_COMMISSION });
    },
  });
}
