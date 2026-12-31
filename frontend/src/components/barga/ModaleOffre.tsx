"use client";

// Barga (feuille de route Niveau 3.1) — « Faire une offre ».
// Le montant est validé par le BACKEND (B-1 : inférieur au prix affiché,
// B-2 : une seule offre en attente) — cette modale ne fait que guider :
// une barre de suggestion 70/80/90 % et un message d'erreur lisible.

import { useState } from "react";
import Modale from "@/components/ui/Modale";
import { faireOffre } from "@/lib/api";
import { formatFCFA } from "@/lib/format";

export default function ModaleOffre({
  ouverte,
  onFermer,
  produitId,
  produitTitre,
  prix,
  varianteId,
  varianteNom,
}: {
  ouverte: boolean;
  onFermer: () => void;
  produitId: number;
  produitTitre: string;
  prix: string;
  varianteId?: number;
  varianteNom?: string;
}) {
  const [montant, setMontant] = useState("");
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const [merci, setMerci] = useState(false);

  const prixNombre = Number(prix);
  const suggestions = [0.7, 0.8, 0.9]
    .map((part) => Math.round((prixNombre * part) / 100) * 100)
    .filter((s) => s > 0 && s < prixNombre);

  async function envoyer() {
    if (!montant) {
      setErreur("Indique le montant de ton offre.");
      return;
    }
    setErreur("");
    setEnvoi(true);
    try {
      await faireOffre(produitId, montant, varianteId);
      setMerci(true);
    } catch (e) {
      setErreur(
        e instanceof Error ? e.message : "Une erreur est survenue — réessaie.",
      );
    } finally {
      setEnvoi(false);
    }
  }

  function fermer() {
    setMontant("");
    setErreur("");
    setMerci(false);
    onFermer();
  }

  return (
    <Modale
      ouverte={ouverte}
      onFermer={fermer}
      titre="Faire une offre (barga)"
      sousTitre={
        (varianteNom ? varianteNom + " · " : "") +
        formatFCFA(prix) +
        " affiché — négocie comme au marché."
      }
    >
      {merci ? (
        <div className="space-y-4 text-center">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-sarcelle-100 text-2xl">
            🤝
          </div>
          <p className="text-sm font-bold text-marine-900">
            Offre envoyée au vendeur !
          </p>
          <p className="text-sm leading-relaxed text-texte-doux">
            Il a 48 h pour répondre : accepter, refuser ou faire une
            contre-offre. Tu suis tout depuis la page « Négociations » et
            reçois la réponse ici même.
          </p>
          <button
            type="button"
            onClick={fermer}
            className="w-full rounded-xl bg-marine-700 px-4 py-3 text-sm font-bold text-white transition hover:bg-marine-800"
          >
            Fermer
          </button>
        </div>
      ) : (
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            void envoyer();
          }}
        >
          <p className="text-sm leading-relaxed text-texte-doux">
            Propose ton prix pour «{" "}
            <span className="font-bold text-marine-900">{produitTitre}</span>{" "}
            ». Une fois d&apos;accord, le prix négocié est verrouillé 24 h
            pour toi — le temps de commander.
          </p>
          <div className="flex flex-wrap gap-2">
            {suggestions.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => setMontant(String(s))}
                className="rounded-xl border border-bordure bg-white px-3.5 py-2 text-sm font-bold text-marine-700 transition hover:border-sarcelle-400 hover:text-sarcelle-700"
              >
                {formatFCFA(String(s))}
              </button>
            ))}
          </div>
          <div>
            <label
              htmlFor="montant-offre"
              className="text-xs font-extrabold uppercase tracking-wide text-marine-900"
            >
              Ton offre (FCFA)
            </label>
            <input
              id="montant-offre"
              type="number"
              min="1"
              step="0.01"
              value={montant}
              onChange={(e) => setMontant(e.target.value)}
              placeholder={String(suggestions[suggestions.length - 1] ?? "")}
              required
              className="mt-1.5 w-full rounded-xl border border-bordure bg-white px-4 py-3 text-lg font-extrabold text-marine-900 outline-none transition focus:border-sarcelle-400 focus:ring-4 focus:ring-sarcelle-100"
            />
            {montant && Number(montant) >= prixNombre ? (
              <p className="mt-1 text-xs font-semibold text-red-600">
                Une offre doit rester inférieure au prix affiché — sinon
                autant acheter directement.
              </p>
            ) : null}
          </div>
          {erreur ? (
            <p
              role="alert"
              className="rounded-xl bg-red-50 px-4 py-3 text-sm font-semibold text-red-700"
            >
              {erreur}
            </p>
          ) : null}
          <button
            type="submit"
            disabled={envoi}
            className="w-full rounded-xl bg-sarcelle-600 px-4 py-3 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700 disabled:cursor-wait disabled:opacity-60"
          >
            {envoi ? "Envoi…" : "Envoyer l'offre au vendeur"}
          </button>
        </form>
      )}
    </Modale>
  );
}
