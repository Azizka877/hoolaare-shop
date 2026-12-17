"use client";

// Lot 10 — litiges du vendeur (CDC §7 : « Réponse aux réclamations et
// dépôt de preuves »). Le dossier vit sur la page de suivi de la commande
// (même vue que l'acheteur : transparence CDC §3 « Neutralité ») — ce
// panneau liste, alerte sur les délais et renvoie vers le dossier.
// Toutes les actions réelles (répondre, preuves, retour) se font depuis
// la page de commande : le backend reste la seule source de vérité.

import Link from "next/link";
import { BanniereErreur } from "@/components/auth/Champ";
import { useLitigesVendeur } from "@/hooks/useLitige";
import { formatDateFR, formatFCFA } from "@/lib/format";
import type { LitigeListe } from "@/lib/api";

const CLASSES_LITIGE: Record<string, string> = {
  ouvert: "bg-red-50 text-red-700 border-red-100",
  preuves_attendues: "bg-amber-50 text-amber-700 border-amber-200",
  en_examen: "bg-marine-100 text-marine-800 border-marine-200",
  decision_prise: "bg-marine-100 text-marine-800 border-marine-200",
  retour_en_cours: "bg-amber-50 text-amber-700 border-amber-200",
  rembourse: "bg-marine-900 text-white border-marine-900",
  clos: "bg-marine-50 text-marine-600 border-marine-100",
};

export default function PanneauLitiges() {
  const litigesQ = useLitigesVendeur();
  const litiges = litigesQ.data ?? [];
  const actifs = litiges.filter(
    (l) => l.statut !== "clos" && l.statut !== "rembourse",
  );
  const clos = litiges.filter(
    (l) => l.statut === "clos" || l.statut === "rembourse",
  );

  return (
    <section className="rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5 sm:p-8">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-extrabold text-marine-900">Litiges</h2>
          <p className="mt-1 text-xs leading-relaxed text-texte-doux">
            Une réclamation ? Réponds vite depuis la page de commande : un
            litige ouvert bloque le reversement (RG-05) jusqu&apos;à la décision
            du support — toujours sur preuves, pour les deux parties.
          </p>
        </div>
        <span className="rounded-full bg-marine-50 px-3 py-1 text-xs font-bold text-marine-700">
          {actifs.length} actif{actifs.length > 1 ? "s" : ""} · {clos.length}{" "}
          clos{clos.length > 1 ? "s" : ""}
        </span>
      </div>

      {litigesQ.isError ? (
        <div className="mt-4">
          <BanniereErreur message="Impossible de charger tes litiges (backend allumé ?)." />
        </div>
      ) : null}

      <div className="mt-5 space-y-3">
        {litigesQ.isPending ? (
          <div
            className="h-24 animate-pulse rounded-2xl bg-marine-50"
            aria-hidden="true"
          />
        ) : litiges.length === 0 ? (
          <p className="rounded-2xl bg-marine-50/60 px-4 py-6 text-center text-xs leading-relaxed text-texte-doux">
            Aucun litige — une livraison qui se passe bien, c&apos;est un
            reversement qui arrive vite.
          </p>
        ) : (
          <>
            {actifs.map((litige) => (
              <CarteLitige key={litige.reference} litige={litige} />
            ))}
            {clos.length > 0 ? (
              <details className="rounded-2xl border border-bordure px-4 py-3">
                <summary className="cursor-pointer text-xs font-extrabold text-marine-700">
                  {clos.length} litige(s) clos
                </summary>
                <ul className="mt-3 space-y-3">
                  {clos.map((litige) => (
                    <CarteLitige
                      key={litige.reference}
                      litige={litige}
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

function CarteLitige({
  litige,
  compacte = false,
}: {
  litige: LitigeListe;
  compacte?: boolean;
}) {
  const classes =
    CLASSES_LITIGE[litige.statut] ??
    "bg-marine-50 text-marine-700 border-marine-100";
  const actif = litige.statut !== "clos" && litige.statut !== "rembourse";
  return (
    <article
      className={
        "rounded-2xl border p-4 " +
        (actif && !compacte
          ? "border-red-100 bg-red-50/40"
          : "border-bordure bg-white")
      }
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="text-sm font-extrabold text-marine-900">
            {litige.commande_reference} · {litige.reference}
          </p>
          <p className="mt-0.5 text-xs text-texte-doux">
            Ouvert le {formatDateFR(litige.created_at)} par{" "}
            {litige.acheteur ?? "?"} ·{" "}
            <span className="font-bold text-marine-800">
              {formatFCFA(litige.commande_total)}
            </span>
          </p>
          <p className="mt-1 text-xs font-semibold text-marine-800">
            Motif : {litige.motif_affiche}
            {litige.issue_affiche
              ? " · Décision : " + litige.issue_affiche
              : ""}
          </p>
        </div>
        <span
          className={
            "rounded-full border px-3 py-1 text-xs font-bold " + classes
          }
        >
          {litige.statut_affiche}
        </span>
      </div>
      {!compacte ? (
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <Link
            href={"/commandes/" + encodeURIComponent(litige.commande_reference)}
            className="rounded-lg bg-marine-700 px-4 py-2 text-xs font-extrabold text-white shadow-md shadow-marine-900/20 transition hover:bg-marine-800"
          >
            Ouvrir le dossier
          </Link>
          <span className="text-[11px] leading-relaxed text-texte-doux">
            Réponds avec tes preuves (photos d&apos;emballage, scellement,
            bordereau) — la réponse passe le dossier en examen.
          </span>
        </div>
      ) : null}
    </article>
  );
}
