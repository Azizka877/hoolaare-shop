"use client";

// Lot 4 — page catalogue redessinée : hero marine, barre de filtres,
// grille de cartes produits, squelettes de chargement, état vide,
// bannière d'erreur et pagination. Aucun état réseau ici : tout
// vient du hook useCatalogue.

import Link from "next/link";
import CarteProduit from "@/components/produits/CarteProduit";
import { useCatalogue } from "@/hooks/useCatalogue";

const CLASSES_SELECT =
  "rounded-lg border border-bordure bg-white px-3 py-2 text-sm font-medium text-texte transition focus:border-sarcelle-600 focus:outline-none focus:ring-2 focus:ring-sarcelle-600/25";

function SqueletteCarte() {
  return (
    <div className="animate-pulse overflow-hidden rounded-2xl border border-bordure bg-white shadow-sm">
      <div className="aspect-[4/3] w-full bg-marine-50" />
      <div className="space-y-2.5 p-4">
        <div className="h-2.5 w-1/3 rounded-full bg-sarcelle-100" />
        <div className="h-3.5 w-3/4 rounded-full bg-marine-100" />
        <div className="h-5 w-1/2 rounded-full bg-marine-100" />
        <div className="h-3 w-2/5 rounded-full bg-marine-50" />
      </div>
    </div>
  );
}

export default function PageCatalogue() {
  const {
    categories,
    produits,
    total,
    page,
    pagesTotales,
    chargement,
    erreur,
    recherche,
    setRecherche,
    changerPage,
    definirCategorie,
    definirEtat,
    definirTri,
    reinitialiser,
  } = useCatalogue();

  return (
    <>
      {/* --- Hero confiance (lot 9b, maquettes) : la promesse avant le catalogue --- */}
      <section className="border-b border-bordure bg-gradient-to-b from-white via-white to-sarcelle-50/70">
        <div className="mx-auto w-full max-w-6xl px-4 pb-10 pt-6 sm:px-6 sm:pb-14 sm:pt-10">
          <div className="relative max-w-xl">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={2}
              strokeLinecap="round"
              strokeLinejoin="round"
              className="pointer-events-none absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-marine-400"
              aria-hidden="true"
            >
              <path d="M21 21l-5.197-5.197m0 0A7.5 7.5 0 105.196 5.196a7.5 7.5 0 0010.607 10.607z" />
            </svg>
            <input
              type="search"
              value={recherche}
              onChange={(e) => setRecherche(e.target.value)}
              placeholder="Rechercher un produit…"
              aria-label="Rechercher un produit"
              className="w-full rounded-xl border border-bordure bg-white py-3.5 pl-11 pr-4 text-sm text-marine-900 shadow-md shadow-marine-900/5 placeholder:text-texte-doux focus:outline-none focus:ring-2 focus:ring-sarcelle-500"
            />
          </div>
          <p className="mt-6 inline-flex items-center gap-1.5 rounded-full border border-sarcelle-200 bg-sarcelle-50 px-3 py-1 text-xs font-semibold text-sarcelle-700">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={2}
              strokeLinecap="round"
              strokeLinejoin="round"
              className="h-3.5 w-3.5"
              aria-hidden="true"
            >
              <path d="M4.5 12.75l6 6 9-13.5" />
            </svg>
            La marketplace de confiance au Sénégal
          </p>
          <h1 className="mt-4 max-w-2xl text-3xl font-extrabold tracking-tight text-marine-900 sm:text-4xl">
            Achetez et vendez{" "}
            <span className="text-sarcelle-600">en toute confiance.</span>
          </h1>
          <p className="mt-3 max-w-xl text-sm leading-relaxed text-texte-doux sm:text-base">
            Paiement protégé, preuve de préparation, code de remise à la
            livraison et fenêtre d&apos;inspection : votre argent
            n&apos;est versé au vendeur qu&apos;après votre validation. Et le
            vendeur est protégé contre les refus abusifs.
          </p>
          {/* CTA (maquettes) : vers le catalogue, et l'espace vendeur */}
          <div className="mt-6 flex flex-col items-stretch gap-3 sm:flex-row sm:items-center sm:gap-5">
            <a
              href="#catalogue"
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-sarcelle-600 px-6 py-3 text-sm font-extrabold text-white shadow-lg shadow-sarcelle-600/30 transition hover:bg-sarcelle-700"
            >
              Découvrir les produits
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth={2}
                strokeLinecap="round"
                strokeLinejoin="round"
                className="h-4 w-4"
                aria-hidden="true"
              >
                <path d="M19.5 13.5L12 21m0 0l-7.5-7.5M12 21V3" />
              </svg>
            </a>
            <Link
              href="/inscription"
              className="inline-flex items-center justify-center text-sm font-bold text-marine-700 underline decoration-sarcelle-400 decoration-2 underline-offset-4 transition hover:text-sarcelle-700"
            >
              Devenir vendeur
            </Link>
          </div>
        </div>
      </section>

      {/* --- Barre de filtres (chevauche le bas du hero) --- */}
      <section className="relative z-10 mx-auto -mt-7 w-full max-w-6xl px-4 sm:px-6">
        <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-bordure bg-white p-3 shadow-lg shadow-marine-900/5 sm:gap-4 sm:p-4">
          <label className="flex items-center gap-2 text-sm font-semibold text-texte-doux">
            <span className="hidden sm:inline">Catégorie</span>
            <select
              className={CLASSES_SELECT}
              onChange={(e) => definirCategorie(e.target.value)}
              aria-label="Filtrer par catégorie"
            >
              <option value="">Toutes</option>
              {categories.map((c) => (
                <option key={c.id} value={c.slug}>
                  {c.parent ? "— " : ""}
                  {c.name}
                </option>
              ))}
            </select>
          </label>
          <label className="flex items-center gap-2 text-sm font-semibold text-texte-doux">
            <span className="hidden sm:inline">État</span>
            <select
              className={CLASSES_SELECT}
              onChange={(e) => definirEtat(e.target.value as "" | "neuf" | "occasion")}
              aria-label="Filtrer par état"
            >
              <option value="">Neuf et occasion</option>
              <option value="neuf">Neuf</option>
              <option value="occasion">Occasion</option>
            </select>
          </label>
          <label className="flex items-center gap-2 text-sm font-semibold text-texte-doux">
            <span className="hidden sm:inline">Trier par</span>
            <select
              className={CLASSES_SELECT}
              onChange={(e) => definirTri(e.target.value as "" | "price" | "-price")}
              aria-label="Trier les produits"
            >
              <option value="">Plus récents</option>
              <option value="price">Prix croissant</option>
              <option value="-price">Prix décroissant</option>
            </select>
          </label>
          <span className="ml-auto text-sm font-semibold text-texte-doux">
            {chargement ? "…" : `${total} produit${total > 1 ? "s" : ""}`}
          </span>
        </div>
      </section>

      {/* --- Résultats --- */}
      <main
        id="catalogue"
        className="mx-auto w-full max-w-6xl scroll-mt-24 px-4 pb-16 pt-8 sm:px-6"
      >
        {erreur ? (
          <p className="mb-6 rounded-xl bg-red-50 px-4 py-3 text-sm font-medium text-red-700">
            {erreur}
          </p>
        ) : null}

        {chargement ? (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {Array.from({ length: 8 }, (_, i) => (
              <SqueletteCarte key={i} />
            ))}
          </div>
        ) : produits.length === 0 && !erreur ? (
          <div className="flex flex-col items-center rounded-2xl border border-dashed border-marine-200 bg-white px-6 py-16 text-center">
            <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-marine-50">
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth={1.8}
                strokeLinecap="round"
                strokeLinejoin="round"
                className="h-7 w-7 text-marine-400"
                aria-hidden="true"
              >
                <path d="M21 21l-5.197-5.197m0 0A7.5 7.5 0 105.196 5.196a7.5 7.5 0 0010.607 10.607z" />
              </svg>
            </span>
            <h2 className="mt-4 text-base font-bold text-marine-900">
              Aucun produit trouvé
            </h2>
            <p className="mt-1 max-w-sm text-sm text-texte-doux">
              Essayez d&apos;élargir vos critères — ou revenez plus tard, les
              vendeurs publient chaque jour.
            </p>
            <button
              onClick={reinitialiser}
              className="mt-5 rounded-lg bg-marine-700 px-4 py-2 text-sm font-bold text-white transition hover:bg-marine-600"
            >
              Réinitialiser les filtres
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {produits.map((p) => (
              <CarteProduit key={p.id} produit={p} />
            ))}
          </div>
        )}

        {/* --- Pagination --- */}
        {!chargement && pagesTotales > 1 ? (
          <nav
            className="mt-10 flex items-center justify-center gap-4"
            aria-label="Pagination"
          >
            <button
              onClick={() => changerPage(page - 1)}
              disabled={page <= 1}
              className="rounded-lg border border-bordure bg-white px-4 py-2 text-sm font-semibold text-marine-700 transition hover:bg-marine-50 disabled:cursor-not-allowed disabled:opacity-40"
            >
              ← Précédent
            </button>
            <span className="text-sm font-medium text-texte-doux">
              Page {page} sur {pagesTotales}
            </span>
            <button
              onClick={() => changerPage(page + 1)}
              disabled={page >= pagesTotales}
              className="rounded-lg border border-bordure bg-white px-4 py-2 text-sm font-semibold text-marine-700 transition hover:bg-marine-50 disabled:cursor-not-allowed disabled:opacity-40"
            >
              Suivant →
            </button>
          </nav>
        ) : null}
      </main>
    </>
  );
}
