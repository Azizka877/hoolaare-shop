"use client";

// Lot 6 — liste des produits du vendeur avec actions de publication.
// Publier / dépublier / archiver : trois mutations TanStack — la liste
// se met à jour toute seule (invalidation de ['mes-produits']).

import { urlMedia } from "@/lib/api";
import { formatFCFA, formatDateFR } from "@/lib/format";
import {
  useArchiverProduit,
  useChangerStatutProduit,
} from "@/hooks/useVendeur";
import { useState } from "react";
import { BanniereErreur } from "@/components/auth/Champ";
import BadgeStatut from "@/components/vendeur/BadgeStatut";
import PanneauVariantes from "@/components/vendeur/PanneauVariantes";
import type { Produit } from "@/types";
import Image from "next/image";

export default function ListeMesProduits({
  produits,
}: {
  produits: Produit[];
}) {
  const statutM = useChangerStatutProduit();
  const archivageM = useArchiverProduit();
  const [variantesDe, setVariantesDe] = useState<Produit | null>(null);
  const enCours = statutM.isPending || archivageM.isPending;
  const erreur = statutM.error?.message ?? archivageM.error?.message ?? "";

  function archiver(p: Produit) {
    if (
      window.confirm(
        "Archiver « " + p.title + " » ? Il sera retiré du catalogue.",
      )
    ) {
      archivageM.mutate(p.id);
    }
  }

  if (produits.length === 0) {
    return (
      <div className="rounded-2xl border border-dashed border-bordure bg-white p-10 text-center">
        <p className="text-sm font-extrabold text-marine-900">
          Aucun produit pour l&apos;instant
        </p>
        <p className="mt-1 text-sm text-texte-doux">
          Ajoute ton premier article avec le formulaire « Nouveau produit ».
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {erreur ? <BanniereErreur message={erreur} /> : null}
      <ul className="space-y-3">
        {produits.map((p) => {
          const vignette = urlMedia(p.medias?.[0]?.file ?? null);
          return (
            <li
              key={p.id}
              className="flex flex-wrap items-center gap-3 rounded-2xl border border-bordure bg-white p-4 shadow-sm shadow-marine-900/5"
            >
              {vignette ? (
                <Image
                  src={vignette}
                  alt=""
                  className="h-12 w-12 rounded-xl border border-bordure object-cover"
                  width={48}
                  height={48}
                />
              ) : (
                <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-marine-50 text-sm font-extrabold text-marine-400">
                  {p.title.slice(0, 1).toUpperCase()}
                </span>
              )}

              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="truncate text-sm font-extrabold text-marine-900">
                    {p.title}
                  </p>
                  <BadgeStatut statut={p.statut} />
                </div>
                <p className="mt-0.5 text-xs text-texte-doux">
                  {formatFCFA(p.price)} · stock {p.stock} · {p.categorie} ·
                  ajouté le {formatDateFR(p.created_at)}
                </p>
              </div>

              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={enCours}
                  onClick={() => setVariantesDe(p)}
                  className="rounded-xl border border-sarcelle-200 bg-white px-3 py-2 text-xs font-bold text-sarcelle-700 transition hover:bg-sarcelle-50 disabled:opacity-50"
                >
                  Variantes
                  {(p.variantes?.length ?? 0) > 0 ? (
                    <span className="ml-1.5 rounded-full bg-sarcelle-100 px-1.5 py-0.5 text-[10px] font-extrabold">
                      {p.variantes!.length}
                    </span>
                  ) : null}
                </button>
                {p.statut === "brouillon" ? (
                  <button
                    type="button"
                    disabled={enCours}
                    onClick={() =>
                      statutM.mutate({ id: p.id, statut: "publie" })
                    }
                    className="rounded-xl bg-sarcelle-600 px-3 py-2 text-xs font-bold text-white transition hover:bg-sarcelle-700 disabled:opacity-50"
                  >
                    Publier
                  </button>
                ) : null}
                {p.statut === "publie" ? (
                  <button
                    type="button"
                    disabled={enCours}
                    onClick={() =>
                      statutM.mutate({ id: p.id, statut: "brouillon" })
                    }
                    className="rounded-xl border border-bordure bg-white px-3 py-2 text-xs font-bold text-marine-700 transition hover:bg-marine-50 disabled:opacity-50"
                  >
                    Dépublier
                  </button>
                ) : null}
                {p.statut !== "archive" ? (
                  <button
                    type="button"
                    disabled={enCours}
                    onClick={() => archiver(p)}
                    className="rounded-xl border border-red-200 bg-white px-3 py-2 text-xs font-bold text-red-700 transition hover:bg-red-50 disabled:opacity-50"
                  >
                    Archiver
                  </button>
                ) : null}
              </div>
            </li>
          );
        })}
      </ul>
      {variantesDe ? (
        <PanneauVariantes produit={variantesDe} onFermer={() => setVariantesDe(null)} />
      ) : null}
    </div>
  );
}
