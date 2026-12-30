"use client";

// Panneau « Mes codes promo » de l'espace vendeur (feuille de route
// Niveau 2, item 1). Le vendeur crée, suit et stoppe ses codes —
// le backend impose SA boutique et revalide tout à la commande (RG-01) :
// rien de critique ne repose sur ce panneau.

import { useState } from "react";
import { BanniereErreur } from "@/components/auth/Champ";
import { useCouponsVendeur } from "@/hooks/useVendeur";
import { formatFCFA, formatDateFR } from "@/lib/format";
import type { Coupon } from "@/lib/api";

const CLASSE_CHAMP =
  "w-full rounded-xl border border-bordure bg-white px-3.5 py-2.5 text-sm text-marine-900 transition placeholder:text-texte-doux/60 focus:border-sarcelle-600 focus:outline-none focus:ring-4 focus:ring-sarcelle-600/15";

function expireDans(iso: string): string {
  const heures = (new Date(iso).getTime() - Date.now()) / 3_600_000;
  if (heures < 0) return "expiré";
  if (heures < 48) return Math.ceil(heures) + " h restantes";
  return Math.round(heures / 24) + " jours restants";
}

export default function PanneauCoupons() {
  const couponsQ = useCouponsVendeur();
  const [code, setCode] = useState("");
  const [remise, setRemise] = useState("10");
  const [plafond, setPlafond] = useState("");
  const [jours, setJours] = useState("7");
  const [limite, setLimite] = useState("1");

  const coupons = couponsQ.data ?? [];
  const actifs = coupons.filter((c) => c.is_active);

  function soumettre(e: React.FormEvent) {
    e.preventDefault();
    couponsQ.creer.mutate(
      {
        code,
        remise_percent: Number(remise),
        plafond_fcfa: plafond || null,
        expire_le: new Date(
          Date.now() + Number(jours) * 86_400_000,
        ).toISOString(),
        limite_par_utilisateur: Number(limite || "1"),
      },
      {
        onSuccess: () => {
          setCode("");
          setRemise("10");
          setPlafond("");
          setJours("7");
          setLimite("1");
        },
      },
    );
  }

  return (
    <section className="rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5">
      <h2 className="text-lg font-extrabold text-marine-900">
        Mes codes promo
      </h2>
      <p className="mt-1 text-xs leading-relaxed text-texte-doux">
        Un code réduit le total de TA boutique (dans les lignes, le
        séquestre ne change pas). Le pourcentage s&apos;applique au
        sous-total de tes articles dans le panier de l&apos;acheteur.
      </p>

      {couponsQ.isError ? (
        <div className="mt-4">
          <BanniereErreur message="Impossible de charger tes codes (backend allumé ?)." />
        </div>
      ) : null}

      {/* Création */}
      <form className="mt-4 space-y-3" onSubmit={soumettre}>
        <div className="grid grid-cols-2 gap-3">
          <label className="block">
            <span className="mb-1 block text-xs font-bold text-marine-900">
              Code *
            </span>
            <input
              className={CLASSE_CHAMP + " uppercase"}
              value={code}
              onChange={(e) => setCode(e.target.value.toUpperCase())}
              placeholder="PROMO10"
              required
              minLength={3}
              maxLength={30}
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-bold text-marine-900">
              Remise % *
            </span>
            <input
              className={CLASSE_CHAMP}
              type="number"
              min="1"
              max="90"
              value={remise}
              onChange={(e) => setRemise(e.target.value)}
              required
            />
          </label>
        </div>
        <div className="grid grid-cols-3 gap-3">
          <label className="block">
            <span className="mb-1 block text-xs font-bold text-marine-900">
              Plafond FCFA
            </span>
            <input
              className={CLASSE_CHAMP}
              type="number"
              min="1"
              value={plafond}
              onChange={(e) => setPlafond(e.target.value)}
              placeholder="∞"
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-bold text-marine-900">
              Expire dans
            </span>
            <select
              className={CLASSE_CHAMP}
              value={jours}
              onChange={(e) => setJours(e.target.value)}
            >
              <option value="1">1 jour</option>
              <option value="3">3 jours</option>
              <option value="7">7 jours</option>
              <option value="30">30 jours</option>
            </select>
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-bold text-marine-900">
              / par client
            </span>
            <input
              className={CLASSE_CHAMP}
              type="number"
              min="1"
              value={limite}
              onChange={(e) => setLimite(e.target.value)}
            />
          </label>
        </div>
        {couponsQ.creer.error ? (
          <p
            role="alert"
            className="rounded-xl bg-red-50 px-4 py-2.5 text-xs font-semibold text-red-700"
          >
            {couponsQ.creer.error instanceof Error
              ? couponsQ.creer.error.message
              : "Une erreur est survenue."}
          </p>
        ) : null}
        <button
          type="submit"
          disabled={couponsQ.creer.isPending}
          className="w-full rounded-xl bg-sarcelle-600 px-4 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {couponsQ.creer.isPending ? "Création…" : "Créer le code"}
        </button>
      </form>

      {/* Liste */}
      <h3 className="mt-6 text-sm font-extrabold uppercase tracking-wide text-marine-900">
        {actifs.length > 0
          ? actifs.length + " code(s) actif(s)"
          : "Aucun code actif"}
      </h3>
      {couponsQ.isPending ? (
        <div className="mt-3 h-16 animate-pulse rounded-xl bg-marine-50" aria-hidden="true" />
      ) : null}
      <ul className="mt-3 space-y-2">
        {coupons.map((coupon: Coupon) => (
          <li
            key={coupon.id}
            className={
              "flex flex-wrap items-center gap-x-3 gap-y-1 rounded-xl border px-4 py-3 " +
              (coupon.is_active
                ? "border-sarcelle-200 bg-sarcelle-50/50"
                : "border-bordure bg-marine-50/40 opacity-70")
            }
          >
            <span className="font-mono text-sm font-extrabold uppercase tracking-wide text-marine-900">
              {coupon.code}
            </span>
            <span className="rounded-full bg-red-50 px-2 py-0.5 text-[11px] font-extrabold text-red-600">
              −{coupon.remise_percent} %
            </span>
            {coupon.plafond_fcfa ? (
              <span className="text-[11px] font-semibold text-texte-doux">
                plafond {formatFCFA(coupon.plafond_fcfa)}
              </span>
            ) : null}
            <span className="text-[11px] font-semibold text-texte-doux">
              {coupon.is_active
                ? expireDans(coupon.expire_le)
                : "stoppé"}
              {" · expire le "}
              {formatDateFR(coupon.expire_le)}
            </span>
            <span className="text-[11px] font-semibold text-texte-doux">
              {coupon.nb_utilisations} utilisation(s)
              {" · "}
              {coupon.limite_par_utilisateur}/client
            </span>
            {coupon.is_active ? (
              <button
                type="button"
                onClick={() => couponsQ.desactiver.mutate(coupon.id)}
                disabled={couponsQ.desactiver.isPending}
                className="ml-auto rounded-lg border border-bordure bg-white px-3 py-1.5 text-[11px] font-bold text-marine-700 transition hover:bg-marine-50 disabled:opacity-50"
              >
                Stopper
              </button>
            ) : null}
          </li>
        ))}
      </ul>
    </section>
  );
}
