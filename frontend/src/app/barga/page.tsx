"use client";

// Page « Négociations » (barga, Niveau 3.1) — deux onglets :
//   - « Mes offres » (acheteur) : propositions, contre-offres du
//     vendeur, prix verrouillés et leur compte à rebours ;
//   - « Reçues » (vendeur) : accepter / refuser / contre-offre.
// Toutes les règles vivent côté backend — ici on affiche et on envoie.

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BanniereErreur } from "@/components/auth/Champ";
import Modale from "@/components/ui/Modale";
import { mesOffres, offresRecues, repondreOffre } from "@/lib/api";
import { formatFCFA, formatDateFR } from "@/lib/format";
import type { OffreBarga } from "@/types";

const CLASSES_STATUT: Record<string, string> = {
  en_attente: "bg-amber-50 text-amber-700 border-amber-200",
  acceptee: "bg-sarcelle-50 text-sarcelle-700 border-sarcelle-200",
  refusee: "bg-marine-50 text-marine-500 border-marine-100",
  depassee: "bg-marine-50 text-marine-500 border-marine-100",
  expiree: "bg-marine-50 text-marine-500 border-marine-100",
  utilisee: "bg-marine-100 text-marine-700 border-marine-200",
};

function LigneOffre({
  offre,
  coteVendeur,
  onContreOffre,
  onAction,
}: {
  offre: OffreBarga;
  coteVendeur: boolean;
  onContreOffre: (offre: OffreBarga) => void;
  onAction: (offre: OffreBarga, action: "accepter" | "refuser") => void;
}) {
  const ma_reponse_attendue = coteVendeur
    ? offre.provenance === "acheteur"
    : offre.provenance === "vendeur";
  return (
    <li className="rounded-2xl border border-bordure bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-center gap-2">
        <span
          className={
            "rounded-full border px-2.5 py-1 text-[11px] font-bold " +
            (CLASSES_STATUT[offre.statut] ?? "")
          }
        >
          {offre.statut_affiche}
        </span>
        {offre.provenance === "vendeur" ? (
          <span className="rounded-full bg-marine-50 px-2.5 py-1 text-[11px] font-bold text-marine-600">
            contre-offre
          </span>
        ) : null}
        {offre.variante_nom ? (
          <span className="rounded-full bg-marine-100 px-2.5 py-1 text-[11px] font-bold text-marine-700">
            {offre.variante_nom}
          </span>
        ) : null}
        <span className="ml-auto text-xs text-texte-doux">
          {formatDateFR(offre.created_at)}
        </span>
      </div>
      <p className="mt-2.5 text-sm font-bold text-marine-900">
        {offre.produit_titre}
        <span className="ml-2 text-xs font-semibold text-texte-doux">
          affiché {formatFCFA(offre.produit_prix)} · par{" "}
          {offre.acheteur_nom}
        </span>
      </p>
      <p className="mt-1 text-xl font-extrabold text-sarcelle-700">
        {formatFCFA(offre.montant)}
        {offre.expire_dans !== null ? (
          <span className="ml-2 text-[11px] font-bold text-texte-doux">
            · {offre.expire_dans} h restante(s)
          </span>
        ) : null}
      </p>

      {offre.statut === "en_attente" && ma_reponse_attendue ? (
        <div className="mt-4 flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => onAction(offre, "accepter")}
            className="rounded-xl bg-sarcelle-600 px-4 py-2.5 text-xs font-bold text-white transition hover:bg-sarcelle-700"
          >
            Accepter
          </button>
          {coteVendeur ? (
            <button
              type="button"
              onClick={() => onContreOffre(offre)}
              className="rounded-xl border border-sarcelle-600 bg-white px-4 py-2.5 text-xs font-bold text-sarcelle-700 transition hover:bg-sarcelle-50"
            >
              Contre-offre
            </button>
          ) : null}
          <button
            type="button"
            onClick={() => onAction(offre, "refuser")}
            className="rounded-xl border border-bordure bg-white px-4 py-2.5 text-xs font-bold text-marine-700 transition hover:bg-marine-50"
          >
            Refuser
          </button>
        </div>
      ) : null}
    </li>
  );
}

export default function PageBarga() {
  const client = useQueryClient();
  const [onglet, setOnglet] = useState<"mes-offres" | "recues">("mes-offres");
  const mesOffresQ = useQuery({
    queryKey: ["barga", "mes-offres"],
    queryFn: mesOffres,
    retry: false,
  });
  const recuesQ = useQuery({
    queryKey: ["barga", "recues"],
    queryFn: offresRecues,
    retry: false,
  });

  const [erreur, setErreur] = useState("");
  const [contreDe, setContreDe] = useState<OffreBarga | null>(null);
  const [montant, setMontant] = useState("");

  const repondreM = useMutation({
    mutationFn: ({
      offreId,
      action,
      montant,
    }: {
      offreId: number;
      action: "accepter" | "refuser" | "contre_offre";
      montant?: string;
    }) => repondreOffre(offreId, action, montant),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["barga"] });
      void client.invalidateQueries({ queryKey: ["favoris"] });
      setContreDe(null);
      setMontant("");
      setErreur("");
    },
    onError: (e) =>
      setErreur(e instanceof Error ? e.message : "Une erreur est survenue."),
  });

  function action(offre: OffreBarga, act: "accepter" | "refuser") {
    setErreur("");
    repondreM.mutate({ offreId: offre.id, action: act });
  }

  const offres = onglet === "mes-offres" ? mesOffresQ.data ?? [] : recuesQ.data ?? [];

  return (
    <div className="mx-auto w-full max-w-4xl px-4 py-8">
      <p className="text-xs font-extrabold uppercase tracking-widest text-sarcelle-600">
        Barga — le marché, en ligne
      </p>
      <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-marine-900 sm:text-3xl">
        Négociations
      </h1>
      <p className="mt-1 text-sm text-texte-doux">
        Fais ton prix, le vendeur répond — un accord verrouille le prix 24 h
        pour toi.
      </p>

      <div className="mt-6 flex gap-2">
        <button
          type="button"
          onClick={() => setOnglet("mes-offres")}
          className={
            "rounded-xl border px-4 py-2 text-xs font-bold transition " +
            (onglet === "mes-offres"
              ? "border-marine-700 bg-marine-700 text-white"
              : "border-bordure bg-white text-marine-700 hover:bg-marine-50")
          }
        >
          Mes offres ({mesOffresQ.data?.length ?? 0})
        </button>
        <button
          type="button"
          onClick={() => setOnglet("recues")}
          className={
            "rounded-xl border px-4 py-2 text-xs font-bold transition " +
            (onglet === "recues"
              ? "border-marine-700 bg-marine-700 text-white"
              : "border-bordure bg-white text-marine-700 hover:bg-marine-50")
          }
        >
          Reçues ({recuesQ.data?.length ?? 0})
        </button>
      </div>

      {erreur ? (
        <div className="mt-4">
          <BanniereErreur message={erreur} />
        </div>
      ) : null}

      {(onglet === "mes-offres" ? mesOffresQ : recuesQ).isError ? (
        <div className="mt-4">
          <BanniereErreur message="Impossible de charger les négociations (backend allumé ?)." />
        </div>
      ) : null}

      {(onglet === "mes-offres" ? mesOffresQ : recuesQ).isPending ? (
        <div className="mt-6 space-y-3" aria-hidden="true">
          <div className="h-24 animate-pulse rounded-2xl bg-marine-50" />
          <div className="h-24 animate-pulse rounded-2xl bg-marine-50" />
        </div>
      ) : null}

      {!(onglet === "mes-offres" ? mesOffresQ : recuesQ).isPending &&
      offres.length === 0 ? (
        <p className="mt-8 rounded-2xl border border-bordure bg-white px-6 py-8 text-center text-sm text-texte-doux">
          {onglet === "mes-offres"
            ? "Aucune offre pour le moment — le bouton « Faire une offre » est sur chaque fiche produit."
            : "Aucune offre reçue — quand un acheteur négociera tes prix, elle apparaîtra ici."}
        </p>
      ) : null}

      <ul className="mt-6 space-y-4">
        {offres.map((offre) => (
          <LigneOffre
            key={offre.id}
            offre={offre}
            coteVendeur={onglet === "recues"}
            onContreOffre={(o) => {
              setContreDe(o);
              setMontant("");
            }}
            onAction={(o, act) => action(o, act)}
          />
        ))}
      </ul>

      {/* Modale de contre-offre (vendeur) */}
      <Modale
        ouverte={contreDe !== null}
        onFermer={() => setContreDe(null)}
        titre="Contre-offre"
        sousTitre={
          contreDe
            ? contreDe.produit_titre +
              " — offert à " +
              formatFCFA(contreDe.montant) +
              " / affiché " +
              formatFCFA(contreDe.produit_prix)
            : ""
        }
      >
        {contreDe ? (
          <form
            className="space-y-4"
            onSubmit={(e) => {
              e.preventDefault();
              if (!montant) return;
              setErreur("");
              repondreM.mutate({
                offreId: contreDe.id,
                action: "contre_offre",
                montant,
              });
            }}
          >
            <p className="text-sm leading-relaxed text-texte-doux">
              Propose un autre prix — l&apos;acheteur pourra l&apos;accepter
              ou le refuser. Chaque proposition reste visible dans
              l&apos;historique.
            </p>
            <div>
              <label
                htmlFor="montant-contre"
                className="text-xs font-extrabold uppercase tracking-wide text-marine-900"
              >
                Ta contre-offre (FCFA)
              </label>
              <input
                id="montant-contre"
                type="number"
                min="1"
                step="0.01"
                value={montant}
                onChange={(e) => setMontant(e.target.value)}
                required
                className="mt-1.5 w-full rounded-xl border border-bordure bg-white px-4 py-3 text-lg font-extrabold text-marine-900 outline-none transition focus:border-sarcelle-400 focus:ring-4 focus:ring-sarcelle-100"
              />
            </div>
            <button
              type="submit"
              className="w-full rounded-xl bg-sarcelle-600 px-4 py-3 text-sm font-bold text-white transition hover:bg-sarcelle-700"
            >
              Envoyer la contre-offre
            </button>
          </form>
        ) : null}
      </Modale>
    </div>
  );
}
