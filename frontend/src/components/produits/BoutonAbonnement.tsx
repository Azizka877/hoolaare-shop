"use client";

// Lot 40 — « S'abonner » à une boutique : le vendeur est prévenu à
// chaque nouveauté publiée (cloche in-app, type nouveau_produit).
// Visiteur → /connexion ; le vendeur propriétaire reçoit le refus 400.

import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/useAuth";
import {
  messageErreurFavori,
  useBasculerAbonnement,
  useResumeFavoris,
} from "@/hooks/useFavoris";
import { useState } from "react";

export default function BoutonAbonnement({ boutiqueId }: { boutiqueId: number }) {
  const { utilisateur, statut } = useAuth();
  const router = useRouter();
  const bascule = useBasculerAbonnement();
  const [message, setMessage] = useState<string | null>(null);

  const estConnecte = statut === "connecte" && utilisateur !== null;
  const resumeQ = useResumeFavoris(estConnecte);
  const abonne = resumeQ.data?.boutiques.includes(boutiqueId) ?? false;

  function basculer() {
    if (!estConnecte) {
      router.push("/connexion");
      return;
    }
    setMessage(null);
    bascule.mutate(boutiqueId, {
      onError: (erreur) => setMessage(messageErreurFavori(erreur)),
    });
  }

  return (
    <div className="relative">
      <button
        type="button"
        onClick={basculer}
        disabled={bascule.isPending}
        className={
          "flex items-center gap-2 rounded-xl px-5 py-2.5 text-sm font-extrabold shadow-md transition disabled:opacity-60 " +
          (abonne
            ? "bg-sarcelle-600 text-white hover:bg-sarcelle-700"
            : "bg-white text-marine-800 ring-1 ring-bordure hover:text-sarcelle-700")
        }
        aria-pressed={abonne}
        aria-label={abonne ? "Se désabonner de la boutique" : "S'abonner à la boutique"}
      >
        <svg
          viewBox="0 0 24 24"
          fill={abonne ? "currentColor" : "none"}
          stroke="currentColor"
          strokeWidth={1.8}
          strokeLinecap="round"
          strokeLinejoin="round"
          className="h-4 w-4"
          aria-hidden="true"
        >
          <path d="M15.75 6a3.75 3.75 0 11-7.5 0 3.75 3.75 0 017.5 0zM4.501 20.118a7.5 7.5 0 0114.998 0A17.933 17.933 0 0112 21.75c-2.676 0-5.216-.584-7.499-1.632z" />
        </svg>
        {abonne ? "Abonné — nouveautés activées" : "S'abonner aux nouveautés"}
      </button>
      {message ? (
        <p className="absolute top-full mt-1 w-max max-w-60 rounded-lg bg-marine-900 px-3 py-1.5 text-xs font-semibold text-white">
          {message}
        </p>
      ) : null}
    </div>
  );
}