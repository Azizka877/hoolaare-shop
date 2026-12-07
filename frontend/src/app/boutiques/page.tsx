"use client";

// Lot 17 — annuaire public des boutiques (CDC §15 : « Annuaire, profils
// vendeurs et indicateurs de confiance »). Recherche temporisée 350 ms
// (même patron que le catalogue), pagination, états vides explicites.
// Tous les compteurs viennent du backend (RG-01).

import Link from "next/link";
import { useEffect, useState } from "react";
import CarteBoutique from "@/components/public/CarteBoutique";
import { useAnnuaireBoutiques } from "@/hooks/useBoutiques";

const DELAI_FRAPPE_MS = 350;
const BOUTIQUES_PAR_PAGE = 20;

const SOUS_TITRE =
  "Chaque boutique affiche ses indicateurs de confiance : badge de " +
  "vérification, ancienneté et catalogue réel. Le paiement reste " +
  "protégé jusqu'à la livraison.";

const MESSAGE_ERREUR_CHARGEMENT =
  "Impossible de charger l'annuaire (backend allumé ?).";

function SqueletteCarteBoutique() {
  return (
    <div className="animate-pulse overflow-hidden rounded-2xl border border-bordure bg-white shadow-sm">
      <div className="h-24 w-full bg-marine-50" />
      <div className="space-y-2.5 p-4">
        <div className="h-3.5 w-2/3 rounded-full bg-marine-100" />
        <div className="h-3 w-1/3 rounded-full bg-marine-50" />
        <div className="h-3 w-full rounded-full bg-marine-50" />
        <div className="h-3 w-1/2 rounded-full bg-marine-50" />
      </div>
    </div>
  );
}

export default function PageAnnuaireBoutiques() {
  const [saisie, setSaisie] = useState("");
  const [recherche, setRecherche] = useState("");
  const [page, setPage] = useState(1);

  // Recherche temporisée : 350 ms de pause avant de requêter ; tout
  // changement de recherche ramène à la page 1.
  useEffect(() => {
    const minuteur = setTimeout(() => {
      const valeur = saisie.trim();
      if (valeur !== recherche) {
        setRecherche(valeur);
        setPage(1);
      }
    }, DELAI_FRAPPE_MS);
    return () => clearTimeout(minuteur);
  }, [saisie, recherche]);

  const annuaireQ = useAnnuaireBoutiques(recherche, page);
  const boutiques = annuaireQ.data?.results ?? [];
  const total = annuaireQ.data?.count ?? 0;
  const pagesTotales = Math.max(1, Math.ceil(total / BOUTIQUES_PAR_PAGE));

  function changerPage(nouvelle: number) {
    setPage(nouvelle);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  return (
    <main className="mx-auto w-full max-w-6xl px-4 py-10 sm:px-6">
      <header className="text-center">
        <p className="text-xs font-bold uppercase tracking-widest text-sarcelle-600">
          Découvrir
        </p>
        <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-marine-900 sm:text-3xl">
          Les boutiques de la communauté
        </h1>
        <p className="mx-auto mt-3 max-w-2xl text-sm leading-relaxed text-texte-doux">
          {SOUS_TITRE}
        </p>
        <div className="mx-auto mt-6 flex max-w-xl items-center gap-2 rounded-xl border border-bordure bg-white px-4 py-2.5 shadow-sm focus-within:border-sarcelle-600 focus-within:ring-2 focus-within:ring-sarcelle-600/25">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth={1.8}
            strokeLinecap="round"
            strokeLinejoin="round"
            className="h-4 w-4 shrink-0 text-texte-doux"
            aria-hidden="true"
          >
            <path d="M21 21l-5.197-5.197m0 0A7.5 7.5 0 105.196 5.196a7.5 7.5 0 0010.607 10.607z" />
          </svg>
          <input
            type="search"
            value={saisie}
            onChange={(evenement) => setSaisie(evenement.target.value)}
            placeholder="Rechercher une boutique, une localité…"
            className="w-full bg-transparent text-sm text-texte outline-none placeholder:text-texte-doux/70"
            aria-label="Rechercher une boutique"
          />
        </div>
      </header>

      {annuaireQ.isPending ? (
        <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }, (_, i) => (
            <SqueletteCarteBoutique key={i} />
          ))}
        </div>
      ) : annuaireQ.isError ? (
        <div className="mt-10 rounded-2xl border border-bordure bg-white p-8 text-center">
          <p className="text-sm font-bold text-marine-900">
            {MESSAGE_ERREUR_CHARGEMENT}
          </p>
          <Link
            href="/"
            className="mt-3 inline-block text-sm font-bold text-sarcelle-700 underline"
          >
            Retour au catalogue
          </Link>
        </div>
      ) : boutiques.length === 0 ? (
        <div className="mt-10 rounded-2xl border border-bordure bg-white p-8 text-center">
          <p className="text-sm font-bold text-marine-900">
            {recherche
              ? "Aucune boutique ne correspond à cette recherche."
              : "Aucune boutique visible pour le moment."}
          </p>
          <p className="mt-2 text-sm text-texte-doux">
            Les vendeurs apparaissent ici dès la création de leur boutique.
          </p>
          <Link
            href="/inscription"
            className="mt-4 inline-block rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
          >
            Devenir vendeur
          </Link>
        </div>
      ) : (
        <>
          <p className="mt-8 text-xs font-bold uppercase tracking-wide text-texte-doux">
            {total} boutique{total > 1 ? "s" : ""}
          </p>
          <div className="mt-4 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {boutiques.map((boutique) => (
              <CarteBoutique key={boutique.id} boutique={boutique} />
            ))}
          </div>
          {pagesTotales > 1 ? (
            <div className="mt-8 flex items-center justify-center gap-4">
              <button
                type="button"
                onClick={() => changerPage(page - 1)}
                disabled={page <= 1}
                className="rounded-lg border border-bordure bg-white px-4 py-2 text-sm font-bold text-marine-700 transition hover:bg-marine-50 disabled:opacity-40"
              >
                Précédent
              </button>
              <span className="text-sm font-semibold text-texte-doux">
                Page {page} sur {pagesTotales}
              </span>
              <button
                type="button"
                onClick={() => changerPage(page + 1)}
                disabled={page >= pagesTotales}
                className="rounded-lg border border-bordure bg-white px-4 py-2 text-sm font-bold text-marine-700 transition hover:bg-marine-50 disabled:opacity-40"
              >
                Suivant
              </button>
            </div>
          ) : null}
        </>
      )}
    </main>
  );
}
