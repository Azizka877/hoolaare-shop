"use client";

import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { BanniereErreur, BanniereSucces } from "@/components/auth/Champ";
import { CLE_PROFIL, useProfil } from "@/hooks/useAuth";
import {
  CLE_COMMANDE_REF,
  useCommandeParReference,
  useInitierPaiement,
  usePaiement,
} from "@/hooks/usePaiement";
import { definirMotDePasse } from "@/lib/api";
import { formatFCFA } from "@/lib/format";
import type { CanalPaiement } from "@/lib/api";
import Image from "next/image";

export default function PagePaiement() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto w-full max-w-4xl px-4 py-10" aria-hidden="true">
          <div className="h-96 animate-pulse rounded-3xl bg-marine-50" />
        </div>
      }
    >
      <ContenuPaiement />
    </Suspense>
  );
}

const CANAUX: {
  valeur: CanalPaiement;
  nom: string;
  detail: string;
  logo: string | null; // image de marque ; null = icône multi-moyens
  fond: string; // fond du bloc logo (couleur de marque, reconnaissable sans lire)
  coche: string; // bordure + halo quand la carte est sélectionnée
}[] = [
  {
    valeur: "wave",
    nom: "Wave",
    detail: "Application Wave — scan ou validation dans l'app",
    logo: "/images/paiement/wave.png",
    fond: "bg-[#1dc8ff]",
    coche: "border-sky-400 shadow-lg shadow-sky-400/30",
  },
  {
    valeur: "orange_money",
    nom: "Orange Money",
    detail: "Code USSD ou application Orange Money",
    logo: "/images/paiement/orange-money.png",
    fond: "bg-black",
    coche: "border-orange-500 shadow-lg shadow-orange-500/30",
  },
  {
    valeur: "auto",
    nom: "Choisir sur la page de paiement",
    detail: "Wave, Orange Money, Free Money et cartes sur PayDunya",
    logo: null,
    fond: "bg-gradient-to-br from-marine-600 to-marine-800",
    coche: "border-marine-700 shadow-lg shadow-marine-900/20",
  },
];

// Carte « auto » : aperçu visuel des moyens proposés par PayDunya —
// chaque pastille reprend une couleur de canal, compréhensible sans lire.
function IconeMultiCanaux() {
  return (
    <span className="grid grid-cols-2 gap-2.5" aria-hidden="true">
      <span className="h-10 w-10 rounded-full bg-[#1dc8ff]" />
      <span className="h-10 w-10 rounded-full bg-orange-500" />
      <span className="h-10 w-10 rounded-full bg-violet-500" />
      <span className="flex h-10 w-10 items-center justify-center rounded-full bg-white shadow-sm">
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={2}
          strokeLinecap="round"
          strokeLinejoin="round"
          className="h-5 w-5 text-marine-800"
          aria-hidden="true"
        >
          <path d="M2.25 8.25h19.5M2.25 6A2.25 2.25 0 014.5 3.75h15A2.25 2.25 0 0121.75 6v12a2.25 2.25 0 01-2.25 2.25h-15A2.25 2.25 0 012.25 18V6zm0 6h19.5" />
        </svg>
      </span>
    </span>
  );
}

function ContenuPaiement() {
  const parametres = useParams<{ reference: string }>();
  const recherche = useSearchParams();
  const reference = parametres?.reference ?? "";
  const retour = recherche?.get("retour");

  const client = useQueryClient();
  const profilQ = useProfil();
  const commandeQ = useCommandeParReference(reference);
  const initierQ = useInitierPaiement();
  const [canal, setCanal] = useState<CanalPaiement>("wave");

  const commande = commandeQ.data ?? null;
  const connecte = profilQ.data !== null;
  const profil = profilQ.data;

  // Retour depuis PayDunya : on relaie la confirmation au serveur
  // (polling ; le backend relit la facture avant chaque réponse, RG-02).
  const paiementId =
    retour === "1" ? (commande?.paiement_actif?.id ?? null) : null;
  const paiementQ = usePaiement(paiementId);
  const statutLu = paiementQ.data?.statut ?? null;
  const statutFait = statutLu === "confirmee" || commande?.statut === "payee";

  // Le serveur a confirmé : rafraîchir la commande (UNE fois par bascule).
  useEffect(() => {
    if (statutFait) {
      void client.invalidateQueries({ queryKey: CLE_COMMANDE_REF(reference) });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statutFait, reference]);

  if (commandeQ.isPending || profilQ.isPending) {
    return (
      <div className="mx-auto w-full max-w-4xl px-4 py-10" aria-hidden="true">
        <div className="h-96 animate-pulse rounded-3xl bg-marine-50" />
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
          Voir mes commandes
        </Link>
      </div>
    );
  }

  // --- Bandeau retour navigateur (jamais autoritaire, RG-02) ------------
  const bandeauRetour =
    retour === "1" ? (
      <div className="mt-6">
        {statutFait ? (
          <BanniereSucces message="Paiement confirmé côté serveur — fonds protégés jusqu'à la livraison. Le vendeur est notifié." />
        ) : statutLu === "echouee" || statutLu === "annulee" ? (
          <BanniereErreur message="Le paiement n'a pas abouti (échec ou annulation). Tu peux réessayer ci-dessous — ton stock reste réservé." />
        ) : (
          <div className="flex items-center gap-3 rounded-xl border border-marine-100 bg-marine-50 px-4 py-3 text-sm font-semibold text-marine-800">
            <span
              className="h-4 w-4 animate-spin rounded-full border-2 border-marine-300 border-t-marine-700"
              aria-hidden="true"
            />
            Retour du prestataire — vérification serveur en cours…
          </div>
        )}
      </div>
    ) : retour === "0" ? (
      <div className="mt-6">
        <BanniereErreur message="Paiement annulé sur la page du prestataire. Aucun montant n'a été débité — réessaie quand tu veux." />
      </div>
    ) : null;

  return (
    <div className="mx-auto w-full max-w-4xl px-4 py-8 sm:px-6">
      <p className="text-xs font-extrabold uppercase tracking-widest text-sarcelle-600">
        Étape 2 sur 2 — paiement protégé
      </p>
      <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-marine-900 sm:text-3xl">
        Payer la commande {commande.reference}
      </h1>
      <p className="mt-1 text-sm text-texte-doux">
        Les fonds restent bloqués jusqu&apos;à la livraison confirmée (fenêtre
        d&apos;inspection) — c&apos;est la promesse Hoolaare Shop.
      </p>

      {bandeauRetour}

      {/* Déjà traitée ? */}
      {commande.statut !== "en_attente_paiement" ? (
        commande.statut === "payee" ? (
          <div className="mt-8 rounded-3xl border border-sarcelle-200 bg-sarcelle-50 p-8 text-center shadow-xl shadow-sarcelle-600/10">
            <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-sarcelle-600">
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth={2.2}
                strokeLinecap="round"
                strokeLinejoin="round"
                className="h-7 w-7 text-white"
                aria-hidden="true"
              >
                <path d="M4.5 12.75l6 6 9-13.5" />
              </svg>
            </span>
            <h2 className="mt-4 text-lg font-extrabold text-marine-900">
              Commande payée — fonds protégés
            </h2>
            <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-texte-doux">
              {formatFCFA(commande.total)} encaissés via le prestataire et
              cantonnés. Le vendeur prépare ta commande ; l&apos;argent ne lui
              est versé qu&apos;après ta confirmation de réception.
            </p>
            {/* Lot 9 : le suivi de livraison affichera le code de remise
            puis la fenêtre d'inspection (CDC §8). */}
            <Link
              href={"/commandes/" + encodeURIComponent(commande.reference)}
              className="mt-6 inline-block rounded-xl bg-marine-700 px-5 py-2.5 text-sm font-bold text-white shadow-lg shadow-marine-900/20 transition hover:bg-marine-800"
            >
              Suivre ma livraison
            </Link>
          </div>
        ) : (
          <div className="mt-8 rounded-3xl border border-bordure bg-white p-8 text-center shadow-xl shadow-marine-900/5">
            <h2 className="text-lg font-extrabold text-marine-900">
              Cette commande n&apos;attend plus de paiement
            </h2>
            <p className="mt-2 text-sm text-texte-doux">
              Statut actuel : {commande.statut_affiche}.
            </p>
            <Link
              href="/commandes"
              className="mt-6 inline-block rounded-xl bg-marine-700 px-5 py-2.5 text-sm font-bold text-white shadow-lg shadow-marine-900/20 transition hover:bg-marine-800"
            >
              Retour à mes commandes
            </Link>
          </div>
        )
      ) : !connecte ? (
        /* Visiteur : le panier est rattaché au compte */
        <div className="mt-8 rounded-3xl border border-bordure bg-white p-10 text-center shadow-xl shadow-marine-900/5">
          <h2 className="text-lg font-extrabold text-marine-900">
            Connecte-toi pour payer
          </h2>
          <Link
            href="/connexion"
            className="mt-6 inline-block rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
          >
            Se connecter
          </Link>
        </div>
      ) : commande.paiement_actif ? (
        /* Paiement déjà initié : reprise, pas de double création (RG-06) */
        <div className="mt-8 rounded-3xl border border-bordure bg-white p-8 shadow-xl shadow-marine-900/5">
          <h2 className="text-lg font-extrabold text-marine-900">
            Un paiement est déjà en cours
          </h2>
          <p className="mt-2 text-sm leading-relaxed text-texte-doux">
            Ta tentative de paiement est ouverte (
            {commande.paiement_actif.canal === "wave"
              ? "Wave"
              : commande.paiement_actif.canal === "orange_money"
                ? "Orange Money"
                : "canal libre"}
            ). Reprends-la sur la page sécurisée du prestataire — la
            confirmation est faite côté serveur, jamais dans le navigateur.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <a
              href={commande.paiement_actif.url_facture}
              onClick={(e) => {
                // URL interne (simulation) : navigation Next normal ;
                // URL externe (PayDunya) : navigation directe.
                if (commande.paiement_actif?.url_facture.startsWith("/")) {
                  e.preventDefault();
                  window.location.assign(commande.paiement_actif.url_facture);
                }
              }}
              className="rounded-xl bg-marine-700 px-5 py-3 text-sm font-bold text-white shadow-lg shadow-marine-900/20 transition hover:bg-marine-800"
            >
              Reprendre le paiement
            </a>
            <Link
              href="/commandes"
              className="rounded-xl border border-bordure bg-white px-5 py-3 text-sm font-bold text-marine-700 transition hover:bg-marine-50"
            >
              Plus tard
            </Link>
          </div>
        </div>
      ) : (
        /* Choix du canal + CTA principal — LE bouton « Payer » attendu */
        <form
          onSubmit={(e) => {
            e.preventDefault();
            initierQ.mutate(
              { commandeId: commande.id, canal: canal },
              {
                onSuccess: (paiement) => {
                  // simulation → page interne ; test/live → page PayDunya.
                  window.location.assign(paiement.url_facture);
                },
              },
            );
          }}
          className="mt-8 space-y-5 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5 sm:p-8"
        >
          <div className="flex items-baseline justify-between gap-3">
            <h2 className="text-lg font-extrabold text-marine-900">
              Choisis ton moyen de paiement
            </h2>
            <span className="text-2xl font-extrabold text-marine-700">
              {formatFCFA(commande.total)}
            </span>
          </div>

          <div
            className="grid grid-cols-1 gap-3 sm:grid-cols-3"
            role="radiogroup"
            aria-label="Moyen de paiement"
          >
            {CANAUX.map((c) => {
              const choisi = canal === c.valeur;
              return (
                <label
                  key={c.valeur}
                  className={
                    "relative flex cursor-pointer flex-col overflow-hidden rounded-2xl border-2 bg-white transition has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-marine-700 has-[:focus-visible]:ring-offset-2 " +
                    (choisi
                      ? c.coche
                      : "border-bordure hover:border-marine-300 hover:shadow-sm")
                  }
                >
                  <input
                    type="radio"
                    name="canal"
                    value={c.valeur}
                    checked={choisi}
                    onChange={() => setCanal(c.valeur)}
                    className="sr-only"
                  />
                  {/* Bloc logo : la couleur de marque suffit à reconnaître
                  le canal, même sans savoir lire. */}
                  <span
                    className={
                      "flex h-28 items-center justify-center " + c.fond
                    }
                  >
                    {c.logo ? (
                      <Image
                        src={c.logo}
                        alt=""
                        draggable={false}
                        className="h-full w-full object-contain p-3"
                        width={224}
                        height={112}
                      />
                    ) : (
                      <IconeMultiCanaux />
                    )}
                  </span>
                  {/* Badge de sélection : coche sarcelle, compréhensible
                  sans savoir lire. */}
                  {choisi ? (
                    <span
                      className="absolute right-2.5 top-2.5 flex h-7 w-7 items-center justify-center rounded-full bg-sarcelle-600 shadow-md"
                      aria-hidden="true"
                    >
                      <svg
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth={2.5}
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        className="h-4 w-4 text-white"
                      >
                        <path d="M4.5 12.75l6 6 9-13.5" />
                      </svg>
                    </span>
                  ) : null}
                  <span className="flex flex-1 flex-col gap-0.5 border-t border-bordure px-4 py-3">
                    <span className="text-sm font-extrabold text-marine-900">
                      {c.nom}
                    </span>
                    <span className="text-xs leading-snug text-texte-doux">
                      {c.detail}
                    </span>
                  </span>
                </label>
              );
            })}
          </div>

          {initierQ.isError ? (
            <BanniereErreur
              message={
                initierQ.error instanceof Error
                  ? initierQ.error.message
                  : "Impossible d'initier le paiement."
              }
            />
          ) : null}

          <button
            type="submit"
            disabled={initierQ.isPending}
            className="w-full rounded-xl bg-marine-700 px-5 py-4 text-base font-extrabold text-white shadow-lg shadow-marine-900/20 transition hover:bg-marine-800 disabled:opacity-60"
          >
            {initierQ.isPending
              ? "Ouverture de la page sécurisée…"
              : "Payer " + formatFCFA(commande.total) + " en sécurité"}
          </button>

          <ul className="space-y-1.5 text-[11px] leading-snug text-texte-doux">
            <li className="flex gap-2">
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth={2}
                strokeLinecap="round"
                strokeLinejoin="round"
                className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sarcelle-600"
                aria-hidden="true"
              >
                <path d="M16.5 10.5V6.75a4.5 4.5 0 10-9 0v3.75M3.75 21h16.5A1.5 1.5 0 0021.75 19.5v-9A1.5 1.5 0 0020.25 9H3.75A1.5 1.5 0 002.25 10.5v9A1.5 1.5 0 003.75 21z" />
              </svg>
              Tu paies sur la page sécurisée du prestataire — Hoolaare Shop ne
              voit jamais tes identifiants de portefeuille.
            </li>
            <li className="flex gap-2">
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth={2}
                strokeLinecap="round"
                strokeLinejoin="round"
                className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sarcelle-600"
                aria-hidden="true"
              >
                <path d="M4.5 12.75l6 6 9-13.5" />
              </svg>
              Confirmation par le serveur uniquement : le retour navigateur ne
              suffit jamais à valider un paiement.
            </li>
            <li className="flex gap-2">
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth={2}
                strokeLinecap="round"
                strokeLinejoin="round"
                className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sarcelle-600"
                aria-hidden="true"
              >
                <path d="M12 6v6h4.5m4.5 0a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
              Le stock reste réservé tant que la commande est en attente de
              paiement.
            </li>
          </ul>
        </form>
      )}

      {/* Récapitulatif de la commande (instantanés RG-01) */}
      <div className="mt-8 rounded-3xl border border-bordure bg-white p-6 shadow-sm">
        <h2 className="text-sm font-extrabold uppercase tracking-wide text-marine-900">
          Récapitulatif — {commande.lignes.length} article
          {commande.lignes.length > 1 ? "s" : ""}
        </h2>
        <ul className="mt-3 divide-y divide-bordure">
          {commande.lignes.map((ligne) => (
            <li
              key={ligne.id}
              className="flex items-start justify-between gap-4 py-2.5"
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
        <div className="mt-3 flex justify-between border-t border-bordure pt-3 text-sm">
          <span className="font-bold text-marine-900">Total à payer</span>
          <span className="font-extrabold text-marine-700">
            {formatFCFA(commande.total)}
          </span>
        </div>
        <p className="mt-3 text-xs leading-relaxed text-texte-doux">
          Livraison : {commande.adresse} · {commande.telephone}
        </p>
      </div>

      {/* Feuille de route 3.3 : compte créé par l'achat sans compte —
          après l'achat, on propose de définir un mot de passe (GV-5). */}
      {profil?.a_mot_de_passe === false ? <EncartMotDePasse /> : null}
    </div>
  );
}

/** Le compte du numéro devient un compte complet : un mot de passe à
 * définir une seule fois, le reste est déjà là (historique, points). */
function EncartMotDePasse() {
  const clientQ = useQueryClient();
  const [mot, setMot] = useState("");
  const [erreur, setErreur] = useState("");
  const [succes, setSucces] = useState("");
  const definirQ = useMutation({
    mutationFn: definirMotDePasse,
    onSuccess: (detail) => {
      setSucces(detail);
      setErreur("");
      void clientQ.invalidateQueries({ queryKey: CLE_PROFIL });
    },
    onError: (err) =>
      setErreur(err instanceof Error ? err.message : "Impossible de définir le mot de passe."),
  });

  if (succes) {
    return (
      <div className="mt-8 rounded-3xl border border-sarcelle-300 bg-sarcelle-50 p-6">
        <BanniereSucces message={succes} />
      </div>
    );
  }
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (!mot.trim()) return;
        definirQ.mutate(mot);
      }}
      className="mt-8 rounded-3xl border border-sarcelle-300 bg-sarcelle-50 p-6"
    >
      <h2 className="text-lg font-extrabold text-marine-900">
        Crée ton mot de passe — et ton compte est complet
      </h2>
      <p className="mt-1 text-sm leading-relaxed text-texte-doux">
        Tu as commandé avec ton numéro : un compte te suit déjà (historique,
        points de fidélité). Choisis un mot de passe pour te connecter
        ensuite avec, sans re-demande de code.
      </p>
      {erreur ? <div className="mt-3"><BanniereErreur message={erreur} /></div> : null}
      <div className="mt-4 flex flex-col gap-3 sm:flex-row">
        <input
          type="password"
          value={mot}
          onChange={(e) => setMot(e.target.value)}
          placeholder="8 caractères minimum"
          autoComplete="new-password"
          className="min-w-0 flex-1 rounded-xl border border-bordure bg-white px-4 py-2.5 text-sm text-marine-900 transition placeholder:text-texte-doux/60 focus:border-sarcelle-600 focus:outline-none focus:ring-4 focus:ring-sarcelle-600/15"
        />
        <button
          type="submit"
          disabled={definirQ.isPending || !mot.trim()}
          className="shrink-0 rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-extrabold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700 disabled:opacity-60"
        >
          {definirQ.isPending ? "…" : "Définir mon mot de passe"}
        </button>
      </div>
    </form>
  );
}
