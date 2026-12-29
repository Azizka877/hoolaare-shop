"use client";

// Fonctionnalité n°1 — page « Mes favoris » (CDC §5.2 : « sauvegarder un
// produit » + « suivre une boutique »). Deux onglets : Produits (cœurs)
// et Boutiques (abonnements). Toutes les données viennent du backend
// (RG-01) : le prix et la disponibilité sont RELUS du produit à chaque
// affichage — un favori n'est PAS une réservation de stock.

import Link from "next/link";
import Image from "next/image";
import { useState } from "react";
import { BanniereErreur } from "@/components/auth/Champ";
import { useProfil } from "@/hooks/useAuth";
import {
  useBasculerAbonnement,
  useBasculerFavori,
  useBoutiquesSuivies,
  useFavoris,
} from "@/hooks/useFavoris";
// Convention du projet : l'aide messageErreur vit dans usePanier et
// sert à toutes les pages acheteur (panier, litiges, commandes…).
import { messageErreur } from "@/hooks/usePanier";
import { urlMedia } from "@/lib/api";
import { formatFCFA } from "@/lib/format";
import type { BoutiqueSuivie, FavoriItem } from "@/types";

type Onglet = "produits" | "boutiques";

const ICON_CŒUR = (
  <svg
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth={1.8}
    strokeLinecap="round"
    strokeLinejoin="round"
    className="h-12 w-12"
    aria-hidden="true"
  >
    <path d="M21 8.25c0-2.485-2.099-4.5-4.688-4.5-1.935 0-3.597 1.126-4.312 2.733-.715-1.607-2.377-2.733-4.313-2.733C5.1 3.75 3 5.765 3 8.25c0 7.22 9 12 9 12s9-4.78 9-12Z" />
  </svg>
);

const ICON_BOUTIQUE = (
  <svg
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth={1.8}
    strokeLinecap="round"
    strokeLinejoin="round"
    className="h-12 w-12"
    aria-hidden="true"
  >
    <path d="M13.5 21v-7.5a.75.75 0 01.75-.75h3a.75.75 0 01.75.75V21m-4.5 0H2.36m11.14 0H18m0 0h3.64m-1.39 0V9.349m-16.5 11.65V9.35m0 0a3.001 3.001 0 003.75-.615A3.001 3.001 0 009.75 9.75c.896 0 1.7-.393 2.25-1.016a3.001 3.001 0 002.25 1.016c.896 0 1.7-.393 2.25-1.016a3.001 3.001 0 003.75.614m-16.5 0a3.004 3.004 0 01-.621-4.72L4.318 3.44A1.5 1.5 0 015.378 3h13.243a1.5 1.5 0 011.06.44l1.19 1.189a3 3 0 01-.621 4.72" />
  </svg>
);

function premiereImage(medias?: { media_type: string; file: string }[]) {
  if (!medias || medias.length === 0) return null;
  const image = medias.find((m) => m.media_type === "image");
  return urlMedia(image ? image.file : null);
}

/** Carte d'un favori : photo, titre, prix à jour, boutique, bouton
 * retirer. Produit dépublié/épuisé → grisée + badge « Plus disponible »,
 * pas de retrait silencieux (l'acheteur garde la trace de ce qu'il
 * suivait) ; un clic ouvre quand même la fiche (état réel du produit). */
function CarteFavori({
  favori,
  onRetirer,
  occupe,
}: {
  favori: FavoriItem;
  onRetirer: () => void;
  occupe: boolean;
}) {
  const produit = favori.produit;
  const image = premiereImage(produit.medias);
  const indisponible =
    produit.statut !== "publie" || !produit.is_available || produit.stock === 0;

  return (
    <div
      className={
        "group relative overflow-hidden rounded-2xl border border-bordure bg-white shadow-sm transition duration-200 hover:shadow-lg " +
        (indisponible ? "opacity-70" : "")
      }
    >
      <Link href={"/produit/" + produit.id} className="block">
        <div className="relative aspect-[4/3] w-full overflow-hidden bg-marine-50">
          {image ? (
            <Image
              src={image}
              alt={produit.title}
              loading="lazy"
              className="h-full w-full object-cover transition duration-300 group-hover:scale-105"
              width={1200}
              height={900}
            />
          ) : (
            <div className="flex h-full w-full items-center justify-center bg-gradient-to-br from-marine-100 via-marine-50 to-sarcelle-50">
              {ICON_CŒUR}
            </div>
          )}
          <span className="absolute left-3 top-3 rounded-full bg-white/95 px-2.5 py-1 text-xs font-bold text-marine-700 shadow-sm">
            {produit.etat === "neuf" ? "Neuf" : "Occasion"}
          </span>
          {indisponible ? (
            <span className="absolute right-3 top-3 rounded-full bg-marine-900/85 px-2.5 py-1 text-xs font-bold text-white">
              Plus disponible
            </span>
          ) : null}
        </div>
      </Link>

      <div className="flex flex-col gap-1.5 p-4">
        <p className="text-xs font-bold uppercase tracking-wide text-sarcelle-600">
          {produit.categorie}
        </p>
        <Link
          href={"/produit/" + produit.id}
          className="line-clamp-2 text-sm font-bold leading-snug text-marine-900 hover:underline"
        >
          {produit.title}
        </Link>
        <p className="pt-1 text-lg font-extrabold text-marine-700">
          {formatFCFA(produit.price)}
        </p>
        <div className="mt-1 flex items-center justify-between gap-2">
          <span className="flex min-w-0 items-center gap-1.5 text-xs text-texte-doux">
            <span className="truncate">{produit.boutique}</span>
          </span>
          <button
            type="button"
            onClick={onRetirer}
            disabled={occupe}
            className="shrink-0 rounded-lg border border-bordure px-2.5 py-1.5 text-xs font-bold text-marine-700 transition hover:border-red-300 hover:bg-red-50 hover:text-red-700 disabled:cursor-not-allowed disabled:opacity-50"
            aria-label={"Retirer " + produit.title + " des favoris"}
          >
            Retirer
          </button>
        </div>
      </div>
    </div>
  );
}

/** Ligne d'une boutique suivie : logo, nom, localisation, nombre de
 * produits publiés (agrégat backend), bouton « Ne plus suivre ». */
function LigneBoutique({
  abonnement,
  onQuitter,
  occupe,
}: {
  abonnement: BoutiqueSuivie;
  onQuitter: () => void;
  occupe: boolean;
}) {
  const boutique = abonnement.boutique;
  const logo = urlMedia(boutique.logo);

  return (
    <div className="flex items-center gap-4 rounded-2xl border border-bordure bg-white p-4 shadow-sm transition hover:shadow-md">
      <div className="flex h-14 w-14 shrink-0 items-center justify-center overflow-hidden rounded-xl bg-marine-50">
        {logo ? (
          <Image
            src={logo}
            alt={boutique.name}
            width={56}
            height={56}
            className="h-full w-full object-cover"
          />
        ) : (
          <span className="text-xl font-extrabold text-marine-400">
            {boutique.name.charAt(0).toUpperCase()}
          </span>
        )}
      </div>
      <div className="min-w-0 flex-1">
        <Link
          href={"/boutiques/" + boutique.slug}
          className="block truncate text-sm font-bold text-marine-900 hover:underline"
        >
          {boutique.name}
        </Link>
        <p className="mt-0.5 truncate text-xs text-texte-doux">
          {boutique.location ? boutique.location + " — " : ""}
          {abonnement.nb_produits} produit
          {abonnement.nb_produits > 1 ? "s" : ""} en vente
        </p>
      </div>
      <button
        type="button"
        onClick={onQuitter}
        disabled={occupe}
        className="shrink-0 rounded-lg border border-bordure px-3 py-1.5 text-xs font-bold text-marine-700 transition hover:border-red-300 hover:bg-red-50 hover:text-red-700 disabled:cursor-not-allowed disabled:opacity-50"
        aria-label={"Ne plus suivre " + boutique.name}
      >
        Ne plus suivre
      </button>
    </div>
  );
}

/** État vide par onglet : icône, phrase, appel à l'action catalogue. */
function VideFavoris({ onglet }: { onglet: Onglet }) {
  const estProduits = onglet === "produits";
  return (
    <div className="rounded-3xl border border-bordure bg-white p-10 text-center shadow-xl shadow-marine-900/5">
      <div className="mx-auto flex h-20 w-20 items-center justify-center rounded-full bg-marine-50 text-marine-400">
        {estProduits ? ICON_CŒUR : ICON_BOUTIQUE}
      </div>
      <h2 className="mt-4 text-lg font-extrabold text-marine-900">
        {estProduits
          ? "Aucun produit favori pour l'instant"
          : "Tu ne suis aucune boutique"}
      </h2>
      <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-texte-doux">
        {estProduits
          ? "Touche le cœur sur une fiche produit pour la mettre de côté. Tu retrouveras ici son prix à jour — sans réserver le stock."
          : "Suis une boutique depuis sa page pour être prévenu de ses nouveautés ; retrouves-les ici avec leur nombre de produits en vente."}
      </p>
      <Link
        href={estProduits ? "/" : "/boutiques"}
        className="mt-6 inline-block rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
      >
        {estProduits ? "Parcourir le catalogue" : "Découvrir les boutiques"}
      </Link>
    </div>
  );
}

export default function PageFavoris() {
  const profilQ = useProfil();
  const favorisQ = useFavoris();
  const boutiquesQ = useBoutiquesSuivies();
  const basculeFavoriQ = useBasculerFavori();
  const basculeAbonnementQ = useBasculerAbonnement();

  const [onglet, setOnglet] = useState<Onglet>("produits");
  const [erreur, setErreur] = useState("");

  const connecte = profilQ.data !== null;
  const favoris = favorisQ.data ?? [];
  const boutiques = boutiquesQ.data ?? [];
  const occupe = basculeFavoriQ.isPending || basculeAbonnementQ.isPending;

  function retirerFavori(produitId: number) {
    setErreur("");
    basculeFavoriQ.mutate(produitId, {
      onError: (e) => setErreur(messageErreur(e)),
    });
  }

  function quitterBoutique(boutiqueId: number) {
    setErreur("");
    basculeAbonnementQ.mutate(boutiqueId, {
      onError: (e) => setErreur(messageErreur(e)),
    });
  }

  if (favorisQ.isPending || boutiquesQ.isPending || profilQ.isPending) {
    return (
      <div className="mx-auto w-full max-w-5xl px-4 py-10" aria-hidden="true">
        <div className="h-64 animate-pulse rounded-3xl bg-marine-50" />
      </div>
    );
  }

  return (
    <div className="mx-auto w-full max-w-5xl px-4 py-8 sm:px-6">
      <p className="text-xs font-extrabold uppercase tracking-widest text-sarcelle-600">
        Espace acheteur
      </p>
      <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-marine-900 sm:text-3xl">
        Mes favoris
      </h1>
      <p className="mt-1 text-sm text-texte-doux">
        {favoris.length} produit{favoris.length > 1 ? "s" : ""} mis de côté —{" "}
        {boutiques.length} boutique{boutiques.length > 1 ? "s" : ""} suivie
        {boutiques.length > 1 ? "s" : ""}
      </p>

      {erreur ? (
        <div className="mt-6">
          <BanniereErreur message={erreur} />
        </div>
      ) : null}

      {/* Visiteur : invitation à se connecter (les favoris sont liés au
          compte — aucune donnée flottante dans le navigateur). */}
      {!connecte ? (
        <div className="mt-8 rounded-3xl border border-bordure bg-white p-10 text-center shadow-xl shadow-marine-900/5">
          <h2 className="text-lg font-extrabold text-marine-900">
            Connecte-toi pour voir tes favoris
          </h2>
          <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-texte-doux">
            Tes produits mis de côté et tes boutiques suivies sont rattachés à
            ton compte : tu les retrouves sur tous tes appareils, avec le prix
            à jour.
          </p>
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <Link
              href="/connexion"
              className="rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
            >
              Se connecter
            </Link>
            <Link
              href="/inscription"
              className="rounded-xl border border-bordure bg-white px-5 py-2.5 text-sm font-bold text-marine-900 transition hover:bg-marine-50"
            >
              Créer un compte
            </Link>
          </div>
        </div>
      ) : (
        <>
          {/* Onglets Produits / Boutiques */}
          <div
            className="mt-6 flex gap-2 rounded-2xl border border-bordure bg-white p-1.5 shadow-sm"
            role="tablist"
            aria-label="Favoris"
          >
            {(
              [
                ["produits", "Produits (" + favoris.length + ")"],
                ["boutiques", "Boutiques (" + boutiques.length + ")"],
              ] as [Onglet, string][]
            ).map(([valeur, libelle]) => (
              <button
                key={valeur}
                type="button"
                role="tab"
                aria-selected={onglet === valeur}
                onClick={() => setOnglet(valeur)}
                className={
                  "flex-1 rounded-xl px-4 py-2 text-sm font-bold transition " +
                  (onglet === valeur
                    ? "bg-marine-700 text-white shadow-sm"
                    : "text-marine-700 hover:bg-marine-50")
                }
              >
                {libelle}
              </button>
            ))}
          </div>

          {onglet === "produits" ? (
            favoris.length > 0 ? (
              <div className="mt-6 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
                {favoris.map((favori) => (
                  <CarteFavori
                    key={favori.id}
                    favori={favori}
                    onRetirer={() => retirerFavori(favori.produit.id)}
                    occupe={occupe}
                  />
                ))}
              </div>
            ) : (
              <div className="mt-6">
                <VideFavoris onglet="produits" />
              </div>
            )
          ) : boutiques.length > 0 ? (
            <div className="mt-6 flex flex-col gap-3">
              {boutiques.map((abonnement) => (
                <LigneBoutique
                  key={abonnement.id}
                  abonnement={abonnement}
                  onQuitter={() => quitterBoutique(abonnement.boutique.id)}
                  occupe={occupe}
                />
              ))}
            </div>
          ) : (
            <div className="mt-6">
              <VideFavoris onglet="boutiques" />
            </div>
          )}
        </>
      )}
    </div>
  );
}