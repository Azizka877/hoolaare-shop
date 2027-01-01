"use client";

// Lot 9 — livraisons du vendeur (CDC §8 : parcours de preuve adapté à la
// livraison directe par le vendeur). File de travail : les commandes
// payées à expédier (avec l'adresse de remise), puis le colis avance
// (prise en charge → transit → arrivée → présentée) et le vendeur saisit
// le code de remise communiqué par l'acheteur : SANS ce code, la
// plateforme refuse la livraison (RG-07 — la confirmation unilatérale du
// vendeur est bloquée côté backend ; RG-06 : chaque étape est journalisée).

import { useState } from "react";
import { BanniereErreur } from "@/components/auth/Champ";
import {
  useCommandesAExpedier,
  useExpedierLivraison,
  useLivraisonsVendeur,
  useTransitionLivraison,
  useVerifierCodeRemise,
} from "@/hooks/useLivraison";
import { formatDateFR, formatFCFA } from "@/lib/format";
import type { Livraison } from "@/lib/api";

const CLASSES_LIVRAISON: Record<string, string> = {
  prise_en_charge: "bg-marine-50 text-marine-700 border-marine-100",
  en_transit: "bg-marine-100 text-marine-800 border-marine-200",
  arrivee: "bg-marine-100 text-marine-800 border-marine-200",
  presentee: "bg-sarcelle-50 text-sarcelle-700 border-sarcelle-100",
  livree: "bg-marine-900 text-white border-marine-900",
  refusee: "bg-red-50 text-red-700 border-red-100",
  echec: "bg-red-50 text-red-700 border-red-100",
  retour_expediteur: "bg-red-50 text-red-700 border-red-100",
};

const ETAPES_AVANCEES = ["en_transit", "arrivee", "presentee"] as const;

export default function PanneauLivraisons() {
  const livraisonsQ = useLivraisonsVendeur();
  const aExpedierQ = useCommandesAExpedier();
  const expedierQ = useExpedierLivraison();
  const [erreur, setErreur] = useState<string | null>(null);

  const livraisons = livraisonsQ.data ?? [];
  const aExpedier = aExpedierQ.data ?? [];
  const aTraiter = livraisons.filter((l) =>
    ["prise_en_charge", "en_transit", "arrivee", "presentee"].includes(
      l.statut,
    ),
  );
  const terminees = livraisons.filter(
    (l) =>
      !["prise_en_charge", "en_transit", "arrivee", "presentee"].includes(
        l.statut,
      ),
  );

  const expédier = (reference: string) => {
    setErreur(null);
    expedierQ.mutate(
      { reference: reference },
      { onError: (e) => setErreur(e.message) },
    );
  };

  return (
    <section className="rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5 sm:p-8">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-extrabold text-marine-900">Livraisons</h2>
          <p className="mt-1 text-xs leading-relaxed text-texte-doux">
            Expédie tes commandes payées, fais avancer le colis, puis demande le
            code de remise à l&apos;acheteur : sans ce code, la plateforme
            refuse la livraison — il protège les deux parties.
          </p>
        </div>
        <span className="rounded-full bg-marine-50 px-3 py-1 text-xs font-bold text-marine-700">
          {aExpedier.length} à expédier · {aTraiter.length} en cours
        </span>
      </div>

      {erreur ? (
        <div className="mt-4">
          <BanniereErreur message={erreur} />
        </div>
      ) : null}
      {livraisonsQ.isError || aExpedierQ.isError ? (
        <div className="mt-4">
          <BanniereErreur message="Impossible de charger tes livraisons (backend allumé ?)." />
        </div>
      ) : null}

      <div className="mt-5 space-y-4">
        {livraisonsQ.isPending || aExpedierQ.isPending ? (
          <div
            className="h-24 animate-pulse rounded-2xl bg-marine-50"
            aria-hidden="true"
          />
        ) : aExpedier.length === 0 && livraisons.length === 0 ? (
          <p className="rounded-2xl bg-marine-50/60 px-4 py-6 text-center text-xs leading-relaxed text-texte-doux">
            Aucune livraison pour l&apos;instant — les commandes payées
            apparaissent ici dès qu&apos;un acheteur a confirmé son paiement.
          </p>
        ) : (
          <>
            {/* File : commandes payées à expédier */}
            {aExpedier.map((commande) => (
              <article
                key={commande.reference}
                className="rounded-2xl border border-sarcelle-100 bg-sarcelle-50/50 p-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-sm font-extrabold text-marine-900">
                      {commande.reference}
                    </p>
                    <p className="mt-0.5 text-xs text-texte-doux">
                      {formatDateFR(commande.created_at)} ·{" "}
                      <span className="font-bold text-marine-800">
                        {formatFCFA(commande.total)}
                      </span>{" "}
                      · fonds protégés
                    </p>
                    <ul className="mt-1.5 space-y-0.5">
                      {commande.lignes.map((ligne) => (
                        <li
                          key={ligne.titre}
                          className="text-xs text-marine-700"
                        >
                          {ligne.quantite} × {ligne.titre}
                        </li>
                      ))}
                    </ul>
                    <p className="mt-1.5 text-[11px] leading-relaxed text-texte-doux">
                      <span className="font-bold text-marine-800">
                        Remise au :
                      </span>{" "}
                      {commande.adresse} · {commande.telephone}
                    </p>
                  </div>
                  <button
                    type="button"
                    disabled={expedierQ.isPending}
                    onClick={() => expédier(commande.reference)}
                    className="rounded-lg bg-marine-700 px-4 py-2 text-xs font-extrabold text-white shadow-md shadow-marine-900/20 transition hover:bg-marine-800 disabled:opacity-40"
                  >
                    {expedierQ.isPending ? "Expédition…" : "Expédier"}
                  </button>
                </div>
              </article>
            ))}

            {/* Colis en route */}
            {aTraiter.map((livraison) => (
              <CarteLivraison
                key={livraison.reference}
                livraison={livraison}
                onErreur={setErreur}
              />
            ))}

            {/* Terminées / interrompues */}
            {terminees.length > 0 ? (
              <details className="rounded-2xl border border-bordure px-4 py-3">
                <summary className="cursor-pointer text-xs font-extrabold text-marine-700">
                  {terminees.length} livraison(s) terminée(s) ou interrompue(s)
                </summary>
                <ul className="mt-3 space-y-3">
                  {terminees.map((livraison) => (
                    <CarteLivraison
                      key={livraison.reference}
                      livraison={livraison}
                      onErreur={setErreur}
                      compacte
                    />
                  ))}
                </ul>
              </details>
            ) : null}
          </>
        )}
      </div>
    </section>
  );
}

function CarteLivraison({
  livraison,
  onErreur,
  compacte = false,
}: {
  livraison: Livraison;
  onErreur: (message: string | null) => void;
  compacte?: boolean;
}) {
  const transitionQ = useTransitionLivraison();
  const verifierQ = useVerifierCodeRemise();
  const [code, setCode] = useState("");

  const classes =
    CLASSES_LIVRAISON[livraison.statut] ??
    "bg-marine-50 text-marine-700 border-marine-100";
  const reference = livraison.commande_reference;
  const busy = transitionQ.isPending || verifierQ.isPending;

  const avancer = (statut: "en_transit" | "arrivee" | "presentee") => {
    onErreur(null);
    transitionQ.mutate(
      { reference: reference, statut: statut },
      { onError: (e) => onErreur(e.message) },
    );
  };

  const verifier = () => {
    onErreur(null);
    verifierQ.mutate(
      { reference: reference, code: code.trim() },
      {
        onSuccess: () => setCode(""),
        onError: (e) => onErreur(e.message),
      },
    );
  };

  return (
    <article className="rounded-2xl border border-bordure bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          <p className="truncate text-sm font-extrabold text-marine-900">
            {reference}
          </p>
          <p className="text-xs text-texte-doux">
            {livraison.reference} · créée le{" "}
            {formatDateFR(livraison.created_at)}
            {livraison.commande_statut === "terminee"
              ? " · reversement : " + livraison.statut_reversement_affiche
              : ""}
          </p>
        </div>
        <span
          className={
            "rounded-full border px-3 py-1 text-xs font-bold " + classes
          }
        >
          {livraison.statut_affiche}
        </span>
      </div>

      {/* Reversement (feuille de route 4.1) : séparation claire des
          revenus — le vendeur voit son NET, la part plateforme est
          explicite. Les montants sont figés côté backend (RG-03). */}
      {livraison.reversement ? (
        <div className="mt-3 grid gap-2 sm:grid-cols-3">
          <div className="rounded-xl border border-bordure bg-marine-50/40 px-3 py-2">
            <p className="text-[11px] font-bold uppercase tracking-wide text-texte-doux">
              Brut produits
            </p>
            <p className="mt-0.5 text-sm font-extrabold text-marine-900">
              {formatFCFA(livraison.reversement.montant_brut)}
            </p>
          </div>
          <div className="rounded-xl border border-bordure bg-marine-50/40 px-3 py-2">
            <p className="text-[11px] font-bold uppercase tracking-wide text-texte-doux">
              Commission plateforme
            </p>
            <p className="mt-0.5 text-sm font-extrabold text-marine-900">
              {formatFCFA(livraison.reversement.commission_montant)}
            </p>
          </div>
          <div className="rounded-xl border border-sarcelle-100 bg-sarcelle-50/60 px-3 py-2">
            <p className="text-[11px] font-bold uppercase tracking-wide text-texte-doux">
              Net pour toi
            </p>
            <p className="mt-0.5 text-sm font-extrabold text-sarcelle-700">
              {formatFCFA(livraison.reversement.montant_net)}
            </p>
          </div>
        </div>
      ) : null}

      {!compacte ? (
        <div className="mt-4 space-y-3">
          {/* Chaîne de progression CDC §11 (hors « livrée » : OTP requis) */}
          <div className="flex flex-wrap gap-2">
            {(
              [
                ["en_transit", "En transit"],
                ["arrivee", "Arrivée"],
                ["presentee", "Présentée"],
              ] as const
            ).map(([statut, etiquette]) => {
              const dejaFait =
                ETAPES_AVANCEES.indexOf(
                  livraison.statut as (typeof ETAPES_AVANCEES)[number],
                ) > ETAPES_AVANCEES.indexOf(statut);
              const estActuelle = livraison.statut === statut;
              const rangActuel =
                livraison.statut === "prise_en_charge"
                  ? -1
                  : ETAPES_AVANCEES.indexOf(
                      livraison.statut as (typeof ETAPES_AVANCEES)[number],
                    );
              const accessible =
                rangActuel >= 0 &&
                ETAPES_AVANCEES.indexOf(statut) === rangActuel + 1;
              return (
                <button
                  key={statut}
                  type="button"
                  disabled={busy || dejaFait || !accessible}
                  onClick={() => avancer(statut)}
                  className={
                    "rounded-lg px-3 py-2 text-xs font-extrabold transition disabled:opacity-40 " +
                    (estActuelle
                      ? "bg-marine-700 text-white shadow-md shadow-marine-900/20"
                      : "border border-bordure bg-white text-marine-700 hover:bg-marine-50")
                  }
                  title={
                    accessible
                      ? "Faire avancer le colis"
                      : dejaFait
                        ? "Étape déjà franchie"
                        : "Fais d'abord franchir l'étape précédente"
                  }
                >
                  {estActuelle ? "→ " : ""}
                  {etiquette}
                </button>
              );
            })}
          </div>

          {/* Saisie du code de remise de l'acheteur (RG-07) */}
          {livraison.statut === "presentee" ? (
            <div className="rounded-xl border border-sarcelle-100 bg-sarcelle-50/60 p-3">
              <p className="text-xs font-extrabold text-marine-900">
                L&apos;acheteur t&apos;a donné son code de remise ?
              </p>
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <input
                  value={code}
                  onChange={(e) =>
                    setCode(e.target.value.replace(/\D/g, "").slice(0, 6))
                  }
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  placeholder="6 chiffres"
                  className="w-32 rounded-lg border border-bordure bg-white px-3 py-2 font-mono text-sm font-extrabold tracking-[0.25em] text-marine-900 outline-none focus:border-sarcelle-400"
                  aria-label="Code de remise communiqué par l'acheteur"
                />
                <button
                  type="button"
                  disabled={busy || code.length !== 6}
                  onClick={verifier}
                  className="rounded-lg bg-sarcelle-600 px-4 py-2 text-xs font-extrabold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700 disabled:opacity-40"
                >
                  {verifierQ.isPending
                    ? "Vérification…"
                    : "Confirmer la remise"}
                </button>
              </div>
              <p className="mt-2 text-[11px] leading-relaxed text-texte-doux">
                5 codes faux bloquent la vérification 15 minutes (anti fraude).
                Si l&apos;acheteur s&apos;est trompé, il régénère son code
                depuis sa page de suivi.
              </p>
            </div>
          ) : null}
        </div>
      ) : null}
    </article>
  );
}
