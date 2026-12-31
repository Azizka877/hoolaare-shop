"use client";

// Lot 6 — espace vendeur avec TanStack Query.
// La boutique ['boutique'] et les produits du vendeur ['mes-produits']
// sont de l'état serveur ; les mutations mettent le cache à jour
// (création/modification de boutique) ou invalident la liste (produits).
// useState reste réservé à l'interface : champs de formulaire, panneaux.

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ajouterMediaProduit,
  archiverProduit,
  changerStatutProduit,
  creerBoutique,
  creerCoupon,
  creerProduit,
  desactiverCoupon,
  listerCategories,
  maBoutique,
  mesCoupons,
  mesProduits,
  modifierBoutique,
  tableauDeBord,
} from "@/lib/api";
import type { DonneesBoutique, DonneesProduit, MetadataVideo } from "@/lib/api";

/** Clés de cache de l'espace vendeur — exportées pour les pages. */
export const CLE_BOUTIQUE = ["boutique"] as const;
export const CLE_MES_PRODUITS = ["mes-produits"] as const;

/** La boutique du vendeur connecté ; null tant qu'il n'en a pas créée. */
export function useMaBoutique() {
  return useQuery({
    queryKey: CLE_BOUTIQUE,
    queryFn: maBoutique,
    staleTime: 2 * 60_000,
    retry: false,
  });
}

/** Catégories du formulaire produit — même clé que le catalogue public :
 * le cache est partagé, aucune requête supplémentaire si déjà visité. */
export function useCategories() {
  return useQuery({
    queryKey: ["categories"],
    queryFn: listerCategories,
    staleTime: 10 * 60_000,
  });
}

/** Tous les produits du vendeur, brouillons inclus (tableau de bord). */
export function useMesProduits() {
  return useQuery({
    queryKey: CLE_MES_PRODUITS,
    queryFn: mesProduits,
    retry: false,
  });
}

/** KPI du tableau de bord (lot 21, CDC §7) — recalculés en base à
 * chaque requête côté backend ; cache court pour limiter les
 * allers-retours sans afficher d'argent périmé. */
export const CLE_TABLEAU_BORD = ["tableau-bord"] as const;

export function useTableauDeBord() {
  return useQuery({
    queryKey: CLE_TABLEAU_BORD,
    queryFn: tableauDeBord,
    staleTime: 30_000,
    retry: false,
  });
}

/** Création : la boutique renvoyée remplace immédiatement le cache —
 * la page bascule du formulaire au tableau de bord sans rechargement. */
export function useCreerBoutique() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (donnees: DonneesBoutique) => creerBoutique(donnees),
    onSuccess: (boutique) => {
      client.setQueryData(CLE_BOUTIQUE, boutique);
    },
  });
}

/** Modification des informations boutique (PATCH /stores/mine/). */
export function useModifierBoutique() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (donnees: DonneesBoutique) => modifierBoutique(donnees),
    onSuccess: (boutique) => {
      client.setQueryData(CLE_BOUTIQUE, boutique);
    },
  });
}

interface DonneesNouveauProduit {
  donnees: DonneesProduit;
  photos: File[];
  video?: File | null;
  /** Feuille de route 2.7 : durée/résolution lues par le navigateur. */
  videoMetadata?: MetadataVideo | null;
}

/** Création du produit puis upload séquentiel des photos
 * (POST /catalog/products/<id>/media/) ; la liste est invalidée quoi
 * qu'il arrive — un échec d'upload laisse le produit visible en liste. */
export function useCreerProduit() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async ({ donnees, photos, video, videoMetadata }: DonneesNouveauProduit) => {
      const produit = await creerProduit(donnees);
      for (let position = 0; position < photos.length; position++) {
        await ajouterMediaProduit(produit.id, photos[position], position);
      }
      // La vidéo (optionnelle) est uploadée après les photos, à la fin,
      // avec ses métadonnées de lecture si le navigateur a su les lire.
      if (video) {
        await ajouterMediaProduit(
          produit.id,
          video,
          photos.length,
          "video",
          videoMetadata ?? undefined,
        );
      }
      return produit;
    },
    onSettled: () => {
      void client.invalidateQueries({ queryKey: CLE_MES_PRODUITS });
      void client.invalidateQueries({ queryKey: CLE_TABLEAU_BORD });
    },
  });
}

/** Changement de statut : publier un brouillon, dépublier un produit… */
export function useChangerStatutProduit() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({
      id,
      statut,
    }: {
      id: number;
      statut: "brouillon" | "publie" | "archive";
    }) => changerStatutProduit(id, statut),
    onSettled: () => {
      void client.invalidateQueries({ queryKey: CLE_MES_PRODUITS });
      void client.invalidateQueries({ queryKey: CLE_TABLEAU_BORD });
    },
  });
}

/** Archivage (soft delete côté backend : jamais de perte de trace). */
export function useArchiverProduit() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => archiverProduit(id),
    onSettled: () => {
      void client.invalidateQueries({ queryKey: CLE_MES_PRODUITS });
      void client.invalidateQueries({ queryKey: CLE_TABLEAU_BORD });
    },
  });
}

// --- Coupons (feuille de route Niveau 2) ------------------------------------

export const CLE_COUPONS = ["coupons"] as const;

/** Les codes promo de MA boutique (+ mutation de création). */
export function useCouponsVendeur() {
  const client = useQueryClient();
  const liste = useQuery({
    queryKey: CLE_COUPONS,
    queryFn: mesCoupons,
    retry: false,
  });
  const creer = useMutation({
    mutationFn: creerCoupon,
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: CLE_COUPONS });
    },
  });
  const desactiver = useMutation({
    mutationFn: desactiverCoupon,
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: CLE_COUPONS });
    },
  });
  return { liste, creer, desactiver, ...liste };
}
