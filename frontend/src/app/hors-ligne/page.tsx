"use client";

import Link from "next/link";

// Niveau 2, item 5 — repli hors-ligne : servi par le service worker
// quand une navigation échoue (pas de réseau, pas de copie en cache).
// Page volontairement sans donnée : elle doit toujours fonctionner
// même avec le réseau coupé.
export default function PageHorsLigne() {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4 px-4 py-16 text-center">
      <span className="flex h-16 w-16 items-center justify-center rounded-2xl bg-sarcelle-600/10 text-sarcelle-600">
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={1.8}
          strokeLinecap="round"
          strokeLinejoin="round"
          className="h-8 w-8"
          aria-hidden="true"
        >
          <path d="M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126zM12 15.75h.007v.008H12v-.008z" />
        </svg>
      </span>
      <h1 className="text-2xl font-extrabold text-texte">
        Vous êtes hors ligne
      </h1>
      <p className="max-w-md text-sm leading-relaxed text-texte-doux">
        Hoolaare Shop a besoin d&apos;une connexion Internet pour afficher le
        catalogue, le panier et vos commandes. Les pages déjà visitées
        restent lisibles pendant la coupure.
      </p>
      <div className="mt-2 flex flex-wrap items-center justify-center gap-3">
        <button
          onClick={() => window.location.reload()}
          className="rounded-lg bg-sarcelle-600 px-4 py-2 text-sm font-bold text-white shadow-md shadow-sarcelle-600/30 transition hover:bg-sarcelle-500"
        >
          Réessayer
        </button>
        <Link
          href="/"
          className="rounded-lg bg-marine-900/5 px-4 py-2 text-sm font-semibold text-texte transition hover:bg-marine-900/10"
        >
          Retour à l&apos;accueil
        </Link>
      </div>
    </div>
  );
}
