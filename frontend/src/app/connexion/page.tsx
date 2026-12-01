"use client";

// Lot 5 — page connexion redessinée : disposition auth partagée,
// identifiant (nom d'utilisateur ou téléphone) + mot de passe.
// La logique reste celle du lot 4b : mutations TanStack, profil issu
// du cache ['profil'], vérification OTP intégrée pour un compte non
// vérifié. Aucun état réseau local.

import Link from "next/link";
import { FormEvent, useState } from "react";
import {
  useConnexion,
  useDeconnexion,
  useDemandeOtp,
  useProfil,
  useVerificationOtp,
} from "@/hooks/useAuth";
import DispositionAuth from "@/components/auth/DispositionAuth";
import {
  BanniereErreur,
  BanniereSucces,
  Champ,
  ChampCode,
} from "@/components/auth/Champ";

export default function PageConnexion() {
  const { data: utilisateur } = useProfil();
  const connexionM = useConnexion();
  const deconnexionM = useDeconnexion();
  const demandeOtpM = useDemandeOtp();
  const verificationOtpM = useVerificationOtp();

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [otpCode, setOtpCode] = useState("");

  const occupe = connexionM.isPending;
  const erreur = connexionM.error?.message ?? "";

  const otpMessage = demandeOtpM.data
    ? demandeOtpM.data.detail +
      (demandeOtpM.data.code_dev
        ? " Code de développement : " + demandeOtpM.data.code_dev
        : " (code envoyé par SMS)")
    : "";
  const otpErreur = verificationOtpM.error?.message ?? "";

  function seConnecter(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    connexionM.mutate(
      { username, password },
      { onSuccess: () => setPassword("") }
    );
  }

  function recevoirCode() {
    if (!utilisateur) return;
    demandeOtpM.mutate(utilisateur.username);
  }

  function validerCode(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!utilisateur) return;
    verificationOtpM.mutate(
      { identifiant: utilisateur.username, code: otpCode },
      { onSuccess: () => setOtpCode("") }
    );
  }

  function sortir() {
    deconnexionM.mutate();
    setUsername("");
    setPassword("");
  }

  return (
    <DispositionAuth
      titre={utilisateur ? "Vous êtes connecté" : "Content de vous revoir"}
      sousTitre={
        utilisateur
          ? "Votre session est active — elle est partagée par tout le site."
          : "Nom d'utilisateur ou téléphone + mot de passe. Un code OTP vérifie votre numéro."
      }
    >
      {utilisateur ? (
        <div className="mt-8 space-y-4">
          <div className="rounded-2xl border border-bordure bg-marine-50 p-5">
            <div className="flex flex-wrap items-center gap-3">
              <span className="flex h-10 w-10 items-center justify-center rounded-full bg-marine-700 text-sm font-extrabold uppercase text-white">
                {utilisateur.username.slice(0, 1)}
              </span>
              <div className="min-w-0">
                <p className="truncate text-sm font-extrabold text-marine-900">
                  {utilisateur.username}
                </p>
                <div className="mt-1 flex flex-wrap gap-2">
                  <span className="rounded-full bg-marine-100 px-2.5 py-0.5 text-xs font-bold text-marine-700">
                    {utilisateur.role}
                  </span>
                  {utilisateur.is_phone_verified ? (
                    <span className="rounded-full bg-sarcelle-50 px-2.5 py-0.5 text-xs font-bold text-sarcelle-700">
                      Téléphone vérifié
                    </span>
                  ) : (
                    <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-bold text-amber-800">
                      Téléphone non vérifié
                    </span>
                  )}
                </div>
              </div>
            </div>
          </div>

          {utilisateur.role === "vendeur" ? (
            <Link
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-sarcelle-600 px-4 py-3 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
              href="/vendeur"
            >
              Aller à mon espace vendeur
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth={2}
                strokeLinecap="round"
                strokeLinejoin="round"
                className="h-4 w-4"
                aria-hidden="true"
              >
                <path d="M13.5 4.5L21 12m0 0l-7.5 7.5M21 12H3" />
              </svg>
            </Link>
          ) : (
            <Link
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-sarcelle-600 px-4 py-3 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
              href="/"
            >
              Retour au catalogue
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth={2}
                strokeLinecap="round"
                strokeLinejoin="round"
                className="h-4 w-4"
                aria-hidden="true"
              >
                <path d="M13.5 4.5L21 12m0 0l-7.5 7.5M21 12H3" />
              </svg>
            </Link>
          )}

          {!utilisateur.is_phone_verified ? (
            <div className="rounded-2xl border border-bordure p-5">
              <p className="text-sm font-extrabold text-marine-900">
                Vérifier mon téléphone
              </p>
              <p className="mt-1 text-xs text-texte-doux">
                Un code à 6 chiffres sécurise vos commandes et vos paiements.
              </p>
              <div className="mt-4 space-y-3">
                <button
                  type="button"
                  onClick={recevoirCode}
                  className="inline-flex w-full items-center justify-center rounded-xl border border-marine-200 bg-white px-4 py-2.5 text-sm font-bold text-marine-700 transition hover:bg-marine-50"
                >
                  Recevoir un code OTP
                </button>
                {otpMessage ? <BanniereSucces message={otpMessage} /> : null}
                {otpErreur ? <BanniereErreur message={otpErreur} /> : null}
                <form
                  onSubmit={validerCode}
                  className="flex items-end gap-3"
                >
                  <div className="flex-1">
                    <ChampCode
                      placeholder="Code à 6 chiffres"
                      value={otpCode}
                      maxLength={6}
                      inputMode="numeric"
                      onChange={(e) => setOtpCode(e.target.value)}
                    />
                  </div>
                  <button
                    className="inline-flex items-center justify-center rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white transition hover:bg-sarcelle-700"
                    type="submit"
                  >
                    Vérifier
                  </button>
                </form>
                {verificationOtpM.data ? (
                  <BanniereSucces message={verificationOtpM.data} />
                ) : null}
              </div>
            </div>
          ) : null}

          <button
            type="button"
            onClick={sortir}
            className="inline-flex w-full items-center justify-center rounded-xl border border-bordure bg-white px-4 py-2.5 text-sm font-bold text-marine-700 transition hover:bg-marine-50"
          >
            Se déconnecter
          </button>
        </div>
      ) : (
        <form className="mt-8 space-y-5" onSubmit={seConnecter}>
          {erreur ? <BanniereErreur message={erreur} /> : null}
          <Champ
            label="Nom d'utilisateur ou téléphone"
            autoComplete="username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
          />
          <Champ
            label="Mot de passe"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
          <button
            className="inline-flex w-full items-center justify-center rounded-xl bg-sarcelle-600 px-4 py-3 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700 disabled:cursor-not-allowed disabled:opacity-50"
            type="submit"
            disabled={occupe}
          >
            {occupe ? "Connexion..." : "Se connecter"}
          </button>
          <p className="text-center text-sm text-texte-doux">
            Pas encore de compte ?{" "}
            <Link
              href="/inscription"
              className="font-bold text-sarcelle-700 hover:text-sarcelle-800 hover:underline"
            >
              Créer un compte
            </Link>
          </p>
        </form>
      )}
    </DispositionAuth>
  );
}
