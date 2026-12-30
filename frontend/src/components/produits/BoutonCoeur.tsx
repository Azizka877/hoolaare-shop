"use client";



import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useBasculerFavori } from "@/hooks/useFavoris";
import { obtenirAccess, statutFavori } from "@/lib/api";

export default function BoutonCoeur({ produitId }: { produitId: number }) {
  const router = useRouter();
  const basculeQ = useBasculerFavori();
  const [favori, setFavori] = useState(false);
  const connecte = obtenirAccess() !== null;

  // État initial : une seule lecture au montage (et quand l'id change).
  useEffect(() => {
    if (!connecte) return;
    let vivant = true;
    statutFavori(produitId)
      .then((reponse) => {
        if (vivant) setFavori(reponse.favori);
      })
      .catch(() => {
        // Pas grave : le cœur démarre éteint, un clic le rallumera.
      });
    return () => {
      vivant = false;
    };
  }, [connecte, produitId]);

  function basculer() {
    if (!connecte) {
      router.push("/connexion");
      return;
    }
    setFavori((f) => !f); // retour visuel immédiat, corrigé par la réponse
    basculeQ.mutate(produitId, {
      onSuccess: (reponse) => setFavori(reponse.favori),
      onError: () => setFavori((f) => !f), // rollback si l'appel échoue
    });
  }

  return (
    <button
      type="button"
      onClick={basculer}
      disabled={basculeQ.isPending}
      aria-pressed={favori}
      aria-label={
        favori
          ? "Retirer ce produit de tes favoris"
          : "Ajouter ce produit à tes favoris"
      }
      title={favori ? "Retirer des favoris" : "Ajouter aux favoris"}
      className={
        "flex h-11 w-11 shrink-0 items-center justify-center rounded-full border transition disabled:cursor-wait " +
        (favori
          ? "border-red-200 bg-red-50 text-red-600"
          : "border-bordure bg-white text-marine-400 hover:border-red-200 hover:text-red-500")
      }
    >
      <svg
        viewBox="0 0 24 24"
        fill={favori ? "currentColor" : "none"}
        stroke="currentColor"
        strokeWidth={1.8}
        strokeLinecap="round"
        strokeLinejoin="round"
        className="h-5 w-5"
        aria-hidden="true"
      >
        <path d="M21 8.25c0-2.485-2.099-4.5-4.688-4.5-1.935 0-3.597 1.126-4.312 2.733-.715-1.607-2.377-2.733-4.313-2.733C5.1 3.75 3 5.765 3 8.25c0 7.22 9 12 9 12s9-4.78 9-12Z" />
      </svg>
    </button>
  );
}