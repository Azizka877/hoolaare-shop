/* eslint-disable @next/next/no-img-element */
"use client";

// Lot 7 — mes commandes (CDC §6 : historique des commandes). Chaque
// carte affiche l'instantané RG-01 des lignes : ce qui a été vendu au
// moment de l'achat, même si la fiche produit a changé depuis (RG-03).
// La bannière « nouvelle » est activée par /commandes?nouvelle=REF —
// redirection depuis le panier après une commande réussie.

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { BanniereErreur, BanniereSucces } from "@/components/auth/Champ";
import { useProfil } from "@/hooks/useAuth";
import { messageErreur, useCommandes } from "@/hooks/usePanier";
import { formatDateFR, formatFCFA } from "@/lib/format";

// Les statuts suivent le CDC §11 — commande ≠ paiement (RG-08) :
// le lot 7 ne crée que « en_attente_paiement », le lot 8 fera avancer.
const CLASSES_STATUT: Record<string, string> = {
  en_attente_paiement: "bg-marine-50 text-marine-700 border-marine-100",
  payee: "bg-sarcelle-50 text-sarcelle-700 border-sarcelle-100",
  acceptee: "bg-sarcelle-50 text-sarcelle-700 border-sarcelle-100",
  en_preparation: "bg-sarcelle-50 text-sarcelle-700 border-sarcelle-100",
  expediee: "bg-marine-100 text-marine-800 border-marine-200",
  livree: "bg-marine-100 text-marine-800 border-marine-200",
  terminee: "bg-marine-900 text-white border-marine-900",
  annulee: "bg-red-50 text-red-700 border-red-100",
  en_litige: "bg-red-50 text-red-700 border-red-100",
};

// Next 16 (cacheComponents) : useSearchParams exige une frontière
// Suspense pour le prerender — le contenu réel est dans ContenuCommandes.
export default function PageCommandes() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto w-full max-w-4xl px-4 py-10" aria-hidden="true">
          <div className="h-64 animate-pulse rounded-3xl bg-marine-50" />
        </div>
      }
    >
      <ContenuCommandes />
    </Suspense>
  );
}

function ContenuCommandes() {
  const parametres = useSearchParams();
  const nouvelleReference = parametres?.get("nouvelle");
  const profilQ = useProfil();
  const commandesQ = useCommandes();

  const connecte = profilQ.data !== null;
  const commandes = commandesQ.data ?? [];

  if (commandesQ.isPending || profilQ.isPending) {
    return (
      <div className="mx-auto w-full max-w-4xl px-4 py-10" aria-hidden="true">
        <div className="h-64 animate-pulse rounded-3xl bg-marine-50" />
      </div>
    );
  }

  return (
    <div className="mx-auto w-full max-w-4xl px-4 py-8 sm:px-6">
      <p className="text-xs font-extrabold uppercase tracking-widest text-sarcelle-600">
        Espace acheteur
      </p>
      <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-marine-900 sm:text-3xl">
        Mes commandes
      </h1>
      <p className="mt-1 text-sm text-texte-doux">
        Suivi des commandes, de la réservation du stock à la livraison.
      </p>

      {/* Confirmation après une commande passée depuis le panier */}
      {nouvelleReference ? (
        <div className="mt-6">
          <BanniereSucces
            message={
              "Commande " + nouvelleReference + " créée ! Ton stock est réservé " +
              "— le paiement protégé arrive au lot 8. Retrouve-la ci-dessous."
            }
          />
        </div>
      ) : null}

      {commandesQ.isError ? (
        <div className="mt-6">
          <BanniereErreur message={messageErreur(commandesQ.error)} />
        </div>
      ) : null}

      {!connecte && !commandesQ.isError ? (
        <div className="mt-8 rounded-3xl border border-bordure bg-white p-10 text-center shadow-xl shadow-marine-900/5">
          <h2 className="text-lg font-extrabold text-marine-900">
            Connecte-toi pour voir tes commandes
          </h2>
          <Link
            href="/connexion"
            className="mt-6 inline-block rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
          >
            Se connecter
          </Link>
        </div>
      ) : commandes.length === 0 && !commandesQ.isError ? (
        <div className="mt-8 rounded-3xl border border-bordure bg-white p-10 text-center shadow-xl shadow-marine-900/5">
          <h2 className="text-lg font-extrabold text-marine-900">
            Aucune commande pour l&apos;instant
          </h2>
          <p className="mt-2 text-sm text-texte-doux">
            Ta première commande apparaîtra ici dès que tu confirmes un
            panier.
          </p>
          <Link
            href="/"
            className="mt-6 inline-block rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
          >
            Découvrir le catalogue
          </Link>
        </div>
      ) : (
        <ul className="mt-8 space-y-5">
          {commandes.map((commande) => {
            const classes =
              CLASSES_STATUT[commande.statut] ??
              "bg-marine-50 text-marine-700 border-marine-100";
            return (
              <li
                key={commande.id}
                className="overflow-hidden rounded-3xl border border-bordure bg-white shadow-lg shadow-marine-900/5"
              >
                {/* En-tête de la commande */}
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-bordure bg-marine-50/60 px-5 py-4">
                  <div>
                    <p className="text-sm font-extrabold tracking-tight text-marine-900">
                      {commande.reference}
                    </p>
                    <p className="text-xs text-texte-doux">
                      Passée le {formatDateFR(commande.created_at)} ·{" "}
                      {commande.lignes.length} article
                      {commande.lignes.length > 1 ? "s" : ""}
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <span
                      className={
                        "rounded-full border px-3 py-1 text-xs font-bold " + classes
                      }
                    >
                      {commande.statut_affiche}
                    </span>
                    <span className="text-base font-extrabold text-marine-800">
                      {formatFCFA(commande.total)}
                    </span>
                  </div>
                </div>

                {/* Lignes : instantanés RG-01 */}
                <ul className="divide-y divide-bordure">
                  {commande.lignes.map((ligne) => (
                    <li
                      key={ligne.id}
                      className="flex items-start justify-between gap-4 px-5 py-3"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-sm font-bold text-marine-900">
                          {ligne.titre}
                        </p>
                        <p className="mt-0.5 text-xs text-texte-doux">
                          {ligne.quantite} ×{" "}
                          {formatFCFA(ligne.prix_unitaire)}
                        </p>
                      </div>
                      <span className="shrink-0 text-sm font-extrabold text-marine-800">
                        {formatFCFA(ligne.sous_total)}
                      </span>
                    </li>
                  ))}
                </ul>

                {/* Livraison demandée */}
                <div className="border-t border-bordure bg-white px-5 py-3">
                  <p className="text-xs leading-relaxed text-texte-doux">
                    <span className="font-bold text-marine-800">
                      Livraison :
                    </span>{" "}
                    {commande.adresse} · {commande.telephone}
                    {commande.note ? " · Note : " + commande.note : ""}
                  </p>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
