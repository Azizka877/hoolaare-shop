"use client";

// Lot 20 — panneau de filtres avancés du catalogue (CDC §6 : « filtres
// par prix, état, disponibilité, livraison et niveau de vérification »
// ; recherche par mot-clé, catégorie et localisation). L'état vit dans
// useCatalogue : ce composant ne fait que saisir et proposer — aucun
// calcul métier côté client, la liste des villes vient du backend (RG-01).

import { useState } from "react";
import type { FiltresCatalogue } from "@/hooks/useCatalogue";

const CLASSES_CHAMP =
  "w-full rounded-lg border border-bordure bg-white px-3 py-2 text-sm text-texte transition focus:border-sarcelle-600 focus:outline-none focus:ring-2 focus:ring-sarcelle-600/25";

export default function FiltresAvances({
  filtres,
  localisations,
  nbActifs,
  definir,
}: {
  filtres: FiltresCatalogue;
  localisations: string[];
  nbActifs: number;
  definir: (partiel: Partial<FiltresCatalogue>) => void;
}) {
  const [ouvert, setOuvert] = useState(false);

  // Efface UNIQUEMENT les filtres avancés (prix, localisation,
  // disponibilité, vérification) — la recherche et la catégorie
  // de l'utilisateur sont conservées.
  const effacerAvances = () =>
    definir({
      prixMin: "",
      prixMax: "",
      localisation: "",
      disponible: false,
      verifies: false,
    });

  return (
    <div className="mt-3">
      <button
        type="button"
        onClick={() => setOuvert((o) => !o)}
        aria-expanded={ouvert}
        aria-controls="filtres-avances-panneau"
        className={
          "inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-sm font-semibold transition " +
          (nbActifs > 0
            ? "border-sarcelle-600 bg-sarcelle-50 text-sarcelle-700"
            : "border-bordure bg-white text-texte-doux hover:bg-marine-50")
        }
      >
        {/* Entonnoir (Heroicons v2 outline) */}
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={1.8}
          strokeLinecap="round"
          strokeLinejoin="round"
          className="h-4 w-4"
          aria-hidden="true"
        >
          <path d="M12 3c2.755 0 5.455.232 8.083.678.533.09.917.556.917 1.096v1.044a2.25 2.25 0 01-.659 1.591l-5.432 5.432a2.25 2.25 0 00-.659 1.591v2.927a2.25 2.25 0 01-1.244 2.013L9.75 21v-6.568a2.25 2.25 0 00-.659-1.591L3.659 7.409A2.25 2.25 0 013 5.818V4.774c0-.54.384-1.006.917-1.096A48.32 48.32 0 0112 3z" />
        </svg>
        Filtres avancés
        {nbActifs > 0 ? (
          <span
            className="rounded-full bg-sarcelle-600 px-2 py-0.5 text-[11px] font-bold text-white"
            aria-label={
              nbActifs +
              " filtre" +
              (nbActifs > 1 ? "s" : "") +
              " actif" +
              (nbActifs > 1 ? "s" : "")
            }
          >
            {nbActifs}
          </span>
        ) : null}
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={1.8}
          strokeLinecap="round"
          strokeLinejoin="round"
          className={
            "h-3.5 w-3.5 transition-transform " + (ouvert ? "rotate-180" : "")
          }
          aria-hidden="true"
        >
          <path d="M19.5 8.25l-7.5 7.5-7.5-7.5" />
        </svg>
      </button>

      {ouvert ? (
        <div
          id="filtres-avances-panneau"
          className="mt-3 grid grid-cols-1 gap-4 rounded-2xl border border-bordure bg-white p-4 shadow-sm sm:grid-cols-2 lg:grid-cols-4"
        >
          {/* Prix (CDC §6 : filtre par prix) */}
          <div>
            <label
              htmlFor="filtre-prix-min"
              className="block text-xs font-bold uppercase tracking-wide text-texte-doux"
            >
              Prix minimum (FCFA)
            </label>
            <input
              id="filtre-prix-min"
              type="number"
              inputMode="numeric"
              min={0}
              placeholder="0"
              value={filtres.prixMin}
              onChange={(e) => definir({ prixMin: e.target.value.trim() })}
              className={CLASSES_CHAMP + " mt-1.5"}
            />
          </div>
          <div>
            <label
              htmlFor="filtre-prix-max"
              className="block text-xs font-bold uppercase tracking-wide text-texte-doux"
            >
              Prix maximum (FCFA)
            </label>
            <input
              id="filtre-prix-max"
              type="number"
              inputMode="numeric"
              min={0}
              placeholder="100 000"
              value={filtres.prixMax}
              onChange={(e) => definir({ prixMax: e.target.value.trim() })}
              className={CLASSES_CHAMP + " mt-1.5"}
            />
          </div>

          {/* Localisation (CDC §6 : recherche par localisation) —
              la liste vient du backend, jamais codée en dur. */}
          <div>
            <label
              htmlFor="filtre-localisation"
              className="block text-xs font-bold uppercase tracking-wide text-texte-doux"
            >
              Localisation
            </label>
            <select
              id="filtre-localisation"
              value={filtres.localisation}
              onChange={(e) => definir({ localisation: e.target.value })}
              className={CLASSES_CHAMP + " mt-1.5"}
              aria-label="Filtrer par localisation"
            >
              <option value="">Tout le Sénégal</option>
              {localisations.map((ville) => (
                <option key={ville} value={ville}>
                  {ville}
                </option>
              ))}
            </select>
          </div>

          {/* Disponibilité + niveau de vérification (CDC §6) */}
          <div className="space-y-2.5">
            <p className="text-xs font-bold uppercase tracking-wide text-texte-doux">
              Options
            </p>
            <label className="flex items-center gap-2 text-sm font-medium text-texte">
              <input
                type="checkbox"
                checked={filtres.disponible}
                onChange={(e) => definir({ disponible: e.target.checked })}
                className="h-4 w-4 rounded border-bordure accent-sarcelle-600"
              />
              En stock uniquement
            </label>
            <label className="flex items-center gap-2 text-sm font-medium text-texte">
              <input
                type="checkbox"
                checked={filtres.verifies}
                onChange={(e) => definir({ verifies: e.target.checked })}
                className="h-4 w-4 rounded border-bordure accent-sarcelle-600"
              />
              Boutiques vérifiées uniquement
            </label>
          </div>

          <div className="flex items-center justify-between gap-3 text-xs text-texte-doux sm:col-span-2 lg:col-span-4">
            <p>
              Les filtres avancés s&apos;appliquent en plus de la recherche et
              de la catégorie. Les valeurs de prix non numériques sont
              simplement ignorées.
            </p>
            {nbActifs > 0 ? (
              <button
                type="button"
                onClick={effacerAvances}
                className="shrink-0 font-bold text-sarcelle-700 underline underline-offset-2 transition hover:text-sarcelle-600"
              >
                Effacer les filtres avancés
              </button>
            ) : null}
          </div>
        </div>
      ) : null}
    </div>
  );
}
