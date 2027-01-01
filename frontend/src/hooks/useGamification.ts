"use client";

// Gamification (feuille de route 3.7) : points de fidélité, parrainage
// « code ami » et badges vendeurs — état serveur via TanStack Query.
// Les points de l'acheteur et les badges du vendeur ne changent qu'au
// reversement confirmé (backend = autorité, RG-06) : un staleTime
// modéré suffit, aucune file de travail vivante ici.

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  badgesBoutique,
  lierParrainage,
  mesBadgesVendeur,
  mesPoints,
  monParrainage,
  type VueBadgesVendeur,
} from "@/lib/api";

export const CLE_POINTS = ["points"] as const;
export const CLE_PARRAINAGE = ["parrainage"] as const;
export const CLE_BADGES_VENDEUR = ["badges-vendeur"] as const;
/** Clé paramétrée par le slug de boutique (vitrine publique). */
export const CLE_BADGES_BOUTIQUE = (slug: string) =>
  ["badges-boutique", slug] as const;

/** ACHETEUR : solde, valeur et historique des points de fidélité. */
export function useMesPoints() {
  return useQuery({
    queryKey: CLE_POINTS,
    queryFn: mesPoints,
    staleTime: 2 * 60_000,
    retry: false,
  });
}

/** ACHETEUR : mon code ami, mon parrain et mes filleuls. */
export function useMonParrainage() {
  return useQuery({
    queryKey: CLE_PARRAINAGE,
    queryFn: monParrainage,
    staleTime: 2 * 60_000,
    retry: false,
  });
}

/** ACHETEUR : saisie d'un code ami (une seule fois par compte). */
export function useLierParrainage() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (code_ami: string) => lierParrainage(code_ami),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: CLE_PARRAINAGE });
      void client.invalidateQueries({ queryKey: CLE_POINTS });
    },
  });
}

/** VENDEUR : badges du vendeur connecté, progression complète. */
export function useMesBadgesVendeur(active = true) {
  return useQuery<VueBadgesVendeur>({
    queryKey: CLE_BADGES_VENDEUR,
    queryFn: mesBadgesVendeur,
    enabled: active,
    staleTime: 5 * 60_000,
    retry: false,
  });
}

/** PUBLIC : badges mérités d'une boutique (vitrine). */
export function useBadgesBoutique(slug: string | undefined) {
  return useQuery({
    queryKey: CLE_BADGES_BOUTIQUE(slug ?? ""),
    queryFn: () => badgesBoutique(slug ?? ""),
    enabled: Boolean(slug),
    staleTime: 5 * 60_000,
    retry: false,
  });
}
