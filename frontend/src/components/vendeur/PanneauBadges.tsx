"use client";

// Gamification (feuille de route 3.7) — badges du vendeur connecté :
// « ventes réalisées » avec paliers évolutifs (bronze 10 / argent 50 /
// or 100 livraisons confirmées OTP), « Réponse rapide » (délai moyen du
// chat sur 30 jours) et « Top vendeur du mois » (classement du mois
// civil précédent). Les badges sont CALCULÉS côté backend (G-5) : ce
// panneau ne fait qu'afficher la progression renvoyée par l'API, avec
// la mise en valeur des trois niveaux de vérification (CDC §14).

import { useMesBadgesVendeur } from "@/hooks/useGamification";
import { BanniereErreur } from "@/components/auth/Champ";

// Badge « ventes » : couleur par niveau atteint (comme les statuts).
const CLASSES_NIVEAU: Record<string, string> = {
  bronze: "bg-amber-50 text-amber-800 border-amber-200",
  argent: "bg-marine-50 text-marine-700 border-marine-100",
  or: "bg-marine-900 text-white border-marine-900",
  aucun: "bg-marine-50 text-marine-400 border-marine-100",
};

const LIBELLES_NIVEAU: Record<string, string> = {
  bronze: "Bronze — 10 ventes",
  argent: "Argent — 50 ventes",
  or: "Or — 100 ventes",
  aucun: "Aucune vente confirmée",
};

const LIBELLES_VERIFICATION = [
  "Téléphone vérifié",
  "Identité vérifiée",
  "Boutique contrôlée",
];

export default function PanneauBadges() {
  const badgesQ = useMesBadgesVendeur();

  return (
    <section className="rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5 sm:p-8">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-extrabold text-marine-900">
            Badges de votre boutique
          </h2>
          <p className="mt-1 text-xs text-texte-doux">
            Gagnés automatiquement selon vos ventes et votre réactivité — ils
            sont visibles sur votre vitrine publique.
          </p>
        </div>
        {badgesQ.data ? (
          <span className="rounded-full bg-marine-50 px-3 py-1 text-xs font-bold text-marine-700">
            Niveau de vérification : {badgesQ.data.niveau_verification}/3
          </span>
        ) : null}
      </div>

      {badgesQ.data ? (
        <div className="mt-3 flex flex-wrap gap-2">
          {LIBELLES_VERIFICATION.map((libelle, index) => (
            <span
              key={libelle}
              title={libelle}
              className={
                "rounded-full border px-2.5 py-1 text-[11px] font-bold " +
                (badgesQ.data!.niveau_verification >= index + 1
                  ? "bg-sarcelle-50 text-sarcelle-700 border-sarcelle-100"
                  : "bg-marine-50 text-texte-doux border-bordure")
              }
            >
              {badgesQ.data!.niveau_verification >= index + 1 ? "✓" : "○"}{" "}
              {libelle}
            </span>
          ))}
        </div>
      ) : null}

      {badgesQ.isError ? (
        <div className="mt-4">
          <BanniereErreur message="Impossible de charger vos badges (backend allumé ?)." />
        </div>
      ) : null}

      {badgesQ.isPending ? (
        <div className="mt-4 grid gap-3 sm:grid-cols-3" aria-hidden="true">
          <div className="h-28 animate-pulse rounded-2xl bg-marine-50" />
          <div className="h-28 animate-pulse rounded-2xl bg-marine-50" />
          <div className="h-28 animate-pulse rounded-2xl bg-marine-50" />
        </div>
      ) : null}

      {badgesQ.data ? (
        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          {badgesQ.data.badges.map((badge) => (
            <article
              key={badge.code}
              className={
                "rounded-2xl border p-4 " +
                (badge.obtenu
                  ? "border-sarcelle-100 bg-sarcelle-50/40"
                  : "border-bordure")
              }
            >
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-sm font-extrabold text-marine-900">
                  {badge.nom}
                </h3>
                {badge.code === "ventes" && badge.niveau ? (
                  <span
                    className={
                      "rounded-full border px-2.5 py-1 text-[11px] font-bold " +
                      (CLASSES_NIVEAU[badge.niveau] ?? CLASSES_NIVEAU.aucun)
                    }
                  >
                    {LIBELLES_NIVEAU[badge.niveau] ?? badge.niveau}
                  </span>
                ) : badge.obtenu ? (
                  <span className="rounded-full border border-sarcelle-100 bg-sarcelle-50 px-2.5 py-1 text-[11px] font-bold text-sarcelle-700">
                    Obtenu
                  </span>
                ) : (
                  <span className="rounded-full border border-bordure bg-marine-50 px-2.5 py-1 text-[11px] font-bold text-marine-400">
                    En cours
                  </span>
                )}
              </div>
              <p className="mt-2 text-xs text-texte-doux">{badge.description}</p>
              <p className="mt-2 text-xs font-extrabold text-marine-700">
                {badge.code === "ventes"
                  ? badge.progression.prochain_palier != null
                    ? `${badge.progression.ventes ?? 0} vente(s) confirmée(s) — prochain palier : ${badge.progression.prochain_palier}`
                    : `${badge.progression.ventes ?? 0} vente(s) confirmée(s) — tous les paliers atteints !`
                  : null}
                {badge.code === "reponse_rapide"
                  ? badge.progression.delai_moyen_minutes != null
                    ? `Délai moyen : ${badge.progression.delai_moyen_minutes} min sur ${badge.progression.nb_reponses} réponse(s)`
                    : "Pas encore de messages mesurés sur 30 jours"
                  : null}
                {badge.code === "top_mois"
                  ? badge.progression.rang
                    ? `Rang ${badge.progression.rang} le mois ${badge.progression.mois} (${badge.progression.ventes_mois} vente(s))`
                    : `Pas classé le mois ${badge.progression.mois}`
                  : null}
              </p>
            </article>
          ))}
        </div>
      ) : null}
    </section>
  );
}
