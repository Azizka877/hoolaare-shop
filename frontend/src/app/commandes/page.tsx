"use client";

// Lot 7 + lot 8 — mes commandes (CDC §6 : historique + paiement protégé).
// Chaque carte affiche l'instantané RG-01 des lignes : ce qui a été vendu
// au moment de l'achat, même si la fiche produit a changé depuis (RG-03).
// Lot 8 : bannière « payée » activée par /commandes?payee=REF (retour de
// la page de paiement) et bouton « Payer » sur les commandes en attente
// (RG-08 : une commande en_attente_paiement doit toujours pouvoir être
// payée, même après un échec ou une fermeture de navigateur).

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
  const payeeReference = parametres?.get("payee");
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

      {/* Confirmation après un paiement réussi (retour de /paiement) */}
      {payeeReference ? (
        <div className="mt-6">
          <BanniereSucces
            message={
              "Commande " +
              payeeReference +
              " payée — fonds protégés ! " +
              "Le vendeur est notifié et prépare ta commande. Retrouve-la ci-dessous."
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
            Ta première commande apparaîtra ici dès que tu confirmes un panier.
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
                        "rounded-full border px-3 py-1 text-xs font-bold " +
                        classes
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
                          {ligne.quantite} × {formatFCFA(ligne.prix_unitaire)}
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
                  {/* Lot 8 : une commande en attente peut TOUJOURS être payée
                  (après un échec, une annulation ou une fermeture de page). */}
                  {commande.statut === "en_attente_paiement" ? (
                    <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-marine-50 px-4 py-3">
                      <p className="text-xs font-semibold text-marine-800">
                        Stock réservé — il reste à payer{" "}
                        <span className="font-extrabold">
                          {formatFCFA(commande.total)}
                        </span>{" "}
                        pour lancer la livraison.
                      </p>
                      <Link
                        href={
                          "/paiement/" + encodeURIComponent(commande.reference)
                        }
                        className="rounded-lg bg-marine-700 px-4 py-2 text-xs font-extrabold text-white shadow-md shadow-marine-900/20 transition hover:bg-marine-800"
                      >
                        Payer {formatFCFA(commande.total)}
                      </Link>
                    </div>
                  ) : null}
                  {/* Lot 9 : suivi de livraison dès la commande payée —
                  expédition, code de remise, fenêtre d'inspection. */}
                  {commande.statut !== "en_attente_paiement" ? (
                    <div className="mt-3 flex justify-end">
                      <Link
                        href={
                          "/commandes/" + encodeURIComponent(commande.reference)
                        }
                        className="rounded-lg border border-bordure bg-white px-4 py-2 text-xs font-extrabold text-marine-700 transition hover:bg-marine-50"
                      >
                        Suivre la livraison →
                      </Link>
                    </div>
                  ) : null}
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
