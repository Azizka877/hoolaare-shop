"use client";

// Feuille de route 2.7 — aperçu vidéo dans les résultats de recherche :
// badge « Vidéo » sur les fiches qui en ont une + lecture muette en boucle
// après 350 ms de survol (pas de déclenchement accidentel au passage de
// la souris). La vidéo n'est montée QUE au survol : zéro octet chargé au
// simple scroll de la page — mobile incluse (pas de survol = pas d'aperçu,
// le badge suffit et la fiche produit reste le lecteur).

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import BoutonFavori from "@/components/produits/BoutonFavori";
import { urlMedia } from "@/lib/api";
import { formatFCFA } from "@/lib/format";
import type { MediaProduit, Produit } from "@/types";
import Image from "next/image";

function premiereImage(medias?: MediaProduit[]): string | null {
  if (!medias || medias.length === 0) return null;
  const image = medias.find((m) => m.media_type === "image");
  return urlMedia(image ? image.file : null);
}

/** Ventes flash : la promo active de cette fiche, calculée à l'affichage
 * (prix + pourcentage entier) — null dès qu'elle a expiré. */
function promoActive(produit: Produit): { prix: string; pourcent: number } | null {
  if (!produit.prix_promo) return null;
  if (produit.fin_promo && new Date(produit.fin_promo) <= new Date()) return null;
  const prix = Number(produit.prix_promo);
  const normal = Number(produit.price);
  if (!prix || !normal || prix >= normal) return null;
  return { prix: produit.prix_promo, pourcent: Math.round((1 - prix / normal) * 100) };
}

export default function CarteProduit({ produit }: { produit: Produit }) {
  const image = premiereImage(produit.medias);
  const epuise = !produit.is_available || produit.stock === 0;
  const promo = promoActive(produit);
  const videoApercu =
    produit.medias?.find((m) => m.media_type === "video") ?? null;
  const urlVideoApercu = videoApercu ? urlMedia(videoApercu.file) : null;
  const [survol, setSurvol] = useState(false);
  const minuteur = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Nettoyage du minuteur si la carte disparaît pendant le délai.
  useEffect(() => {
    return () => {
      if (minuteur.current) clearTimeout(minuteur.current);
    };
  }, []);

  function survolDebut() {
    if (!urlVideoApercu) return;
    if (minuteur.current) clearTimeout(minuteur.current);
    minuteur.current = setTimeout(() => setSurvol(true), 350);
  }

  function survolFin() {
    if (minuteur.current) clearTimeout(minuteur.current);
    setSurvol(false);
  }

  const apercuActif = survol && Boolean(urlVideoApercu);

  return (
    <Link
      href={"/produit/" + produit.id}
      className="group flex flex-col t overflow-hidden rounded-2xl border border-bordure bg-white shadow-sm transition duration-200 hover:-translate-y-1 hover:shadow-xl hover:shadow-marine-900/10"
      aria-label={"Voir la fiche de " + produit.title}
      onMouseEnter={survolDebut}
      onMouseLeave={survolFin}
    >
      <div className="relative aspect-[4/3] w-full overflow-hidden bg-marine-50">
        {image ? (
          <Image
            src={image}
            alt={produit.title}
            loading="lazy"
            className={
              "h-full w-full object-cover transition duration-300 group-hover:scale-105 " +
              (apercuActif ? "opacity-0" : "")
            }
            width={1200}
            height={900}
          />
        ) : urlVideoApercu ? (
          /* Fiche avec vidéo mais sans photo : la première image de la
             vidéo sert de vignette (preload="metadata" = juste le cadre,
             pas la lecture) plutôt qu'un placeholder vide. */
          <video
            src={urlVideoApercu}
            className="h-full w-full object-cover"
            muted
            playsInline
            preload="metadata"
            aria-hidden="true"
          />
        ) : (
          <div className="flex h-full w-full items-center justify-center bg-gradient-to-br from-marine-100 via-marine-50 to-sarcelle-50">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={1.5}
              strokeLinecap="round"
              strokeLinejoin="round"
              className="h-12 w-12 text-marine-300"
              aria-hidden="true"
            >
              <path d="M2.25 15.75l5.159-5.159a2.25 2.25 0 013.182 0l5.159 5.159m-1.5-1.5l1.409-1.409a2.25 2.25 0 013.182 0l2.909 2.909M3.75 21h16.5A1.5 1.5 0 0021.75 19.5V4.5A1.5 1.5 0 0020.25 3H3.75A1.5 1.5 0 002.25 4.5v15A1.5 1.5 0 003.75 21z" />
            </svg>
          </div>
        )}
        {apercuActif && urlVideoApercu ? (
          <video
            src={urlVideoApercu}
            className="absolute inset-0 h-full w-full object-cover"
            autoPlay
            muted
            loop
            playsInline
            preload="metadata"
            aria-hidden="true"
          />
        ) : null}
        <span className="absolute left-3 top-3 rounded-full bg-white/95 px-2.5 py-1 text-xs font-bold text-marine-700 shadow-sm">
          {produit.etat === "neuf" ? "Neuf" : "Occasion"}
        </span>
        {epuise ? (
          <span className="absolute right-3 top-3 rounded-full bg-marine-900/85 px-2.5 py-1 text-xs font-bold text-white">
            Épuisé
          </span>
        ) : null}
        {videoApercu && !apercuActif ? (
          <span className="absolute bottom-3 left-3 flex items-center gap-1 rounded-full bg-marine-900/85 px-2.5 py-1 text-xs font-bold text-white shadow-sm">
            <svg
              viewBox="0 0 24 24"
              fill="currentColor"
              className="h-3 w-3"
              aria-hidden="true"
            >
              <path d="M4.5 5.653c0-1.427 1.529-2.33 2.779-1.643l11.54 6.347c1.295.712 1.295 2.573 0 3.286L7.28 19.99c-1.25.687-2.779-.217-2.779-1.643V5.653z" />
            </svg>
            Vidéo
          </span>
        ) : null}
        <BoutonFavori produitId={produit.id} />
      </div>

      <div className="flex flex-1 flex-col gap-1.5 p-4">
        <p className="text-xs font-bold uppercase tracking-wide text-sarcelle-600">
          {produit.categorie}
        </p>
        <h3 className="line-clamp-2 text-sm font-bold leading-snug text-marine-900">
          {produit.title}
        </h3>
        {/* Ventes flash : prix barré + badge remise — la promo expirée
            retombe toute seule sur le prix normal. */}
        {promo ? (
          <p className="flex flex-wrap items-baseline gap-1.5 pt-1">
            <span className="text-lg font-extrabold text-sarcelle-700">
              {formatFCFA(promo.prix)}
            </span>
            <span className="text-xs font-semibold text-texte-doux line-through">
              {formatFCFA(produit.price)}
            </span>
            <span className="rounded-full bg-red-50 px-2 py-0.5 text-[11px] font-extrabold text-red-600">
              −{promo.pourcent} %
            </span>
          </p>
        ) : (
          <p className="pt-1 text-lg font-extrabold text-marine-700">
            {formatFCFA(produit.price)}
          </p>
        )}
        {/* Lot 19 — note du produit (agrégat backend, RG-01) */}
        {produit.nb_avis ? (
          <p className="flex items-center gap-1 text-xs font-bold text-marine-700">
            <span className="text-sarcelle-500">★</span>
            {typeof produit.note_moyenne === "number"
              ? produit.note_moyenne.toFixed(1).replace(".", ",")
              : "—"}
            <span className="font-semibold text-texte-doux">
              ({produit.nb_avis})
            </span>
          </p>
        ) : null}
        <p className="mt-auto flex items-center gap-1.5 text-xs text-texte-doux">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth={1.8}
            strokeLinecap="round"
            strokeLinejoin="round"
            className="h-3.5 w-3.5 shrink-0"
            aria-hidden="true"
          >
            <path d="M13.5 21v-7.5a.75.75 0 01.75-.75h3a.75.75 0 01.75.75V21m-4.5 0H2.36m11.14 0H18m0 0h3.64m-1.39 0V9.349m-16.5 11.65V9.35m0 0a3.001 3.001 0 003.75-.615A3.001 3.001 0 009.75 9.75c.896 0 1.7-.393 2.25-1.016a3.001 3.001 0 002.25 1.016c.896 0 1.7-.393 2.25-1.016a3.001 3.001 0 003.75.614m-16.5 0a3.004 3.004 0 01-.621-4.72L4.318 3.44A1.5 1.5 0 015.378 3h13.243a1.5 1.5 0 011.06.44l1.19 1.189a3 3 0 01-.621 4.72" />
          </svg>
          <span className="truncate">{produit.boutique}</span>
        </p>
      </div>
    </Link>
  );
}
