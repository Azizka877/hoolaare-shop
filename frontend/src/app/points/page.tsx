"use client";

// Gamification (feuille de route 3.7) — « Mes points » de l'acheteur :
// solde du ledger (RG-01 : relu côté backend), valeur indicative du
// cashback en points, code ami de parrainage et historique des
// mouvements. Les points sont gagnés au SEUL reversement confirmé de
// chaque commande (G-1) — la page n'écrit jamais le solde elle-même.

import { useState } from "react";
import Link from "next/link";
import { BanniereErreur, BanniereSucces } from "@/components/auth/Champ";
import { useLierParrainage, useMesPoints, useMonParrainage } from "@/hooks/useGamification";
import { useProfil } from "@/hooks/useAuth";
import { formatDateFR, formatFCFA } from "@/lib/format";

// Pills par type de mouvement (mêmes palettes que les statuts commande).
const CLASSES_TYPE: Record<string, string> = {
  achat: "bg-sarcelle-50 text-sarcelle-700 border-sarcelle-100",
  palier: "bg-marine-900 text-white border-marine-900",
  regulier_mois: "bg-sarcelle-50 text-sarcelle-700 border-sarcelle-100",
  parrainage_filleul: "bg-marine-50 text-marine-700 border-marine-100",
  parrainage_parrain: "bg-marine-50 text-marine-700 border-marine-100",
};

export default function PagePoints() {
  const profilQ = useProfil();
  const pointsQ = useMesPoints();
  const parrainageQ = useMonParrainage();

  if (profilQ.isPending || pointsQ.isPending || parrainageQ.isPending) {
    return (
      <div className="mx-auto w-full max-w-4xl px-4 py-10" aria-hidden="true">
        <div className="h-64 animate-pulse rounded-3xl bg-marine-50" />
      </div>
    );
  }

  if (profilQ.data === null) {
    return (
      <div className="mx-auto w-full max-w-2xl px-4 py-16 text-center sm:px-6">
        <p className="text-xs font-extrabold uppercase tracking-widest text-sarcelle-600">
          Points de fidélité
        </p>
        <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-marine-900 sm:text-3xl">
          Connectez-vous pour voir vos points
        </h1>
        <p className="mt-3 text-sm text-texte-doux">
          Chaque commande terminée rapporte des points de fidélité — un
          cashback en points, des bonus par paliers et un parrainage avec
          code ami.
        </p>
        <Link
          href="/connexion"
          className="mt-6 inline-block rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
        >
          Se connecter
        </Link>
      </div>
    );
  }

  const points = pointsQ.data;
  const parrainage = parrainageQ.data;

  return (
    <div className="mx-auto w-full max-w-4xl px-4 py-8 sm:px-6">
      <p className="text-xs font-extrabold uppercase tracking-widest text-sarcelle-600">
        Espace acheteur
      </p>
      <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-marine-900 sm:text-3xl">
        Mes points de fidélité
      </h1>
      <p className="mt-1 text-sm text-texte-doux">
        Chaque commande terminée rapporte des points sur les lignes produits
        — les frais de livraison ne comptent pas (comme la commission).
      </p>

      {!points?.programme_actif ? (
        <div className="mt-6">
          <BanniereErreur message="Le programme de fidélité est momentanément en pause — vos points restent acquis, aucun nouveau point n'est attribué pour le moment." />
        </div>
      ) : null}

      {/* Solde */}
      <section className="mt-6 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-xs font-extrabold uppercase tracking-widest text-marine-400">
              Solde
            </p>
            <p className="mt-1 text-4xl font-extrabold tracking-tight text-marine-900">
              {points?.solde ?? 0}
              <span className="ml-2 text-base font-bold text-marine-400">pts</span>
            </p>
            <p className="mt-1 text-sm text-texte-doux">
              Valeur indicative :{" "}
              {formatFCFA((points?.solde ?? 0) * (points?.valeur_point_fcfa ?? 0))}
            </p>
          </div>
          <div className="rounded-2xl border border-bordure bg-marine-50/40 px-4 py-3 text-xs text-marine-700">
            <p className="font-extrabold text-marine-900">Comment gagner ?</p>
            <p className="mt-1">
              {points?.points_par_1000_fcfa ?? 10} pts par tranche de
              1&nbsp;000 FCFA de produits achetés
            </p>
            <p className="mt-1">
              {parrainage?.points_parrainage_filleul ?? 0} pts de bienvenue
              avec un code ami ·{" "}
              {parrainage?.points_parrainage_parrain ?? 0} pts par filleul
            </p>
          </div>
        </div>
      </section>

      {/* Parrainage */}
      <CarteParrainage />

      {/* Historique */}
      <section className="mt-6 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-extrabold text-marine-900">
            Historique des mouvements
          </h2>
          <span className="rounded-full bg-marine-50 px-3 py-1 text-xs font-bold text-marine-700">
            {points?.mouvements.length ?? 0} mouvement(s)
          </span>
        </div>
        {points && points.mouvements.length > 0 ? (
          <ul className="mt-4 divide-y divide-bordure">
            {points.mouvements.map((mouvement) => (
              <li key={mouvement.id} className="flex flex-wrap items-center gap-3 py-3">
                <span
                  className={
                    "rounded-full border px-3 py-1 text-xs font-bold " +
                    (CLASSES_TYPE[mouvement.type] ??
                      "bg-marine-50 text-marine-700 border-marine-100")
                  }
                >
                  {mouvement.type_affiche}
                </span>
                <span className="text-sm font-extrabold text-sarcelle-600">
                  +{mouvement.points} pts
                </span>
                <span className="text-xs text-texte-doux">
                  {mouvement.note || "—"} · {formatDateFR(mouvement.created_at)}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-4 text-sm text-texte-doux">
            Aucun point pour le moment — vos premiers points arrivent dès la
            première commande terminée (livraison confirmée puis fenêtre
            d&apos;inspection passée).
          </p>
        )}
      </section>
    </div>
  );
}

/** Parrainage : mon code ami (copiable) + saisie du code d'un ami. */
function CarteParrainage() {
  const parrainageQ = useMonParrainage();
  const liaisonQ = useLierParrainage();
  const [code, setCode] = useState("");
  const [copie, setCopie] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);
  const [succes, setSucces] = useState<string | null>(null);

  const parrainage = parrainageQ.data;
  if (!parrainage) return null;

  const copier = async () => {
    try {
      await navigator.clipboard.writeText(parrainage.code_ami);
      setCopie(true);
      window.setTimeout(() => setCopie(false), 2000);
    } catch {
      setErreur("Copie impossible — recopiez le code à la main.");
    }
  };

  const lier = () => {
    setErreur(null);
    setSucces(null);
    liaisonQ.mutate(code.trim(), {
      onSuccess: (resultat) => {
        setSucces(
          "Code ami activé — parrain : " +
            resultat.parrain +
            ". Votre première commande terminée débloquera vos points.",
        );
        setCode("");
      },
      onError: (e) => setErreur(e.message),
    });
  };

  const aDejaParrain = parrainage.parrain !== null;

  return (
    <section className="mt-6 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5">
      <h2 className="text-lg font-extrabold text-marine-900">
        Parrainage — code ami
      </h2>
      <p className="mt-1 text-sm text-texte-doux">
        Partagez votre code : quand votre filleul termine sa première
        commande, vous gagnez {parrainage.points_parrainage_parrain} pts et
        il en gagne {parrainage.points_parrainage_filleul}.
      </p>

      <div className="mt-4 flex flex-wrap items-center gap-3">
        <code className="rounded-xl border border-bordure bg-marine-50/40 px-4 py-2 text-base font-extrabold tracking-widest text-marine-900">
          {parrainage.code_ami}
        </code>
        <button
          type="button"
          onClick={copier}
          className="rounded-lg border border-bordure bg-white px-4 py-2 text-xs font-extrabold text-marine-700 hover:bg-marine-50"
        >
          {copie ? "Copié !" : "Copier mon code"}
        </button>
      </div>

      {aDejaParrain ? (
        <p className="mt-4 rounded-2xl border border-bordure bg-marine-50/40 px-4 py-3 text-sm text-marine-700">
          Votre parrain : <span className="font-extrabold">{parrainage.parrain}</span>
          {parrainage.statut_parrainage === "recompense"
            ? " — parrainage récompensé, bien joué !"
            : " — votre première commande terminée débloquera les points."}
        </p>
      ) : (
        <div className="mt-4">
          {erreur ? <BanniereErreur message={erreur} /> : null}
          {succes ? <BanniereSucces message={succes} /> : null}
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <label htmlFor="code-ami" className="text-xs font-extrabold text-marine-700">
              Vous avez un code ami ?
            </label>
            <input
              id="code-ami"
              value={code}
              onChange={(e) => setCode(e.target.value.toUpperCase())}
              placeholder="HOOL-XXXXXX"
              className="rounded-lg border border-bordure px-3 py-2 text-sm text-marine-900 outline-none focus:border-sarcelle-400"
            />
            <button
              type="button"
              disabled={liaisonQ.isPending || code.trim().length === 0}
              onClick={lier}
              className="rounded-lg bg-marine-700 px-4 py-2 text-xs font-extrabold text-white shadow-md shadow-marine-900/20 transition hover:bg-marine-800 disabled:opacity-50"
            >
              {liaisonQ.isPending ? "Activation…" : "Activer le code"}
            </button>
          </div>
        </div>
      )}

      {parrainage.filleuls.length > 0 ? (
        <ul className="mt-4 divide-y divide-bordure">
          {parrainage.filleuls.map((filleul) => (
            <li key={filleul.filleul} className="flex flex-wrap items-center gap-3 py-3">
              <span className="text-sm font-extrabold text-marine-900">
                {filleul.filleul}
              </span>
              <span
                className={
                  "rounded-full border px-3 py-1 text-xs font-bold " +
                  (filleul.statut === "recompense"
                    ? "bg-marine-900 text-white border-marine-900"
                    : "bg-marine-50 text-marine-700 border-marine-100")
                }
              >
                {filleul.statut === "recompense" ? "Récompensé" : "En attente du 1er achat"}
              </span>
              {filleul.statut === "recompense" ? (
                <span className="text-xs font-extrabold text-sarcelle-600">
                  +{filleul.points_parrain} pts
                </span>
              ) : null}
              <span className="text-xs text-texte-doux">
                {formatDateFR(filleul.created_at)}
              </span>
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}
