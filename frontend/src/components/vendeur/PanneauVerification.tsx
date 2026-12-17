"use client";

// Lot 35 — panneau « Vérification du vendeur » pour la page /vendeur
// (redessinée avec TanStack Query). Consomme les endpoints du lot 34 :
//   GET  /auth/statut-verification/          — badges consolidés + explications ;
//   POST /auth/verifier-telephone/envoyer/   — code OTP du numéro (60 s anti-abus) ;
//   POST /auth/verifier-telephone/verifier/  — confirmation du code ;
//   POST /auth/vendeur/verification/         — dépôt de la pièce (multipart).
// Aucun nouveau style (directive « pas de style ») : uniquement les utilitaires
// Tailwind déjà employés par la page (marine / sarcelle / bordure /
// texte-doux) et la BanniereErreur existante.

import { useState, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  demanderVerificationVendeur,
  envoyerCodeTelephone,
  statutVerification,
  verifierCodeTelephone,
} from "@/lib/api";
import type { StatutVerification } from "@/lib/api";
import { BanniereErreur } from "@/components/auth/Champ";

const TYPES_PIECE = ["CNI", "Passeport", "Registre de commerce", "Autre"];

const LIBELLES_BOUTIQUE: Record<string, string> = {
  en_attente: "En attente de validation",
  verifiee: "Vérifiée",
  rejetee: "Rejetée",
  suspendue: "Suspendue",
};

const LIBELLES_DEMANDE: Record<string, string> = {
  aucune: "Aucune demande",
  en_attente: "En attente de validation",
  acceptee: "Acceptée",
  rejetee: "Rejetée",
};

function Coche() {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2.4}
      strokeLinecap="round"
      strokeLinejoin="round"
      className="h-3.5 w-3.5"
      aria-hidden="true"
    >
      <path d="M4.5 12.75l6 6 9-13.5" />
    </svg>
  );
}

function Pastille({
  variante,
  children,
}: {
  variante: "ok" | "attente";
  children: ReactNode;
}) {
  if (variante === "ok") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-sarcelle-50 px-3 py-1 text-xs font-bold text-sarcelle-700">
        <Coche />
        {children}
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-marine-50 px-3 py-1 text-xs font-bold text-marine-700">
      {children}
    </span>
  );
}

export default function PanneauVerification() {
  const client = useQueryClient();

  const statutQ = useQuery({
    queryKey: ["statut-verification"],
    queryFn: statutVerification,
    retry: false,
  });

  const [code, setCode] = useState("");
  const [codeEnvoye, setCodeEnvoye] = useState(false);
  const [noteDev, setNoteDev] = useState("");
  const [message, setMessage] = useState("");
  const [erreur, setErreur] = useState("");
  const [typePiece, setTypePiece] = useState("CNI");
  const [fichier, setFichier] = useState<File | null>(null);
  const [jetonFichier, setJetonFichier] = useState(0);

  const envoyerCode = useMutation({
    mutationFn: envoyerCodeTelephone,
    onSuccess: (donnees) => {
      setErreur("");
      setMessage(
        "Code envoyé par SMS — saisis-le ci-dessous (valable 10 minutes).",
      );
      setNoteDev(donnees.code_dev ?? "");
      setCodeEnvoye(true);
    },
    onError: (err) => {
      setMessage("");
      setErreur(
        err instanceof Error ? err.message : "Échec de l'envoi du code.",
      );
    },
  });

  const confirmerCode = useMutation({
    mutationFn: () => verifierCodeTelephone(code),
    onSuccess: () => {
      setErreur("");
      setMessage("Numéro vérifié — merci !");
      setCode("");
      setNoteDev("");
      setCodeEnvoye(false);
      client.invalidateQueries({ queryKey: ["statut-verification"] });
      client.invalidateQueries({ queryKey: ["profil"] });
    },
    onError: (err) => {
      setMessage("");
      setErreur(err instanceof Error ? err.message : "Code refusé.");
    },
  });

  const deposerDemande = useMutation({
    mutationFn: () => {
      if (!fichier) {
        throw new Error(
          "Choisis ta pièce justificative (image ou PDF, 5 Mo max).",
        );
      }
      return demanderVerificationVendeur(typePiece, fichier);
    },
    onSuccess: (donnees) => {
      setErreur("");
      setMessage(
        "Demande envoyée — l'équipe va contrôler ta pièce. La décision apparaîtra ici.",
      );
      setFichier(null);
      setJetonFichier((n) => n + 1);
      client.setQueryData<StatutVerification>(["statut-verification"], donnees);
    },
    onError: (err) => {
      setMessage("");
      setErreur(
        err instanceof Error ? err.message : "Échec de l'envoi de la demande.",
      );
    },
  });

  if (statutQ.isPending) {
    return (
      <section
        className="mt-8 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5 sm:p-8"
        aria-hidden="true"
      >
        <div className="h-6 w-56 animate-pulse rounded-xl bg-marine-50" />
        <div className="mt-4 h-20 animate-pulse rounded-2xl bg-marine-50" />
      </section>
    );
  }

  // Visiteur, compte non vendeur ou backend éteint : le panneau s'efface.
  if (statutQ.isError || !statutQ.data || statutQ.data.role !== "vendeur") {
    return null;
  }

  const statut = statutQ.data;
  const telephoneOk = statut.telephone.verifie;
  const identiteOk = statut.identite.verifie;
  const boutiqueOk = statut.boutique_controlee.verifie;

  return (
    <section className="mt-8 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5 sm:p-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-extrabold text-marine-900">
          Vérification du vendeur
        </h2>
        {statut.vendeur_verifie ? (
          <span className="inline-flex items-center gap-1.5 rounded-full bg-sarcelle-600 px-3 py-1 text-xs font-bold text-white">
            <Coche /> Vendeur vérifié
          </span>
        ) : statut.statut_demande === "en_attente" ? (
          <span className="rounded-full bg-marine-50 px-3 py-1 text-xs font-bold text-marine-700">
            Vérification en cours
          </span>
        ) : (
          <span className="rounded-full bg-marine-50 px-3 py-1 text-xs font-bold text-marine-700">
            Vendeur non vérifié
          </span>
        )}
      </div>
      <p className="mt-1 text-xs leading-relaxed text-texte-doux">
        Trois niveaux, expliqués : le badge public « vendeur vérifié » exige les
        trois — il rassure les acheteurs et débloque l&apos;insigne « Vérifiée »
        sur ta boutique.
      </p>

      {message ? (
        <div className="mt-4 rounded-2xl bg-sarcelle-50 p-4 text-sm font-medium text-sarcelle-800">
          {message}
        </div>
      ) : null}
      {erreur ? (
        <div className="mt-4">
          <BanniereErreur message={erreur} />
        </div>
      ) : null}
      {statut.statut_demande === "rejetee" && statut.motif_rejet ? (
        <div className="mt-4 rounded-2xl border border-bordure bg-marine-50 p-4 text-sm text-marine-700">
          <span className="font-bold">
            Demande rejetée — {statut.motif_rejet}
          </span>
          <span className="mt-1 block text-xs">
            Corrige le point indiqué puis redépose ta pièce ci-dessous.
          </span>
        </div>
      ) : null}

      <div className="mt-5 space-y-4">
        {/* 1. Numéro de téléphone — vérification OTP en direct */}
        <div className="rounded-2xl border border-bordure p-4 sm:p-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <div className="flex items-center gap-2">
                <p className="text-sm font-bold text-marine-900">
                  1. Numéro de téléphone
                </p>
                {telephoneOk ? (
                  <Pastille variante="ok">Vérifié</Pastille>
                ) : (
                  <Pastille variante="attente">Non vérifié</Pastille>
                )}
              </div>
              <p className="mt-1 text-xs leading-relaxed text-texte-doux">
                {statut.telephone.explication}
              </p>
            </div>
            {!telephoneOk && !codeEnvoye ? (
              <button
                type="button"
                onClick={() => envoyerCode.mutate()}
                disabled={envoyerCode.isPending}
                className="shrink-0 rounded-xl bg-sarcelle-600 px-4 py-2 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {envoyerCode.isPending ? "Envoi…" : "Recevoir le code"}
              </button>
            ) : null}
          </div>
          {codeEnvoye ? (
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <input
                inputMode="numeric"
                maxLength={6}
                value={code}
                onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
                placeholder="Code à 6 chiffres"
                className="w-40 rounded-xl border border-bordure bg-white px-3 py-2 text-center text-sm font-bold tracking-[0.2em] text-marine-900 focus:outline-none focus:ring-2 focus:ring-sarcelle-500"
              />
              <button
                type="button"
                onClick={() => confirmerCode.mutate()}
                disabled={confirmerCode.isPending || code.length !== 6}
                className="rounded-xl bg-sarcelle-600 px-4 py-2 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {confirmerCode.isPending ? "Vérification…" : "Confirmer"}
              </button>
              <button
                type="button"
                onClick={() => {
                  setCodeEnvoye(false);
                  setCode("");
                  setNoteDev("");
                }}
                className="rounded-xl border border-bordure bg-white px-4 py-2 text-sm font-bold text-marine-700 transition hover:bg-marine-50"
              >
                Annuler
              </button>
              {noteDev ? (
                <span className="text-xs text-texte-doux">
                  Mode développement — code :{" "}
                  <span className="font-bold text-marine-900">{noteDev}</span>
                </span>
              ) : null}
            </div>
          ) : null}
        </div>

        {/* 2. Identité vérifiée — dépôt de pièce, décision par l'équipe */}
        <div className="rounded-2xl border border-bordure p-4 sm:p-5">
          <div className="flex items-center gap-2">
            <p className="text-sm font-bold text-marine-900">
              2. Identité vérifiée
            </p>
            {identiteOk ? (
              <Pastille variante="ok">Vérifiée</Pastille>
            ) : (
              <Pastille variante="attente">Non vérifiée</Pastille>
            )}
          </div>
          <p className="mt-1 text-xs leading-relaxed text-texte-doux">
            {statut.identite.explication}
            {statut.id_type ? " (pièce déposée : " + statut.id_type + ")" : ""}
          </p>
          {statut.statut_demande === "en_attente" && !identiteOk ? (
            <p className="mt-2 text-xs font-bold text-marine-700">
              Demande déposée (
              {LIBELLES_DEMANDE[statut.statut_demande] ?? statut.statut_demande}
              ) — la décision apparaîtra ici.
            </p>
          ) : null}
          {!identiteOk && statut.statut_demande !== "en_attente" ? (
            <form
              className="mt-4 space-y-3"
              onSubmit={(e) => {
                e.preventDefault();
                deposerDemande.mutate();
              }}
            >
              <div className="flex flex-wrap items-center gap-3">
                <select
                  value={typePiece}
                  onChange={(e) => setTypePiece(e.target.value)}
                  className="rounded-xl border border-bordure bg-white px-3 py-2 text-sm font-medium text-marine-900 focus:outline-none focus:ring-2 focus:ring-sarcelle-500"
                >
                  {TYPES_PIECE.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </select>
                <input
                  key={jetonFichier}
                  type="file"
                  accept="image/*,application/pdf"
                  onChange={(e) =>
                    setFichier(e.target.files ? e.target.files[0] : null)
                  }
                  className="block w-full max-w-xs text-xs text-texte-doux file:mr-3 file:cursor-pointer file:rounded-lg file:border-0 file:bg-marine-50 file:px-3 file:py-2 file:text-xs file:font-bold file:text-marine-700"
                />
              </div>
              {fichier ? (
                <p className="text-xs text-texte-doux">
                  Fichier choisi : {fichier.name}
                </p>
              ) : null}
              <button
                type="submit"
                disabled={deposerDemande.isPending}
                className="rounded-xl bg-sarcelle-600 px-4 py-2 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {deposerDemande.isPending
                  ? "Envoi…"
                  : "Déposer ma demande de vérification"}
              </button>
            </form>
          ) : null}
        </div>

        {/* 3. Boutique contrôlée — décision par l'équipe après création */}
        <div className="rounded-2xl border border-bordure p-4 sm:p-5">
          <div className="flex items-center gap-2">
            <p className="text-sm font-bold text-marine-900">
              3. Boutique contrôlée
            </p>
            {boutiqueOk ? (
              <Pastille variante="ok">Contrôlée</Pastille>
            ) : (
              <Pastille variante="attente">Non contrôlée</Pastille>
            )}
          </div>
          <p className="mt-1 text-xs leading-relaxed text-texte-doux">
            {statut.boutique_controlee.explication}
          </p>
          {!statut.boutique_nom ? (
            <p className="mt-2 text-xs text-texte-doux">
              Crée d&apos;abord ta boutique : ce niveau sera contrôlé après sa
              création.
            </p>
          ) : statut.boutique_statut ? (
            <p className="mt-2 text-xs text-texte-doux">
              Statut de ta boutique :{" "}
              <span className="font-bold text-marine-900">
                {LIBELLES_BOUTIQUE[statut.boutique_statut] ??
                  statut.boutique_statut}
              </span>
            </p>
          ) : null}
        </div>
      </div>
    </section>
  );
}
