"use client";

// Lot 21 — tableau de bord vendeur (CDC §7) : commandes, chiffre
// d'affaires, produits actifs, taux d'annulation, litiges, évaluations
// et suivi des paiements (« en attente, protégé, en litige, libéré,
// remboursé »). Les montants sont agrégés PAR LIGNE de commande côté
// backend (une commande peut mélanger plusieurs boutiques) et passent
// par formatFCFA() — aucun calcul d'argent côté client (RG-01). RG-08 :
// la partition du suivi ne traverse que les statuts de COMMANDE, les
// statuts paiement et livraison restent distincts.

import { BanniereErreur } from "@/components/auth/Champ";
import { useTableauDeBord } from "@/hooks/useVendeur";
import { formatFCFA } from "@/lib/format";
import type { TableauDeBord as DonneesTableauDeBord } from "@/lib/api";

// Suivi des paiements (CDC §7) : où est mon argent, bouton par bouton.
// Chaque ligne est expliquée au survol (même patron que les badges de
// vérification du profil public).
const SUIVI_PAIEMENTS: {
  cle: "attente" | "protege" | "litige" | "libere" | "rembourse";
  libelle: string;
  explication: string;
}[] = [
  {
    cle: "attente",
    libelle: "En attente de paiement",
    explication:
      "Commandes créées mais pas encore payées — aucun fonds collecté.",
  },
  {
    cle: "protege",
    libelle: "Fonds protégés",
    explication:
      "Payées : l'argent est sous séquestre chez le prestataire jusqu'à la livraison validée (CDC §4).",
  },
  {
    cle: "litige",
    libelle: "Bloqués en litige",
    explication:
      "Un litige est ouvert : le reversement reste bloqué pendant l'examen (RG-05).",
  },
  {
    cle: "libere",
    libelle: "Libérés — reversés",
    explication:
      "Livraison confirmée et fenêtre d'inspection passée : les fonds sont reversés au vendeur.",
  },
  {
    cle: "rembourse",
    libelle: "Remboursés à l'acheteur",
    explication:
      "Commandes annulées ou retournées : l'argent est reparti à l'acheteur.",
  },
];

function CarteKpi({
  valeur,
  libelle,
  detail,
}: {
  valeur: string;
  libelle: string;
  detail: string;
}) {
  return (
    <div
      className="rounded-2xl border border-bordure bg-white p-4 shadow-sm"
      title={detail}
    >
      <p className="text-xl font-extrabold tracking-tight text-marine-900 sm:text-2xl">
        {valeur}
      </p>
      <p className="mt-1 text-xs font-bold leading-snug text-texte-doux">
        {libelle}
      </p>
    </div>
  );
}

export default function TableauDeBord() {
  const bordQ = useTableauDeBord();

  if (bordQ.isPending) {
    return (
      <section
        className="rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5 sm:p-8"
        aria-hidden="true"
      >
        <div className="h-6 w-44 animate-pulse rounded-full bg-marine-100" />
        <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {Array.from({ length: 6 }, (_, i) => (
            <div
              key={i}
              className="h-24 animate-pulse rounded-2xl bg-marine-50"
            />
          ))}
        </div>
        <div className="mt-7 h-24 animate-pulse rounded-2xl bg-marine-50" />
      </section>
    );
  }

  if (bordQ.isError || !bordQ.data) {
    return (
      <BanniereErreur message="Impossible de charger ton tableau de bord (backend allumé ?)." />
    );
  }

  const bord: DonneesTableauDeBord = bordQ.data;
  const pourcentage = String(bord.kpi.taux_annulation).replace(".", ",") + " %";
  const note = bord.kpi.note_moyenne
    ? bord.kpi.note_moyenne.replace(".", ",") + " / 5"
    : "—";

  return (
    <section
      aria-labelledby="titre-tableau-bord"
      className="rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5 sm:p-8"
    >
      <h2
        id="titre-tableau-bord"
        className="text-lg font-extrabold text-marine-900"
      >
        Tableau de bord
      </h2>
      <p className="mt-1 text-xs leading-relaxed text-texte-doux">
        Recalculé en base à chaque chargement — commandes, chiffre
        d&apos;affaires, produits actifs, litiges et évaluations (CDC §7).
      </p>

      <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <CarteKpi
          valeur={String(bord.kpi.nb_commandes)}
          libelle="Commandes reçues"
          detail="Commandes contenant tes produits, hors paniers jamais payés."
        />
        <CarteKpi
          valeur={formatFCFA(bord.kpi.chiffre_affaires)}
          libelle="Chiffre d'affaires"
          detail="Commandes payées : fonds protégés, en litige ou déjà reversés."
        />
        <CarteKpi
          valeur={String(bord.kpi.produits_actifs)}
          libelle="Produits actifs"
          detail="Publiés et à la vente (les brouillons et archivés sont exclus)."
        />
        <CarteKpi
          valeur={pourcentage}
          libelle="Taux d'annulation"
          detail="Annulées ou retournées parmi les commandes reçues."
        />
        <CarteKpi
          valeur={String(bord.kpi.nb_litiges_ouverts)}
          libelle="Litiges ouverts"
          detail="Litiges actifs : le reversement est bloqué pendant l'examen (RG-05)."
        />
        <CarteKpi
          valeur={note}
          libelle="Note moyenne"
          detail={
            bord.kpi.nb_avis > 0
              ? bord.kpi.nb_avis +
                " avis vérifié(s) — publiés par des acheteurs ayant reçu leur commande (RG-09)."
              : "Aucun avis vérifié pour le moment (RG-09)."
          }
        />
      </div>

      <h3 className="mt-8 text-sm font-extrabold uppercase tracking-wide text-marine-900">
        Suivi de mes paiements
      </h3>
      <p className="mt-1 text-xs leading-relaxed text-texte-doux">
        Où est mon argent ? Les montants sont calculés sur tes lignes de
        commande uniquement — RG-08 : statuts commande, paiement et livraison
        restent distincts.
      </p>
      <dl className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-5">
        {SUIVI_PAIEMENTS.map((suivi) => (
          <div
            key={suivi.cle}
            className="rounded-2xl border border-bordure bg-marine-50/60 p-4"
            title={suivi.explication}
          >
            <dt className="text-xs font-bold leading-snug text-texte-doux">
              {suivi.libelle}
            </dt>
            <dd className="mt-1.5 text-sm font-extrabold text-marine-900">
              {formatFCFA(bord.paiements[suivi.cle])}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
