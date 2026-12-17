"use client";

// Modale réutilisable aux couleurs du site.
// - Voile sombre flouté : fermeture au clic extérieur ou touche Échap ;
// - Feuille plein écran sur mobile, boîte centrée dès sm ;
// - En-tête sur le dégradé verdâtre très fin repris de l'accueil ;
// - Corps défilable : le contenu reste accessible quel que soit l'écran ;
// - Accessibilité : role="dialog", aria-modal, focus posé sur la boîte.
// Aucune logique réseau : la page passe le contenu (children) et onFermer.

import { useEffect, useRef } from "react";
import type { ReactNode } from "react";

interface ProprietesModale {
  ouverte: boolean;
  onFermer: () => void;
  titre: string;
  sousTitre?: string;
  children: ReactNode;
}

export default function Modale({
  ouverte,
  onFermer,
  titre,
  sousTitre,
  children,
}: ProprietesModale) {
  const boite = useRef<HTMLDivElement>(null);

  // Pendant l'ouverture : Échap ferme, le scroll de fond est verrouillé,
  // le focus est posé sur la boîte (lecture clavier et lecteurs d'écran).
  useEffect(() => {
    if (!ouverte) return;
    const surTouche = (e: KeyboardEvent) => {
      if (e.key === "Escape") onFermer();
    };
    document.addEventListener("keydown", surTouche);
    const debordementAvant = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    boite.current?.focus();
    return () => {
      document.removeEventListener("keydown", surTouche);
      document.body.style.overflow = debordementAvant;
    };
  }, [ouverte, onFermer]);

  if (!ouverte) return null;

  return (
    <div
      className="animation-modale-voile fixed inset-0 z-50 flex items-end justify-center bg-marine-950/55 backdrop-blur-sm sm:items-center sm:p-6"
      onClick={onFermer}
    >
      <div
        ref={boite}
        role="dialog"
        aria-modal="true"
        aria-label={titre}
        tabIndex={-1}
        onClick={(e) => e.stopPropagation()}
        className="animation-modale-boite w-full max-w-lg overflow-hidden rounded-t-3xl border border-bordure bg-white shadow-2xl shadow-marine-900/30 outline-none sm:rounded-3xl"
      >
        {/* En-tête : même dégradé verdâtre fin que les accents de l'accueil */}
        <div className="flex items-start gap-3 bg-gradient-to-br from-sarcelle-50 to-marine-100 px-6 py-5">
          <div className="min-w-0 flex-1">
            <h2 className="text-lg font-extrabold tracking-tight text-marine-900">
              {titre}
            </h2>
            {sousTitre ? (
              <p className="mt-0.5 text-xs leading-relaxed text-texte-doux">
                {sousTitre}
              </p>
            ) : null}
          </div>
          <button
            type="button"
            onClick={onFermer}
            aria-label="Fermer"
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-white/70 text-marine-700 transition hover:bg-white hover:text-marine-900"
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
              <path d="M6 6l12 12M6 18L18 6" />
            </svg>
          </button>
        </div>

        {/* Corps défilable (formulaires longs sur petits écrans) */}
        <div className="max-h-[82vh] overflow-y-auto px-6 py-5 sm:max-h-[75vh]">
          {children}
        </div>
      </div>
    </div>
  );
}
