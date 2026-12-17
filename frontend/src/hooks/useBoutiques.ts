"use client";

// Lot 17 — pages publiques : annuaire des boutiques + profil vendeur
// public (CDC §15). Conventions TanStack du dépôt : une clé de cache
// stable par (filtres, page) et keepPreviousData pour que la pagination
// ne clignote pas pendant le chargement suivant.

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import {
  annuaireBoutiques,
  boutiquePublique,
  produitsBoutique,
} from "@/lib/api";

/** Clé de cache de l'annuaire — une entrée par (recherche, page). */
export const CLE_ANNUAIRE = (recherche: string, page: number) =>
  ["boutiques", "annuaire", recherche, page] as const;

export function useAnnuaireBoutiques(recherche: string, page: number) {
  return useQuery({
    queryKey: CLE_ANNUAIRE(recherche, page),
    queryFn: () => annuaireBoutiques({ recherche, page }),
    placeholderData: keepPreviousData,
  });
}

/** Clé de cache du profil public d'une boutique. */
export const CLE_BOUTIQUE_PUBLIQUE = (slug: string) =>
  ["boutique", slug] as const;

export function useBoutiquePublique(slug: string) {
  return useQuery({
    queryKey: CLE_BOUTIQUE_PUBLIQUE(slug),
    queryFn: () => boutiquePublique(slug),
    enabled: slug !== "",
    staleTime: 60_000,
  });
}

/** Clé de cache du catalogue publié d'une boutique (filtre `store`). */
export const CLE_PRODUITS_BOUTIQUE = (slug: string, page: number) =>
  ["produits-boutique", slug, page] as const;

export function useProduitsBoutique(slug: string, page: number) {
  return useQuery({
    queryKey: CLE_PRODUITS_BOUTIQUE(slug, page),
    queryFn: () => produitsBoutique(slug, page),
    placeholderData: keepPreviousData,
    enabled: slug !== "",
  });
}
