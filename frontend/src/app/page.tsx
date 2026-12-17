"use client";

// Lot 14 — page d'accueil complète, d'après les maquettes validées :
// hero de confiance (avec maquette de commande illustrative), barre des
// garanties, catégories populaires (VRAIES catégories du backend), catalogue
// fonctionnel (recherche, filtres, cartes, pagination — tout vient du hook
// useCatalogue, lot 4), puis « comment ça marche » et appel aux vendeurs.

import CarteProduit from "@/components/produits/CarteProduit";
import HeroAccueil from "@/components/accueil/HeroAccueil";
import BarreConfiance from "@/components/accueil/BarreConfiance";
import CategoriesPopulaires from "@/components/accueil/CategoriesPopulaires";
import CommentCaMarche from "@/components/accueil/CommentCaMarche";
import AppelVendeur from "@/components/accueil/AppelVendeur";
import FiltresAvances from "@/components/accueil/FiltresAvances";
import Reveal from "@/components/accueil/Reveal";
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

export default function PageAccueil() {
  const {
    categories,
    localisations,
    produits,
    total,
    page,
    pagesTotales,
    chargement,
    erreur,
    filtres,
    recherche,
    setRecherche,
    changerPage,
    definirCategorie,
    definirEtat,
    definirTri,
    definirAvances,
    nbFiltresAvances,
    reinitialiser,
  } = useCatalogue();

  // Depuis les tuiles « Catégories populaires » : applique le filtre et
  // amène le catalogue dans le champ de vision.
  const choisirCategorie = (slug: string) => {
    definirCategorie(slug);
    document
      .getElementById("catalogue")
      ?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <>
      <HeroAccueil
        recherche={recherche}
        setRecherche={setRecherche}
        onRechercher={() =>
          document
            .getElementById("catalogue")
            ?.scrollIntoView({ behavior: "smooth" })
        }
      />
      <BarreConfiance />
      <CategoriesPopulaires
        categories={categories}
        onChoisir={choisirCategorie}
      />

      {/* --- Catalogue fonctionnel (lot 4, habillage maquettes lot 14) --- */}
      <section className="bg-fond">
        <div className="mx-auto w-full max-w-6xl px-4 pt-10 sm:px-6">
          <Reveal className="max-w-2xl">
            <p className="text-xs font-bold uppercase tracking-widest text-sarcelle-600">
              Sélection du moment
            </p>
            <h2 className="mt-2 text-2xl font-bold tracking-tight text-marine-900 sm:text-3xl">
              Produits en vedette
            </h2>
            <p className="mt-2 text-sm text-texte-doux sm:text-base">
              Des annonces vérifiées de boutiques sénégalaises : chaque commande
              est protégée du paiement jusqu&apos;à votre validation.
            </p>
          </Reveal>

          {/* Barre de filtres */}
          <Reveal delay={0.08}>
            <div
              id="catalogue"
              className="mt-7 flex scroll-mt-24 flex-wrap items-center gap-3 rounded-2xl border border-bordure bg-white p-3 shadow-lg shadow-marine-900/5 sm:gap-4 sm:p-4"
            >
              <label className="flex items-center gap-2 text-sm font-semibold text-texte-doux">
                <span className="hidden sm:inline">Catégorie</span>
                <select
                  className={CLASSES_SELECT}
                  value={filtres.categorie}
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
                  value={filtres.etat}
                  onChange={(e) =>
                    definirEtat(e.target.value as "" | "neuf" | "occasion")
                  }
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
                  value={filtres.tri}
                  onChange={(e) =>
                    definirTri(e.target.value as "" | "price" | "-price")
                  }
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
          </Reveal>

          {/* Lot 20 — filtres avancés (CDC §6) : prix, localisation,
              disponibilité, niveau de vérification. Le panneau gère
              son propre état d'ouverture ; les valeurs vivent dans
              useCatalogue, comme les filtres simples. */}
          <FiltresAvances
            filtres={filtres}
            localisations={localisations}
            nbActifs={nbFiltresAvances}
            definir={definirAvances}
          />
        </div>

        {/* Résultats */}
        <div
          className="mx-auto w-full max-w-6xl px-4 pb-16 pt-8 sm:px-6"
          aria-label="Résultats du catalogue"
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
              <h3 className="mt-4 text-base font-bold text-marine-900">
                Aucun produit trouvé
              </h3>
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

          {/* Pagination */}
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
        </div>
      </section>

      <CommentCaMarche />
      <AppelVendeur />
    </>
  );
}
