"use client";

// Fonctionnalité n°2 — signalement d'un contenu (CDC §9).
// Le bouton s'affiche partout où un contenu public existe : fiche
// produit, page boutique, avis. Tout est refait côté backend (S-1
// doublon actif, S-2 auto-signalement, S-3 cible unique, throttle
// 10/min) — le front ne gère que le confort : une modale claire, les
// six motifs officiels, un champ de détails et le message d'erreur
// renvoyé par l'API (lisible, en français).
// Visiteur : le clic renvoie vers /connexion (même règle que le cœur).

import { useRouter } from "next/navigation";
import { useState } from "react";
import Modale from "@/components/ui/Modale";
import { creerSignalement } from "@/lib/api";
import { obtenirAccess } from "@/lib/api";
import type { CibleSignalement, MotifSignalement } from "@/types";

const MOTIFS: { valeur: MotifSignalement; libelle: string; aide: string }[] = [
  {
    valeur: "arnaque",
    libelle: "Arnaque / prix trompeur",
    aide: "Le produit ne vaut pas le prix affiché, la livraison n'arrive jamais…",
  },
  {
    valeur: "non_conforme",
    libelle: "Description non conforme",
    aide: "L'article reçu ne correspond pas à la description ni aux photos.",
  },
  {
    valeur: "contenu_interdit",
    libelle: "Contenu interdit",
    aide: "Produit ou discours interdit par les règles de la plateforme.",
  },
  {
    valeur: "contrefacon",
    libelle: "Contrefaçon suspectée",
    aide: "Marque ou logo imité sans autorisation.",
  },
  {
    valeur: "spam",
    libelle: "Spam / publicité",
    aide: "Publication répétée, publicité hors sujet.",
  },
  {
    valeur: "autre",
    libelle: "Autre",
    aide: "Explique le problème dans le champ de détails.",
  },
];

const VARIANTES: Record<CibleSignalement, string> = {
  produit: "ce produit",
  boutique: "cette boutique",
  avis: "cet avis",
};

export default function BoutonSignaler({
  cible,
  cibleId,
  libelle,
  compact = false,
}: {
  cible: CibleSignalement;
  cibleId: number;
  /** Titre du contenu visé — affiché dans la modale (jamais envoyé). */
  libelle: string;
  /** Vrai : simple lien discret « Signaler » (avis, fiche produit). */
  compact?: boolean;
}) {
  const router = useRouter();
  const [ouverte, setOuverte] = useState(false);
  const [motif, setMotif] = useState<MotifSignalement | null>(null);
  const [details, setDetails] = useState("");
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const [merci, setMerci] = useState(false);

  function ouvrir() {
    if (!obtenirAccess()) {
      router.push("/connexion");
      return;
    }
    setErreur("");
    setMerci(false);
    setMotif(null);
    setDetails("");
    setOuverte(true);
  }

  async function envoyer() {
    if (!motif) {
      setErreur("Choisissez un motif de signalement.");
      return;
    }
    setErreur("");
    setEnvoi(true);
    try {
      await creerSignalement(cible, cibleId, motif, details);
      setMerci(true);
    } catch (e) {
      setErreur(
        e instanceof Error ? e.message : "Une erreur est survenue — réessaie.",
      );
    } finally {
      setEnvoi(false);
    }
  }

  return (
    <>
      <button
        type="button"
        onClick={ouvrir}
        aria-label={"Signaler " + VARIANTES[cible]}
        title={"Signaler " + VARIANTES[cible]}
        className={
          compact
            ? "inline-flex items-center gap-1 text-xs font-semibold text-texte-doux transition hover:text-red-600"
            : "inline-flex items-center gap-1.5 rounded-xl border border-bordure bg-white px-3 py-2 text-xs font-bold text-texte-doux transition hover:border-red-200 hover:text-red-600"
        }
      >
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={1.8}
          strokeLinecap="round"
          strokeLinejoin="round"
          className={compact ? "h-3.5 w-3.5" : "h-4 w-4"}
          aria-hidden="true"
        >
          <path d="M3 21v-4m0 0V5a2 2 0 012-2h6.5a1 1 0 011 1v1m-7.5 11a2.5 2.5 0 015 0m0 0h5.243a2 2 0 000-4l-4.374-1.256A.5.5 0 0112.5 8.3V4m-6 13v-4" />
        </svg>
        {compact ? "Signaler" : "Signaler " + VARIANTES[cible]}
      </button>

      <Modale
        ouverte={ouverte}
        onFermer={() => setOuverte(false)}
        titre="Signaler un contenu"
        sousTitre={
          libelle.length > 60 ? libelle.slice(0, 57) + "…" : libelle
        }
      >
        {merci ? (
          <div className="space-y-4 text-center">
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-sarcelle-100 text-sarcelle-700">
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth={2}
                strokeLinecap="round"
                strokeLinejoin="round"
                className="h-7 w-7"
                aria-hidden="true"
              >
                <path d="M4.5 12.75l6 6 9-13.5" />
              </svg>
            </div>
            <p className="text-sm font-bold text-marine-900">
              Merci — ton signalement est enregistré.
            </p>
            <p className="text-sm leading-relaxed text-texte-doux">
              L&apos;équipe de modération va l&apos;examiner. Tu peux suivre son
              statut depuis ton profil.
            </p>
            <button
              type="button"
              onClick={() => setOuverte(false)}
              className="w-full rounded-xl bg-marine-700 px-4 py-3 text-sm font-bold text-white transition hover:bg-marine-800"
            >
              Fermer
            </button>
          </div>
        ) : (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void envoyer();
            }}
            className="space-y-4"
          >
            <p className="text-sm leading-relaxed text-texte-doux">
              Pourquoi signales-tu {VARIANTES[cible]} ? Un signalement est
              confidentiel : le vendeur n&apos;en connaît jamais l&apos;auteur.
            </p>
            <fieldset className="space-y-2">
              <legend className="text-xs font-extrabold uppercase tracking-wide text-marine-900">
                Motif
              </legend>
              {MOTIFS.map((m) => (
                <label
                  key={m.valeur}
                  className={
                    "flex cursor-pointer items-start gap-3 rounded-xl border px-4 py-3 transition " +
                    (motif === m.valeur
                      ? "border-sarcelle-400 bg-sarcelle-50"
                      : "border-bordure bg-white hover:border-sarcelle-200")
                  }
                >
                  <input
                    type="radio"
                    name="motif"
                    value={m.valeur}
                    checked={motif === m.valeur}
                    onChange={() => setMotif(m.valeur)}
                    className="mt-1 h-4 w-4 accent-sarcelle-600"
                  />
                  <span>
                    <span className="block text-sm font-bold text-marine-900">
                      {m.libelle}
                    </span>
                    <span className="block text-xs leading-relaxed text-texte-doux">
                      {m.aide}
                    </span>
                  </span>
                </label>
              ))}
            </fieldset>
            <div>
              <label
                htmlFor="details-signalement"
                className="text-xs font-extrabold uppercase tracking-wide text-marine-900"
              >
                Détails (facultatif)
              </label>
              <textarea
                id="details-signalement"
                value={details}
                onChange={(e) => setDetails(e.target.value)}
                rows={3}
                maxLength={2000}
                placeholder="Décris le problème — ça aide la modération à trancher vite."
                className="mt-1.5 w-full rounded-xl border border-bordure bg-white px-4 py-3 text-sm text-texte outline-none transition focus:border-sarcelle-400 focus:ring-2 focus:ring-sarcelle-100"
              />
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
              className="w-full rounded-xl bg-red-600 px-4 py-3 text-sm font-bold text-white transition hover:bg-red-700 disabled:cursor-wait disabled:opacity-60"
            >
              {envoi ? "Envoi…" : "Envoyer le signalement"}
            </button>
          </form>
        )}
      </Modale>
    </>
  );
}
