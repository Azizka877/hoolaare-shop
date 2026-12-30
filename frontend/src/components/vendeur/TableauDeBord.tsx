"use client";

// Lot 21 — tableau de bord vendeur (CDC §7) : commandes, chiffre
// d'affaires, produits actifs, taux d'annulation, litiges, évaluations
// et suivi des paiements (« en attente, protégé, en litige, libéré,
// remboursé »). Les montants sont agrégés PAR LIGNE de commande côté
// backend (une commande peut mélanger plusieurs boutiques) et passent
// par formatFCFA() — aucun calcul d'argent côté client (RG-01). RG-08 :
// la partition du suivi ne traverse que les statuts de COMMANDE, les
// statuts paiement et livraison restent distincts.

import Link from "next/link";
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

/** Fonctionnalité n°5 — mini-graphe des ventes (14 jours), sans
 * bibliothèque : barres proportionnelles en flex, hauteur en %, au
 * survol le jour et le montant. Les jours sans vente gardent une
 * barre minimale : la tendance se lit d'un coup d'œil. */
function GrapheVentes({ serie }: { serie: DonneesTableauDeBord["analytics"]["ventes_14_jours"] }) {
  const maximum = Math.max(...serie.map((j) => Number(j.total)), 1);
  return (
    <div
      className="flex h-28 items-end gap-1.5"
      role="img"
      aria-label="Ventes des 14 derniers jours, une barre par jour"
    >
      {serie.map((jour) => {
        const hauteur = Math.max((Number(jour.total) / maximum) * 100, 2);
        const libelle = new Date(jour.date + "T12:00:00").toLocaleDateString(
          "fr-FR",
          { day: "numeric", month: "short" },
        );
        return (
          <div
            key={jour.date}
            className="group relative flex h-full flex-1 items-end"
            title={libelle + " — " + formatFCFA(jour.total) + " (" + jour.commandes + " commande(s))"}
          >
            <div
              className={
                "w-full rounded-t-md transition-all " +
                (Number(jour.total) > 0
                  ? "bg-sarcelle-500/80 group-hover:bg-sarcelle-600"
                  : "bg-marine-100")
              }
              style={{ height: hauteur + "%" }}
            />
          </div>
        );
      })}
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
  const tauxLitiges =
    String(bord.analytics.taux_litiges).replace(".", ",") + " %";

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

      <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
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
          valeur={formatFCFA(bord.analytics.panier_moyen)}
          libelle="Panier moyen"
          detail="Chiffre d'affaires divisé par le nombre de commandes reçues."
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
          detail={
            "Taux de litiges : " +
            tauxLitiges +
            " (litiges ouverts et réglés parmi les commandes reçues) — en dessous de 5 %, c'est sain."
          }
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
        <CarteKpi
          valeur={String(bord.analytics.total_vues)}
          libelle="Vues de mes fiches"
          detail="Somme des vues de tes produits publiés — compare-la à tes ventes."
        />
      </div>

      {/* Fonctionnalité n°5 — ventes des 14 derniers jours */}
      <h3 className="mt-8 text-sm font-extrabold uppercase tracking-wide text-marine-900">
        Ventes des 14 derniers jours
      </h3>
      <p className="mt-1 text-xs leading-relaxed text-texte-doux">
        Une barre par jour, calculée en base — les jours creux restent
        visibles : c&apos;est souvent là que se cache la vraie histoire.
      </p>
      <div className="mt-3">
        <GrapheVentes serie={bord.analytics.ventes_14_jours} />
        <div className="mt-1.5 flex justify-between text-[10px] font-semibold text-texte-doux">
          <span>
            {new Date(
              bord.analytics.ventes_14_jours[0]?.date
                ? bord.analytics.ventes_14_jours[0].date + "T12:00:00"
                : "",
            ).toLocaleDateString("fr-FR", { day: "numeric", month: "short" })}
          </span>
          <span>Aujourd&apos;hui</span>
        </div>
      </div>

      {/* Fonctionnalité n°5 — top produits */}
      <h3 className="mt-8 text-sm font-extrabold uppercase tracking-wide text-marine-900">
        Top produits
      </h3>
      <p className="mt-1 text-xs leading-relaxed text-texte-doux">
        Tes fiches par chiffre d&apos;affaires. Compare vues et ventes : une
        fiche très vue mais peu vendue mérite un meilleur prix ou de
        meilleures photos.
      </p>
      {bord.analytics.top_produits.length === 0 ? (
        <p className="mt-3 rounded-xl bg-marine-50 px-4 py-3 text-sm text-texte-doux">
          Aucune vente pour le moment — publie tes premières fiches, elles
          apparaîtront ici dès la première commande payée.
        </p>
      ) : (
        <ul className="mt-3 divide-y divide-bordure rounded-2xl border border-bordure">
          {bord.analytics.top_produits.map((produit, rang) => (
            <li
              key={produit.id}
              className="flex flex-wrap items-center gap-x-3 gap-y-1 px-4 py-3"
            >
              <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-marine-50 text-xs font-extrabold text-marine-700">
                {rang + 1}
              </span>
              <Link
                href={"/produit/" + produit.id}
                className="min-w-0 flex-1 truncate text-sm font-bold text-marine-900 hover:text-sarcelle-700"
              >
                {produit.titre}
              </Link>
              <span className="text-xs font-semibold text-texte-doux">
                {produit.quantite} vendu(s) · {produit.vues} vue(s)
              </span>
              <span className="text-sm font-extrabold text-marine-900">
                {formatFCFA(produit.total)}
              </span>
            </li>
          ))}
        </ul>
      )}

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
