"use client";

import { useEffect, useState } from "react";

// Événement non standard émis par Chromium quand l'app devient
// installable (manifest + service worker actifs). Typé ici car il ne
// fait pas partie du DOM standard TypeScript.
interface EvenementInstallation extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

// Niveau 2, item 5 — mini-bandeau d'installation mobile. Apparaît quand
// le navigateur juge l'app installable (iOS ne déclenche jamais
// beforeinstallprompt : le bandeau ne s'affiche pas, l'installation
// passe par Partager → « Sur l'écran d'accueil »). Disparaît après
// installation, refus ou fermeture manuelle.
export default function BoutonInstaller() {
  const [evenement, setEvenement] = useState<EvenementInstallation | null>(
    null,
  );
  const [ferme, setFerme] = useState(false);

  useEffect(() => {
    const capture = (e: Event) => {
      e.preventDefault(); // neutralise la bannière native du navigateur
      setEvenement(e as EvenementInstallation);
    };
    const installe = () => setEvenement(null);
    window.addEventListener("beforeinstallprompt", capture);
    window.addEventListener("appinstalled", installe);
    return () => {
      window.removeEventListener("beforeinstallprompt", capture);
      window.removeEventListener("appinstalled", installe);
    };
  }, []);

  if (!evenement || ferme) return null;

  async function installer() {
    if (!evenement) return;
    await evenement.prompt();
    const choix = await evenement.userChoice;
    if (choix.outcome === "accepted") setEvenement(null);
  }

  return (
    <div className="fixed inset-x-3 bottom-3 z-50 mx-auto flex max-w-sm items-center gap-3 rounded-xl border border-marine-950/40 bg-marine-800 p-3 shadow-2xl shadow-marine-950/40 lg:hidden">
      <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-sarcelle-600 text-base font-extrabold text-white">
        H
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-sm font-bold text-white">
          Installer Hoolaare Shop
        </p>
        <p className="truncate text-xs text-white/70">
          Accès direct depuis votre écran d&apos;accueil
        </p>
      </div>
      <button
        onClick={installer}
        className="shrink-0 rounded-lg bg-sarcelle-600 px-3 py-1.5 text-xs font-bold text-white transition hover:bg-sarcelle-500"
      >
        Installer
      </button>
      <button
        onClick={() => setFerme(true)}
        aria-label="Fermer la bannière d'installation"
        className="shrink-0 rounded-lg p-1.5 text-white/70 transition hover:bg-white/10 hover:text-white"
      >
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={2}
          strokeLinecap="round"
          className="h-4 w-4"
          aria-hidden="true"
        >
          <path d="M6 6l12 12M6 18L18 6" />
        </svg>
      </button>
    </div>
  );
}
