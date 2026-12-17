"use client";

// Lot 17 — carte d'une boutique dans l'annuaire public (CDC §15 :
// « Annuaire, profils vendeurs et indicateurs de confiance »). Toute la
// carte est cliquable vers le profil public ; les indicateurs viennent
// du backend (RG-01) — le composant n'en déduit aucun.

import Link from "next/link";
import { urlMedia } from "@/lib/api";
import { formatDateFR } from "@/lib/format";
import type { BoutiquePublique } from "@/types";
import Image from "next/image";

export const LIBELLES_STATUT_BOUTIQUE: Record<string, string> = {
  verifiee: "Vérifiée",
  en_attente: "Vérification en cours",
};

function BadgeConfiance({
  titre,
  explication,
}: {
  titre: string;
  explication: string;
}) {
  return (
    <span
      className="flex items-center gap-1 rounded-full bg-sarcelle-50 px-2 py-0.5 text-[10px] font-bold text-sarcelle-700"
      title={explication}
    >
      <svg
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth={2.5}
        strokeLinecap="round"
        strokeLinejoin="round"
        className="h-3 w-3"
        aria-hidden="true"
      >
        <path d="M4.5 12.75l6 6 9-13.5" />
      </svg>
      {titre}
    </span>
  );
}

export default function CarteBoutique({
  boutique,
}: {
  boutique: BoutiquePublique;
}) {
  const logo = urlMedia(boutique.logo);
  const initiales = boutique.name.trim().slice(0, 2).toUpperCase() || "H";

  return (
    <Link
      href={"/boutiques/" + boutique.slug}
      className="group flex h-full flex-col overflow-hidden rounded-2xl border border-bordure bg-white shadow-sm transition hover:-translate-y-1 hover:shadow-lg hover:shadow-marine-900/5"
    >
      {/* Bandeau logo / initiales — lot 22 : gabarit UNIFORME. Sans ce
          cadre fixe, object-contain dessinait chaque logo à la taille
          propre de son ratio source (un carré paraissait minuscule au
          centre du bandeau, une photo large le remplissait). Le logo vit
          désormais dans la même boîte que le repli « initiales » : toutes
          les cartes affichent exactement le même gabarit, sans
          déformation ; le fond blanc rend lisibles les fichiers
          transparents ou clairs. next/image conservé (width/height). */}
      <div className="flex h-24 items-center justify-center bg-gradient-to-br from-marine-800 via-marine-700 to-sarcelle-700">
        {logo ? (
          <span className="flex h-14 w-14 items-center justify-center overflow-hidden rounded-2xl bg-white p-1 shadow-inner">
            <Image
              src={logo}
              alt={"Logo de " + boutique.name}
              className="h-full w-full object-contain"
              width={192}
              height={96}
            />
          </span>
        ) : (
          <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-white/15 text-xl font-extrabold text-white">
            {initiales}
          </span>
        )}
      </div>

      <div className="flex flex-1 flex-col gap-2 p-4">
        <div className="flex items-start justify-between gap-2">
          <h3 className="text-sm font-extrabold text-marine-900 group-hover:text-sarcelle-700">
            {boutique.name}
          </h3>
          <span
            className={
              "shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold " +
              (boutique.statut === "verifiee"
                ? "bg-sarcelle-50 text-sarcelle-700"
                : "bg-marine-50 text-marine-700")
            }
          >
            {LIBELLES_STATUT_BOUTIQUE[boutique.statut] ?? boutique.statut}
          </span>
        </div>

        <p className="text-xs text-texte-doux">Par {boutique.vendeur}</p>

        {boutique.location ? (
          <p className="flex items-center gap-1.5 text-xs font-semibold text-texte">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={1.8}
              strokeLinecap="round"
              strokeLinejoin="round"
              className="h-3.5 w-3.5 shrink-0 text-sarcelle-600"
              aria-hidden="true"
            >
              <path d="M15 10.5a3 3 0 11-6 0 3 3 0 016 0z" />
              <path d="M19.5 10.5c0 7.142-7.5 11.25-7.5 11.25S4.5 17.642 4.5 10.5a7.5 7.5 0 1115 0z" />
            </svg>
            {boutique.location}
          </p>
        ) : null}

        {boutique.description ? (
          <p className="line-clamp-2 text-xs leading-relaxed text-texte-doux">
            {boutique.description}
          </p>
        ) : null}

        {/* Indicateurs de confiance — badges à plusieurs niveaux (CDC §17). */}
        <div className="mt-1 flex flex-wrap gap-1.5">
          {boutique.telephone_verifie ? (
            <BadgeConfiance
              titre="Téléphone"
              explication="Le numéro du vendeur a été confirmé par code OTP."
            />
          ) : null}
          {boutique.identite_verifiee ? (
            <BadgeConfiance
              titre="Identité"
              explication="La pièce d'identité du vendeur a été contrôlée par l'équipe."
            />
          ) : null}
          {boutique.boutique_controlee ? (
            <BadgeConfiance
              titre="Boutique"
              explication="La boutique a été inspectée par l'équipe Hoolaare."
            />
          ) : null}
        </div>

        <div className="mt-auto flex items-center justify-between border-t border-bordure pt-2.5 text-[11px] font-semibold text-texte-doux">
          <span>
            {boutique.nb_produits} produit{boutique.nb_produits > 1 ? "s" : ""}
          </span>
          <span>Membre depuis le {formatDateFR(boutique.created_at)}</span>
        </div>
      </div>
    </Link>
  );
}
