"use client";

// Lot 9 — suivi de commande et livraison protégée (CDC §8, RG-07/08).
// La commande et la livraison sont de l'état serveur (TanStack Query) :
// polling 8 s tant que le colis voyage — les statuts affichés viennent
// toujours du backend. Le code de remise n'est PAS mis en cache : le
// backend ne le renvoie qu'UNE fois (comme un SMS), l'état d'interface
// le garde le temps de la session ; régénérer invalide l'ancien code.
// Le vendeur ne peut jamais marquer « livré » sans ce code (RG-07) —
// l'acheteur garde le contrôle de la remise, puis de l'inspection.

import Link from "next/link";
import { useParams } from "next/navigation";
import { Fragment, Suspense, useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { BanniereErreur, BanniereSucces } from "@/components/auth/Champ";
import { useProfil } from "@/hooks/useAuth";
import { useCommandeParReference } from "@/hooks/usePaiement";
import { messageErreur } from "@/hooks/usePanier";
import {
  useConfirmerInspection,
  useLivraison,
  useRegenererCodeRemise,
} from "@/hooks/useLivraison";
import {
  useAjouterPieceLitige,
  useConfirmerRetourRecu,
  useLitige,
  useOuvrirLitige,
  useRepondreLitige,
} from "@/hooks/useLitige";
import { urlMedia, telechargerFacture } from "@/lib/api";
import type { Litige, PieceLitige } from "@/types";
import { MOTIFS_LITIGE } from "@/types";
import { formatDateFR, formatFCFA } from "@/lib/format";
import Image from "next/image";

const CLASSES_STATUT: Record<string, string> = {
  en_attente_paiement: "bg-marine-50 text-marine-700 border-marine-100",
  payee: "bg-sarcelle-50 text-sarcelle-700 border-sarcelle-100",
  expediee: "bg-marine-100 text-marine-800 border-marine-200",
  livree: "bg-marine-100 text-marine-800 border-marine-200",
  terminee: "bg-marine-900 text-white border-marine-900",
  en_litige: "bg-red-50 text-red-700 border-red-100",
  retournee: "bg-amber-50 text-amber-700 border-amber-200",
  annulee: "bg-marine-50 text-marine-500 border-marine-100",
};

const CLASSES_LITIGE: Record<string, string> = {
  ouvert: "bg-red-50 text-red-700 border-red-100",
  preuves_attendues: "bg-amber-50 text-amber-700 border-amber-200",
  en_examen: "bg-marine-100 text-marine-800 border-marine-200",
  decision_prise: "bg-marine-100 text-marine-800 border-marine-200",
  retour_en_cours: "bg-amber-50 text-amber-700 border-amber-200",
  rembourse: "bg-marine-900 text-white border-marine-900",
  clos: "bg-marine-50 text-marine-600 border-marine-100",
};

const ETIQUETTES_LITIGE: Record<string, string> = {
  ouverture: "Litige ouvert par l'acheteur",
  piece_ajoutee: "Preuve déposée",
  reponse_vendeur: "Réponse du vendeur",
  passage_examen: "Passage en examen (support)",
  decision: "Décision motivée du support",
  retour_en_cours: "Retour du colis en cours",
  remboursement_confirme: "Remboursement confirmé",
  clos: "Litige clos",
};

const ETIQUETTES_ETAPES: Record<string, string> = {
  creation: "Expédition créée",
  prise_en_charge: "Colis pris en charge par le vendeur",
  en_transit: "En transit",
  arrivee: "Arrivé au point de remise",
  presentee: "Présenté à l'acheteur",
  livree: "Livrée — code de remise vérifié",
  refusee: "Refusée",
  echec: "Échec de livraison",
  retour_expediteur: "Retour à l'expéditeur",
  otp_emis: "Code de remise émis",
  otp_echec: "Code erroné tenté",
  otp_verrouille: "Vérifications bloquées (trop de codes erronés)",
  otp_verifie: "Code de remise vérifié",
  inspection_confirmee: "Conformité confirmée par l'acheteur",
  fenetre_expiree: "Fenêtre d'inspection expirée",
  reversement_demande: "Reversement demandé au prestataire",
  reversement_bloque: "Reversement bloqué (litige)",
  reversement_confirme: "Reversement confirmé",
};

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

function resteHumain(secondes: number): string {
  if (secondes <= 0) return "fenêtre expirée";
  const heures = Math.floor(secondes / 3600);
  const minutes = Math.floor((secondes % 3600) / 60);
  if (heures >= 24) {
    const jours = Math.floor(heures / 24);
    return `${jours} j ${heures % 24} h`;
  }
  if (heures > 0) return `${heures} h ${String(minutes).padStart(2, "0")} min`;
  return `${minutes} min`;
}

// Next 16 (cacheComponents) : useParams exige une frontière Suspense
// pour le prerender — le contenu réel est dans ContenuSuivi.
export default function PageSuiviCommande() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto w-full max-w-4xl px-4 py-10" aria-hidden="true">
          <div className="h-96 animate-pulse rounded-3xl bg-marine-50" />
        </div>
      }
    >
      <ContenuSuivi />
    </Suspense>
  );
}

function ContenuSuivi() {
  const parametres = useParams<{ reference: string }>();
  const reference = decodeURIComponent(parametres?.reference ?? "");
  const profilQ = useProfil();
  const commandeQ = useCommandeParReference(reference);
  const livraisonQ = useLivraison(reference, commandeQ.data !== undefined);
  const litigeQ = useLitige(reference, commandeQ.data !== undefined);
  const [codeAffiche, setCodeAffiche] = useState<string | null>(null);
  const [erreurCode, setErreurCode] = useState<string | null>(null);
  const [banniere, setBanniere] = useState<string | null>(null);
  const [minuteur, setMinuteur] = useState(0);
  // Lot 10 — formulaire d'ouverture du litige (acheteur, dans les délais).
  const [montrerLitige, setMontrerLitige] = useState(false);
  // Niveau 2.6 — facture PDF : état de téléchargement + erreur lisible.
  const [factureEnCours, setFactureEnCours] = useState(false);
  const [erreurFacture, setErreurFacture] = useState<string | null>(null);

  // Décompte local de la fenêtre d'inspection (affichage) : le backend
  // reste la source de vérité (fenetre_restante_secondes), ici on ne
  // fait qu'actualiser l'affichage entre deux re-fetch.
  useEffect(() => {
    const intervalle = setInterval(() => setMinuteur((m) => m + 1), 30_000);
    return () => clearInterval(intervalle);
  }, []);

  const commande = commandeQ.data ?? null;
  const livraison = livraisonQ.data ?? null;
  const litige = litigeQ.data ?? null;
  const connecte = profilQ.data !== null;
  // Lot 10 — le vendeur de la livraison peut répondre et déposer ses
  // preuves depuis la même page que l'acheteur (transparence CDC §3).
  const estVendeurCommande =
    livraison !== null && livraison.vendeur === profilQ.data?.username;

  // Niveau 2.6 — télécharge la facture ; apiFetch ajoute le JWT et
  // repart automatiquement sur un refresh si l'access token a expiré.
  async function telechargerLaFacture() {
    if (!commande || factureEnCours) return;
    setFactureEnCours(true);
    setErreurFacture(null);
    try {
      await telechargerFacture(commande.reference);
    } catch (erreur) {
      setErreurFacture(messageErreur(erreur));
    } finally {
      setFactureEnCours(false);
    }
  }
 

  if (commandeQ.isPending || profilQ.isPending) {
    return (
      <div className="mx-auto w-full max-w-4xl px-4 py-10" aria-hidden="true">
        <div className="h-96 animate-pulse rounded-3xl bg-marine-50" />
      </div>
    );
  }

  if (!connecte) {
    return (
      <div className="mx-auto w-full max-w-4xl px-4 py-16 sm:px-6">
        <div className="rounded-3xl border border-bordure bg-white p-10 text-center shadow-xl shadow-marine-900/5">
          <h1 className="text-lg font-extrabold text-marine-900">
            Connecte-toi pour suivre ta commande
          </h1>
          <Link
            href="/connexion"
            className="mt-6 inline-block rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
          >
            Se connecter
          </Link>
        </div>
      </div>
    );
  }

  if (commandeQ.isError || !commande) {
    return (
      <div className="mx-auto w-full max-w-4xl px-4 py-16 sm:px-6">
        <h1 className="text-2xl font-extrabold text-marine-900">
          Commande introuvable
        </h1>
        <p className="mt-2 text-sm text-texte-doux">
          Cette référence n&apos;existe pas ou appartient à un autre compte.
        </p>
        <Link
          href="/commandes"
          className="mt-6 inline-block rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
        >
          Mes commandes
        </Link>
      </div>
    );
  }

  const classesStatut =
    CLASSES_STATUT[commande.statut] ??
    "bg-marine-50 text-marine-700 border-marine-100";
  const colisEnCours =
    livraison !== null &&
    ["prise_en_charge", "en_transit", "arrivee", "presentee"].includes(
      livraison.statut,
    );
  const colisLivre = livraison?.statut === "livree";
  const fenetreRestante =
    livraison?.fenetre_restante_secondes != null && colisLivre
      ? Math.max(0, livraison.fenetre_restante_secondes - minuteur * 30)
      : null;

  return (
    <div className="mx-auto w-full max-w-4xl px-4 py-8 sm:px-6">
      <Link
        href="/commandes"
        className="text-xs font-bold text-sarcelle-600 hover:text-sarcelle-700"
      >
        ← Mes commandes
      </Link>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-extrabold tracking-tight text-marine-900 sm:text-3xl">
          {commande.reference}
        </h1>
        <span
          className={
            "rounded-full border px-3 py-1 text-xs font-bold " + classesStatut
          }
        >
          {commande.statut_affiche}
        </span>
      </div>
      <p className="mt-1 text-sm text-texte-doux">
        Passée le {formatDateFR(commande.created_at)} · {commande.lignes.length}{" "}
        article
        {commande.lignes.length > 1 ? "s" : ""} ·{" "}
        <span className="font-extrabold text-marine-800">
          {formatFCFA(commande.total)}
        </span>
      </p>

      {/* Niveau 2.6 — facture PDF dès que la commande est payée (le
          séquestre est confirmé) ; invisible pour un panier en attente
          ou une commande annulée, comme côté backend. */}
      {commande.statut !== "en_attente_paiement" &&
      commande.statut !== "annulee" ? (
        <div className="mt-4">
          <button
            onClick={telechargerLaFacture}
            disabled={factureEnCours}
            className="rounded-lg border border-marine-100 bg-marine-50 px-4 py-2 text-xs font-extrabold text-marine-700 transition hover:bg-marine-100 disabled:opacity-60"
          >
            {factureEnCours
              ? "Préparation du PDF…"
              : "Télécharger la facture (PDF)"}
          </button>
          {erreurFacture ? (
            <div className="mt-3">
              <BanniereErreur message={erreurFacture} />
            </div>
          ) : null}
        </div>
      ) : null}

      {/* Bande paiement si la commande n'est pas encore payée */}
      {commande.statut === "en_attente_paiement" ? (
        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-marine-100 bg-marine-50 px-5 py-4">
          <p className="text-sm font-semibold text-marine-800">
            Il reste à payer{" "}
            <span className="font-extrabold">{formatFCFA(commande.total)}</span>{" "}
            pour lancer la livraison.
          </p>
          <Link
            href={"/paiement/" + encodeURIComponent(commande.reference)}
            className="rounded-lg bg-marine-700 px-4 py-2 text-xs font-extrabold text-white shadow-md shadow-marine-900/20 transition hover:bg-marine-800"
          >
            Payer protégé
          </Link>
        </div>
      ) : null}

      {/* Lignes de la commande : instantanés RG-01 */}
      <section className="mt-6 overflow-hidden rounded-3xl border border-bordure bg-white shadow-lg shadow-marine-900/5">
        <div className="border-b border-bordure bg-marine-50/60 px-5 py-3">
          <h2 className="text-sm font-extrabold text-marine-900">
            Contenu de la commande
          </h2>
        </div>
        <ul className="divide-y divide-bordure">
          {commande.lignes.map((ligne) => (
            <li
              key={ligne.id}
              className="flex items-start justify-between gap-4 px-5 py-3"
            >
              <div className="min-w-0">
                <p className="truncate text-sm font-bold text-marine-900">
                  {ligne.titre}
                </p>
                <p className="mt-0.5 text-xs text-texte-doux">
                  {ligne.quantite} × {formatFCFA(ligne.prix_unitaire)}
                </p>
              </div>
              <span className="shrink-0 text-sm font-extrabold text-marine-800">
                {formatFCFA(ligne.sous_total)}
              </span>
            </li>
          ))}
        </ul>
        <div className="border-t border-bordure px-5 py-3">
          <p className="text-xs leading-relaxed text-texte-doux">
            <span className="font-bold text-marine-800">Livraison :</span>{" "}
            {commande.adresse} · {commande.telephone}
            {commande.note ? " · Note : " + commande.note : ""}
          </p>
        </div>
      </section>

      {/* Livraison protégée */}
      <section className="mt-6 overflow-hidden rounded-3xl border border-bordure bg-white shadow-lg shadow-marine-900/5">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-bordure bg-marine-50/60 px-5 py-3">
          <h2 className="text-sm font-extrabold text-marine-900">
            Livraison protégée
          </h2>
          {livraison ? (
            <span className="text-xs font-bold text-marine-600">
              {livraison.reference} · {livraison.statut_affiche}
            </span>
          ) : null}
        </div>

        {/* Lot 9b — progression Payé → Préparé → Expédié → Livré (maquettes) */}
        {commande.statut !== "en_attente_paiement" &&
        commande.statut !== "annulee" ? (
          <EtapesSuivi
            commandeStatut={commande.statut}
            livraisonStatut={livraison?.statut ?? null}
            fenetreHeures={livraison?.fenetre_heures ?? 48}
          />
        ) : null}

        {livraisonQ.isError ? (
          <div className="p-5">
            <BanniereErreur message={messageErreur(livraisonQ.error)} />
          </div>
        ) : null}

        {!livraison ? (
          <div className="px-5 py-8 text-center">
            <p className="text-sm font-bold text-marine-800">
              En attente d&apos;expédition
            </p>
            <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-texte-doux">
              Ton paiement est confirmé et tes fonds sont protégés. Le vendeur
              prépare ton colis — dès son expédition, tu pourras afficher ici
              ton code de remise à 6 chiffres.
            </p>
          </div>
        ) : (
          <div className="px-5 py-5">
            <p className="text-xs text-texte-doux">
              Portée par{" "}
              <span className="font-bold text-marine-800">
                {livraison.vendeur}
              </span>{" "}
              ·{" "}
              {livraison.mode === "vendeur_direct"
                ? "livraison directe par le vendeur"
                : livraison.mode}
            </p>

            {/* Chronologie des événements (CDC §8 : date, acteur, preuve) */}
            <ol className="mt-4 space-y-2">
              {[...livraison.evenements].reverse().map((evenement) => (
                <li
                  key={evenement.created_at + evenement.type}
                  className="flex items-start gap-3"
                >
                  <span
                    className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-sarcelle-500"
                    aria-hidden="true"
                  />
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-marine-800">
                      {ETIQUETTES_ETAPES[evenement.type] ??
                        evenement.type_affiche}
                    </p>
                    <p className="text-xs text-texte-doux">
                      {dateHeure(evenement.created_at)}
                      {evenement.acteur ? " · par " + evenement.acteur : ""}
                    </p>
                  </div>
                </li>
              ))}
            </ol>

            {/* Code de remise — zone ACHETEUR */}
            {colisEnCours ? (
              <div className="mt-5 rounded-2xl border border-sarcelle-100 bg-sarcelle-50/60 p-4">
                <p className="text-sm font-extrabold text-marine-900">
                  Ton code de remise
                </p>
                {codeAffiche ? (
                  <>
                    {/* Lot 9b — code en pastilles (maquettes) */}
                    <p className="mt-3 flex select-all flex-wrap items-center justify-center gap-x-2.5 font-mono text-4xl font-extrabold text-sarcelle-700 sm:text-5xl">
                      {codeAffiche.split("").map((chiffre, index) => (
                        <Fragment key={index}>
                          {index > 0 ? (
                            <span className="text-sarcelle-300">·</span>
                          ) : null}
                          <span>{chiffre}</span>
                        </Fragment>
                      ))}
                    </p>
                    <p className="mt-2 text-xs leading-relaxed text-texte-doux">
                      Donne ce code au vendeur SEULEMENT quand tu as le colis en
                      main : il vaut ta signature. Il est affiché une seule fois
                      — régénère-le si tu le perds, l&apos;ancien code sera
                      annulé.
                    </p>
                    <button
                      type="button"
                      onClick={() => setCodeAffiche(null)}
                      className="mt-3 text-xs font-bold text-marine-600 underline underline-offset-2 hover:text-marine-800"
                    >
                      Masquer
                    </button>
                  </>
                ) : (
                  <div className="mt-2">
                    <BoutonCodeRemise
                      reference={reference}
                      onCode={(code) => {
                        setCodeAffiche(code);
                        setErreurCode(null);
                      }}
                      onErreur={(message) => setErreurCode(message)}
                    />
                    {erreurCode ? (
                      <p className="mt-2 text-xs font-semibold text-red-700">
                        {erreurCode}
                      </p>
                    ) : null}
                    <p className="mt-2 text-xs leading-relaxed text-texte-doux">
                      La remise exige ton code : sans lui, le vendeur ne peut
                      pas marquer le colis « livré » — c&apos;est ta preuve de
                      réception (RG-07).
                    </p>
                  </div>
                )}
              </div>
            ) : null}

            {livraison.otp_statut === "verifie" ? (
              <div className="mt-5">
                <BanniereSucces message="Colis remis — ton code de remise a été vérifié. Vérifie ton produit pendant la fenêtre d'inspection." />
              </div>
            ) : null}

            {/* Fenêtre d'inspection (CDC §5.1) */}
            {colisLivre ? (
              <div className="mt-5 rounded-2xl border border-bordure bg-white p-4">
                {livraison.inspection_confirmee_le ? (
                  <BanniereSucces message="Conformité confirmée — merci ! Le reversement au vendeur a été demandé au prestataire." />
                ) : fenetreRestante !== null && fenetreRestante > 0 ? (
                  <>
                    <p className="text-sm font-extrabold text-marine-900">
                      Fenêtre d&apos;inspection ouverte — il reste{" "}
                      <span className="text-sarcelle-700">
                        {resteHumain(fenetreRestante)}
                      </span>
                    </p>
                    <p className="mt-1 text-xs leading-relaxed text-texte-doux">
                      Vérifie ton colis et ton produit. S&apos;il y a un
                      problème, ouvre un litige avant la fin de la fenêtre — tes
                      fonds restent protégés. Passé le délai sans contestation,
                      le reversement au vendeur est exécuté.
                    </p>
                    <BoutonInspection
                      reference={reference}
                      succes={(message) => {
                        setBanniere(message);
                        setCodeAffiche(null);
                      }}
                      erreur={(message) => setErreurCode(message)}
                    />
                    {banniere ? (
                      <div className="mt-3">
                        <BanniereSucces message={banniere} />
                      </div>
                    ) : null}
                    {erreurCode ? (
                      <p className="mt-2 text-xs font-semibold text-red-700">
                        {erreurCode}
                      </p>
                    ) : null}
                  </>
                ) : (
                  <p className="text-sm font-semibold text-marine-800">
                    Fenêtre d&apos;inspection terminée — le reversement suit son
                    cours (hors litige).
                  </p>
                )}
              </div>
            ) : null}

            {/* Reversement (RG-04/05) */}
            {livraison.statut_reversement !== "aucun" ? (
              <div className="mt-4 rounded-2xl border border-bordure bg-marine-50/60 px-4 py-3">
                <p className="text-xs font-bold text-marine-800">
                  Reversement des fonds :{" "}
                  <span className="font-extrabold text-sarcelle-700">
                    {livraison.statut_reversement_affiche}
                  </span>
                  {livraison.reversement
                    ? " · " + livraison.reversement.reference
                    : ""}
                </p>
              </div>
            ) : null}

            {/* Litige (lot 10, CDC §5.3/§9 : ouvert DANS LES DÉLAIS →
            reversement bloqué — RG-05 ; décision motivée → remboursement
            ou reversement, idempotent — RG-06). */}
            {litige ? (
              <BandeLitige litige={litige} estVendeur={estVendeurCommande} />
            ) : !estVendeurCommande &&
              (commande.statut === "expediee" ||
                commande.statut === "livree") ? (
              <div className="mt-4">
                {montrerLitige ? (
                  <FormulaireOuvrirLitige
                    reference={reference}
                    succes={() => setMontrerLitige(false)}
                    annuler={() => setMontrerLitige(false)}
                  />
                ) : (
                  <p className="text-xs leading-relaxed text-texte-doux">
                    Un problème avec ce colis ?{" "}
                    <button
                      type="button"
                      onClick={() => setMontrerLitige(true)}
                      className="font-bold text-red-700 underline underline-offset-2 hover:text-red-800"
                    >
                      Signaler un litige
                    </button>{" "}
                    — tant que le dossier est ouvert, tes fonds restent bloqués
                    et ne partent pas au vendeur (RG-05).
                  </p>
                )}
              </div>
            ) : null}
          </div>
        )}
      </section>
    </div>
  );
}

// Lot 9b — progression horizontale Payé → Préparé → Expédié → Livré,
// reprenant la maquette mobile : étapes franchies en sarcelle, étape
// courante en ambre, chips d'information (livraison estimée, inspection).
const LIBELLES_SUIVI = ["Payé", "Préparé", "Expédié", "Livré"] as const;

function indicesSuivi(
  commandeStatut: string,
  livraisonStatut: string | null,
): { faites: boolean[]; courante: number } {
  const faites = [false, false, false, false];
  if (
    commandeStatut === "en_attente_paiement" ||
    commandeStatut === "annulee"
  ) {
    return { faites, courante: 0 };
  }
  faites[0] = true; // payée — fonds protégés (RG-02)
  if (commandeStatut === "terminee" || livraisonStatut === "livree") {
    return { faites: [true, true, true, true], courante: 3 };
  }
  if (livraisonStatut) {
    faites[1] = true; // colis pris en charge = prêt côté vendeur
    return { faites, courante: 2 }; // expédié — en voyage jusqu'à la remise
  }
  return { faites, courante: 1 }; // payée : le vendeur prépare le colis
}

function EtapesSuivi({
  commandeStatut,
  livraisonStatut,
  fenetreHeures,
}: {
  commandeStatut: string;
  livraisonStatut: string | null;
  fenetreHeures: number;
}) {
  const { faites, courante } = indicesSuivi(commandeStatut, livraisonStatut);
  return (
    <div className="border-b border-bordure bg-marine-50/40 px-5 py-4">
      <ol className="flex items-start">
        {LIBELLES_SUIVI.map((libelle, index) => (
          <li key={libelle} className="flex min-w-0 flex-1 items-start">
            <div className="flex flex-col items-center gap-1.5">
              <span
                className={
                  "flex h-7 w-7 items-center justify-center rounded-full border-2 text-xs font-extrabold " +
                  (faites[index]
                    ? "border-sarcelle-600 bg-sarcelle-600 text-white"
                    : index === courante
                      ? "border-amber-400 bg-white text-amber-600 shadow-sm"
                      : "border-marine-200 bg-white text-marine-300")
                }
                aria-current={index === courante ? "step" : undefined}
              >
                {faites[index] ? (
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth={3}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    className="h-3.5 w-3.5"
                    aria-hidden="true"
                  >
                    <path d="M4.5 12.75l6 6 9-13.5" />
                  </svg>
                ) : (
                  index + 1
                )}
              </span>
              <span
                className={
                  "whitespace-nowrap text-[11px] font-bold " +
                  (faites[index]
                    ? "text-sarcelle-700"
                    : index === courante
                      ? "text-amber-600"
                      : "text-marine-300")
                }
              >
                {libelle}
              </span>
            </div>
            {index < LIBELLES_SUIVI.length - 1 ? (
              <span
                className={
                  "mx-1 mt-3.5 h-0.5 flex-1 rounded-full " +
                  (faites[index] ? "bg-sarcelle-500" : "bg-marine-100")
                }
                aria-hidden="true"
              />
            ) : null}
          </li>
        ))}
      </ol>

      {/* Chips d'information (maquette : livraison estimée + inspection) */}
      <div className="mt-4 flex flex-wrap gap-2">
        {courante === 3 ? null : (
          <span className="inline-flex items-center gap-1.5 rounded-full border border-marine-100 bg-white px-3 py-1 text-xs font-semibold text-marine-700">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={1.8}
              strokeLinecap="round"
              strokeLinejoin="round"
              className="h-3.5 w-3.5 text-marine-400"
              aria-hidden="true"
            >
              <path d="M8.25 18.75a1.5 1.5 0 01-3 0m3 0a1.5 1.5 0 00-3 0m3 0h6m-9 0H3.375a1.125 1.125 0 01-1.125-1.125V14.25m17.25 4.5a1.5 1.5 0 01-3 0m3 0a1.5 1.5 0 00-3 0m3 0h1.125c.621 0 1.129-.504 1.09-1.124a17.902 17.902 0 00-3.213-9.193 2.056 2.056 0 00-1.58-.86H14.25M16.5 18.75h-2.25m0-11.177v-.958c0-.568-.422-1.048-.987-1.106a48.554 48.554 0 00-10.026 0 1.106 1.106 0 00-.987 1.106v7.635m10-5.877c0 .656-.126 1.283-.36 1.857M7.5 18.75c0-3.036 2.464-5.5 5.5-5.5 1.736 0 3.289.806 4.298 2.065" />
            </svg>
            Livraison estimée : sous 24–48 h
          </span>
        )}
        <span className="inline-flex items-center gap-1.5 rounded-full border border-sarcelle-100 bg-sarcelle-50 px-3 py-1 text-xs font-semibold text-sarcelle-700">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth={1.8}
            strokeLinecap="round"
            strokeLinejoin="round"
            className="h-3.5 w-3.5"
            aria-hidden="true"
          >
            <path d="M12 6v6h4.5m4.5 0a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          Inspection : {fenetreHeures} h après la livraison
        </span>
      </div>
    </div>
  );
}

/** Le clic (re)génère le code : le backend renvoie le code une seule
 * fois ; l'affichage reste dans l'état de la page, jamais en cache. */
function BoutonCodeRemise({
  reference,
  onCode,
  onErreur,
}: {
  reference: string;
  onCode: (code: string) => void;
  onErreur: (message: string | null) => void;
}) {
  const mutation = useRegenererCodeRemise();
  return (
    <button
      type="button"
      disabled={mutation.isPending}
      onClick={() => {
        onErreur(null);
        mutation.mutate(
          { reference: reference },
          {
            onSuccess: (donnees) => onCode(donnees.code),
            onError: (erreur) => onErreur(messageErreur(erreur)),
          },
        );
      }}
      className="rounded-lg bg-sarcelle-600 px-4 py-2 text-xs font-extrabold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700 disabled:opacity-50"
    >
      {mutation.isPending ? "Génération…" : "Afficher mon code de remise"}
    </button>
  );
}

/** Confirmation de conformité pendant la fenêtre (CDC §5.1). */
function BoutonInspection({
  reference,
  succes,
  erreur,
}: {
  reference: string;
  succes: (message: string) => void;
  erreur: (message: string | null) => void;
}) {
  const mutation = useConfirmerInspection();
  const client = useQueryClient();
  return (
    <button
      type="button"
      disabled={mutation.isPending}
      onClick={() => {
        erreur(null);
        mutation.mutate(
          { reference: reference },
          {
            onSuccess: () => {
              succes(
                "Conformité confirmée — le reversement au vendeur a été demandé.",
              );
              void client.invalidateQueries({ queryKey: ["commande"] });
            },
            onError: (e) => erreur(messageErreur(e)),
          },
        );
      }}
      className="mt-3 inline-block rounded-lg bg-marine-700 px-4 py-2 text-xs font-extrabold text-white shadow-md shadow-marine-900/20 transition hover:bg-marine-800 disabled:opacity-50"
    >
      {mutation.isPending
        ? "Confirmation…"
        : "Tout est conforme — libérer le paiement"}
    </button>
  );
}

// ---- Lot 10 — litige (CDC §5.3/§9/§11/§16.1) -------------------------------

/** Le dossier de litige complet : les deux parties voient la MÊME
 * chronologie et les mêmes preuves (transparence CDC §3). Toutes les
 * décisions financières restent côté backend ; ici, uniquement des
 * formulaires et des affichages — React échappe tout rendu (anti-XSS). */
function BandeLitige({
  litige,
  estVendeur,
}: {
  litige: Litige;
  estVendeur: boolean;
}) {
  const classes =
    CLASSES_LITIGE[litige.statut] ??
    "bg-marine-50 text-marine-700 border-marine-100";
  const actif = litige.statut !== "clos" && litige.statut !== "rembourse";
  const reponsePossible =
    estVendeur &&
    actif &&
    ["ouvert", "preuves_attendues", "en_examen"].includes(litige.statut);
  const retourEnCours = estVendeur && litige.statut === "retour_en_cours";

  return (
    <div
      className={
        "mt-4 rounded-2xl border p-4 " +
        (actif
          ? "border-red-100 bg-red-50/40"
          : "border-bordure bg-marine-50/60")
      }
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-extrabold text-marine-900">
          Litige {litige.reference} ·{" "}
          <span className="font-semibold text-marine-700">
            {litige.motif_affiche}
          </span>
        </p>
        <span
          className={
            "rounded-full border px-3 py-1 text-xs font-bold " + classes
          }
        >
          {litige.statut_affiche}
        </span>
      </div>

      <p className="mt-2 whitespace-pre-line text-xs leading-relaxed text-marine-800">
        {litige.description}
      </p>

      {/* Délai visible (CDC §17 : centre de résolution avec délais affichés) */}
      {actif && ["ouvert", "preuves_attendues"].includes(litige.statut) ? (
        <p className="mt-2 text-[11px] font-semibold text-amber-700">
          Réponse du vendeur attendue avant le{" "}
          {dateHeure(litige.delai_reponse_expire_le)} — les preuves des deux
          côtés accélèrent la décision.
        </p>
      ) : null}

      {/* Décision motivée (CDC §9) + remboursement éventuel (RG-06) */}
      {litige.tranche_le ? (
        <div className="mt-3 rounded-xl border border-bordure bg-white p-3">
          <p className="text-xs font-extrabold text-marine-900">
            Décision du support{" "}
            {litige.issue_affiche ? "· " + litige.issue_affiche : ""}
          </p>
          <p className="mt-1 whitespace-pre-line text-xs leading-relaxed text-texte-doux">
            {litige.decision}
          </p>
          {litige.remboursement ? (
            <p className="mt-2 text-xs font-bold text-marine-800">
              Remboursement {litige.remboursement.reference} :{" "}
              {formatFCFA(litige.remboursement.montant)} —{" "}
              <span className="text-sarcelle-700">
                {litige.remboursement.statut_affiche}
              </span>
            </p>
          ) : null}
        </div>
      ) : null}

      {/* Preuves déposées (photos / vidéos validées par le backend) */}
      {litige.pieces.length > 0 ? (
        <div className="mt-3">
          <p className="text-xs font-extrabold text-marine-900">
            Preuves ({litige.pieces.length})
          </p>
          <GaleriePieces pieces={litige.pieces} />
        </div>
      ) : null}

      {/* Chronologie du dossier (même journal que le backend écrit) */}
      <ol className="mt-3 space-y-1.5">
        {[...litige.evenements].reverse().map((evenement) => (
          <li
            key={evenement.created_at + evenement.type}
            className="flex items-start gap-2"
          >
            <span
              className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-red-400"
              aria-hidden="true"
            />
            <p className="text-xs text-marine-800">
              <span className="font-bold">
                {ETIQUETTES_LITIGE[evenement.type] ?? evenement.type}
              </span>{" "}
              — {dateHeure(evenement.created_at)}
              {evenement.acteur ? " · " + evenement.acteur : ""}
            </p>
          </li>
        ))}
      </ol>

      {/* Actions VENDEUR : réponse + preuves + réception du retour */}
      {reponsePossible ? (
        <FormulaireReponseVendeur reference={litige.commande_reference} />
      ) : null}
      {retourEnCours ? (
        <BoutonRetourRecu reference={litige.commande_reference} />
      ) : null}

      {/* Dépôt de preuves pour les deux parties tant que le dossier vit */}
      {actif ? (
        <DepotPieces
          reference={litige.commande_reference}
          estVendeur={estVendeur}
        />
      ) : (
        <p className="mt-3 text-[11px] font-semibold text-marine-600">
          Dossier clos — merci, la décision est appliquée aux fonds.
        </p>
      )}
    </div>
  );
}

/** ACHETEUR : formulaire d'ouverture — motif fermé (CDC §5.3) et
 * description d'au moins 15 caractères ; le backend re-valide TOUT
 * (délais RG-05, rôle, doublons) même si le front est contourné. */
function FormulaireOuvrirLitige({
  reference,
  succes,
  annuler,
}: {
  reference: string;
  succes: () => void;
  annuler: () => void;
}) {
  const mutation = useOuvrirLitige();
  const [motif, setMotif] = useState(MOTIFS_LITIGE[0].valeur);
  const [description, setDescription] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);

  return (
    <form
      className="rounded-2xl border border-red-100 bg-white p-4"
      onSubmit={(e) => {
        e.preventDefault();
        setErreur(null);
        if (description.trim().length < 15) {
          setErreur(
            "Décris le problème en au moins 15 caractères — le support en a besoin pour trancher équitablement.",
          );
          return;
        }
        mutation.mutate(
          { reference, motif, description: description.trim() },
          { onSuccess: succes, onError: (e2) => setErreur(messageErreur(e2)) },
        );
      }}
    >
      <p className="text-sm font-extrabold text-marine-900">
        Signaler un problème — tes fonds restent protégés
      </p>
      <label className="mt-3 block text-xs font-bold text-marine-800">
        Motif
        <select
          value={motif}
          onChange={(e) => setMotif(e.target.value as typeof motif)}
          className="mt-1 w-full rounded-lg border border-bordure bg-white px-3 py-2 text-sm font-semibold text-marine-900 outline-none focus:border-sarcelle-400"
        >
          {MOTIFS_LITIGE.map((m) => (
            <option key={m.valeur} value={m.valeur}>
              {m.libelle}
            </option>
          ))}
        </select>
      </label>
      <label className="mt-3 block text-xs font-bold text-marine-800">
        Ce qui s&apos;est passé
        <textarea
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          rows={4}
          maxLength={2000}
          placeholder="Décris factuellement : ce qui était annoncé, ce que tu as reçu, ce qui ne va pas…"
          className="mt-1 w-full rounded-lg border border-bordure bg-white px-3 py-2 text-sm text-marine-900 outline-none focus:border-sarcelle-400"
        />
        <span className="mt-1 block text-[11px] font-normal text-texte-doux">
          {description.trim().length}/15 caractères minimum · pas de données
          sensibles (carte bancaire, mots de passe)
        </span>
      </label>
      {erreur ? (
        <p className="mt-2 text-xs font-semibold text-red-700">{erreur}</p>
      ) : null}
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <button
          type="submit"
          disabled={mutation.isPending}
          className="rounded-lg bg-red-700 px-4 py-2 text-xs font-extrabold text-white shadow-md shadow-red-900/20 transition hover:bg-red-800 disabled:opacity-50"
        >
          {mutation.isPending ? "Ouverture…" : "Ouvrir le litige"}
        </button>
        <button
          type="button"
          onClick={annuler}
          className="text-xs font-bold text-marine-600 underline underline-offset-2 hover:text-marine-800"
        >
          Annuler
        </button>
      </div>
    </form>
  );
}

/** VENDEUR : réponse écrite → le dossier passe en examen (CDC §7). */
function FormulaireReponseVendeur({ reference }: { reference: string }) {
  const mutation = useRepondreLitige();
  const [texte, setTexte] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);

  return (
    <form
      className="mt-3 rounded-xl border border-bordure bg-white p-3"
      onSubmit={(e) => {
        e.preventDefault();
        setErreur(null);
        mutation.mutate(
          { reference, texte: texte.trim() },
          {
            onSuccess: () => setTexte(""),
            onError: (e2) => setErreur(messageErreur(e2)),
          },
        );
      }}
    >
      <p className="text-xs font-extrabold text-marine-900">
        Ta réponse au litige (elle est visible par l&apos;acheteur et le
        support)
      </p>
      <textarea
        value={texte}
        onChange={(e) => setTexte(e.target.value)}
        rows={3}
        maxLength={2000}
        placeholder="Explique ta préparation, joins tes preuves ci-dessous, propose une solution…"
        className="mt-2 w-full rounded-lg border border-bordure bg-white px-3 py-2 text-sm text-marine-900 outline-none focus:border-sarcelle-400"
      />
      {erreur ? (
        <p className="mt-2 text-xs font-semibold text-red-700">{erreur}</p>
      ) : null}
      <button
        type="submit"
        disabled={mutation.isPending || texte.trim().length < 10}
        className="mt-2 rounded-lg bg-marine-700 px-4 py-2 text-xs font-extrabold text-white shadow-md shadow-marine-900/20 transition hover:bg-marine-800 disabled:opacity-50"
      >
        {mutation.isPending ? "Envoi…" : "Envoyer ma réponse"}
      </button>
    </form>
  );
}

/** VENDEUR : réception du colis retourné → le remboursement de l'acheteur
 * part au prestataire (simulation) puis le dossier se clôt (RG-06 :
 * idempotent — re-cliquer ne double rien). */
function BoutonRetourRecu({ reference }: { reference: string }) {
  const mutation = useConfirmerRetourRecu();
  const [erreur, setErreur] = useState<string | null>(null);
  return (
    <div className="mt-3 rounded-xl border border-sarcelle-100 bg-sarcelle-50/60 p-3">
      <p className="text-xs font-extrabold text-marine-900">
        Le colis retourné est arrivé en bon état ?
      </p>
      {erreur ? (
        <p className="mt-2 text-xs font-semibold text-red-700">{erreur}</p>
      ) : null}
      <button
        type="button"
        disabled={mutation.isPending}
        onClick={() => {
          setErreur(null);
          mutation.mutate(
            { reference },
            { onError: (e) => setErreur(messageErreur(e)) },
          );
        }}
        className="mt-2 rounded-lg bg-sarcelle-600 px-4 py-2 text-xs font-extrabold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700 disabled:opacity-50"
      >
        {mutation.isPending
          ? "Confirmation…"
          : "Colis reçu — déclencher le remboursement"}
      </button>
      <p className="mt-2 text-[11px] leading-relaxed text-texte-doux">
        Le remboursement est confirmé une seule fois (RG-06) : re-cliquer ne
        déclenche rien de plus.
      </p>
    </div>
  );
}

/** Dépôt de preuve (acheteur et vendeur) : photo JPG/PNG/WebP ou vidéo
 * MP4/WebM — extension, taille et SIGNATURE binaire revérifiées par le
 * backend ; un fichier renommé est refusé même si le front est contourné. */
function DepotPieces({
  reference,
  estVendeur,
}: {
  reference: string;
  estVendeur: boolean;
}) {
  const mutation = useAjouterPieceLitige();
  const [fichier, setFichier] = useState<File | null>(null);
  const [legende, setLegende] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);
  const [succesMsg, setSuccesMsg] = useState<string | null>(null);

  return (
    <form
      className="mt-3 rounded-xl border border-bordure bg-white p-3"
      onSubmit={(e) => {
        e.preventDefault();
        setErreur(null);
        setSuccesMsg(null);
        if (!fichier) {
          setErreur("Choisis d'abord une photo ou une vidéo.");
          return;
        }
        mutation.mutate(
          { reference, fichier, legende: legende.trim() },
          {
            onSuccess: () => {
              setFichier(null);
              setLegende("");
              setSuccesMsg("Preuve déposée sur le dossier.");
            },
            onError: (e2) => setErreur(messageErreur(e2)),
          },
        );
      }}
    >
      <p className="text-xs font-extrabold text-marine-900">
        {estVendeur ? "Déposer ta preuve" : "Déposer une preuve"}
        (photo d&apos;emballage, colis, produit…)
      </p>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <input
          type="file"
          accept="image/jpeg,image/png,image/webp,video/mp4,video/webm"
          onChange={(e) => setFichier(e.target.files?.[0] ?? null)}
          className="max-w-full text-xs text-marine-700"
        />
        <input
          value={legende}
          onChange={(e) => setLegende(e.target.value)}
          maxLength={200}
          placeholder="Légende (facultative)"
          className="w-48 rounded-lg border border-bordure bg-white px-3 py-1.5 text-xs text-marine-900 outline-none focus:border-sarcelle-400"
        />
        <button
          type="submit"
          disabled={mutation.isPending || !fichier}
          className="rounded-lg border border-marine-200 bg-marine-50 px-3 py-1.5 text-xs font-extrabold text-marine-800 transition hover:bg-marine-100 disabled:opacity-40"
        >
          {mutation.isPending ? "Dépôt…" : "Déposer"}
        </button>
      </div>
      {erreur ? (
        <p className="mt-2 text-xs font-semibold text-red-700">{erreur}</p>
      ) : null}
      {succesMsg ? (
        <p className="mt-2 text-xs font-semibold text-sarcelle-700">
          {succesMsg}
        </p>
      ) : null}
    </form>
  );
}

/** Galerie des preuves : les fichiers sont servis par le backend (noms
 * nettoyés, stockage hors exécution) — aucun HTML utilisateur n'est
 * rendu ici, seulement des médias dans des balises d'affichage. */
function GaleriePieces({ pieces }: { pieces: PieceLitige[] }) {
  return (
    <ul className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-3">
      {pieces.map((piece) => (
        <li
          key={piece.id}
          className="overflow-hidden rounded-xl border border-bordure bg-white"
        >
          {piece.media_type === "image" ? (
            <Image
              src={urlMedia(piece.fichier) ?? ""}
              alt={piece.legende || piece.nom_original}
              className="h-28 w-full object-cover"
              width={448}
              height={112}
            />
          ) : (
            <video
              src={urlMedia(piece.fichier) ?? ""}
              controls
              className="h-28 w-full object-cover"
            />
          )}
          <div className="px-2 py-1.5">
            <p className="truncate text-[11px] font-bold text-marine-800">
              {piece.legende || piece.nom_original}
            </p>
            <p className="text-[10px] text-texte-doux">
              {piece.depot_role === "vendeur" ? "Vendeur" : "Acheteur"} ·{" "}
              {dateHeure(piece.created_at)}
            </p>
          </div>
        </li>
      ))}
    </ul>
  );
}
