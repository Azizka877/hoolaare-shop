"use client";

// Lot 15 — console d'administration (CDC §9 + §16 MVP « décision admin »).
// Deux blocs : le tableau de bord global (compteurs RG-10 calculés par
// des agrégats SQL, refetch 30 s) et le centre de résolution (liste des
// litiges, RG-10, refetch 15 s). Le détail et le tranchement motivé
// vivent sur /admin/litiges/[reference].
// Aucune règle métier côté front : les compteurs viennent de
// /admin/overview/, les litiges de /disputes/admin/ — le backend reste
// la seule source de vérité (convention des lots 6-14).

import Link from "next/link";
import { useState } from "react";
import { BanniereErreur } from "@/components/auth/Champ";
import {
  useBasculerPalierFidelite,
  useBasculerRegleCommission,
  useBoutiquesAdmin,
  useCreerPalierFidelite,
  useCreerRegleCommission,
  useDeciderVerification,
  useDemandesVerification,
  useLitigesAdmin,
  useMajRegleGamification,
  usePaliersFidelite,
  useReglesCommission,
  useRegleGamification,
  useRevenusPlateforme,
  useStatistiquesAdmin,
  useStatutBoutique,
  useTopVendeursMois,
  useVueEnsemble,
} from "@/hooks/useAdmin";
import { useProfil } from "@/hooks/useAuth";
import { formatDateFR, formatFCFA } from "@/lib/format";
import type { LitigeListe } from "@/lib/api";

/** Dossier encore vivant = décision pas encore exécutée ni clos. */
const STATUTS_ACTIFS = [
  "ouvert",
  "preuves_attendues",
  "en_examen",
  "decision_prise",
  "retour_en_cours",
];

const CLASSES_LITIGE: Record<string, string> = {
  ouvert: "bg-red-50 text-red-700 border-red-100",
  preuves_attendues: "bg-amber-50 text-amber-700 border-amber-200",
  en_examen: "bg-marine-100 text-marine-800 border-marine-200",
  decision_prise: "bg-marine-100 text-marine-800 border-marine-200",
  retour_en_cours: "bg-amber-50 text-amber-700 border-amber-200",
  rembourse: "bg-marine-900 text-white border-marine-900",
  clos: "bg-marine-50 text-marine-600 border-marine-100",
};

type Filtre = "actifs" | "clos" | "tous";

const FILTRES: { valeur: Filtre; libelle: string }[] = [
  { valeur: "actifs", libelle: "Actifs" },
  { valeur: "clos", libelle: "Clos" },
  { valeur: "tous", libelle: "Tous" },
];

export default function PageAdmin() {
  const profilQ = useProfil();
  const utilisateur = profilQ.data ?? null;
  const estAdmin = utilisateur?.role === "admin";
  const actif = profilQ.isSuccess && estAdmin;
  const vueQ = useVueEnsemble(actif);
  const litigesQ = useLitigesAdmin(actif);
  const [filtre, setFiltre] = useState<Filtre>("actifs");

  const vue = vueQ.data ?? null;
  const litiges = litigesQ.data ?? [];
  const actifs = litiges.filter((l) => STATUTS_ACTIFS.includes(l.statut));
  const clos = litiges.filter(
    (l) => l.statut === "clos" || l.statut === "rembourse",
  );
  const affiches =
    filtre === "actifs" ? actifs : filtre === "clos" ? clos : litiges;

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-8">
      <p className="text-xs font-extrabold uppercase tracking-widest text-sarcelle-600">
        Administration
      </p>
      <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-marine-900 sm:text-3xl">
        Tableau de bord Hoolaare
      </h1>
      <p className="mt-1 text-sm text-texte-doux">
        Vue d&apos;ensemble de la plateforme et centre de résolution des litiges
        — chaque décision est motivée et tracée (RG-10).
      </p>

      {/* Chargement du profil : squelettes aux couleurs de la marque */}
      {profilQ.isPending ? (
        <div className="mt-8 space-y-4" aria-hidden="true">
          <div className="h-40 animate-pulse rounded-3xl bg-marine-50" />
          <div className="h-24 animate-pulse rounded-2xl bg-marine-50" />
        </div>
      ) : null}

      {/* Visiteur : invitation à se connecter */}
      {!profilQ.isPending && !utilisateur ? (
        <div className="mt-8 rounded-3xl border border-bordure bg-white p-10 text-center shadow-xl shadow-marine-900/5">
          <h2 className="text-lg font-extrabold text-marine-900">
            Connecte-toi avec un compte administrateur
          </h2>
          <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-texte-doux">
            La console d&apos;administration est réservée aux comptes « admin »
            : supervision des transactions et résolution des litiges avec
            preuves.
          </p>
          <div className="mt-6">
            <Link
              href="/connexion"
              className="rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
            >
              Se connecter
            </Link>
          </div>
        </div>
      ) : null}

      {/* Rôle non admin : explication claire (le backend refuse aussi, RG-10) */}
      {!profilQ.isPending && utilisateur && !estAdmin ? (
        <div className="mt-8 rounded-3xl border border-bordure bg-white p-10 text-center shadow-xl shadow-marine-900/5">
          <h2 className="text-lg font-extrabold text-marine-900">
            Ton compte est un compte {utilisateur.role}
          </h2>
          <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-texte-doux">
            La supervision des transactions et des litiges est réservée à
            l&apos;équipe Hoolaare (RG-10). Chaque action sensible exige un rôle
            autorisé et une trace d&apos;audit.
          </p>
          <div className="mt-6">
            <Link
              href="/"
              className="rounded-xl border border-bordure bg-white px-5 py-2.5 text-sm font-bold text-marine-700 transition hover:bg-marine-50"
            >
              Retour au catalogue
            </Link>
          </div>
        </div>
      ) : null}

      {/* Console admin */}
      {actif ? (
        <>
          {vueQ.isError ? (
            <div className="mt-6">
              <BanniereErreur message="Impossible de charger la vue d'ensemble (backend allumé ?)." />
            </div>
          ) : null}

          {/* Tableau de bord : compteurs RG-10 */}
          {vueQ.isPending ? (
            <div
              className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
              aria-hidden="true"
            >
              <div className="h-32 animate-pulse rounded-2xl bg-marine-50" />
              <div className="h-32 animate-pulse rounded-2xl bg-marine-50" />
              <div className="h-32 animate-pulse rounded-2xl bg-marine-50" />
              <div className="h-32 animate-pulse rounded-2xl bg-marine-50" />
            </div>
          ) : vue ? (
            <>
              <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <CarteCompteur
                  titre="Utilisateurs"
                  valeur={vue.utilisateurs.total}
                  detail={
                    vue.utilisateurs.vendeurs +
                    " vendeur(s) · " +
                    vue.utilisateurs.acheteurs +
                    " acheteur(s)"
                  }
                />
                <CarteCompteur
                  titre="Boutiques"
                  valeur={vue.boutiques.total}
                  detail={
                    vue.boutiques.verifiees +
                    " vérifiée(s) · " +
                    vue.boutiques.en_attente +
                    " en attente"
                  }
                />
                <CarteCompteur
                  titre="Commandes"
                  valeur={vue.commandes.total}
                  detail={
                    (vue.commandes.par_statut["en_litige"] ?? 0) +
                    " en litige · " +
                    (vue.commandes.par_statut["terminee"] ?? 0) +
                    " terminée(s)"
                  }
                />
                <CarteCompteur
                  titre="Litiges actifs"
                  valeur={vue.litiges.actifs}
                  detail={vue.litiges.total + " dossier(s) au total"}
                  accent={vue.litiges.actifs > 0}
                />
                <Link
                  href="/admin/signalements"
                  className={
                    "rounded-2xl border p-5 text-left transition hover:shadow-lg " +
                    (vue.signalements.en_attente > 0
                      ? "border-amber-200 bg-amber-50/60"
                      : "border-bordure bg-white shadow-lg shadow-marine-900/5")
                  }
                >
                  <p className="text-xs font-extrabold uppercase tracking-widest text-texte-doux">
                    Signalements
                  </p>
                  <p className="mt-2 text-3xl font-extrabold tracking-tight text-marine-900">
                    {vue.signalements.en_attente}
                  </p>
                  <p className="mt-1 text-xs text-texte-doux">
                    en attente · {vue.signalements.total} au total — ouvrir la
                    file de modération →
                  </p>
                </Link>
              </div>

              {/* Commissions — feuille de route 4.1 : séparation des revenus */}
              <SectionCommissions />

              {/* Statistiques globales — feuille de route 4.2 */}
              <SectionStatistiques />

              {/* Gamification — feuille de route 3.7 : fidélité + badges */}
              <SectionGamification />

              {/* Vérification des vendeurs — feuille de route 4.2 */}
              <SectionVerification />

              {/* Suivi des boutiques — feuille de route 4.2 */}
              <SectionBoutiques />

              {/* Fonds — RG-08 : chaque montant vient d'UN statut distinct */}
              <div className="mt-4 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5">
                <h2 className="text-base font-extrabold text-marine-900">
                  Fonds de la plateforme
                </h2>
                <p className="mt-1 text-xs leading-relaxed text-texte-doux">
                  Montants en FCFA, calculés côté backend — les statuts paiement
                  / livraison / reversement restent distincts (RG-08) et une
                  décision de litige bloque le reversement (RG-05).
                </p>
                <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                  <CarteMontant
                    libelle="Encaissé (protégé)"
                    montant={vue.montants.total_encaisse}
                  />
                  <CarteMontant
                    libelle="En attente de reversement"
                    montant={vue.montants.en_attente_reversement}
                  />
                  <CarteMontant
                    libelle="Bloqués (litige)"
                    montant={vue.montants.bloques_litige}
                    accent={vue.montants.bloques_litige > 0}
                  />
                  <CarteMontant
                    libelle="Reversés aux vendeurs"
                    montant={vue.montants.total_reverses}
                  />
                  <CarteMontant
                    libelle="Remboursements"
                    montant={vue.montants.total_remboursements}
                  />
                </div>
              </div>
            </>
          ) : null}

          {/* Centre de résolution (CDC §9) : liste des dossiers RG-10 */}
          <section className="mt-8 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5 sm:p-8">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-lg font-extrabold text-marine-900">
                  Centre de résolution
                </h2>
                <p className="mt-1 text-xs leading-relaxed text-texte-doux">
                  Les dossiers des deux parties : preuves, journal et décision
                  motivée. Ouvre un dossier pour l&apos;examiner puis le
                  trancher.
                </p>
              </div>
              <div className="flex gap-1 rounded-xl bg-marine-50 p-1">
                {FILTRES.map((f) => (
                  <button
                    key={f.valeur}
                    onClick={() => setFiltre(f.valeur)}
                    className={
                      "rounded-lg px-3 py-1.5 text-xs font-extrabold transition " +
                      (filtre === f.valeur
                        ? "bg-white text-marine-900 shadow-sm"
                        : "text-marine-600 hover:text-marine-900")
                    }
                    aria-pressed={filtre === f.valeur}
                  >
                    {f.libelle +
                      " (" +
                      (f.valeur === "actifs"
                        ? actifs.length
                        : f.valeur === "clos"
                          ? clos.length
                          : litiges.length) +
                      ")"}
                  </button>
                ))}
              </div>
            </div>

            {litigesQ.isError ? (
              <div className="mt-4">
                <BanniereErreur message="Impossible de charger les litiges (backend allumé ?)." />
              </div>
            ) : null}

            <div className="mt-5 space-y-3">
              {litigesQ.isPending ? (
                <div
                  className="h-24 animate-pulse rounded-2xl bg-marine-50"
                  aria-hidden="true"
                />
              ) : affiches.length === 0 ? (
                <p className="rounded-2xl bg-marine-50/60 px-4 py-6 text-center text-xs leading-relaxed text-texte-doux">
                  {filtre === "actifs"
                    ? "Aucun dossier actif — les livraisons se passent bien."
                    : "Aucun litige dans cette vue pour l'instant."}
                </p>
              ) : (
                affiches.map((litige) => (
                  <CarteLitigeAdmin key={litige.reference} litige={litige} />
                ))
              )}
            </div>
          </section>
        </>
      ) : null}
    </div>
  );
}

function CarteCompteur({
  titre,
  valeur,
  detail,
  accent = false,
}: {
  titre: string;
  valeur: number;
  detail: string;
  accent?: boolean;
}) {
  return (
    <div
      className={
        "rounded-2xl border p-5 " +
        (accent
          ? "border-red-100 bg-red-50/60"
          : "border-bordure bg-white shadow-lg shadow-marine-900/5")
      }
    >
      <p className="text-xs font-extrabold uppercase tracking-widest text-texte-doux">
        {titre}
      </p>
      <p className="mt-2 text-3xl font-extrabold tracking-tight text-marine-900">
        {valeur}
      </p>
      <p className="mt-1 text-xs text-texte-doux">{detail}</p>
    </div>
  );
}

function CarteMontant({
  libelle,
  montant,
  accent = false,
}: {
  libelle: string;
  montant: number;
  accent?: boolean;
}) {
  return (
    <div
      className={
        "rounded-2xl border px-4 py-3 " +
        (accent
          ? "border-red-200 bg-red-50/70"
          : "border-bordure bg-marine-50/40")
      }
    >
      <p className="text-[11px] font-bold uppercase tracking-wide text-texte-doux">
        {libelle}
      </p>
      <p
        className={
          "mt-1 text-lg font-extrabold " +
          (accent ? "text-red-700" : "text-marine-900")
        }
      >
        {formatFCFA(montant)}
      </p>
    </div>
  );
}

/** Niveaux de vérification vendeur (CDC §14) — même libellés que le backend. */
const NIVEAUX_VENDEUR = [
  { valeur: "", libelle: "Tous niveaux" },
  { valeur: "0", libelle: "0 — Sans vérification" },
  { valeur: "1", libelle: "1 — Téléphone vérifié" },
  { valeur: "2", libelle: "2 — Identité vérifiée" },
  { valeur: "3", libelle: "3 — Boutique contrôlée" },
];

/** Feuille de route 4.1 : revenus de la plateforme (commissions) et
 * gestion des règles de tarification. Aucune règle métier ici : tout
 * vient de /admin/commissions/ — le backend est la seule source de
 * vérité et recontrôle RG-10 à chaque appel. */
function SectionCommissions() {
  const revenusQ = useRevenusPlateforme();
  const reglesQ = useReglesCommission();
  const creationQ = useCreerRegleCommission();
  const basculeQ = useBasculerRegleCommission();
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({
    nom: "",
    pourcentage: "",
    montant_fixe: "",
    niveau_vendeur: "",
    plafond: "",
    minimum: "",
    note: "",
  });

  const revenus = revenusQ.data ?? null;
  const regles = reglesQ.data ?? [];

  const creer = () => {
    setErreur(null);
    creationQ.mutate(
      {
        nom: form.nom.trim(),
        pourcentage: form.pourcentage.trim() || undefined,
        montant_fixe: form.montant_fixe.trim() || undefined,
        niveau_vendeur: form.niveau_vendeur === "" ? null : Number(form.niveau_vendeur),
        plafond: form.plafond.trim() || null,
        minimum: form.minimum.trim() || null,
        note: form.note.trim() || undefined,
      },
      {
        onSuccess: () =>
          setForm({
            nom: "",
            pourcentage: "",
            montant_fixe: "",
            niveau_vendeur: "",
            plafond: "",
            minimum: "",
            note: "",
          }),
        onError: (e) => setErreur(e.message),
      },
    );
  };

  const basculer = (id: number, is_active: boolean) => {
    setErreur(null);
    basculeQ.mutate(
      { id, is_active },
      { onError: (e) => setErreur(e.message) },
    );
  };

  return (
    <section className="mt-4 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-extrabold text-marine-900">
            Commissions de la plateforme
          </h2>
          <p className="mt-1 text-xs leading-relaxed text-texte-doux">
            La commission est prélevée sur les lignes produits remisées (jamais
            sur les frais de livraison), au moment du reversement. Brut −
            commission = net vendeur : les revenus sont séparés dès
            l&apos;écriture.
          </p>
        </div>
        <span className="rounded-full bg-marine-50 px-3 py-1 text-xs font-bold text-marine-700">
          {revenus ? revenus.totaux.nombre + " reversement(s) confirmé(s)" : "…"}
        </span>
      </div>

      {erreur ? (
        <div className="mt-4">
          <BanniereErreur message={erreur} />
        </div>
      ) : null}
      {revenusQ.isError || reglesQ.isError ? (
        <div className="mt-4">
          <BanniereErreur message="Impossible de charger les commissions (backend allumé ?)." />
        </div>
      ) : null}

      {/* Revenus — séparés dès l'écriture (4.1) */}
      <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <CarteMontant
          libelle="Commissions encaissées (revenu Hoolaare)"
          montant={revenus?.totaux.commission ?? 0}
        />
        <CarteMontant
          libelle="Net reversé aux vendeurs"
          montant={revenus?.totaux.net ?? 0}
        />
        <CarteMontant libelle="Brut produits vendus" montant={revenus?.totaux.brut ?? 0} />
        <CarteMontant libelle="GMV (total encaissé)" montant={revenus?.totaux.gmv ?? 0} />
      </div>

      {/* Série mensuelle compacte */}
      {revenus && revenus.par_mois.length > 0 ? (
        <div className="mt-4 flex flex-wrap gap-2">
          {revenus.par_mois.map((mois) => (
            <span
              key={mois.mois}
              className="rounded-lg border border-bordure bg-marine-50/40 px-3 py-1.5 text-xs text-marine-700"
            >
              {mois.mois} ·{" "}
              <span className="font-extrabold text-marine-900">
                {formatFCFA(mois.commission)}
              </span>{" "}
              de commission
            </span>
          ))}
        </div>
      ) : null}

      {/* Formulaire de création d'une règle */}
      <details className="mt-5 rounded-2xl border border-bordure px-4 py-3">
        <summary className="cursor-pointer text-xs font-extrabold text-marine-700">
          Ajouter une règle de commission
        </summary>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <input
            value={form.nom}
            onChange={(e) => setForm({ ...form, nom: e.target.value })}
            placeholder="Nom (ex. Commission standard)"
            className="rounded-lg border border-bordure px-3 py-2 text-sm text-marine-900 outline-none focus:border-sarcelle-400"
            aria-label="Nom de la règle"
          />
          <input
            value={form.pourcentage}
            onChange={(e) =>
              setForm({ ...form, pourcentage: e.target.value.replace(/[^\d.,]/g, "").replace(",", ".") })
            }
            inputMode="decimal"
            placeholder="Pourcentage du brut (ex. 8)"
            className="rounded-lg border border-bordure px-3 py-2 text-sm text-marine-900 outline-none focus:border-sarcelle-400"
            aria-label="Pourcentage de commission"
          />
          <input
            value={form.montant_fixe}
            onChange={(e) =>
              setForm({ ...form, montant_fixe: e.target.value.replace(/[^\d]/g, "") })
            }
            inputMode="numeric"
            placeholder="Montant fixe par ligne (FCFA)"
            className="rounded-lg border border-bordure px-3 py-2 text-sm text-marine-900 outline-none focus:border-sarcelle-400"
            aria-label="Montant fixe par ligne"
          />
          <select
            value={form.niveau_vendeur}
            onChange={(e) => setForm({ ...form, niveau_vendeur: e.target.value })}
            className="rounded-lg border border-bordure bg-white px-3 py-2 text-sm text-marine-900 outline-none focus:border-sarcelle-400"
            aria-label="Niveau de vendeur visé"
          >
            {NIVEAUX_VENDEUR.map((niveau) => (
              <option key={niveau.valeur} value={niveau.valeur}>
                {niveau.libelle}
              </option>
            ))}
          </select>
          <input
            value={form.plafond}
            onChange={(e) => setForm({ ...form, plafond: e.target.value.replace(/[^\d]/g, "") })}
            inputMode="numeric"
            placeholder="Plafond par commande (FCFA)"
            className="rounded-lg border border-bordure px-3 py-2 text-sm text-marine-900 outline-none focus:border-sarcelle-400"
            aria-label="Plafond de commission par commande"
          />
          <input
            value={form.minimum}
            onChange={(e) => setForm({ ...form, minimum: e.target.value.replace(/[^\d]/g, "") })}
            inputMode="numeric"
            placeholder="Minimum par commande (FCFA)"
            className="rounded-lg border border-bordure px-3 py-2 text-sm text-marine-900 outline-none focus:border-sarcelle-400"
            aria-label="Minimum de commission par commande"
          />
          <input
            value={form.note}
            onChange={(e) => setForm({ ...form, note: e.target.value })}
            placeholder="Note interne (optionnelle)"
            className="rounded-lg border border-bordure px-3 py-2 text-sm text-marine-900 outline-none focus:border-sarcelle-400 sm:col-span-2"
            aria-label="Note interne"
          />
          <button
            type="button"
            disabled={creationQ.isPending || !form.nom.trim()}
            onClick={creer}
            className="rounded-lg bg-marine-700 px-4 py-2 text-xs font-extrabold text-white shadow-md shadow-marine-900/20 transition hover:bg-marine-800 disabled:opacity-40"
          >
            {creationQ.isPending ? "Création…" : "Créer la règle"}
          </button>
        </div>
      </details>

      {/* Liste des règles */}
      <div className="mt-5 space-y-2">
        {reglesQ.isPending ? (
          <div className="h-20 animate-pulse rounded-2xl bg-marine-50" aria-hidden="true" />
        ) : regles.length === 0 ? (
          <p className="rounded-2xl bg-marine-50/60 px-4 py-6 text-center text-xs leading-relaxed text-texte-doux">
            Aucune règle — tant qu&apos;aucune règle n&apos;est active, les
            vendeurs reçoivent 100 % du brut (comportement d&apos;avant le
            lot 4.1).
          </p>
        ) : (
          regles.map((regle) => (
            <article
              key={regle.id}
              className={
                "flex flex-wrap items-center justify-between gap-2 rounded-2xl border p-4 " +
                (regle.is_active
                  ? "border-bordure bg-white"
                  : "border-bordure bg-marine-50/40 opacity-70")
              }
            >
              <div className="min-w-0">
                <p className="text-sm font-extrabold text-marine-900">
                  {regle.nom}
                  {!regle.is_active ? " (désactivée)" : ""}
                </p>
                <p className="mt-0.5 text-xs text-texte-doux">
                  {regle.pourcentage !== "0.00"
                    ? regle.pourcentage.replace(".", ",") + " % du brut"
                    : "sans pourcentage"}
                  {regle.montant_fixe !== "0.00"
                    ? " + " + formatFCFA(Number(regle.montant_fixe)) + " / ligne"
                    : ""}
                  {" · "}
                  {regle.categorie_nom ?? "toutes catégories"} ·{" "}
                  {regle.niveau_vendeur === null
                    ? "tous niveaux"
                    : "niveau " + regle.niveau_vendeur}
                  {regle.plafond
                    ? " · plafond " + formatFCFA(Number(regle.plafond))
                    : ""}
                  {regle.minimum
                    ? " · minimum " + formatFCFA(Number(regle.minimum))
                    : ""}
                </p>
                <p className="mt-0.5 text-[11px] text-texte-doux">
                  créée le {formatDateFR(regle.created_at)}
                  {regle.note ? " · " + regle.note : ""}
                </p>
              </div>
              <button
                type="button"
                disabled={basculeQ.isPending}
                onClick={() => basculer(regle.id, !regle.is_active)}
                className={
                  "rounded-lg px-4 py-2 text-xs font-extrabold transition disabled:opacity-40 " +
                  (regle.is_active
                    ? "border border-red-200 bg-red-50 text-red-700 hover:bg-red-100"
                    : "bg-sarcelle-600 text-white shadow-md shadow-sarcelle-600/25 hover:bg-sarcelle-700")
                }
              >
                {regle.is_active ? "Désactiver" : "Réactiver"}
              </button>
            </article>
          ))
        )}
      </div>
    </section>
  );
}

/** Gamification (3.7) : réglage du programme de fidélité, paliers de
 * bonus et classement « Top vendeur du mois ». Même gabarit que
 * SectionCommissions : formulaire repliable, liste, bannières locales. */
function SectionGamification() {
  const regleQ = useRegleGamification();
  const paliersQ = usePaliersFidelite();
  const topQ = useTopVendeursMois();
  const majQ = useMajRegleGamification();
  const creationQ = useCreerPalierFidelite();
  const basculeQ = useBasculerPalierFidelite();
  const [erreur, setErreur] = useState<string | null>(null);
  const [succes, setSucces] = useState<string | null>(null);
  const [form, setForm] = useState({
    points_par_1000_fcfa: "",
    valeur_point_fcfa: "",
    points_parrainage_parrain: "",
    points_parrainage_filleul: "",
    seuil_reponse_minutes: "",
    nb_achats_mois_regulier: "",
    points_regulier_mois: "",
  });
  const [palier, setPalier] = useState({ nb_achats: "", points_bonus: "" });

  const enregistrer = () => {
    setErreur(null);
    setSucces(null);
    const donnees: Record<string, number | boolean> = {};
    for (const [champ, valeur] of Object.entries(form)) {
      if (valeur !== "") donnees[champ] = Number(valeur);
    }
    majQ.mutate(donnees, {
      onSuccess: () => setSucces("Réglage enregistré."),
      onError: (e) => setErreur(e.message),
    });
  };

  const creerPalier = () => {
    setErreur(null);
    setSucces(null);
    creationQ.mutate(
      { nb_achats: Number(palier.nb_achats), points_bonus: Number(palier.points_bonus) },
      {
        onSuccess: () => {
          setSucces("Palier créé.");
          setPalier({ nb_achats: "", points_bonus: "" });
        },
        onError: (e) => setErreur(e.message),
      },
    );
  };

  const regle = regleQ.data;
  const paliers = paliersQ.data ?? [];
  const top = topQ.data;

  const champ = (nom: keyof typeof form, libelle: string, aide: string) => (
    <label className="block text-xs font-extrabold text-marine-700">
      {libelle}
      <input
        value={form[nom]}
        onChange={(e) => setForm({ ...form, [nom]: e.target.value })}
        inputMode="numeric"
        placeholder={String(
          regle ? regle[nom as keyof typeof regle] as number : "—",
        )}
        className="mt-1 w-full rounded-lg border border-bordure px-3 py-2 text-sm text-marine-900 outline-none focus:border-sarcelle-400"
      />
      <span className="mt-1 block font-normal text-texte-doux">{aide}</span>
    </label>
  );

  return (
    <section className="mt-4 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-extrabold text-marine-900">
            Gamification — points de fidélité et badges
          </h2>
          <p className="mt-1 text-xs text-texte-doux">
            Feuille de route 3.7 : cashback en points au reversement confirmé,
            paliers de fidélité, parrainage « code ami » et badges vendeurs.
          </p>
        </div>
        <span
          className={
            "rounded-full border px-3 py-1 text-xs font-bold " +
            (regle?.is_active
              ? "bg-sarcelle-50 text-sarcelle-700 border-sarcelle-100"
              : "bg-red-50 text-red-700 border-red-100")
          }
        >
          {regle ? (regle.is_active ? "Programme actif" : "Programme en pause") : "…"}
        </span>
      </div>

      {erreur ? <BanniereErreur message={erreur} /> : null}
      {succes ? (
        <p className="mt-3 rounded-xl border border-sarcelle-100 bg-sarcelle-50 px-4 py-2 text-sm font-semibold text-sarcelle-700">
          {succes}
        </p>
      ) : null}

      {regle ? (
        <details className="mt-4 rounded-2xl border border-bordure px-4 py-3">
          <summary className="cursor-pointer text-xs font-extrabold text-marine-700">
            Régler le programme (actuel : {regle.points_par_1000_fcfa} pts / 1 000 FCFA,
            1 pt ≈ {regle.valeur_point_fcfa} FCFA)
          </summary>
          <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {champ("points_par_1000_fcfa", "Points / 1 000 FCFA", "Cashback d'achat sur les lignes produits")}
            {champ("valeur_point_fcfa", "Valeur d'un point (FCFA)", "Affichage acheteur — prépare l'échange en remise")}
            {champ("points_parrainage_parrain", "Points parrain", "Première commande terminée du filleul")}
            {champ("points_parrainage_filleul", "Points filleul", "Bonus de bienvenue du filleul")}
            {champ("seuil_reponse_minutes", "Seuil « Réponse rapide » (min)", "Délai moyen chat sur 30 jours")}
            {champ("nb_achats_mois_regulier", "Client régulier : achats / mois", "0 = bonus mensuel désactivé")}
            {champ("points_regulier_mois", "Bonus client régulier (pts)", "Versé au N-ième achat du mois")}
            <label className="flex items-center gap-2 self-end text-xs font-extrabold text-marine-700">
              <input
                type="checkbox"
                checked={regle.is_active}
                onChange={(e) =>
                  majQ.mutate(
                    { is_active: e.target.checked },
                    {
                      onSuccess: () => setSucces(
                        e.target.checked ? "Programme activé." : "Programme en pause.",
                      ),
                      onError: (err) => setErreur(err.message),
                    },
                  )
                }
                className="h-4 w-4 rounded border-bordure"
              />
              Programme actif
            </label>
          </div>
          <button
            type="button"
            disabled={majQ.isPending}
            onClick={enregistrer}
            className="mt-4 rounded-lg bg-marine-700 px-4 py-2 text-xs font-extrabold text-white shadow-md shadow-marine-900/20 transition hover:bg-marine-800 disabled:opacity-50"
          >
            {majQ.isPending ? "Enregistrement…" : "Enregistrer le réglage"}
          </button>
        </details>
      ) : null}

      {/* Paliers de fidélité */}
      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <div className="rounded-2xl border border-bordure px-4 py-3">
          <p className="text-xs font-extrabold text-marine-700">
            Paliers de fidélité (bonus au N-ième achat terminé)
          </p>
          {paliers.length === 0 ? (
            <p className="mt-2 text-xs text-texte-doux">
              Aucun palier — créez le premier (ex : 3ᵉ achat → 100 pts).
            </p>
          ) : (
            <ul className="mt-2 divide-y divide-bordure">
              {paliers.map((p) => (
                <li key={p.id} className="flex items-center justify-between gap-2 py-2">
                  <span className="text-xs font-extrabold text-marine-900">
                    {p.nb_achats}ᵉ achat → {p.points_bonus} pts
                  </span>
                  <button
                    type="button"
                    disabled={basculeQ.isPending}
                    onClick={() =>
                      basculeQ.mutate(
                        { id: p.id, is_active: !p.is_active },
                        { onError: (e) => setErreur(e.message) },
                      )
                    }
                    className={
                      "rounded-full border px-3 py-1 text-[11px] font-bold " +
                      (p.is_active
                        ? "bg-sarcelle-50 text-sarcelle-700 border-sarcelle-100"
                        : "bg-marine-50 text-marine-400 border-marine-100")
                    }
                  >
                    {p.is_active ? "Actif — désactiver" : "Inactif — réactiver"}
                  </button>
                </li>
              ))}
            </ul>
          )}
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <input
              value={palier.nb_achats}
              onChange={(e) => setPalier({ ...palier, nb_achats: e.target.value })}
              inputMode="numeric"
              placeholder="Nᵉ achat"
              className="w-24 rounded-lg border border-bordure px-3 py-2 text-sm text-marine-900 outline-none focus:border-sarcelle-400"
            />
            <input
              value={palier.points_bonus}
              onChange={(e) => setPalier({ ...palier, points_bonus: e.target.value })}
              inputMode="numeric"
              placeholder="Bonus pts"
              className="w-28 rounded-lg border border-bordure px-3 py-2 text-sm text-marine-900 outline-none focus:border-sarcelle-400"
            />
            <button
              type="button"
              disabled={
                creationQ.isPending ||
                !palier.nb_achats.trim() ||
                !palier.points_bonus.trim()
              }
              onClick={creerPalier}
              className="rounded-lg bg-marine-700 px-4 py-2 text-xs font-extrabold text-white shadow-md shadow-marine-900/20 transition hover:bg-marine-800 disabled:opacity-50"
            >
              Ajouter
            </button>
          </div>
        </div>

        {/* Top vendeurs du mois */}
        <div className="rounded-2xl border border-bordure px-4 py-3">
          <p className="text-xs font-extrabold text-marine-700">
            Top vendeur du mois — classement des livraisons confirmées
          </p>
          {top && top.classement.length > 0 ? (
            <ul className="mt-2 divide-y divide-bordure">
              {top.classement.slice(0, 5).map((ligne, index) => (
                <li key={ligne.vendeur_id} className="flex items-center gap-3 py-2">
                  <span
                    className={
                      "flex h-6 w-6 items-center justify-center rounded-full text-[11px] font-extrabold " +
                      (index === 0
                        ? "bg-marine-900 text-white"
                        : "bg-marine-50 text-marine-700")
                    }
                  >
                    {index + 1}
                  </span>
                  <span className="text-xs font-extrabold text-marine-900">
                    {ligne.vendeur}
                  </span>
                  <span className="ml-auto text-xs text-texte-doux">
                    {ligne.ventes} vente(s)
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-2 text-xs text-texte-doux">
              Aucune livraison confirmée le mois dernier — le badge « Top
              vendeur du mois » ne sera pas décerné.
            </p>
          )}
        </div>
      </div>
    </section>
  );
}

function CarteLitigeAdmin({ litige }: { litige: LitigeListe }) {
  const classes =
    CLASSES_LITIGE[litige.statut] ??
    "bg-marine-50 text-marine-700 border-marine-100";
  const actif = STATUTS_ACTIFS.includes(litige.statut);
  return (
    <article
      className={
        "rounded-2xl border p-4 " +
        (actif ? "border-red-100 bg-red-50/40" : "border-bordure bg-white")
      }
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="text-sm font-extrabold text-marine-900">
            {litige.commande_reference} · {litige.reference}
          </p>
          <p className="mt-0.5 text-xs text-texte-doux">
            Ouvert le {formatDateFR(litige.created_at)} ·{" "}
            {litige.acheteur ?? "?"} contre {litige.vendeur ?? "?"} ·{" "}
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
      <div className="mt-3">
        <Link
          href={
            "/admin/litiges/" + encodeURIComponent(litige.commande_reference)
          }
          className="rounded-lg bg-marine-700 px-4 py-2 text-xs font-extrabold text-white shadow-md shadow-marine-900/20 transition hover:bg-marine-800"
        >
          Examiner le dossier
        </Link>
      </div>
    </article>
  );
}

// --- Console enrichie (feuille de route 4.2) ---------------------------------

/** Statuts d'une boutique — la couleur porte le sens. */
const CLASSES_STATUT_BOUTIQUE: Record<string, string> = {
  en_attente: "bg-amber-50 text-amber-700 border-amber-200",
  verifiee: "bg-emerald-50 text-emerald-700 border-emerald-200",
  rejetee: "bg-red-50 text-red-700 border-red-100",
  suspendue: "bg-marine-900 text-white border-marine-900",
};

const LIBELLE_STATUT_BOUTIQUE: Record<string, string> = {
  en_attente: "En attente",
  verifiee: "Vérifiée",
  rejetee: "Rejetée",
  suspendue: "Suspendue",
};

/** Statistiques globales : GMV, séries 30 jours, actifs, litiges —
 * tout est calculé côté backend, le front n'applique aucune règle. */
function SectionStatistiques() {
  const statsQ = useStatistiquesAdmin();
  const stats = statsQ.data ?? null;

  if (statsQ.isError) {
    return (
      <section className="mt-4 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5">
        <h2 className="text-base font-extrabold text-marine-900">
          Statistiques globales
        </h2>
        <div className="mt-4">
          <BanniereErreur message="Impossible de charger les statistiques (backend allumé ?)." />
        </div>
      </section>
    );
  }

  if (statsQ.isPending || !stats) {
    return (
      <section
        className="mt-4 h-40 animate-pulse rounded-3xl bg-marine-50"
        aria-hidden="true"
      />
    );
  }

  const maximum = Math.max(...stats.series.map((j) => j.ventes_fcfa), 1);

  return (
    <section className="mt-4 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-extrabold text-marine-900">
            Statistiques globales (30 jours)
          </h2>
          <p className="mt-1 text-xs leading-relaxed text-texte-doux">
            GMV des commandes PAYÉES uniquement (fonds protégés), actifs sur
            la fenêtre glissante et taux de litiges — calculés en base, une
            seule source de vérité.
          </p>
        </div>
        <span className="rounded-full bg-marine-50 px-3 py-1 text-xs font-bold text-marine-700">
          depuis le {formatDateFR(stats.periode.depuis)}
        </span>
      </div>

      <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <CarteMontant
          libelle="GMV 30 jours (payées)"
          montant={stats.gmv.trente_jours}
        />
        <CarteMontant
          libelle="Panier moyen 30 jours"
          montant={stats.panier_moyen_30j}
        />
        <CarteCompteur
          titre="Commandes payées (30 j)"
          valeur={stats.commandes_payees_30j}
          detail={stats.litiges.total + " litige(s) au total"}
        />
        <CarteCompteur
          titre="Vendeurs actifs (30 j)"
          valeur={stats.actifs.vendeurs_30j}
          detail="au moins une ligne vendue"
        />
        <CarteCompteur
          titre="Acheteurs actifs (30 j)"
          valeur={stats.actifs.acheteurs_30j}
          detail="au moins une commande passée"
        />
        <CarteCompteur
          titre="Taux de litiges (30 j)"
          valeur={stats.litiges.taux_30j}
          detail={"global : " + stats.litiges.taux_global + " %"}
          accent={stats.litiges.taux_30j > 5}
        />
      </div>

      {/* Évolution des ventes — une barre par jour, commandes PAYÉES */}
      <div className="mt-6">
        <p className="text-xs font-extrabold uppercase tracking-widest text-texte-doux">
          Évolution des ventes
        </p>
        <div
          className="mt-3 flex h-28 items-end gap-1"
          role="img"
          aria-label="Ventes des 30 derniers jours, une barre par jour (commandes payées)"
        >
          {stats.series.map((jour) => {
            const hauteur = Math.max((jour.ventes_fcfa / maximum) * 100, 2);
            const libelle = new Date(
              jour.date + "T12:00:00",
            ).toLocaleDateString("fr-FR", { day: "numeric", month: "short" });
            return (
              <div
                key={jour.date}
                className="group relative flex h-full flex-1 items-end"
                title={
                  libelle +
                  " — " +
                  formatFCFA(jour.ventes_fcfa) +
                  " (" +
                  jour.commandes_payees +
                  " payée(s) / " +
                  jour.commandes +
                  " commande(s))"
                }
              >
                <div
                  className={
                    "w-full rounded-t-md transition-all " +
                    (jour.ventes_fcfa > 0
                      ? "bg-sarcelle-500/80 group-hover:bg-sarcelle-600"
                      : "bg-marine-100")
                  }
                  style={{ height: hauteur + "%" }}
                />
              </div>
            );
          })}
        </div>
        <p className="mt-2 text-[11px] leading-relaxed text-texte-doux">
          Une barre par jour : montant des commandes PAYÉES créées ce jour —
          les commandes impayées ne gonflent jamais le volume.
        </p>
      </div>
    </section>
  );
}

/** File de vérification des vendeurs (apps.accounts, RG-10) : valider
 * l'identité (niveau 2), la boutique (niveau 3) ou rejeter avec motif. */
function SectionVerification() {
  const demandesQ = useDemandesVerification();
  const decisionQ = useDeciderVerification();
  const [rejetId, setRejetId] = useState<number | null>(null);
  const [motif, setMotif] = useState("");

  const decider = (
    vendeurId: number,
    action: "valider_identite" | "valider_boutique" | "rejeter",
  ) => {
    decisionQ.mutate(
      { vendeurId, action, motif: action === "rejeter" ? motif : undefined },
      {
        onSuccess: () => {
          setRejetId(null);
          setMotif("");
        },
      },
    );
  };

  return (
    <section className="mt-4 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-extrabold text-marine-900">
            Vérification des vendeurs
          </h2>
          <p className="mt-1 text-xs leading-relaxed text-texte-doux">
            La file des demandes en attente : identifier le vendeur (badge
            niveau 2), contrôler sa boutique (niveau 3 + statut public
            « vérifiée ») ou rejeter avec un motif visible.
          </p>
        </div>
        <span className="rounded-full bg-marine-50 px-3 py-1 text-xs font-bold text-marine-700">
          {(demandesQ.data ?? []).length} demande(s) en attente
        </span>
      </div>

      {demandesQ.isError ? (
        <div className="mt-4">
          <BanniereErreur message="Impossible de charger la file de vérification (backend allumé ?)." />
        </div>
      ) : null}

      <div className="mt-4 space-y-3">
        {demandesQ.isPending ? (
          <div className="h-16 animate-pulse rounded-2xl bg-marine-50" aria-hidden="true" />
        ) : (demandesQ.data ?? []).length === 0 ? (
          <p className="rounded-2xl bg-marine-50/60 px-4 py-5 text-center text-xs leading-relaxed text-texte-doux">
            Aucune demande en attente — la file est à jour.
          </p>
        ) : (
          (demandesQ.data ?? []).map((demande) => (
            <article
              key={demande.vendeur_id}
              className="rounded-2xl border border-bordure bg-marine-50/40 p-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="text-sm font-extrabold text-marine-900">
                    {demande.username}
                    {demande.boutique ? " — " + demande.boutique : ""}
                  </p>
                  <p className="mt-0.5 text-xs text-texte-doux">
                    Pièce : {demande.id_type ?? "non renseignée"} ·{" "}
                    {demande.a_document ? "document fourni" : "sans document"}{" "}
                    ·{" "}
                    {demande.telephone_verifie
                      ? "téléphone vérifié"
                      : "téléphone non vérifié"}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    disabled={decisionQ.isPending}
                    onClick={() => decider(demande.vendeur_id, "valider_identite")}
                    className="rounded-lg bg-marine-700 px-3 py-2 text-xs font-extrabold text-white transition hover:bg-marine-800 disabled:opacity-60"
                  >
                    Valider l&apos;identité
                  </button>
                  <button
                    type="button"
                    disabled={decisionQ.isPending}
                    onClick={() => decider(demande.vendeur_id, "valider_boutique")}
                    className="rounded-lg bg-emerald-600 px-3 py-2 text-xs font-extrabold text-white transition hover:bg-emerald-700 disabled:opacity-60"
                  >
                    Valider la boutique
                  </button>
                  <button
                    type="button"
                    disabled={decisionQ.isPending}
                    onClick={() =>
                      setRejetId(
                        rejetId === demande.vendeur_id ? null : demande.vendeur_id,
                      )
                    }
                    className="rounded-lg border border-red-200 bg-white px-3 py-2 text-xs font-extrabold text-red-700 transition hover:bg-red-50 disabled:opacity-60"
                  >
                    {rejetId === demande.vendeur_id ? "Annuler" : "Rejeter…"}
                  </button>
                </div>
              </div>

              {rejetId === demande.vendeur_id ? (
                <div className="mt-3">
                  <label
                    htmlFor={"motif-" + demande.vendeur_id}
                    className="text-xs font-extrabold uppercase tracking-wide text-marine-900"
                  >
                    Motif du rejet (visible par le vendeur)
                  </label>
                  <textarea
                    id={"motif-" + demande.vendeur_id}
                    value={motif}
                    onChange={(e) => setMotif(e.target.value)}
                    rows={2}
                    className="mt-1.5 w-full rounded-xl border border-bordure px-3 py-2 text-sm text-marine-900 outline-none focus:border-red-300"
                    placeholder="Ex. : photo de pièce illisible…"
                  />
                  <button
                    type="button"
                    disabled={decisionQ.isPending || !motif.trim()}
                    onClick={() => decider(demande.vendeur_id, "rejeter")}
                    className="mt-2 rounded-lg bg-red-600 px-3 py-2 text-xs font-extrabold text-white transition hover:bg-red-700 disabled:opacity-60"
                  >
                    Confirmer le rejet
                  </button>
                </div>
              ) : null}
            </article>
          ))
        )}
      </div>
    </section>
  );
}

/** Suivi des boutiques : suspension (masque du catalogue public,
 * idempotent) et réactivation — le vendeur est notifié dans tous les cas. */
function SectionBoutiques() {
  const boutiquesQ = useBoutiquesAdmin();
  const statutQ = useStatutBoutique();
  const boutiques = boutiquesQ.data ?? [];

  return (
    <section className="mt-4 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-extrabold text-marine-900">
            Suivi des boutiques
          </h2>
          <p className="mt-1 text-xs leading-relaxed text-texte-doux">
            Suspendre masque la boutique et ses produits du catalogue public
            (les commandes passées restent intactes). Réactiver remet la
            boutique « vérifiée ». Le vendeur est notifié dans les deux sens.
          </p>
        </div>
        <span className="rounded-full bg-marine-50 px-3 py-1 text-xs font-bold text-marine-700">
          {boutiques.filter((b) => b.statut === "suspendue").length} suspendue(s)
          sur {boutiques.length}
        </span>
      </div>

      {boutiquesQ.isError ? (
        <div className="mt-4">
          <BanniereErreur message="Impossible de charger les boutiques (backend allumé ?)." />
        </div>
      ) : null}

      <div className="mt-4 space-y-3">
        {boutiquesQ.isPending ? (
          <div className="h-16 animate-pulse rounded-2xl bg-marine-50" aria-hidden="true" />
        ) : boutiques.length === 0 ? (
          <p className="rounded-2xl bg-marine-50/60 px-4 py-5 text-center text-xs leading-relaxed text-texte-doux">
            Aucune boutique pour l&apos;instant.
          </p>
        ) : (
          boutiques.map((boutique) => (
            <article
              key={boutique.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-bordure bg-marine-50/40 p-4"
            >
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <Link
                    href={"/boutiques/" + boutique.slug}
                    className="text-sm font-extrabold text-marine-900 underline-offset-2 hover:underline"
                  >
                    {boutique.nom}
                  </Link>
                  <span
                    className={
                      "rounded-full border px-2 py-0.5 text-[11px] font-bold " +
                      (CLASSES_STATUT_BOUTIQUE[boutique.statut] ??
                        "bg-marine-100 text-marine-700 border-marine-200")
                    }
                  >
                    {LIBELLE_STATUT_BOUTIQUE[boutique.statut] ?? boutique.statut}
                  </span>
                </div>
                <p className="mt-0.5 text-xs text-texte-doux">
                  {boutique.vendeur}
                  {boutique.telephone_verifie ? " · 📞 vérifié" : ""} ·{" "}
                  {boutique.produits_publies} produit(s) publié(s) · depuis{" "}
                  {formatDateFR(boutique.cree_le)}
                </p>
              </div>
              {boutique.statut === "suspendue" ? (
                <button
                  type="button"
                  disabled={statutQ.isPending}
                  onClick={() =>
                    statutQ.mutate({ id: boutique.id, action: "reactiver" })
                  }
                  className="rounded-lg bg-emerald-600 px-3 py-2 text-xs font-extrabold text-white transition hover:bg-emerald-700 disabled:opacity-60"
                >
                  Réactiver
                </button>
              ) : (
                <button
                  type="button"
                  disabled={statutQ.isPending}
                  onClick={() =>
                    statutQ.mutate({ id: boutique.id, action: "suspendre" })
                  }
                  className="rounded-lg border border-red-200 bg-white px-3 py-2 text-xs font-extrabold text-red-700 transition hover:bg-red-50 disabled:opacity-60"
                >
                  Suspendre
                </button>
              )}
            </article>
          ))
        )}
      </div>
    </section>
  );
}
