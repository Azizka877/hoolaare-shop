"use client";

// Lot 6 — carte d'en-tête de la boutique : bannière, logo (ou initiale),
// nom, statut de vérification et métadonnées. Aucune logique réseau :
// la page lui passe la boutique du cache et le clic « Modifier ».

import Link from "next/link";
import { urlMedia } from "@/lib/api";
import BadgeStatut from "@/components/vendeur/BadgeStatut";
import type { Boutique } from "@/types";
import Image from "next/image";

interface ProprietesPanneauBoutique {
  boutique: Boutique;
  onModifier: () => void;
}

export default function PanneauBoutique({
  boutique,
  onModifier,
}: ProprietesPanneauBoutique) {
  const banniere = urlMedia(boutique.banner);
  const logo = urlMedia(boutique.logo);

  return (
    <section className="overflow-hidden rounded-3xl border border-bordure bg-white shadow-xl shadow-marine-900/5">
      {/* Bannière : image fournie par le vendeur ou dégradé de marque */}
      <div
        className="relative h-32 bg-marine-700 sm:h-40"
        style={
          banniere
            ? {
                backgroundImage: "url(" + banniere + ")",
                backgroundSize: "cover",
                backgroundPosition: "center",
              }
            : undefined
        }
      >
        {!banniere ? (
          <div
            className="pointer-events-none absolute -right-16 -top-16 h-56 w-56 rounded-full bg-sarcelle-500/20 blur-2xl"
            aria-hidden="true"
          />
        ) : null}
      </div>

      <div className="px-5 pb-5 sm:px-6 sm:pb-6">
        <div className="flex flex-wrap items-end gap-x-4 gap-y-2">
          {logo ? (
            // eslint-disable-next-line @next/next/no-img-element
            <Image
              src={logo}
              alt={"Logo " + boutique.name}
              className="-mt-10 h-20 w-20 rounded-2xl border-4 border-white object-cover shadow-md"
            />
          ) : (
            <span className="-mt-10 flex h-20 w-20 items-center justify-center rounded-2xl border-4 border-white bg-sarcelle-600 text-2xl font-extrabold text-white shadow-md">
              {boutique.name.slice(0, 1).toUpperCase()}
            </span>
          )}

          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="truncate text-xl font-extrabold tracking-tight text-marine-900">
                {boutique.name}
              </h2>
              <BadgeStatut statut={boutique.statut} />
            </div>
            <p className="mt-0.5 truncate text-sm text-texte-doux">
              hoolaare.sn/{boutique.slug} ·{" "}
              {boutique.location || "Localisation à préciser"}
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={onModifier}
              className="rounded-xl border border-bordure bg-white px-4 py-2 text-sm font-bold text-marine-700 transition hover:bg-marine-50"
            >
              Modifier
            </button>
            <Link
              href="/"
              className="rounded-xl bg-sarcelle-600 px-4 py-2 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
            >
              Voir le catalogue
            </Link>
          </div>
        </div>

        {boutique.description ? (
          <p className="mt-4 text-sm leading-relaxed text-texte">
            {boutique.description}
          </p>
        ) : null}

        <div className="mt-3 flex flex-wrap gap-x-6 gap-y-1 text-xs text-texte-doux">
          {boutique.phone ? (
            <span>Téléphone : {boutique.phone}</span>
          ) : null}
          <span>Vendeur : {boutique.vendeur}</span>
        </div>
      </div>
    </section>
  );
}
