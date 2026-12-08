"use client";

// Lot 19 — avis vérifiés (CDC §16 « Review », RG-09) : état serveur
// TanStack Query. La liste est publique ; l'éligibilité ne sonde que
// pour un compte connecté ; la publication invalide les avis, le
// produit (moyenne, RG-01) et l'éligibilité.

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { eligibiliteAvis, listerAvis, publierAvis } from "@/lib/api";

/** Clé de cache des avis d'un produit — exportée pour les invalidations. */
export const CLE_AVIS = (produitId: number) => ["avis", produitId] as const;
export const CLE_ELIGIBILITE = (produitId: number) =>
  ["eligibilite", produitId] as const;

/** Les avis vérifiés d'un produit (page 1, 20 par page — RG-01). */
export function useAvis(produitId: number) {
  return useQuery({
    queryKey: CLE_AVIS(produitId),
    queryFn: () => listerAvis(produitId),
    retry: false,
  });
}

/** RG-09 : peut-il évaluer ce produit, et avec quelle commande ?
 * `actif` évite toute requête pour les visiteurs. */
export function useEligibiliteAvis(produitId: number, actif: boolean) {
  return useQuery({
    queryKey: CLE_ELIGIBILITE(produitId),
    queryFn: () => eligibiliteAvis(produitId),
    enabled: actif,
    retry: false,
  });
}

/** Publie un avis vérifié puis rafraîchit avis + produit + éligibilité. */
export function usePublierAvis(produitId: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (corps: {
      reference: string;
      note: number;
      commentaire?: string;
    }) => publierAvis(produitId, corps),
    onSettled: () => {
      void client.invalidateQueries({ queryKey: CLE_AVIS(produitId) });
      void client.invalidateQueries({ queryKey: CLE_ELIGIBILITE(produitId) });
      // Lot 19b — préfixe volontairement SANS l'identifiant : la fiche
      // produit clé avec l'id STRING de useParams (["produit", "5"])
      // alors que produitId ici est un NOMBRE (["produit", 5]) —
      // TanStack Query ne les considère PAS égaux, et la moyenne
      // affichée restait périmée après publication. Le préfixe
      // ["produit"] matche les deux formes.
      void client.invalidateQueries({ queryKey: ["produit"] });
      void client.invalidateQueries({ queryKey: ["produits"] });
    },
  });
}
