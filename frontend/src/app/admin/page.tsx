"use client";

// Lot 15 — console d'administration (CDC §9 + §16 MVP « décision admin »).
// Deux blocs : le tableau de bord global (compteurs RG-10 calculés par
// des agrégats SQL, refetch 30 s) et le centre de résolution (liste des
// litiges, RG-10, refetch 15 s). Le détail et le tranchement motivé
// vivent sur /admin/litiges/[reference].
// Aucune règle métier côté front : les compteurs viennent de
// /admin/overview/, les litiges de /disputes/admin/ — le backend reste
// la seule source de vérité (convention des lots 6-14).

import Link from "next/link";
import { useState } from "react";
import { BanniereErreur } from "@/components/auth/Champ";
import { useLitigesAdmin, useVueEnsemble } from "@/hooks/useAdmin";
import { useProfil } from "@/hooks/useAuth";
import { formatDateFR, formatFCFA } from "@/lib/format";
import type { LitigeListe } from "@/lib/api";

/** Dossier encore vivant = décision pas encore exécutée ni clos. */
const STATUTS_ACTIFS = [
  "ouvert",
  "preuves_attendues",
  "en_examen",
  "decision_prise",
  "retour_en_cours",
];

const CLASSES_LITIGE: Record<string, string> = {
  ouvert: "bg-red-50 text-red-700 border-red-100",
  preuves_attendues: "bg-amber-50 text-amber-700 border-amber-200",
  en_examen: "bg-marine-100 text-marine-800 border-marine-200",
  decision_prise: "bg-marine-100 text-marine-800 border-marine-200",
  retour_en_cours: "bg-amber-50 text-amber-700 border-amber-200",
  rembourse: "bg-marine-900 text-white border-marine-900",
  clos: "bg-marine-50 text-marine-600 border-marine-100",
};

type Filtre = "actifs" | "clos" | "tous";

const FILTRES: { valeur: Filtre; libelle: string }[] = [
  { valeur: "actifs", libelle: "Actifs" },
  { valeur: "clos", libelle: "Clos" },
  { valeur: "tous", libelle: "Tous" },
];

export default function PageAdmin() {
  const profilQ = useProfil();
  const utilisateur = profilQ.data ?? null;
  const estAdmin = utilisateur?.role === "admin";
  const actif = profilQ.isSuccess && estAdmin;
  const vueQ = useVueEnsemble(actif);
  const litigesQ = useLitigesAdmin(actif);
  const [filtre, setFiltre] = useState<Filtre>("actifs");

  const vue = vueQ.data ?? null;
  const litiges = litigesQ.data ?? [];
  const actifs = litiges.filter((l) => STATUTS_ACTIFS.includes(l.statut));
  const clos = litiges.filter(
    (l) => l.statut === "clos" || l.statut === "rembourse",
  );
  const affiches =
    filtre === "actifs" ? actifs : filtre === "clos" ? clos : litiges;

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-8">
      <p className="text-xs font-extrabold uppercase tracking-widest text-sarcelle-600">
        Administration
      </p>
      <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-marine-900 sm:text-3xl">
        Tableau de bord Hoolaare
      </h1>
      <p className="mt-1 text-sm text-texte-doux">
        Vue d&apos;ensemble de la plateforme et centre de résolution des litiges
        — chaque décision est motivée et tracée (RG-10).
      </p>

      {/* Chargement du profil : squelettes aux couleurs de la marque */}
      {profilQ.isPending ? (
        <div className="mt-8 space-y-4" aria-hidden="true">
          <div className="h-40 animate-pulse rounded-3xl bg-marine-50" />
          <div className="h-24 animate-pulse rounded-2xl bg-marine-50" />
        </div>
      ) : null}

      {/* Visiteur : invitation à se connecter */}
      {!profilQ.isPending && !utilisateur ? (
        <div className="mt-8 rounded-3xl border border-bordure bg-white p-10 text-center shadow-xl shadow-marine-900/5">
          <h2 className="text-lg font-extrabold text-marine-900">
            Connecte-toi avec un compte administrateur
          </h2>
          <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-texte-doux">
            La console d&apos;administration est réservée aux comptes « admin »
            : supervision des transactions et résolution des litiges avec
            preuves.
          </p>
          <div className="mt-6">
            <Link
              href="/connexion"
              className="rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
            >
              Se connecter
            </Link>
          </div>
        </div>
      ) : null}

      {/* Rôle non admin : explication claire (le backend refuse aussi, RG-10) */}
      {!profilQ.isPending && utilisateur && !estAdmin ? (
        <div className="mt-8 rounded-3xl border border-bordure bg-white p-10 text-center shadow-xl shadow-marine-900/5">
          <h2 className="text-lg font-extrabold text-marine-900">
            Ton compte est un compte {utilisateur.role}
          </h2>
          <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-texte-doux">
            La supervision des transactions et des litiges est réservée à
            l&apos;équipe Hoolaare (RG-10). Chaque action sensible exige un rôle
            autorisé et une trace d&apos;audit.
          </p>
          <div className="mt-6">
            <Link
              href="/"
              className="rounded-xl border border-bordure bg-white px-5 py-2.5 text-sm font-bold text-marine-700 transition hover:bg-marine-50"
            >
              Retour au catalogue
            </Link>
          </div>
        </div>
      ) : null}

      {/* Console admin */}
      {actif ? (
        <>
          {vueQ.isError ? (
            <div className="mt-6">
              <BanniereErreur message="Impossible de charger la vue d'ensemble (backend allumé ?)." />
            </div>
          ) : null}

          {/* Tableau de bord : compteurs RG-10 */}
          {vueQ.isPending ? (
            <div
              className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
              aria-hidden="true"
            >
              <div className="h-32 animate-pulse rounded-2xl bg-marine-50" />
              <div className="h-32 animate-pulse rounded-2xl bg-marine-50" />
              <div className="h-32 animate-pulse rounded-2xl bg-marine-50" />
              <div className="h-32 animate-pulse rounded-2xl bg-marine-50" />
            </div>
          ) : vue ? (
            <>
              <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <CarteCompteur
                  titre="Utilisateurs"
                  valeur={vue.utilisateurs.total}
                  detail={
                    vue.utilisateurs.vendeurs +
                    " vendeur(s) · " +
                    vue.utilisateurs.acheteurs +
                    " acheteur(s)"
                  }
                />
                <CarteCompteur
                  titre="Boutiques"
                  valeur={vue.boutiques.total}
                  detail={
                    vue.boutiques.verifiees +
                    " vérifiée(s) · " +
                    vue.boutiques.en_attente +
                    " en attente"
                  }
                />
                <CarteCompteur
                  titre="Commandes"
                  valeur={vue.commandes.total}
                  detail={
                    (vue.commandes.par_statut["en_litige"] ?? 0) +
                    " en litige · " +
                    (vue.commandes.par_statut["terminee"] ?? 0) +
                    " terminée(s)"
                  }
                />
                <CarteCompteur
                  titre="Litiges actifs"
                  valeur={vue.litiges.actifs}
                  detail={vue.litiges.total + " dossier(s) au total"}
                  accent={vue.litiges.actifs > 0}
                />
                <Link
                  href="/admin/signalements"
                  className={
                    "rounded-2xl border p-5 text-left transition hover:shadow-lg " +
                    (vue.signalements.en_attente > 0
                      ? "border-amber-200 bg-amber-50/60"
                      : "border-bordure bg-white shadow-lg shadow-marine-900/5")
                  }
                >
                  <p className="text-xs font-extrabold uppercase tracking-widest text-texte-doux">
                    Signalements
                  </p>
                  <p className="mt-2 text-3xl font-extrabold tracking-tight text-marine-900">
                    {vue.signalements.en_attente}
                  </p>
                  <p className="mt-1 text-xs text-texte-doux">
                    en attente · {vue.signalements.total} au total — ouvrir la
                    file de modération →
                  </p>
                </Link>
              </div>

              {/* Fonds — RG-08 : chaque montant vient d'UN statut distinct */}
              <div className="mt-4 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5">
                <h2 className="text-base font-extrabold text-marine-900">
                  Fonds de la plateforme
                </h2>
                <p className="mt-1 text-xs leading-relaxed text-texte-doux">
                  Montants en FCFA, calculés côté backend — les statuts paiement
                  / livraison / reversement restent distincts (RG-08) et une
                  décision de litige bloque le reversement (RG-05).
                </p>
                <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                  <CarteMontant
                    libelle="Encaissé (protégé)"
                    montant={vue.montants.total_encaisse}
                  />
                  <CarteMontant
                    libelle="En attente de reversement"
                    montant={vue.montants.en_attente_reversement}
                  />
                  <CarteMontant
                    libelle="Bloqués (litige)"
                    montant={vue.montants.bloques_litige}
                    accent={vue.montants.bloques_litige > 0}
                  />
                  <CarteMontant
                    libelle="Reversés aux vendeurs"
                    montant={vue.montants.total_reverses}
                  />
                  <CarteMontant
                    libelle="Remboursements"
                    montant={vue.montants.total_remboursements}
                  />
                </div>
              </div>
            </>
          ) : null}

          {/* Centre de résolution (CDC §9) : liste des dossiers RG-10 */}
          <section className="mt-8 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5 sm:p-8">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-lg font-extrabold text-marine-900">
                  Centre de résolution
                </h2>
                <p className="mt-1 text-xs leading-relaxed text-texte-doux">
                  Les dossiers des deux parties : preuves, journal et décision
                  motivée. Ouvre un dossier pour l&apos;examiner puis le
                  trancher.
                </p>
              </div>
              <div className="flex gap-1 rounded-xl bg-marine-50 p-1">
                {FILTRES.map((f) => (
                  <button
                    key={f.valeur}
                    onClick={() => setFiltre(f.valeur)}
                    className={
                      "rounded-lg px-3 py-1.5 text-xs font-extrabold transition " +
                      (filtre === f.valeur
                        ? "bg-white text-marine-900 shadow-sm"
                        : "text-marine-600 hover:text-marine-900")
                    }
                    aria-pressed={filtre === f.valeur}
                  >
                    {f.libelle +
                      " (" +
                      (f.valeur === "actifs"
                        ? actifs.length
                        : f.valeur === "clos"
                          ? clos.length
                          : litiges.length) +
                      ")"}
                  </button>
                ))}
              </div>
            </div>

            {litigesQ.isError ? (
              <div className="mt-4">
                <BanniereErreur message="Impossible de charger les litiges (backend allumé ?)." />
              </div>
            ) : null}

            <div className="mt-5 space-y-3">
              {litigesQ.isPending ? (
                <div
                  className="h-24 animate-pulse rounded-2xl bg-marine-50"
                  aria-hidden="true"
                />
              ) : affiches.length === 0 ? (
                <p className="rounded-2xl bg-marine-50/60 px-4 py-6 text-center text-xs leading-relaxed text-texte-doux">
                  {filtre === "actifs"
                    ? "Aucun dossier actif — les livraisons se passent bien."
                    : "Aucun litige dans cette vue pour l'instant."}
                </p>
              ) : (
                affiches.map((litige) => (
                  <CarteLitigeAdmin key={litige.reference} litige={litige} />
                ))
              )}
            </div>
          </section>
        </>
      ) : null}
    </div>
  );
}

function CarteCompteur({
  titre,
  valeur,
  detail,
  accent = false,
}: {
  titre: string;
  valeur: number;
  detail: string;
  accent?: boolean;
}) {
  return (
    <div
      className={
        "rounded-2xl border p-5 " +
        (accent
          ? "border-red-100 bg-red-50/60"
          : "border-bordure bg-white shadow-lg shadow-marine-900/5")
      }
    >
      <p className="text-xs font-extrabold uppercase tracking-widest text-texte-doux">
        {titre}
      </p>
      <p className="mt-2 text-3xl font-extrabold tracking-tight text-marine-900">
        {valeur}
      </p>
      <p className="mt-1 text-xs text-texte-doux">{detail}</p>
    </div>
  );
}

function CarteMontant({
  libelle,
  montant,
  accent = false,
}: {
  libelle: string;
  montant: number;
  accent?: boolean;
}) {
  return (
    <div
      className={
        "rounded-2xl border px-4 py-3 " +
        (accent
          ? "border-red-200 bg-red-50/70"
          : "border-bordure bg-marine-50/40")
      }
    >
      <p className="text-[11px] font-bold uppercase tracking-wide text-texte-doux">
        {libelle}
      </p>
      <p
        className={
          "mt-1 text-lg font-extrabold " +
          (accent ? "text-red-700" : "text-marine-900")
        }
      >
        {formatFCFA(montant)}
      </p>
    </div>
  );
}

function CarteLitigeAdmin({ litige }: { litige: LitigeListe }) {
  const classes =
    CLASSES_LITIGE[litige.statut] ??
    "bg-marine-50 text-marine-700 border-marine-100";
  const actif = STATUTS_ACTIFS.includes(litige.statut);
  return (
    <article
      className={
        "rounded-2xl border p-4 " +
        (actif ? "border-red-100 bg-red-50/40" : "border-bordure bg-white")
      }
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="text-sm font-extrabold text-marine-900">
            {litige.commande_reference} · {litige.reference}
          </p>
          <p className="mt-0.5 text-xs text-texte-doux">
            Ouvert le {formatDateFR(litige.created_at)} ·{" "}
            {litige.acheteur ?? "?"} contre {litige.vendeur ?? "?"} ·{" "}
            <span className="font-bold text-marine-800">
              {formatFCFA(litige.commande_total)}
            </span>
          </p>
          <p className="mt-1 text-xs font-semibold text-marine-800">
            Motif : {litige.motif_affiche}
            {litige.issue_affiche
              ? " · Décision : " + litige.issue_affiche
              : ""}
          </p>
        </div>
        <span
          className={
            "rounded-full border px-3 py-1 text-xs font-bold " + classes
          }
        >
          {litige.statut_affiche}
        </span>
      </div>
      <div className="mt-3">
        <Link
          href={
            "/admin/litiges/" + encodeURIComponent(litige.commande_reference)
          }
          className="rounded-lg bg-marine-700 px-4 py-2 text-xs font-extrabold text-white shadow-md shadow-marine-900/20 transition hover:bg-marine-800"
        >
          Examiner le dossier
        </Link>
      </div>
    </article>
  );
}
