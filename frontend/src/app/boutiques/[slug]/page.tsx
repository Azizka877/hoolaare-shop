"use client";



import Link from "next/link";
import { useParams } from "next/navigation";
import { Suspense } from "react";
import { BanniereErreur } from "@/components/auth/Champ";
import CarteProduit from "@/components/produits/CarteProduit";
import { LIBELLES_STATUT_BOUTIQUE } from "@/components/public/CarteBoutique";
import { urlMedia } from "@/lib/api";
import { formatDateFR } from "@/lib/format";
import { useBoutiquePublique, useProduitsBoutique } from "@/hooks/useBoutiques";
import { useBadgesBoutique } from "@/hooks/useGamification";
import type { BoutiquePublique } from "@/types";
import BoutonAbonnement from "@/components/produits/BoutonAbonnement";
import BoutonSignaler from "@/components/signalements/BoutonSignaler";
import Image from "next/image";

const NIVEAUX_CONFIANCE: {
  actif: (boutique: BoutiquePublique) => boolean;
  titre: string;
  explication: string;
}[] = [
  {
    actif: (boutique) => boutique.telephone_verifie,
    titre: "Téléphone vérifié",
    explication: "Le numéro du vendeur a été confirmé par code OTP.",
  },
  {
    actif: (boutique) => boutique.identite_verifiee,
    titre: "Identité vérifiée",
    explication: "La pièce d'identité du vendeur a été contrôlée par l'équipe.",
  },
  {
    actif: (boutique) => boutique.boutique_controlee,
    titre: "Boutique contrôlée",
    explication: "La boutique a été inspectée par l'équipe Hoolaare.",
  },
];

function BadgeNiveau({
  actif,
  titre,
  explication,
}: {
  actif: boolean;
  titre: string;
  explication: string;
}) {
  return (
    <span
      className={
        "flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-bold " +
        (actif
          ? "bg-sarcelle-50 text-sarcelle-700"
          : "bg-marine-50 text-texte-doux")
      }
      title={explication}
    >
      {actif ? (
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={2.5}
          strokeLinecap="round"
          strokeLinejoin="round"
          className="h-3.5 w-3.5"
          aria-hidden="true"
        >
          <path d="M4.5 12.75l6 6 9-13.5" />
        </svg>
      ) : (
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={2.5}
          strokeLinecap="round"
          className="h-3.5 w-3.5"
          aria-hidden="true"
        >
          <path d="M5 12h14" />
        </svg>
      )}
      {titre}
    </span>
  );
}

function SqueletteProduit() {
  return (
    <div className="animate-pulse overflow-hidden rounded-2xl border border-bordure bg-white shadow-sm">
      <div className="aspect-[4/3] w-full bg-marine-50" />
      <div className="space-y-2.5 p-4">
        <div className="h-3.5 w-3/4 rounded-full bg-marine-100" />
        <div className="h-5 w-1/2 rounded-full bg-marine-100" />
      </div>
    </div>
  );
}

// Next 16 (cacheComponents) : useParams exige une frontière Suspense —
// même patron que la fiche produit (lot 7).
export default function PageProfilBoutique() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto w-full max-w-5xl px-4 py-10" aria-hidden="true">
          <div className="h-80 animate-pulse rounded-3xl bg-marine-50" />
        </div>
      }
    >
      <ContenuProfil />
    </Suspense>
  );
}

function ContenuProfil() {
  const parametres = useParams<{ slug: string }>();
  const slug = parametres?.slug ?? "";
  const boutiqueQ = useBoutiquePublique(slug);
  const produitsQ = useProduitsBoutique(slug, 1);
  const boutique = boutiqueQ.data ?? null;
  const produits = produitsQ.data?.results ?? [];

  if (boutiqueQ.isPending) {
    return (
      <div className="mx-auto w-full max-w-5xl px-4 py-10" aria-hidden="true">
        <div className="h-80 animate-pulse rounded-3xl bg-marine-50" />
      </div>
    );
  }

  if (boutiqueQ.isError) {
    return (
      <div className="mx-auto w-full max-w-5xl px-4 py-10">
        <BanniereErreur message="Impossible de charger cette boutique (backend allumé ?)." />
        <Link
          href="/boutiques"
          className="mt-4 inline-block text-sm font-bold text-sarcelle-700 underline"
        >
          Retour à l&apos;annuaire
        </Link>
      </div>
    );
  }

  if (!boutique) {
    return (
      <div className="mx-auto w-full max-w-5xl px-4 py-16 text-center">
        <h1 className="text-2xl font-extrabold text-marine-900">
          Boutique introuvable
        </h1>
        <p className="mt-2 text-sm text-texte-doux">
          Cette boutique a peut-être été fermée ou suspendue par son vendeur.
        </p>
        <Link
          href="/boutiques"
          className="mt-6 inline-block rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
        >
          Explorer l&apos;annuaire
        </Link>
      </div>
    );
  }

  const banniere = urlMedia(boutique.banner);
  const logo = urlMedia(boutique.logo);
  const initiales = boutique.name.trim().slice(0, 2).toUpperCase() || "H";

  return (
    <main className="mx-auto w-full max-w-5xl px-4 py-8 sm:px-6">
      {/* Fil d'Ariane */}
      <nav
        className="mb-5 flex items-center gap-2 text-xs font-semibold text-texte-doux"
        aria-label="Fil d'Ariane"
      >
        <Link href="/boutiques" className="transition hover:text-sarcelle-700">
          Boutiques
        </Link>
        <span aria-hidden="true">/</span>
        <span className="truncate text-marine-900">{boutique.name}</span>
      </nav>

      {/* En-tête du profil */}
      <section className="overflow-hidden rounded-3xl border border-bordure bg-white shadow-sm">
        <div className="relative h-36 bg-gradient-to-br from-marine-800 via-marine-700 to-sarcelle-700 sm:h-44">
          {banniere ? (
            <Image
              src={banniere}
              alt={"Bannière de " + boutique.name}
              className="h-full w-full object-cover"
              width={1200}
              height={300}
            />
          ) : null}
        </div>
        <div className="px-5 pb-6 sm:px-7">
          <div className="-mt-10 flex items-end gap-4">
            <span className="flex h-20 w-20 shrink-0 items-center justify-center overflow-hidden rounded-2xl border-4 border-white bg-gradient-to-br from-marine-900 to-sarcelle-700 text-2xl font-extrabold text-white shadow-lg shadow-marine-900/20">
              {logo ? (
                <Image
                  src={logo}
                  alt={"Logo de " + boutique.name}
                  className="h-full w-full object-cover"
                  width={80}
                  height={80}
                />
              ) : (
                initiales
              )}
            </span>
            <span
              className={
                "mb-2 rounded-full px-3 py-1 text-xs font-bold " +
                (boutique.statut === "verifiee"
                  ? "bg-sarcelle-50 text-sarcelle-700"
                  : "bg-marine-50 text-marine-700")
              }
            >
              {LIBELLES_STATUT_BOUTIQUE[boutique.statut] ?? boutique.statut}
            </span>
          </div>

          <h1 className="mt-3 text-2xl font-extrabold tracking-tight text-marine-900">
            {boutique.name}
          </h1>
          <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs font-semibold text-texte-doux">
            <span>Par {boutique.vendeur}</span>
            {boutique.location ? (
              <span className="flex items-center gap-1.5">
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={1.8}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="h-3.5 w-3.5 text-sarcelle-600"
                  aria-hidden="true"
                >
                  <path d="M15 10.5a3 3 0 11-6 0 3 3 0 016 0z" />
                  <path d="M19.5 10.5c0 7.142-7.5 11.25-7.5 11.25S4.5 17.642 4.5 10.5a7.5 7.5 0 1115 0z" />
                </svg>
                {boutique.location}
              </span>
            ) : null}
            <span>Membre depuis le {formatDateFR(boutique.created_at)}</span>
            <span>
              {boutique.nb_produits} produit
              {boutique.nb_produits > 1 ? "s" : ""} au catalogue
            </span>
          </p>

          
          <div className="mt-4 flex flex-wrap gap-2">
            {NIVEAUX_CONFIANCE.map((niveau) => (
              <BadgeNiveau
                key={niveau.titre}
                actif={niveau.actif(boutique)}
                titre={niveau.titre}
                explication={niveau.explication}
              />
            ))}
          </div>
          {/* Gamification (3.7) — badges mérités du vendeur (calculés
          côté backend, vitrine : seuls les gains sont exposés). */}
          <RangreeBadges slug={boutique.slug} />
           {/*  suivre la boutique : alerte à chaque nouveauté publiée */}
          <div className="mt-5 flex flex-wrap items-center gap-3">
            <BoutonAbonnement boutiqueId={boutique.id} />
            <BoutonSignaler
              cible="boutique"
              cibleId={boutique.id}
              libelle={boutique.name}
            />
          </div>
          {boutique.description ? (
            <p className="mt-4 whitespace-pre-line text-sm leading-relaxed text-texte">
              {boutique.description}
            </p>
          ) : null}
        </div>
      </section>

      {/* Catalogue publié de la boutique */}
      <section className="mt-10">
        <h2 className="text-lg font-extrabold text-marine-900">
          Catalogue de la boutique
        </h2>
        {produitsQ.isPending ? (
          <div className="mt-4 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {Array.from({ length: 3 }, (_, i) => (
              <SqueletteProduit key={i} />
            ))}
          </div>
        ) : produits.length === 0 ? (
          <div className="mt-4 rounded-2xl border border-bordure bg-white p-8 text-center">
            <p className="text-sm font-bold text-marine-900">
              Cette boutique n&apos;a encore rien publié.
            </p>
            <p className="mt-2 text-sm text-texte-doux">
              Revenez bientôt — ou explorez le reste du catalogue.
            </p>
            <Link
              href="/"
              className="mt-4 inline-block rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
            >
              Retour au catalogue
            </Link>
          </div>
        ) : (
          <div className="mt-4 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {produits.map((produit) => (
              <CarteProduit key={produit.id} produit={produit} />
            ))}
          </div>
        )}
      </section>
    </main>
  );
}

/** Gamification (3.7) : la rangée des badges mérités du vendeur —
 * « ventes » (bronze/argent/or), « Réponse rapide », « Top vendeur du
 * mois ». Rien n'est affiché tant que rien n'est mérité. */
function RangreeBadges({ slug }: { slug: string }) {
  const badgesQ = useBadgesBoutique(slug);
  const donnees = badgesQ.data;
  if (!donnees || donnees.badges.length === 0) return null;
  return (
    <div className="mt-3 flex flex-wrap gap-2">
      {donnees.badges.map((badge) => (
        <span
          key={badge.code}
          title={"Badge mérité : " + badge.nom}
          className="flex items-center gap-1.5 rounded-full bg-amber-50 px-2.5 py-1 text-[11px] font-bold text-amber-800"
        >
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth={1.8}
            strokeLinecap="round"
            strokeLinejoin="round"
            className="h-3.5 w-3.5"
            aria-hidden="true"
          >
            <path d="M12 3l2.7 5.7 6.3.8-4.6 4.3 1.2 6.2L12 17l-5.6 3 1.2-6.2L3 9.5l6.3-.8L12 3z" />
          </svg>
          {badge.nom}
          {badge.niveau ? " (" + badge.niveau + ")" : ""}
        </span>
      ))}
    </div>
  );
}
