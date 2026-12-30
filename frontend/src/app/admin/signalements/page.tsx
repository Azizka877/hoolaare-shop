"use client";

// Fonctionnalité n°2 — file de modération des signalements (CDC §9,
// RG-10). L'admin voit chaque signalement avec sa cible et son auteur,
// filtre par statut / cible / motif, et tranche avec une décision
// MOTIVÉE. Toutes les règles vivent côté backend (S-1 à S-5, RG-06) :
// ici on affiche, on envoie, on ne déduit rien. Un rejeu identique est
// un no-op serveur propre ; une action contraire est refusée (400).

import Link from "next/link";
import { useState } from "react";
import { BanniereErreur } from "@/components/auth/Champ";
import Modale from "@/components/ui/Modale";
import {
  useSignalementsAdmin,
  useTrancherSignalement,
} from "@/hooks/useAdmin";
import { useProfil } from "@/hooks/useAuth";
import { formatDateFR } from "@/lib/format";
import type { MotifSignalement, SignalementAdmin } from "@/lib/api";

const LIBELLES_MOTIF: Record<MotifSignalement, string> = {
  arnaque: "Arnaque / prix trompeur",
  non_conforme: "Description non conforme",
  contenu_interdit: "Contenu interdit",
  contrefacon: "Contrefaçon suspectée",
  spam: "Spam / publicité",
  autre: "Autre",
};

const CLASSES_MOTIF: Record<MotifSignalement, string> = {
  arnaque: "bg-red-50 text-red-700 border-red-100",
  non_conforme: "bg-amber-50 text-amber-700 border-amber-200",
  contenu_interdit: "bg-red-100 text-red-800 border-red-200",
  contrefacon: "bg-purple-50 text-purple-700 border-purple-200",
  spam: "bg-marine-50 text-marine-700 border-marine-100",
  autre: "bg-marine-50 text-marine-600 border-marine-100",
};

const CLASSES_STATUT: Record<string, string> = {
  en_attente: "bg-amber-50 text-amber-700 border-amber-200",
  traite: "bg-sarcelle-50 text-sarcelle-700 border-sarcelle-200",
  rejete: "bg-marine-50 text-marine-600 border-marine-100",
};

const LIBELLES_STATUT: Record<string, string> = {
  en_attente: "En attente",
  traite: "Traité",
  rejete: "Rejeté",
};

const LIBELLES_CIBLE: Record<string, string> = {
  produit: "Produit",
  boutique: "Boutique",
  avis: "Avis",
};

type FiltreStatut = "en_attente" | "traite" | "rejete" | "tous";
type FiltreCible = "" | "produit" | "boutique" | "avis";

const FILTRES_STATUT: { valeur: FiltreStatut; libelle: string }[] = [
  { valeur: "en_attente", libelle: "En attente" },
  { valeur: "traite", libelle: "Traités" },
  { valeur: "rejete", libelle: "Rejetés" },
  { valeur: "tous", libelle: "Tous" },
];

/** Ligne lisible de la cible : titre produit, nom boutique ou extrait d'avis. */
function LigneCible({ signalement }: { signalement: SignalementAdmin }) {
  const r = signalement.cible_resume;
  if (!r) return <span className="italic">Contenu supprimé</span>;
  if (signalement.cible === "produit")
    return (
      <span>
        <span className="font-bold text-marine-900">{r.titre}</span>
        {" — "}
        {r.boutique}
        {r.statut ? ` (${r.statut})` : ""}
      </span>
    );
  if (signalement.cible === "boutique")
    return (
      <span>
        <span className="font-bold text-marine-900">{r.nom}</span>
        {" — vendeur "}
        {r.vendeur}
      </span>
    );
  return (
    <span>
      <span className="font-bold text-marine-900">{r.note}/5</span>
      {r.commentaire ? ` — « ${r.commentaire} »` : ""}
      {r.acheteur ? ` (par ${r.acheteur})` : ""}
    </span>
  );
}

export default function PageSignalementsAdmin() {
  const profilQ = useProfil();
  const utilisateur = profilQ.data ?? null;
  const estAdmin = utilisateur?.role === "admin";
  const actif = profilQ.isSuccess && estAdmin;

  const [statut, setStatut] = useState<FiltreStatut>("en_attente");
  const [cible, setCible] = useState<FiltreCible>("");
  const fileQ = useSignalementsAdmin(actif, {
    statut: statut === "tous" ? "tous" : statut,
    ...(cible ? { cible } : {}),
  });
  const trancher = useTrancherSignalement();

  const [choisi, setChoisi] = useState<SignalementAdmin | null>(null);
  const [action, setAction] = useState<"traiter" | "rejeter">("traiter");
  const [decision, setDecision] = useState("");
  const [erreurDecision, setErreurDecision] = useState("");

  const lignes = fileQ.data?.results ?? [];
  const enAttente =
    statut !== "tous" ? undefined : lignes.filter((s) => s.statut === "en_attente").length;

  function ouvrirDecision(s: SignalementAdmin, a: "traiter" | "rejeter") {
    setChoisi(s);
    setAction(a);
    setDecision("");
    setErreurDecision("");
  }

  function validerDecision() {
    if (!choisi) return;
    if (decision.trim().length < 10) {
      setErreurDecision("RG-10 : la décision doit être motivée (10 caractères minimum).");
      return;
    }
    setErreurDecision("");
    trancher.mutate(
      { id: choisi.id, action, decisionMotif: decision },
      {
        onSuccess: () => setChoisi(null),
        onError: (e) =>
          setErreurDecision(
            e instanceof Error ? e.message : "Une erreur est survenue — réessaie.",
          ),
      },
    );
  }

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-8">
      <p className="text-xs font-extrabold uppercase tracking-widest text-sarcelle-600">
        Administration
      </p>
      <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-marine-900 sm:text-3xl">
        File de modération
      </h1>
      <p className="mt-1 text-sm text-texte-doux">
        Signalements déposés par les utilisateurs (CDC §9) — chaque décision est
        motivée et tracée (RG-10).
      </p>

      {actif ? (
        <>
          {/* Filtres */}
          <div className="mt-6 flex flex-wrap items-center gap-2">
            {FILTRES_STATUT.map((f) => (
              <button
                key={f.valeur}
                type="button"
                onClick={() => setStatut(f.valeur)}
                className={
                  "rounded-xl border px-4 py-2 text-xs font-bold transition " +
                  (statut === f.valeur
                    ? "border-marine-700 bg-marine-700 text-white"
                    : "border-bordure bg-white text-marine-700 hover:bg-marine-50")
                }
              >
                {f.libelle}
                {f.valeur === "en_attente" && enAttente !== undefined ? ` (${enAttente})` : ""}
              </button>
            ))}
            <span className="mx-1 h-6 w-px bg-bordure" aria-hidden="true" />
            <select
              value={cible}
              onChange={(e) => setCible(e.target.value as FiltreCible)}
              aria-label="Filtrer par cible"
              className="rounded-xl border border-bordure bg-white px-3 py-2 text-xs font-bold text-marine-700"
            >
              <option value="">Toutes les cibles</option>
              <option value="produit">Produits</option>
              <option value="boutique">Boutiques</option>
              <option value="avis">Avis</option>
            </select>
            <Link
              href="/admin"
              className="ml-auto rounded-xl border border-bordure bg-white px-4 py-2 text-xs font-bold text-marine-700 transition hover:bg-marine-50"
            >
              ← Console
            </Link>
          </div>

          {fileQ.isError ? (
            <div className="mt-6">
              <BanniereErreur message="Impossible de charger la file (backend allumé ?)." />
            </div>
          ) : null}

          {fileQ.isPending ? (
            <div className="mt-6 space-y-3" aria-hidden="true">
              <div className="h-24 animate-pulse rounded-2xl bg-marine-50" />
              <div className="h-24 animate-pulse rounded-2xl bg-marine-50" />
            </div>
          ) : null}

          {!fileQ.isPending && lignes.length === 0 ? (
            <p className="mt-8 rounded-2xl border border-bordure bg-white px-6 py-8 text-center text-sm text-texte-doux">
              Aucun signalement dans cette vue — la plateforme respire. 🎉
            </p>
          ) : null}

          <ul className="mt-6 space-y-4">
            {lignes.map((s) => (
              <li
                key={s.id}
                className="rounded-2xl border border-bordure bg-white p-5 shadow-sm"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={
                      "rounded-full border px-2.5 py-1 text-[11px] font-bold " +
                      (CLASSES_MOTIF[s.motif] ?? "")
                    }
                  >
                    {LIBELLES_MOTIF[s.motif] ?? s.motif}
                  </span>
                  <span
                    className={
                      "rounded-full border px-2.5 py-1 text-[11px] font-bold " +
                      (CLASSES_STATUT[s.statut] ?? "")
                    }
                  >
                    {LIBELLES_STATUT[s.statut] ?? s.statut}
                  </span>
                  <span className="rounded-full bg-marine-50 px-2.5 py-1 text-[11px] font-bold text-marine-700">
                    {LIBELLES_CIBLE[s.cible] ?? s.cible}
                  </span>
                  <span className="ml-auto text-xs text-texte-doux">
                    #{s.id} · {formatDateFR(s.created_at)}
                  </span>
                </div>

                <p className="mt-3 text-sm leading-relaxed text-texte">
                  <LigneCible signalement={s} />
                </p>
                {s.details ? (
                  <p className="mt-2 rounded-xl bg-marine-50 px-4 py-2.5 text-sm leading-relaxed text-texte">
                    « {s.details} »
                  </p>
                ) : null}
                <p className="mt-2 text-xs text-texte-doux">
                  Signalé par <span className="font-bold">{s.signaleur}</span>
                </p>

                {s.statut === "en_attente" ? (
                  <div className="mt-4 flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => ouvrirDecision(s, "traiter")}
                      className="rounded-xl bg-sarcelle-600 px-4 py-2.5 text-xs font-bold text-white transition hover:bg-sarcelle-700"
                    >
                      Traiter
                    </button>
                    <button
                      type="button"
                      onClick={() => ouvrirDecision(s, "rejeter")}
                      className="rounded-xl border border-bordure bg-white px-4 py-2.5 text-xs font-bold text-marine-700 transition hover:bg-marine-50"
                    >
                      Rejeter
                    </button>
                  </div>
                ) : (
                  <p className="mt-4 rounded-xl border border-bordure bg-marine-50/60 px-4 py-3 text-xs leading-relaxed text-texte-doux">
                    Décision : <span className="font-bold text-marine-800">
                      {s.statut === "traite" ? "Traité" : "Rejeté"}
                    </span>
                    {s.date_decision ? " · le " + formatDateFR(s.date_decision) : ""}
                    {s.decision_motif ? " — « " + s.decision_motif + " »" : ""}
                  </p>
                )}
              </li>
            ))}
          </ul>
        </>
      ) : (
        <div className="mt-6 rounded-3xl border border-bordure bg-white px-6 py-10 text-center shadow-xl shadow-marine-900/5">
          <p className="text-sm font-bold text-marine-900">
            La file de modération est réservée aux administrateurs.
          </p>
          <Link
            href="/"
            className="mt-4 inline-block rounded-xl border border-bordure bg-white px-5 py-2.5 text-sm font-bold text-marine-700 transition hover:bg-marine-50"
          >
            Retour au catalogue
          </Link>
        </div>
      )}

      {/* Modale de décision motivée (RG-10) */}
      <Modale
        ouverte={choisi !== null}
        onFermer={() => setChoisi(null)}
        titre={action === "traiter" ? "Traiter le signalement" : "Rejeter le signalement"}
        sousTitre={
          action === "traiter"
            ? "Mesures à prendre : retirer le contenu, avertir le vendeur…"
            : "Signalement non fondé — l'auteur et la trace restent conservés."
        }
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            validerDecision();
          }}
          className="space-y-4"
        >
          <div>
            <label
              htmlFor="decision-signalement"
              className="text-xs font-extrabold uppercase tracking-wide text-marine-900"
            >
              Motif de la décision (RG-10)
            </label>
            <textarea
              id="decision-signalement"
              value={decision}
              onChange={(e) => setDecision(e.target.value)}
              rows={4}
              maxLength={1000}
              placeholder="Exemple : photos volées confirmées — produit retiré de la vente et vendeur averti."
              className="mt-1.5 w-full rounded-xl border border-bordure bg-white px-4 py-3 text-sm text-texte outline-none transition focus:border-sarcelle-400 focus:ring-2 focus:ring-sarcelle-100"
            />
          </div>
          {erreurDecision ? (
            <p
              role="alert"
              className="rounded-xl bg-red-50 px-4 py-3 text-sm font-semibold text-red-700"
            >
              {erreurDecision}
            </p>
          ) : null}
          <button
            type="submit"
            disabled={trancher.isPending}
            className={
              "w-full rounded-xl px-4 py-3 text-sm font-bold text-white transition disabled:cursor-wait disabled:opacity-60 " +
              (action === "traiter"
                ? "bg-sarcelle-600 hover:bg-sarcelle-700"
                : "bg-marine-700 hover:bg-marine-800")
            }
          >
            {trancher.isPending
              ? "Décision…"
              : action === "traiter"
                ? "Confirmer le traitement"
                : "Confirmer le rejet"}
          </button>
        </form>
      </Modale>
    </div>
  );
}
