"use client";

// Lot 5 — disposition partagée des pages d'authentification.
// Carte double colonne : panneau de marque marine (gauche, compact sur
// mobile) + zone de formulaire (droite). Les pages passent leur titre
// et leur formulaire en children — aucune logique réseau ici.

import Link from "next/link";
import { NOM_APPLICATION, SLOGAN } from "@/config";

const POINTS_CONFIANCE = [
  {
    titre: "Paiement sous séquestre",
    detail: "Vos fonds restent protégés jusqu'à la confirmation de livraison.",
  },
  {
    titre: "Vendeurs vérifiés",
    detail: "Les boutiques sont contrôlées avant de pouvoir vendre.",
  },
  {
    titre: "Livraison suivie",
    detail: "Chaque étape laisse une preuve horodatée.",
  },
];

function LogoPanneau() {
  return (
    <Link href="/" className="inline-flex items-center gap-2.5">
      <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-sarcelle-600 text-white shadow-md shadow-sarcelle-950/30">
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
          <path d="M15.75 10.5V6a3.75 3.75 0 1 0-7.5 0v4.5" />
          <path d="M19.606 8.507l1.36 12.093A1.125 1.125 0 0 1 19.85 21.8H4.15a1.125 1.125 0 0 1-1.117-1.2l1.36-12.093A1.125 1.125 0 0 1 5.51 7.5h12.98c.576 0 1.059.435 1.117 1.007Z" />
        </svg>
      </span>
      <span className="text-lg font-extrabold tracking-tight text-white">
        Hoolaare
        <span className="text-sarcelle-400">&nbsp;Shop</span>
      </span>
    </Link>
  );
}

interface ProprietesDispositionAuth {
  titre: string;
  sousTitre: string;
  children: React.ReactNode;
}

export default function DispositionAuth({
  titre,
  sousTitre,
  children,
}: ProprietesDispositionAuth) {
  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-8 sm:py-12">
      <div className="overflow-hidden rounded-3xl border border-bordure bg-white shadow-xl shadow-marine-900/5 lg:grid lg:grid-cols-[5fr_6fr]">
        {/* Panneau de marque — bande marine, signature du CDC */}
        <aside className="relative overflow-hidden bg-marine-700 p-7 sm:p-10 lg:p-12">
          <div
            className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-sarcelle-500/20 blur-2xl"
            aria-hidden="true"
          />
          <div
            className="pointer-events-none absolute -bottom-28 -left-20 h-72 w-72 rounded-full bg-marine-500/40 blur-2xl"
            aria-hidden="true"
          />

          <div className="relative">
            <LogoPanneau />
            <p className="mt-5 max-w-sm text-xl font-extrabold leading-snug text-white sm:text-2xl">
              Achetez sereinement.
              <br />
              Vendez en confiance.
            </p>

            <ul className="mt-8 space-y-4 sm:mt-10">
              {POINTS_CONFIANCE.map((point) => (
                <li key={point.titre} className="flex gap-3">
                  <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-sarcelle-500/25 text-sarcelle-300">
                    <svg
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth={2.4}
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      className="h-3.5 w-3.5"
                      aria-hidden="true"
                    >
                      <path d="M4.5 12.75l6 6 9-13.5" />
                    </svg>
                  </span>
                  <div>
                    <p className="text-sm font-bold text-white">
                      {point.titre}
                    </p>
                    <p className="mt-0.5 text-sm leading-snug text-marine-100/90">
                      {point.detail}
                    </p>
                  </div>
                </li>
              ))}
            </ul>

            <p className="mt-8 hidden text-xs text-marine-200/70 lg:block">
              {NOM_APPLICATION} — {SLOGAN.toLowerCase()}.
            </p>
          </div>
        </aside>

        {/* Zone de formulaire */}
        <div className="p-6 sm:p-10 lg:p-12">
          <h1 className="text-2xl font-extrabold tracking-tight text-marine-900">
            {titre}
          </h1>
          <p className="mt-1.5 text-sm leading-snug text-texte-doux">
            {sousTitre}
          </p>
          {children}
        </div>
      </div>
    </div>
  );
}
