"use client";

// Lot 40 — le cœur des favoris. Deux gabarits :
//   - « carte »   : pastille absolue posée sur l'image d'une CarteProduit
//   - « fiche »   : bouton texte à côté de « Ajouter au panier »
// Le clic d'un visiteur renvoie à /connexion ; un vendeur qui clique
// sur son propre produit reçoit le refus du backend en retour clair.
// Dans une carte (clic imbriqué dans un Link) : stopPropagation +
// preventDefault pour ne pas naviguer en même temps.

import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/useAuth";
import {
  messageErreurFavori,
  useBasculerFavori,
  useResumeFavoris,
} from "@/hooks/useFavoris";
import { useState } from "react";

function CheminCoeur({ rempli }: { rempli: boolean }) {
  return rempli ? (
    <svg viewBox="0 0 24 24" fill="currentColor" className="h-5 w-5" aria-hidden="true">
      <path d="M11.645 20.91l-.007-.003-.022-.012a15.247 15.247 0 01-.383-.218 25.18 25.18 0 01-4.244-3.17C4.688 15.36 2.25 12.174 2.25 8.25 2.25 5.322 4.714 3 7.688 3A5.5 5.5 0 0112 5.052 5.5 5.5 0 0116.313 3c2.973 0 5.437 2.322 5.437 5.25 0 3.925-2.438 7.111-4.739 9.256a25.175 25.175 0 01-4.244 3.17 15.247 15.247 0 01-.383.219l-.022.012-.007.004-.003.001a.752.752 0 01-.704 0l-.003-.001z" />
    </svg>
  ) : (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      className="h-5 w-5"
      aria-hidden="true"
    >
      <path d="M21 8.25c0-2.485-2.099-4.5-4.688-4.5-1.935 0-3.597 1.126-4.312 2.733-.715-1.607-2.377-2.733-4.313-2.733C5.1 3.75 3 5.765 3 8.25c0 7.22 9 12 9 12s9-4.78 9-12z" />
    </svg>
  );
}

export default function BoutonFavori({
  produitId,
  variante = "carte",
}: {
  produitId: number;
  variante?: "carte" | "fiche";
}) {
  const { utilisateur, statut } = useAuth();
  const router = useRouter();
  const bascule = useBasculerFavori();
  const [message, setMessage] = useState<string | null>(null);

  const estConnecte = statut === "connecte" && utilisateur !== null;
  // Requête partagée et dédupliquée : toutes les cartes d'une page
  // n'émettent qu'UN SEUL appel /favorites/resume/ (TanStack Query).
  const resumeQ = useResumeFavoris(estConnecte);
  const actif = resumeQ.data?.produits.includes(produitId) ?? false;

  function basculer(evenement: React.MouseEvent) {
    evenement.preventDefault();
    evenement.stopPropagation();
    if (!estConnecte) {
      router.push("/connexion");
      return;
    }
    setMessage(null);
    bascule.mutate(produitId, {
      onError: (erreur) => {
        // Le cas 400 : un vendeur qui met son propre produit en favori.
        setMessage(messageErreurFavori(erreur));
      },
    });
  }

  if (variante === "fiche") {
    return (
      <div className="relative">
        <button
          type="button"
          onClick={basculer}
          disabled={bascule.isPending}
          className={
            "flex w-full items-center justify-center gap-2 rounded-xl border px-5 py-3 text-sm font-extrabold transition disabled:opacity-60 " +
            (actif
              ? "border-sarcelle-600 bg-sarcelle-50 text-sarcelle-700 hover:bg-sarcelle-100"
              : "border-bordure bg-white text-marine-700 hover:border-sarcelle-400 hover:text-sarcelle-700")
          }
          aria-pressed={actif}
          aria-label={actif ? "Retirer des favoris" : "Ajouter aux favoris"}
        >
          <CheminCoeur rempli={actif} />
          {actif ? "Dans mes favoris" : "Favoris"}
        </button>
        {message ? (
          <p className="absolute top-full mt-1 w-max max-w-56 rounded-lg bg-marine-900 px-3 py-1.5 text-xs font-semibold text-white">
            {message}
          </p>
        ) : null}
      </div>
    );
  }

  return (
    <button
      type="button"
      onClick={basculer}
      disabled={bascule.isPending}
      className={
        "absolute bottom-3 right-3 z-10 flex h-9 w-9 items-center justify-center rounded-full shadow-md transition disabled:opacity-60 " +
        (actif
          ? "bg-sarcelle-600 text-white"
          : "bg-white/95 text-marine-700 hover:bg-white hover:text-sarcelle-700")
      }
      aria-pressed={actif}
      aria-label={actif ? "Retirer des favoris" : "Ajouter aux favoris"}
    >
      <CheminCoeur rempli={actif} />
    </button>
  );
}