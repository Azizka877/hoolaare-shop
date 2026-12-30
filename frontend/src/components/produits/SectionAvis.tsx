"use client";

// Lot 19 — section « Avis vérifiés » (CDC §16 « Review », RG-09).
// RG-09 : seul un acheteur ayant une commande effectivement réalisée
// (livrée ou terminée) peut publier — le backend refuse tout le reste
// et le front propose exactement les commandes éligibles. La moyenne
// affichée vient de l'agrégat backend (RG-01), jamais recalculée ici.

import { useState } from "react";
import { BanniereErreur, BanniereSucces } from "@/components/auth/Champ";
import BoutonSignaler from "@/components/signalements/BoutonSignaler";
import { useAuth } from "@/hooks/useAuth";
import { useAvis, useEligibiliteAvis, usePublierAvis } from "@/hooks/useAvis";
import { messageErreur } from "@/hooks/usePanier";
import { formatDateFR } from "@/lib/format";

const TRACE_ETOILE =
  "M11.48 3.499a.562.562 0 011.04 0l2.125 5.111a.563.563 0 00.475.345l5.518.442c.499.04.701.663.321.988l-4.204 3.602a.563.563 0 00-.182.557l1.285 5.385a.562.562 0 01-.84.61l-4.725-2.885a.563.563 0 00-.586 0L6.982 20.54a.562.562 0 01-.84-.61l1.285-5.386a.562.562 0 00-.182-.557l-4.204-3.602a.563.563 0 01.321-.988l5.518-.442a.563.563 0 00.475-.345L11.48 3.5z";

function Etoile({ pleine, grande }: { pleine: boolean; grande?: boolean }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill={pleine ? "currentColor" : "none"}
      stroke="currentColor"
      strokeWidth={1.5}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={grande ? "h-6 w-6" : "h-4 w-4"}
      aria-hidden="true"
    >
      <path d={TRACE_ETOILE} />
    </svg>
  );
}

function EtoilesLecture({ note }: { note: number }) {
  const arrondie = Math.round(note);
  return (
    <span
      className="flex items-center gap-0.5 text-sarcelle-500"
      role="img"
      aria-label={"Note " + note + " sur 5"}
    >
      {[1, 2, 3, 4, 5].map((n) => (
        <Etoile key={n} pleine={n <= arrondie} />
      ))}
    </span>
  );
}

export default function SectionAvis({
  produitId,
  moyenne,
  nbAvis,
}: {
  produitId: number;
  moyenne?: number | null;
  nbAvis?: number;
}) {
  const { utilisateur, statut } = useAuth();
  const connecte = statut === "connecte" && utilisateur !== null;
  const avisQ = useAvis(produitId);
  const eligibiliteQ = useEligibiliteAvis(produitId, connecte);
  const [reference, setReference] = useState("");
  const [note, setNote] = useState(0);
  const [survol, setSurvol] = useState(0);
  const [commentaire, setCommentaire] = useState("");
  const [erreurForm, setErreurForm] = useState("");
  const [succes, setSucces] = useState(false);
  const publier = usePublierAvis(produitId);

  const avis = avisQ.data?.results ?? [];
  const total = avisQ.data?.count ?? nbAvis ?? 0;
  const eligibilite = eligibiliteQ.data ?? null;
  const survolee = survol || note;

  function soumettre() {
    setErreurForm("");
    setSucces(false);
    if (note < 1) {
      setErreurForm("Choisissez une note de 1 à 5 étoiles.");
      return;
    }
    if (!reference) {
      setErreurForm(
        "Choisissez la commande associée — c'est la preuve d'achat vérifié (RG-09).",
      );
      return;
    }
    publier.mutate(
      { reference, note, commentaire },
      {
        onSuccess: () => {
          setSucces(true);
          setReference("");
          setNote(0);
          setCommentaire("");
        },
        onError: (erreur) => setErreurForm(messageErreur(erreur)),
      },
    );
  }

  return (
    <section className="rounded-2xl mt-3 border border-bordure bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-extrabold uppercase tracking-wide text-marine-900">
          Avis vérifiés
        </h2>
        {total > 0 ? (
          <p className="flex flex-wrap items-center gap-2 text-sm">
            <EtoilesLecture note={moyenne ?? 0} />
            <span className="font-extrabold text-marine-900">
              {moyenne != null ? moyenne.toFixed(1).replace(".", ",") : "—"}
              /5
            </span>
            <span className="text-xs text-texte-doux">
              {total} avis — achats vérifiés (RG-09)
            </span>
          </p>
        ) : null}
      </div>

      {avisQ.isPending ? (
        <div className="mt-4 space-y-2" aria-hidden="true">
          <div className="h-16 animate-pulse rounded-xl bg-marine-50" />
          <div className="h-16 animate-pulse rounded-xl bg-marine-50" />
        </div>
      ) : null}

      {!avisQ.isPending && total === 0 ? (
        <p className="mt-3 rounded-xl bg-marine-50 px-4 py-3 text-sm leading-relaxed text-texte-doux">
          Aucun avis pour le moment. Les avis « vérifiés » sont réservés aux
          acheteurs ayant reçu leur commande — impossible de publier sans achat
          réalisé (RG-09).
        </p>
      ) : null}

      {!avisQ.isPending && total > 0 ? (
        <ul className="mt-4 space-y-3">
          {avis.map((a) => (
            <li
              key={a.id}
              className="rounded-xl border border-bordure bg-marine-50/50 px-4 py-3"
            >
              <div className="flex flex-wrap items-center gap-2">
                <EtoilesLecture note={a.note} />
                <span className="text-sm font-extrabold text-marine-900">
                  {a.acheteur}
                </span>
                <span className="flex items-center gap-1 rounded-full bg-sarcelle-100 px-2 py-0.5 text-[11px] font-bold text-sarcelle-800">
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth={2}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    className="h-3 w-3"
                    aria-hidden="true"
                  >
                    <path d="M9 12.75L11.25 15 15 9.75m-3-7.036A11.959 11.959 0 013.598 6 11.99 11.99 0 003 9.749c0 5.592 3.824 10.29 9 11.623 5.176-1.332 9-6.03 9-11.622 0-1.31-.21-2.571-.598-3.751h-.152c-3.196 0-6.1-1.248-8.25-3.285z" />
                  </svg>
                  Achat vérifié
                </span>
                <span className="ml-auto flex items-center gap-3">
                  <span className="text-xs text-texte-doux">
                    {formatDateFR(a.created_at)}
                  </span>
                  {/* Signaler un avis — jamais sur le sien (S-2 refait
                      côté backend, mais autant ne pas l'afficher). */}
                  {connecte && utilisateur?.username !== a.acheteur ? (
                    <BoutonSignaler
                      cible="avis"
                      cibleId={a.id}
                      libelle={"Avis de " + a.acheteur + " — " + a.note + "/5"}
                      compact
                    />
                  ) : null}
                </span>
              </div>
              {a.commentaire ? (
                <p className="mt-2 text-sm leading-relaxed text-texte">
                  {a.commentaire}
                </p>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}

      {/* Formulaire — uniquement pour un acheteur éligible (RG-09). */}
      {connecte && eligibilite?.peut_laisser ? (
        <form
          onSubmit={(evenement) => {
            evenement.preventDefault();
            soumettre();
          }}
          className="mt-5 rounded-xl border border-sarcelle-200 bg-sarcelle-50 p-4"
        >
          <p className="text-xs font-extrabold uppercase tracking-wide text-sarcelle-700">
            Laisser un avis vérifié
          </p>
          {succes ? (
            <div className="mt-2">
              <BanniereSucces message="Merci ! Votre avis vérifié est publié." />
            </div>
          ) : null}
          {erreurForm ? (
            <div className="mt-2">
              <BanniereErreur message={erreurForm} />
            </div>
          ) : null}

          <div className="mt-3 flex items-center gap-1">
            {[1, 2, 3, 4, 5].map((n) => (
              <button
                key={n}
                type="button"
                onClick={() => setNote(n)}
                onMouseEnter={() => setSurvol(n)}
                onMouseLeave={() => setSurvol(0)}
                aria-label={n + " étoile" + (n > 1 ? "s" : "")}
                className="p-0.5 text-sarcelle-600 transition hover:scale-110"
              >
                <Etoile pleine={n <= survolee} grande />
              </button>
            ))}
            <span className="ml-1 text-xs font-semibold text-texte-doux">
              Votre note
            </span>
          </div>

          <label
            htmlFor={"avis-commande-" + produitId}
            className="mt-3 block text-xs font-semibold text-texte"
          >
            Commande concernée (preuve d&apos;achat vérifié)
          </label>
          <select
            id={"avis-commande-" + produitId}
            value={reference}
            onChange={(evenement) => setReference(evenement.target.value)}
            className="mt-1 w-full rounded-xl border border-bordure bg-white px-3 py-2 text-sm"
          >
            <option value="">— choisir la commande —</option>
            {eligibilite.commandes.map((commande) => (
              <option key={commande.reference} value={commande.reference}>
                {commande.libelle}
              </option>
            ))}
          </select>

          <label
            htmlFor={"avis-commentaire-" + produitId}
            className="mt-3 block text-xs font-semibold text-texte"
          >
            Votre commentaire (facultatif)
          </label>
          <textarea
            id={"avis-commentaire-" + produitId}
            value={commentaire}
            onChange={(evenement) => setCommentaire(evenement.target.value)}
            rows={3}
            maxLength={2000}
            placeholder="Qualité du produit, respect de la description, livraison…"
            className="mt-1 w-full rounded-xl border border-bordure bg-white px-3 py-2 text-sm"
          />

          <button
            type="submit"
            disabled={publier.isPending}
            className="mt-3 rounded-xl bg-sarcelle-600 px-4 py-2 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-500 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {publier.isPending ? "Publication…" : "Publier mon avis vérifié"}
          </button>
        </form>
      ) : null}
    </section>
  );
}
