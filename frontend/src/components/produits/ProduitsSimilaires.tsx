"use client";

// Fonctionnalité n°6 — « autres produits de la même catégorie / boutique »
// sur la fiche produit. La liste vient du backend (mêmes règles de
// visibilité que le catalogue : publiés et disponibles seulement) ; le
// front n'affiche que ce qu'il reçoit, jamais un filtre maison.

import { useQuery } from "@tanstack/react-query";
import CarteProduit from "@/components/produits/CarteProduit";
import { apiJson } from "@/lib/api";
import type { Produit } from "@/types";

async function chargerSimilaires(produitId: number): Promise<Produit[]> {
  return apiJson<Produit[]>(`/catalog/products/${produitId}/similaires/`);
}

export default function ProduitsSimilaires({ produitId }: { produitId: number }) {
  const similairesQ = useQuery({
    queryKey: ["produits-similaires", produitId],
    queryFn: () => chargerSimilaires(produitId),
    staleTime: 60_000,
    retry: false,
  });

  const similaires = similairesQ.data ?? [];
  if (similaires.length === 0) return null; // pas de section vide

  return (
    <section aria-labelledby="titre-similaires" className="mt-3">
      <h2
        id="titre-similaires"
        className="text-sm font-extrabold uppercase tracking-wide text-marine-900"
      >
        Ça pourrait aussi te plaire
      </h2>
      <p className="mt-1 text-xs leading-relaxed text-texte-doux">
        D&apos;autres articles de la même catégorie, choisis parmi les fiches
        publiées.
      </p>
      <div className="mt-4 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
        {similaires.slice(0, 8).map((produit) => (
          <CarteProduit key={produit.id} produit={produit} />
        ))}
      </div>
    </section>
  );
}
