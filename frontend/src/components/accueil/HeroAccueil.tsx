// Lot 14 — hero de confiance en deux colonnes, d'après les maquettes.
// Colonne texte : badge, titre, promesse, CTA, points de preuve et la barre
// de recherche fonctionnelle (reliée au hook useCatalogue via props).
// Colonne visuelle : maquette illustrative d'une commande protégée
// (statut, OTP, badges flottants) — pur affichage, aucune donnée réseau.

"use client";

import Link from "next/link";
import { Icone } from "./icones";
import Reveal from "./Reveal";

const POINTS_PREUVE = [
  "Vendeurs vérifiés à plusieurs niveaux",
  "Avis issus d'achats réels uniquement",
  "Support WhatsApp 7 j/7",
];

const FIL_DU_SUIVI = [
  { label: "Payé", etat: "fait" },
  { label: "Préparé", etat: "fait" },
  { label: "Expédié", etat: "encours" },
  { label: "Livré", etat: "avenir" },
] as const;

interface HeroAccueilProps {
  recherche: string;
  setRecherche: (valeur: string) => void;
  onRechercher: () => void;
}

export default function HeroAccueil({
  recherche,
  setRecherche,
  onRechercher,
}: HeroAccueilProps) {
  return (
    <section className="relative overflow-hidden border-b border-bordure/70 bg-white">
      {/* Formes décoratives d'arrière-plan */}
      <div aria-hidden="true" className="pointer-events-none absolute inset-0">
        <div className="absolute -right-28 -top-28 h-80 w-80 rounded-full bg-sarcelle-50 blur-3xl" />
        <div className="absolute -bottom-32 left-1/3 h-72 w-72 rounded-full bg-amber-50 blur-3xl" />
      </div>

      <div className="relative mx-auto grid w-full max-w-7xl items-center gap-12 px-4 pb-16 pt-12 sm:px-6 lg:grid-cols-2 lg:gap-8 lg:px-8 lg:pb-24 lg:pt-20">
        {/* Colonne texte */}
        <Reveal>
          <form
            className="relative max-w-xl"
            role="search"
            onSubmit={(e) => {
              e.preventDefault();
              onRechercher();
            }}
          >
            {/* La loupe devient un bouton : clic = validation ; la touche
            Entrée soumet le formulaire. Le filtrage temps réel (350 ms)
            continue de fonctionner pendant la saisie. */}
            <button
              type="submit"
              aria-label="Lancer la recherche"
              className="absolute left-1.5 top-1/2 flex h-10 w-10 -translate-y-1/2 items-center justify-center rounded-xl text-marine-400 transition hover:bg-marine-50 hover:text-sarcelle-600"
            >
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth={2}
                strokeLinecap="round"
                strokeLinejoin="round"
                className="h-5 w-5"
                aria-hidden="true"
              >
                <path d="M21 21l-5.197-5.197m0 0A7.5 7.5 0 105.196 5.196a7.5 7.5 0 0010.607 10.607z" />
              </svg>
            </button>
            <input
              type="search"
              value={recherche}
              onChange={(e) => setRecherche(e.target.value)}
              placeholder="Rechercher un produit…"
              aria-label="Rechercher un produit"
              className="w-full rounded-xl border border-bordure bg-white py-3.5 pl-12 pr-4 text-sm text-marine-900 shadow-md shadow-marine-900/5 placeholder:text-texte-doux focus:outline-none focus:ring-2 focus:ring-sarcelle-500"
            />
          </form>

          <span className="mt-6 inline-flex items-center gap-2 rounded-full border border-sarcelle-200 bg-sarcelle-50 px-3.5 py-1.5 text-xs font-semibold text-sarcelle-700">
            <Icone nom="shield-check" className="h-3.5 w-3.5" />
            La marketplace de confiance au Sénégal
          </span>

          <h1 className="mt-5 text-4xl font-extrabold leading-[1.08] tracking-tight text-marine-900 sm:text-5xl">
            Achetez et vendez{" "}
            <span className="bg-gradient-to-r from-sarcelle-600 to-marine-700 bg-clip-text text-transparent">
              en toute confiance.
            </span>
          </h1>

          <p className="mt-5 max-w-xl text-base leading-relaxed text-texte-doux sm:text-lg">
            Paiement protégé, preuve de préparation, code OTP à la livraison et
            fenêtre d&apos;inspection : votre argent n&apos;est versé au vendeur
            qu&apos;après votre validation. Et le vendeur est protégé contre les
            refus abusifs.
          </p>

          <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:items-center sm:gap-5">
            <a
              href="#catalogue"
              className="inline-flex h-12 items-center justify-center gap-2 rounded-full bg-sarcelle-600 px-7 text-sm font-semibold text-white shadow-lg shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
            >
              Découvrir les produits
              <Icone nom="arrow-down" className="h-4 w-4" />
            </a>
            <Link
              href="/inscription"
              className="inline-flex h-12 items-center justify-center rounded-full border border-marine-700/30 bg-white px-7 text-sm font-semibold text-marine-700 transition hover:bg-marine-50"
            >
              Devenir vendeur
            </Link>
          </div>

          <ul className="mt-8 flex flex-col gap-2.5 sm:flex-row sm:flex-wrap sm:gap-x-6">
            {POINTS_PREUVE.map((point) => (
              <li
                key={point}
                className="flex items-center gap-2 text-sm text-texte/75"
              >
                <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-sarcelle-50">
                  <Icone nom="check" className="h-3 w-3 text-sarcelle-600" />
                </span>
                {point}
              </li>
            ))}
          </ul>
        </Reveal>

        {/* Colonne visuelle : maquette de commande protégée (illustration) */}
        <Reveal
          delay={0.15}
          className="relative mx-auto w-full max-w-md lg:max-w-none lg:px-6 lg:pb-6 lg:pt-6"
        >
          <div
            className="relative"
            role="img"
            aria-label="Exemple illustratif d'une commande protégée de la préparation à la validation"
          >
            <div className="rounded-2xl border border-bordure bg-white p-5 shadow-2xl shadow-marine-900/10 sm:p-6">
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold uppercase tracking-wider text-texte-doux">
                  Ma commande · HSL-2481
                </p>
                <span className="inline-flex items-center gap-1.5 rounded-full bg-sarcelle-50 px-2.5 py-1 text-[11px] font-semibold text-sarcelle-700">
                  <Icone nom="lock" className="h-3 w-3" />
                  Fonds protégés
                </span>
              </div>

              <div className="mt-4 flex items-center gap-3 rounded-xl bg-marine-50 p-3">
                <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-sarcelle-50 to-marine-100">
                  <Icone nom="smartphone" className="h-6 w-6 text-marine-700" />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-semibold text-marine-700">
                    Samsung Galaxy A15 — 128 Go
                  </p>
                  <p className="text-xs text-texte-doux">
                    145 000 FCFA · TechDakar
                  </p>
                </div>
                <span className="flex shrink-0 items-center gap-1 rounded-md bg-white px-2 py-1 text-xs font-semibold text-marine-700 shadow-sm">
                  <Icone
                    nom="star"
                    className="h-3 w-3 fill-amber-400 text-amber-400"
                  />
                  4,8
                </span>
              </div>

              {/* Statut de la transaction */}
              <div className="mt-5">
                <div className="flex items-start justify-between">
                  {FIL_DU_SUIVI.map((etape) => (
                    <div
                      key={etape.label}
                      className="relative flex flex-1 flex-col items-center gap-2"
                    >
                      <span
                        className={
                          etape.etat === "fait"
                            ? "flex h-7 w-7 items-center justify-center rounded-full bg-sarcelle-600 text-white"
                            : etape.etat === "encours"
                              ? "flex h-7 w-7 items-center justify-center rounded-full bg-amber-500 text-white ring-4 ring-amber-500/20"
                              : "flex h-7 w-7 items-center justify-center rounded-full bg-marine-50 text-texte-doux"
                        }
                      >
                        {etape.etat === "fait" ? (
                          <Icone nom="check" className="h-4 w-4" />
                        ) : (
                          <span className="h-1.5 w-1.5 rounded-full bg-current" />
                        )}
                      </span>
                      <span
                        className={
                          etape.etat === "avenir"
                            ? "text-[11px] font-medium text-texte-doux"
                            : "text-[11px] font-semibold text-marine-700"
                        }
                      >
                        {etape.label}
                      </span>
                    </div>
                  ))}
                </div>
                {/* Ligne de liaison entre les étapes */}
                <div aria-hidden="true" className="relative -mt-[52px] h-7">
                  <div className="absolute left-[14%] right-[14%] top-1/2 h-0.5 -translate-y-1/2 rounded bg-bordure" />
                  <div className="absolute left-[14%] top-1/2 h-0.5 w-[46%] -translate-y-1/2 rounded bg-sarcelle-600" />
                </div>
              </div>

              <div className="mt-6 rounded-xl border border-dashed border-sarcelle-300/60 bg-sarcelle-50/60 p-3.5">
                <div className="flex items-center justify-between">
                  <p className="flex items-center gap-2 text-xs font-medium text-marine-700">
                    <Icone
                      nom="key-round"
                      className="h-4 w-4 text-sarcelle-600"
                    />
                    Code de remise (OTP)
                  </p>
                  <p className="font-mono text-sm font-bold tracking-[0.3em] text-sarcelle-700">
                    4•8•2•1
                  </p>
                </div>
                <p className="mt-1.5 text-[11px] leading-relaxed text-texte-doux">
                  Communiquez ce code au livreur uniquement à la réception du
                  colis.
                </p>
              </div>

              <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-[11px] text-texte-doux">
                <span className="flex items-center gap-1">
                  <Icone nom="truck" className="h-3.5 w-3.5" />
                  Livraison estimée : demain
                </span>
                <span className="flex items-center gap-1">
                  <Icone nom="timer" className="h-3.5 w-3.5" />
                  Inspection : 48 h
                </span>
              </div>
            </div>

            {/* Badge flottant : vendeur vérifié */}
            <div className="absolute -right-4 -top-9 hidden rounded-xl border border-bordure bg-white px-3.5 py-2.5 shadow-xl shadow-marine-900/10 sm:block">
              <p className="flex items-center gap-2 text-xs font-semibold text-marine-700">
                <Icone
                  nom="badge-check"
                  className="h-4 w-4 text-sarcelle-600"
                />
                Vendeur vérifié
              </p>
              <p className="mt-0.5 flex items-center gap-1 text-[11px] text-texte-doux">
                <Icone nom="map-pin" className="h-3 w-3" />
                TechDakar · Dakar
              </p>
            </div>

            {/* Badge flottant : protection des deux parties */}
            <div className="absolute -bottom-9 -left-4 hidden rounded-xl border border-bordure bg-white px-3.5 py-2.5 shadow-xl shadow-marine-900/10 sm:block">
              <p className="flex items-center gap-2 text-xs font-semibold text-marine-700">
                <Icone
                  nom="shield-check"
                  className="h-4 w-4 text-sarcelle-600"
                />
                Protection des deux parties
              </p>
              <p className="mt-0.5 text-[11px] text-texte-doux">
                Preuves horodatées à chaque étape
              </p>
            </div>
          </div>
        </Reveal>
      </div>
    </section>
  );
}
