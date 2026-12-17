"use client";

// Lot 8 — page de SIMULATION de paiement (sandbox local, CDC §16.1 :
// « scénario de démonstration indispensable » sans prestataire réel).
// Visible UNIQUEMENT quand le backend tourne en PAYDUNYA_MODE=simulation :
// la route POST /payments/<id>/simulation/ est verrouillée côté serveur
// (mode + propriétaire), cette page n'est donc qu'un pupitre d'affichage.
// En mode test/live, la page de paiement est celle hébergée par PayDunya.

import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { BanniereErreur } from "@/components/auth/Champ";
import { useProfil } from "@/hooks/useAuth";
import {
  useCommandeParReference,
  useSimulerPaiement,
} from "@/hooks/usePaiement";
import { formatFCFA } from "@/lib/format";

export default function PageSimulerPaiement() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto w-full max-w-3xl px-4 py-10" aria-hidden="true">
          <div className="h-72 animate-pulse rounded-3xl bg-marine-50" />
        </div>
      }
    >
      <ContenuSimulation />
    </Suspense>
  );
}

function ContenuSimulation() {
  const parametres = useParams<{ reference: string }>();
  const recherche = useSearchParams();
  const reference = parametres?.reference ?? "";
  const paiementId = Number(recherche?.get("paiement") ?? "0");

  const profilQ = useProfil();
  const commandeQ = useCommandeParReference(reference);
  const simulerQ = useSimulerPaiement();
  const [termine, setTermine] = useState<"succes" | "echec" | null>(null);

  const commande = commandeQ.data ?? null;
  const paiement = simulerQ.data ?? null;
  const connecte = profilQ.data !== null;

  if (commandeQ.isPending || profilQ.isPending) {
    return (
      <div className="mx-auto w-full max-w-3xl px-4 py-10" aria-hidden="true">
        <div className="h-72 animate-pulse rounded-3xl bg-marine-50" />
      </div>
    );
  }

  // Paiement déjà confirmé par une simulation précédente ?
  const statutFinal =
    paiement?.statut ?? commande?.paiement_actif?.statut ?? null;
  const confirme = statutFinal === "confirmee" || commande?.statut === "payee";
  const echoue = statutFinal === "echouee" || statutFinal === "annulee";

  return (
    <div className="mx-auto w-full max-w-3xl px-4 py-8 sm:px-6">
      <div className="rounded-2xl border-2 border-dashed border-orange-300 bg-orange-50 px-5 py-4">
        <p className="text-sm font-extrabold text-orange-800">
          Environnement de démonstration — aucun argent réel ne bouge
        </p>
        <p className="mt-1 text-xs leading-relaxed text-orange-700">
          Le backend tourne en PAYDUNYA_MODE=simulation : cette page remplace la
          page de paiement Wave / Orange Money de PayDunya le temps du
          développement. En mode « test » ou « live », c&apos;est la page
          sécurisée PayDunya qui s&apos;ouvre ici.
        </p>
      </div>

      <h1 className="mt-6 text-2xl font-extrabold tracking-tight text-marine-900 sm:text-3xl">
        Paiement de {commande ? formatFCFA(commande.total) : "…"}
      </h1>
      <p className="mt-1 text-sm text-texte-doux">
        Commande {reference} — canal choisi :{" "}
        {commande?.paiement_actif?.canal === "wave"
          ? "Wave"
          : commande?.paiement_actif?.canal === "orange_money"
            ? "Orange Money"
            : "libre"}
      </p>

      {!connecte ? (
        <div className="mt-8 rounded-3xl border border-bordure bg-white p-10 text-center shadow-xl shadow-marine-900/5">
          <h2 className="text-lg font-extrabold text-marine-900">
            Connecte-toi pour simuler le paiement
          </h2>
          <Link
            href="/connexion"
            className="mt-6 inline-block rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
          >
            Se connecter
          </Link>
        </div>
      ) : confirme ? (
        <div className="mt-8 rounded-3xl border border-sarcelle-200 bg-sarcelle-50 p-8 text-center shadow-xl shadow-sarcelle-600/10">
          <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-sarcelle-600">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={2.2}
              strokeLinecap="round"
              strokeLinejoin="round"
              className="h-7 w-7 text-white"
              aria-hidden="true"
            >
              <path d="M4.5 12.75l6 6 9-13.5" />
            </svg>
          </span>
          <h2 className="mt-4 text-lg font-extrabold text-marine-900">
            Paiement confirmé — fonds protégés
          </h2>
          <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-texte-doux">
            La commande {reference} est payée (confirmation serveur). Le vendeur
            prépare ta commande ; l&apos;argent ne lui est versé qu&apos;après
            ta confirmation de réception.
          </p>
          <Link
            href="/commandes"
            className="mt-6 inline-block rounded-xl bg-marine-700 px-5 py-2.5 text-sm font-bold text-white shadow-lg shadow-marine-900/20 transition hover:bg-marine-800"
          >
            Suivre ma commande
          </Link>
        </div>
      ) : (
        <div className="mt-8 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5 sm:p-8">
          <h2 className="text-lg font-extrabold text-marine-900">
            Simule un paiement sur ton téléphone
          </h2>
          <p className="mt-1 text-sm text-texte-doux">
            Choisis ce que « ferait » le portefeuille du client pour démontrer
            le parcours complet (CDC §16.1).
          </p>

          {echoue ? (
            <div className="mt-4">
              <BanniereErreur message="Paiement marqué échoué — la commande reste en attente ; tu peux retenter depuis Mes commandes." />
            </div>
          ) : null}
          {simulerQ.isError ? (
            <div className="mt-4">
              <BanniereErreur
                message={
                  simulerQ.error instanceof Error
                    ? simulerQ.error.message
                    : "La simulation a échoué."
                }
              />
            </div>
          ) : null}

          <div className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2">
            <button
              type="button"
              disabled={simulerQ.isPending || !paiementId}
              onClick={() => {
                setTermine("succes");
                simulerQ.mutate({ paiementId, resultat: "succes" });
              }}
              className="rounded-2xl border border-sky-300 bg-sky-50 px-5 py-4 text-sm font-extrabold text-sky-900 transition hover:bg-sky-100 disabled:opacity-60"
            >
              {simulerQ.isPending && termine === "succes"
                ? "Traitement…"
                : "Paiement Wave réussi"}
            </button>
            <button
              type="button"
              disabled={simulerQ.isPending || !paiementId}
              onClick={() => {
                setTermine("echec");
                simulerQ.mutate({ paiementId, resultat: "echec" });
              }}
              className="rounded-2xl border border-red-200 bg-red-50 px-5 py-4 text-sm font-extrabold text-red-800 transition hover:bg-red-100 disabled:opacity-60"
            >
              {simulerQ.isPending && termine === "echec"
                ? "Traitement…"
                : "Paiement refusé (échec)"}
            </button>
          </div>

          <p className="mt-4 text-[11px] leading-snug text-texte-doux">
            {paiementId
              ? "Le backend applique exactement les mêmes transitions et le même journal que pour un vrai callback prestataire (RG-02, RG-06)."
              : "Identifiant de paiement manquant dans l'URL — repasse par la page de paiement."}
          </p>
        </div>
      )}
    </div>
  );
}
