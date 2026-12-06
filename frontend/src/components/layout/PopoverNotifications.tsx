"use client";

// Lot 13 — cloche de notifications de l'en-tête (adapté de Wuro Am).
// Sans bibliothèque externe : popover artisanal (état local + fermeture
// au clic extérieur), icônes SVG inline — mêmes conventions que le chat
// du lot 12 (aucune dep, tokens marine/sarcelle). Chaque notification
// pointe vers une page du front via `url` (ex : /produit/12?chat=1&avec=3)
// : au clic, on marque « lue » puis on navigue.

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import {
  useMarquerLue,
  useNotifications,
  useToutMarquerLu,
} from "@/hooks/use-notifications";
import type { NotificationItem } from "@/types";

/** Différence humaine entre `iso` et maintenant (lot 13). */
function tempsRelatif(iso: string): string {
  const secondes = Math.floor((Date.now() - new Date(iso).getTime()) / 1000);
  if (secondes < 60) return "à l'instant";
  const minutes = Math.floor(secondes / 60);
  if (minutes < 60) return "il y a " + minutes + " min";
  const heures = Math.floor(minutes / 60);
  if (heures < 24) return "il y a " + heures + " h";
  return "il y a " + Math.floor(heures / 24) + " j";
}

function IconeCloche() {
  return (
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
      <path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9" />
      <path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" />
    </svg>
  );
}

function IconeDoubleCoche() {
  return (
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
      <path d="M18 6 7 17l-5-5" />
      <path d="m22 10-7.5 7.5L13 16" />
    </svg>
  );
}

export default function PopoverNotifications() {
  const router = useRouter();
  const [ouvert, setOuvert] = useState(false);
  const conteneurRef = useRef<HTMLDivElement>(null);
  const { data: notifications = [] } = useNotifications();
  const marquerLue = useMarquerLue();
  const toutMarquerLu = useToutMarquerLu();

  const nonLues = notifications.filter((n) => !n.lu);

  // Fermer le panneau au clic extérieur (sans bibliothèque).
  useEffect(() => {
    if (!ouvert) return;
    const fermer = (e: MouseEvent) => {
      if (!conteneurRef.current?.contains(e.target as Node)) {
        setOuvert(false);
      }
    };
    document.addEventListener("mousedown", fermer);
    return () => document.removeEventListener("mousedown", fermer);
  }, [ouvert]);

  function ouvrir(n: NotificationItem) {
    if (!n.lu) marquerLue.mutate(n.id);
    setOuvert(false);
    if (n.url) router.push(n.url);
  }

  return (
    <div ref={conteneurRef} className="relative">
      <button
        type="button"
        onClick={() => setOuvert((o) => !o)}
        className="relative flex h-10 w-10 items-center justify-center rounded-lg text-white transition hover:bg-white/10"
        aria-label={
          "Notifications" +
          (nonLues.length > 0 ? ", " + nonLues.length + " non lue(s)" : "")
        }
        aria-expanded={ouvert}
        title="Notifications"
      >
        <IconeCloche />
        {nonLues.length > 0 && (
          <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-sarcelle-600 px-1 text-[10px] font-extrabold leading-none text-white">
            {nonLues.length > 9 ? "9+" : nonLues.length}
          </span>
        )}
      </button>

      {ouvert && (
        <div className="absolute right-0 z-50 mt-2 w-72 max-w-[calc(100vw-2rem)] overflow-hidden rounded-xl border border-bordure bg-white shadow-xl sm:w-80">
          <div className="flex items-center justify-between border-b border-bordure px-4 py-3">
            <span className="text-sm font-bold text-marine-900">
              Notifications
            </span>
            {nonLues.length > 0 && (
              <button
                type="button"
                onClick={() => toutMarquerLu.mutate()}
                disabled={toutMarquerLu.isPending}
                className="flex items-center gap-1 text-xs font-semibold text-sarcelle-600 transition hover:underline disabled:opacity-50"
              >
                <IconeDoubleCoche />
                Tout marquer lu
              </button>
            )}
          </div>

          <div className="max-h-80 overflow-y-auto">
            {notifications.length === 0 && (
              <p className="px-4 py-8 text-center text-sm text-texte-doux">
                Aucune notification pour l&apos;instant.
              </p>
            )}
            {notifications.map((n) => (
              <button
                key={n.id}
                type="button"
                onClick={() => ouvrir(n)}
                className={
                  "block w-full border-b border-bordure/60 px-4 py-3 text-left transition last:border-0 hover:bg-marine-50 " +
                  (n.lu ? "opacity-60" : "bg-sarcelle-50")
                }
              >
                <p className="text-sm font-semibold text-marine-900">
                  {n.titre}
                </p>
                {n.corps && (
                  <p className="mt-0.5 line-clamp-3 whitespace-pre-line text-xs text-texte-doux">
                    {n.corps}
                  </p>
                )}
                <p className="mt-1 text-[11px] text-texte-doux">
                  {tempsRelatif(n.cree_le)}
                </p>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
