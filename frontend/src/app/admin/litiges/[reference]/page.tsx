"use client";

// Lot 15 — console de décision (CDC §9 : « collecte des preuves,
// échanges, décision motivée, délais et historique » + RG-10).
// L'admin lit le MÊME dossier que l'acheteur et le vendeur (transparence
// CDC §3 « Neutralité ») : description, preuves des deux côtés, journal
// horodaté. Deux actions, toutes refaites côté backend :
//   1. « Passer en examen » — idempotent (RG-06) ;
//   2. « Trancher » — issue fermée + décision MOTIVÉE (20 caractères
//      minimum côté serveur) ; l'effet financier (remboursement
//      acheteur ou reversement vendeur) est exécuté par le backend de
//      façon idempotente (RG-06), le front ne déduit rien.
// Le dossier vit via ['litige', ref] du lot 10 — polling 10 s : si le
// vendeur répond pendant l'examen, le dossier se met à jour en direct.

import Link from "next/link";
import { useParams } from "next/navigation";
import { Suspense, useState, type ReactNode } from "react";
import {
  BanniereErreur,
  BanniereSucces,
} from "@/components/auth/Champ";
import { useExamenLitige, useTrancherLitige } from "@/hooks/useAdmin";
import { useLitige } from "@/hooks/useLitige";
import { messageErreur } from "@/hooks/usePanier";
import { useProfil } from "@/hooks/useAuth";
import { formatFCFA, formatDateFR } from "@/lib/format";
import { urlMedia } from "@/lib/api";
import type { Litige, PieceLitige } from "@/lib/api";
import Image from "next/image";

/** Plafond de la décision motivée — reflète services.reglages()[« DECISION_MIN »]. */
const DECISION_MIN = 20;

const CLASSES_LITIGE: Record<string, string> = {
  ouvert: "bg-red-50 text-red-700 border-red-100",
  preuves_attendues: "bg-amber-50 text-amber-700 border-amber-200",
  en_examen: "bg-marine-100 text-marine-800 border-marine-200",
  decision_prise: "bg-marine-100 text-marine-800 border-marine-200",
  retour_en_cours: "bg-amber-50 text-amber-700 border-amber-200",
  rembourse: "bg-marine-900 text-white border-marine-900",
  clos: "bg-marine-50 text-marine-600 border-marine-100",
};

const ETIQUETTES_EVENEMENT: Record<string, string> = {
  ouverture: "Litige ouvert par l'acheteur",
  piece_ajoutee: "Preuve déposée",
  reponse_vendeur: "Réponse du vendeur",
  passage_examen: "Passage en examen (support)",
  decision: "Décision motivée du support",
  retour_en_cours: "Retour du colis en cours",
  remboursement_confirme: "Remboursement confirmé",
  clos: "Litige clos",
};

const ISSUES: {
  valeur: "remboursement_acheteur" | "reversement_vendeur";
  titre: string;
  detail: string;
}[] = [
  {
    valeur: "remboursement_acheteur",
    titre: "Remboursement de l'acheteur",
    detail:
      "Réclamation fondée : retour du colis au vendeur, remboursement demandé au prestataire (RG-06), litige « retour en cours ».",
  },
  {
    valeur: "reversement_vendeur",
    titre: "Reversement au vendeur",
    detail:
      "Réclamation non fondée : la commande quitte « en litige », le reversement est exécuté et le dossier passe « clos ».",
  },
];

function dateHeure(iso: string): string {
  try {
    return new Date(iso).toLocaleString("fr-FR", {
      day: "numeric",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

/** Le délai de réponse du vendeur est-il dépassé (CDC §17 : délais
 * affichés) ? Date.now() vit dans un helper module — même pattern que
 * tempsRelatif du lot 13 ; l'horloge n'est jamais un état du composant. */
function delaiDepasse(iso: string): boolean {
  const expire = new Date(iso).getTime();
  if (!Number.isFinite(expire) || expire <= 0) return false;
  return Date.now() > expire;
}

// Next 16 (cacheComponents) : useParams exige une frontière Suspense pour
// le prerender — le contenu réel est dans ConsoleDecision (convention
// des pages /produit/[id] et /commandes/[reference]).
export default function PageLitigeAdmin() {
  return (
    <Suspense
      fallback={
        <div
          className="mx-auto w-full max-w-4xl px-4 py-8"
          aria-hidden="true"
        >
          <div className="h-40 animate-pulse rounded-3xl bg-marine-50" />
          <div className="mt-4 h-24 animate-pulse rounded-2xl bg-marine-50" />
        </div>
      }
    >
      <ConsoleDecision />
    </Suspense>
  );
}

function ConsoleDecision() {
  const parametres = useParams<{ reference: string }>();
  const reference = parametres?.reference ?? "";
  const profilQ = useProfil();
  const utilisateur = profilQ.data ?? null;
  const estAdmin = utilisateur?.role === "admin";

  const litigeQ = useLitige(reference, profilQ.isSuccess && estAdmin);
  const litige = litigeQ.data ?? null;

  const examen = useExamenLitige();
  const trancher = useTrancherLitige();
  const [issueChoisie, setIssueChoisie] = useState<string>("");
  const [decision, setDecision] = useState("");
  const [succes, setSucces] = useState("");

  if (!reference || profilQ.isPending) {
    return (
      <div className="mx-auto w-full max-w-4xl px-4 py-8">
        <div className="h-40 animate-pulse rounded-3xl bg-marine-50" aria-hidden="true" />
      </div>
    );
  }

  if (!utilisateur) {
    return (
      <CarteAcces titre="Connecte-toi avec un compte administrateur">
        La lecture et la décision des litiges sont réservées à l&apos;équipe
        Hoolaare (RG-10) — preuves, journal et décision motivée.
      </CarteAcces>
    );
  }

  if (!estAdmin) {
    return (
      <CarteAcces titre={"Ton compte est un compte " + utilisateur.role}>
        La supervision des litiges exige le rôle « admin » (RG-10) : les
        actions sensibles nécessitent un rôle autorisé et une trace
        d&apos;audit.
      </CarteAcces>
    );
  }

  if (litigeQ.isError || litige === null) {
    return (
      <CarteAcces titre="Aucun litige sur cette commande">
        Cette commande n&apos;a pas de dossier de litige — vérifie la
        référence utilisée (c&apos;est la référence de COMMANDE qui ouvre
        le dossier).
      </CarteAcces>
    );
  }

  const actif =
    litige.statut !== "clos" && litige.statut !== "rembourse";
  const trancheOuRetour =
    litige.statut === "decision_prise" || litige.statut === "retour_en_cours";
  const peutExaminer =
    litige.statut === "ouvert" || litige.statut === "preuves_attendues";
  const peutTrancher = ["ouvert", "preuves_attendues", "en_examen"].includes(
    litige.statut
  );

  const depasse =
    peutExaminer && litige.delai_reponse_expire_le
      ? delaiDepasse(litige.delai_reponse_expire_le)
      : false;

  const piecesAcheteur = litige.pieces.filter(
    (p) => p.depot_role === "acheteur"
  );
  const piecesVendeur = litige.pieces.filter(
    (p) => p.depot_role === "vendeur"
  );

  return (
    <div className="mx-auto w-full max-w-4xl px-4 py-8">
      <Link
        href="/admin"
        className="text-xs font-extrabold text-sarcelle-600 transition hover:text-sarcelle-700"
      >
        ← Retour au tableau de bord
      </Link>

      {/* En-tête du dossier */}
      <div className="mt-3 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5 sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="text-xs font-extrabold uppercase tracking-widest text-texte-doux">
              Dossier {litige.reference}
            </p>
            <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-marine-900">
              Commande {litige.commande_reference}
            </h1>
            <p className="mt-1 text-sm text-texte-doux">
              {litige.acheteur ?? "?"} contre {litige.vendeur ?? "?"} ·{" "}
              <span className="font-bold text-marine-800">
                {formatFCFA(litige.commande_total)}
              </span>{" "}
              · ouvert le {formatDateFR(litige.created_at)}
            </p>
          </div>
          <span
            className={
              "rounded-full border px-3 py-1 text-xs font-bold " +
              (CLASSES_LITIGE[litige.statut] ??
                "bg-marine-50 text-marine-700 border-marine-100")
            }
          >
            {litige.statut_affiche}
          </span>
        </div>

        {/* Motif + description (texte stocké déjà nettoyé côté backend) */}
        <div className="mt-5 rounded-2xl bg-marine-50/60 p-4">
          <p className="text-xs font-extrabold uppercase tracking-wide text-marine-700">
            Motif : {litige.motif_affiche}
          </p>
          <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-texte">
            {litige.description}
          </p>
        </div>

        {/* Délai de réponse du vendeur (CDC §17 : délais affichés) */}
        <p className="mt-3 text-xs font-semibold text-marine-700">
          Réponse vendeur attendue avant le{" "}
          {dateHeure(litige.delai_reponse_expire_le)} (
          {litige.delai_reponse_heures} h).
        </p>
        {depasse ? (
          <p
            role="alert"
            className="mt-2 rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-xs font-bold text-red-700"
          >
            Délai dépassé sans réponse : passe le dossier en examen puis
            tranche sur les preuves disponibles — la neutralité protège les
            deux parties.
          </p>
        ) : null}
      </div>

      {/* Erreurs de mutation */}
      {examen.isError ? (
        <div className="mt-4">
          <BanniereErreur message={messageErreur(examen.error)} />
        </div>
      ) : null}
      {trancher.isError ? (
        <div className="mt-4">
          <BanniereErreur message={messageErreur(trancher.error)} />
        </div>
      ) : null}
      {succes ? (
        <div className="mt-4">
          <BanniereSucces message={succes} />
        </div>
      ) : null}

      {/* Preuves des deux parties — transparence CDC §3 */}
      <section className="mt-6 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5">
        <h2 className="text-base font-extrabold text-marine-900">
          Preuves ({litige.pieces.length})
        </h2>
        <p className="mt-1 text-xs text-texte-doux">
          Fichiers validés en profondeur par le backend (extension, taille,
          signature binaire) — un renommé ne passe pas.
        </p>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <GroupePieces titre="Côté acheteur" pieces={piecesAcheteur} />
          <GroupePieces titre="Côté vendeur" pieces={piecesVendeur} />
        </div>
      </section>

      {/* Journal horodaté (RG-06 : traçabilité) */}
      <section className="mt-6 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5">
        <h2 className="text-base font-extrabold text-marine-900">
          Journal du dossier
        </h2>
        <ol className="mt-4 space-y-3">
          {litige.evenements.map((evenement, index) => (
            <li key={index} className="flex gap-3">
              <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-sarcelle-500" />
              <div className="min-w-0">
                <p className="text-sm font-semibold text-marine-900">
                  {ETIQUETTES_EVENEMENT[evenement.type] ?? evenement.type}
                </p>
                <p className="text-xs text-texte-doux">
                  {dateHeure(evenement.created_at)}
                  {evenement.acteur ? " · par " + evenement.acteur : ""}
                </p>
              </div>
            </li>
          ))}
        </ol>
      </section>

      {/* Décision enregistrée */}
      {litige.issue ? (
        <section className="mt-6 rounded-3xl border border-sarcelle-200 bg-sarcelle-50/50 p-6">
          <h2 className="text-base font-extrabold text-marine-900">
            Décision enregistrée : {litige.issue_affiche}
          </h2>
          <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-texte">
            {litige.decision}
          </p>
          <p className="mt-2 text-xs font-semibold text-marine-700">
            Tranchée le {dateHeure(litige.tranche_le ?? litige.created_at)}.
          </p>
          {litige.remboursement ? (
            <div className="mt-3 rounded-2xl border border-bordure bg-white px-4 py-3">
              <p className="text-xs font-bold uppercase tracking-wide text-texte-doux">
                Remboursement {litige.remboursement.reference} ·{" "}
                {litige.remboursement.statut_affiche}
              </p>
              <p className="mt-1 text-lg font-extrabold text-marine-900">
                {formatFCFA(litige.remboursement.montant)} ·{" "}
                {litige.remboursement.prestataire}
              </p>
            </div>
          ) : null}
        </section>
      ) : null}

      {/* Actions admin */}
      {actif ? (
        <section className="mt-6 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5">
          <h2 className="text-base font-extrabold text-marine-900">
            Actions du support
          </h2>

          {peutExaminer ? (
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <button
                onClick={() => {
                  setSucces("");
                  examen.mutate(
                    { reference },
                    {
                      onSuccess: (dossier: Litige) =>
                        setSucces(
                          "Dossier passé en examen (" +
                            dossier.statut_affiche +
                            ")."
                        ),
                    }
                  );
                }}
                disabled={examen.isPending}
                className="rounded-xl bg-marine-700 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-marine-900/20 transition hover:bg-marine-800 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {examen.isPending
                  ? "Traitement…"
                  : "Passer en examen (idempotent)"}
              </button>
              <span className="text-xs leading-relaxed text-texte-doux">
                Signale que le support prend la main — idempotent (RG-06),
                re-cliquer est sans effet.
              </span>
            </div>
          ) : null}

          {trancheOuRetour ? (
            <p className="mt-4 rounded-2xl bg-marine-50/70 px-4 py-3 text-xs leading-relaxed text-texte-doux">
              Une décision différente existe déjà sur ce dossier — le
              backend refuse de re-trancher autrement (RG-06).{" "}
              {litige.statut === "retour_en_cours"
                ? "Le retour du colis est en cours : le vendeur confirmera la réception pour clore et déclencher le remboursement."
                : "Le reversement au vendeur est en cours d'exécution."}
            </p>
          ) : null}

          {peutTrancher ? (
            <div className="mt-5">
              <p className="text-sm font-extrabold text-marine-900">
                Trancher le litige
              </p>
              <p className="mt-1 text-xs leading-relaxed text-texte-doux">
                Choisis l&apos;issue et rédige une décision MOTIVÉE (au
                moins {DECISION_MIN} caractères) : elle est opposable aux
                deux parties et tracée dans le journal (CDC §9).
              </p>
              <div className="mt-4 grid gap-3 sm:grid-cols-2">
                {ISSUES.map((issue) => {
                  const choisi = issueChoisie === issue.valeur;
                  return (
                    <label
                      key={issue.valeur}
                      className={
                        "cursor-pointer rounded-2xl border-2 p-4 transition " +
                        (choisi
                          ? "border-sarcelle-600 bg-sarcelle-50/60"
                          : "border-bordure bg-white hover:border-sarcelle-300")
                      }
                    >
                      <input
                        type="radio"
                        name="issue"
                        value={issue.valeur}
                        checked={choisi}
                        onChange={() => setIssueChoisie(issue.valeur)}
                        className="sr-only"
                      />
                      <p className="text-sm font-extrabold text-marine-900">
                        {issue.titre}
                      </p>
                      <p className="mt-1 text-xs leading-relaxed text-texte-doux">
                        {issue.detail}
                      </p>
                    </label>
                  );
                })}
              </div>
              <label className="mt-4 block">
                <span className="text-xs font-extrabold uppercase tracking-wide text-marine-700">
                  Décision motivée
                </span>
                <textarea
                  value={decision}
                  onChange={(e) => setDecision(e.target.value)}
                  rows={5}
                  placeholder="Ex. : la preuve de préparation et le scellement contredisent la réclamation — litige non fondé, fonds reversés au vendeur conformément aux conditions publiées."
                  className="mt-1 w-full rounded-2xl border border-bordure bg-white p-3 text-sm leading-relaxed text-texte transition focus:border-sarcelle-600 focus:outline-none focus:ring-2 focus:ring-sarcelle-600/25"
                />
              </label>
              <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
                <span
                  className={
                    "text-xs font-bold " +
                    (decision.trim().length >= DECISION_MIN
                      ? "text-sarcelle-700"
                      : "text-texte-doux")
                  }
                >
                  {decision.trim().length} / {DECISION_MIN} caractères
                </span>
                <button
                  onClick={() => {
                    setSucces("");
                    trancher.mutate(
                      {
                        reference,
                        issue: issueChoisie,
                        decision: decision.trim(),
                      },
                      {
                        onSuccess: (dossier: Litige) => {
                          setSucces(
                            "Décision enregistrée : " +
                              (dossier.issue_affiche ?? "") +
                              ". Effet financier exécuté côté backend (RG-06)."
                          );
                          setDecision("");
                          setIssueChoisie("");
                        },
                      }
                    );
                  }}
                  disabled={
                    trancher.isPending ||
                    issueChoisie === "" ||
                    decision.trim().length < DECISION_MIN
                  }
                  className="rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/30 transition hover:bg-sarcelle-700 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {trancher.isPending
                    ? "Traitement…"
                    : "Trancher le litige"}
                </button>
              </div>
              <p className="mt-2 text-[11px] leading-relaxed text-texte-doux">
                RG-06 : la décision et son effet financier sont idempotents
                et journalisés — re-trancher avec la même issue après
                réussite est un no-op propre.
              </p>
            </div>
          ) : null}
        </section>
      ) : (
        <p className="mt-6 rounded-2xl bg-marine-50/60 px-4 py-5 text-center text-xs leading-relaxed text-texte-doux">
          Dossier clos — l&apos;historique complet reste consultable pour
          l&apos;audit et la fiabilité du vendeur.
        </p>
      )}
    </div>
  );
}

function CarteAcces({
  titre,
  children,
}: {
  titre: string;
  children: ReactNode;
}) {
  return (
    <div className="mx-auto w-full max-w-3xl px-4 py-10">
      <div className="rounded-3xl border border-bordure bg-white p-10 text-center shadow-xl shadow-marine-900/5">
        <h2 className="text-lg font-extrabold text-marine-900">{titre}</h2>
        <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-texte-doux">
          {children}
        </p>
        <div className="mt-6">
          <Link
            href="/admin"
            className="rounded-xl border border-bordure bg-white px-5 py-2.5 text-sm font-bold text-marine-700 transition hover:bg-marine-50"
          >
            Retour au tableau de bord
          </Link>
        </div>
      </div>
    </div>
  );
}

function GroupePieces({
  titre,
  pieces,
}: {
  titre: string;
  pieces: PieceLitige[];
}) {
  return (
    <div className="rounded-2xl border border-bordure p-4">
      <p className="text-xs font-extrabold uppercase tracking-wide text-marine-700">
        {titre} ({pieces.length})
      </p>
      {pieces.length === 0 ? (
        <p className="mt-2 text-xs text-texte-doux">
          Aucune preuve déposée de ce côté.
        </p>
      ) : (
        <ul className="mt-3 space-y-3">
          {pieces.map((piece) => {
            const url = urlMedia(piece.fichier);
            return (
              <li key={piece.id} className="space-y-1.5">
                {piece.media_type === "image" && url ? (
                  <Image
                    src={url}
                    alt={"Preuve : " + (piece.legende || piece.nom_original)}
                    className="max-h-48 w-full rounded-xl border border-bordure object-contain"
                    width={1200}
                    height={900}
                  />
                ) : piece.media_type === "video" && url ? (
                  <video
                    src={url}
                    controls
                    className="max-h-48 w-full rounded-xl border border-bordure"
                  />
                ) : null}
                <p className="text-[11px] text-texte-doux">
                  {piece.legende || piece.nom_original} ·{" "}
                  {piece.depot_par ?? "?"} · {dateHeure(piece.created_at)}
                </p>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
