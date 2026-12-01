"use client";

// Lot 5 — champ de formulaire réutilisable des pages d'authentification.
// Un seul style de saisie dans tout le projet : bordure douce, focus
// sarcelle en anneau, placeholders discrets.

import { forwardRef } from "react";

interface ProprietesChamp
  extends React.InputHTMLAttributes<HTMLInputElement> {
  label: string;
  aide?: string;
}

export const Champ = forwardRef<HTMLInputElement, ProprietesChamp>(
  function Champ({ label, aide, ...props }, ref) {
    return (
      <label className="block">
        <span className="mb-1.5 block text-sm font-bold text-marine-900">
          {label}
        </span>
        <input
          ref={ref}
          {...props}
          className="w-full rounded-xl border border-bordure bg-white px-4 py-2.5 text-sm text-marine-900 transition placeholder:text-texte-doux/60 focus:border-sarcelle-600 focus:outline-none focus:ring-4 focus:ring-sarcelle-600/15"
        />
        {aide ? (
          <span className="mt-1 block text-xs text-texte-doux">{aide}</span>
        ) : null}
      </label>
    );
  }
);

// Variante zone de saisieOTP : lettres espacées, centré.
export const ChampCode = forwardRef<
  HTMLInputElement,
  React.InputHTMLAttributes<HTMLInputElement>
>(function ChampCode(props, ref) {
  return (
    <input
      ref={ref}
      {...props}
      className="w-full rounded-xl border border-bordure bg-white px-4 py-2.5 text-center text-lg font-bold tracking-[0.4em] text-marine-900 transition placeholder:font-normal placeholder:tracking-normal placeholder:text-texte-doux/60 focus:border-sarcelle-600 focus:outline-none focus:ring-4 focus:ring-sarcelle-600/15"
    />
  );
});

// Bannière d'erreur sémantique (rouge discret, coins doux).
export function BanniereErreur({ message }: { message: string }) {
  return (
    <p
      role="alert"
      className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-semibold text-red-800"
    >
      {message}
    </p>
  );
}

// Bannière de succès aux couleurs de la marque.
export function BanniereSucces({ message }: { message: string }) {
  return (
    <p
      role="status"
      className="rounded-xl border border-sarcelle-200 bg-sarcelle-50 px-4 py-3 text-sm font-semibold text-sarcelle-800"
    >
      {message}
    </p>
  );
}
