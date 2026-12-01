# -*- coding: utf-8 -*-
"""
lot5.py — Lot 5 : refonte visuelle des pages connexion + inscription
(disposition auth partagée, cartes de rôle, tokens navy/teal).

À placer À LA RACINE du monorepo (~/Desktop/ecommerce/hoolaare-shop/) puis :

    python lot5.py
    cd frontend
    npm run build
    git add -A
    git commit -m "lot 5: refonte connexion + inscription (cartes de rôle)"
    git push

PRÉREQUIS : le Lot 4b doit être appliqué AVANT (ton lot4.py actuel —
la version TanStack). Si ce n'est pas déjà fait :
    python lot4.py && cd frontend && npm install && cd ..
Le script lot5.py n'ajoute AUCUNE dépendance npm.

Ce que le script fait (chaque fichier écrasé est gardé en .bak ; re-run
sans danger — tout ce qui est déjà à jour est ignoré) :

  NOUVEAUX FICHIERS
    src/components/auth/DispositionAuth.tsx
        disposition partagée des pages d'authentification : carte double
        colonne — panneau de marque marine (signature du CDC « Achetez
        sereinement. Vendez en confiance. » + 3 points de confiance) et
        zone formulaire ; compact sur mobile (lg:grid-cols).
    src/components/auth/Champ.tsx
        champ de saisie unique (focus sarcelle en anneau), champ code OTP
        (chiffres espacés), bannières erreur/succès réutilisables.

  FICHIERS REMPLACÉS (logique TanStack du lot 4b conservée à l'identique)
    src/app/connexion/page.tsx
        disposition auth, titre dynamique (visiteur/connecté), carte
        connectée restylée (avatar, badge rôle, badge téléphone),
        bloc OTP restylé, CTA par rôle.
    src/app/inscription/page.tsx
        CARTES DE RÔLE cliquables acheteur/vendeur (icône, détail, état
        sélectionné sarcelle + badge de check), bouton d'envoi adapté au
        rôle (« Créer mon compte vendeur »), mention des conditions.

  ÉDITION CHIRURGICALE
    src/app/hoolaare.css   commentaire : ces classes ne servent plus
                           qu'à l'espace vendeur (migration lot 6).

  La logique réseau ne change PAS : même hook useAuth/useProfil,
  mêmes mutations — seul le rendu change. L'identité visuelle reste
  marine #1F3A5F / sarcelle #0E7C7B (design system CDC).
"""
import shutil
from pathlib import Path

RACINE = Path(__file__).resolve().parent

# ---------------------------------------------------------------- contenus
DISPOSITION = r'''"use client";

// Lot 5 — disposition partagée des pages d'authentification.
// Carte double colonne : panneau de marque marine (gauche, compact sur
// mobile) + zone de formulaire (droite). Les pages passent leur titre
// et leur formulaire en children — aucune logique réseau ici.

import Link from "next/link";
import { NOM_APPLICATION, SLOGAN } from "@/config";

const POINTS_CONFIANCE = [
  {
    titre: "Paiement sous séquestre",
    detail: "Vos fonds restent protégés jusqu'à la confirmation de livraison.",
  },
  {
    titre: "Vendeurs vérifiés",
    detail: "Les boutiques sont contrôlées avant de pouvoir vendre.",
  },
  {
    titre: "Livraison suivie",
    detail: "Chaque étape laisse une preuve horodatée.",
  },
];

function LogoPanneau() {
  return (
    <Link href="/" className="inline-flex items-center gap-2.5">
      <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-sarcelle-600 text-white shadow-md shadow-sarcelle-950/30">
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={1.8}
          strokeLinecap="round"
          strokeLinejoin="round"
          className="h-5 w-5"
          aria-hidden="true"
        >
          <path d="M15.75 10.5V6a3.75 3.75 0 1 0-7.5 0v4.5" />
          <path d="M19.606 8.507l1.36 12.093A1.125 1.125 0 0 1 19.85 21.8H4.15a1.125 1.125 0 0 1-1.117-1.2l1.36-12.093A1.125 1.125 0 0 1 5.51 7.5h12.98c.576 0 1.059.435 1.117 1.007Z" />
        </svg>
      </span>
      <span className="text-lg font-extrabold tracking-tight text-white">
        Hoolaare
        <span className="text-sarcelle-400">&nbsp;Shop</span>
      </span>
    </Link>
  );
}

interface ProprietesDispositionAuth {
  titre: string;
  sousTitre: string;
  children: React.ReactNode;
}

export default function DispositionAuth({
  titre,
  sousTitre,
  children,
}: ProprietesDispositionAuth) {
  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-8 sm:py-12">
      <div className="overflow-hidden rounded-3xl border border-bordure bg-white shadow-xl shadow-marine-900/5 lg:grid lg:grid-cols-[5fr_6fr]">
        {/* Panneau de marque — bande marine, signature du CDC */}
        <aside className="relative overflow-hidden bg-marine-700 p-7 sm:p-10 lg:p-12">
          <div
            className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-sarcelle-500/20 blur-2xl"
            aria-hidden="true"
          />
          <div
            className="pointer-events-none absolute -bottom-28 -left-20 h-72 w-72 rounded-full bg-marine-500/40 blur-2xl"
            aria-hidden="true"
          />

          <div className="relative">
            <LogoPanneau />
            <p className="mt-5 max-w-sm text-xl font-extrabold leading-snug text-white sm:text-2xl">
              Achetez sereinement.
              <br />
              Vendez en confiance.
            </p>

            <ul className="mt-8 space-y-4 sm:mt-10">
              {POINTS_CONFIANCE.map((point) => (
                <li key={point.titre} className="flex gap-3">
                  <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-sarcelle-500/25 text-sarcelle-300">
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
                  </span>
                  <div>
                    <p className="text-sm font-bold text-white">{point.titre}</p>
                    <p className="mt-0.5 text-sm leading-snug text-marine-100/90">
                      {point.detail}
                    </p>
                  </div>
                </li>
              ))}
            </ul>

            <p className="mt-8 hidden text-xs text-marine-200/70 lg:block">
              {NOM_APPLICATION} — {SLOGAN.toLowerCase()}.
            </p>
          </div>
        </aside>

        {/* Zone de formulaire */}
        <div className="p-6 sm:p-10 lg:p-12">
          <h1 className="text-2xl font-extrabold tracking-tight text-marine-900">
            {titre}
          </h1>
          <p className="mt-1.5 text-sm leading-snug text-texte-doux">
            {sousTitre}
          </p>
          {children}
        </div>
      </div>
    </div>
  );
}
'''

CHAMP = r'''"use client";

// Lot 5 — champ de formulaire réutilisable des pages d'authentification.
// Un seul style de saisie dans tout le projet : bordure douce, focus
// sarcelle en anneau, placeholders discrets.

import { forwardRef } from "react";

interface ProprietesChamp
  extends React.InputHTMLAttributes<HTMLInputElement> {
  label: string;
  aide?: string;
}

export const Champ = forwardRef<HTMLInputElement, ProprietesChamp>(
  function Champ({ label, aide, ...props }, ref) {
    return (
      <label className="block">
        <span className="mb-1.5 block text-sm font-bold text-marine-900">
          {label}
        </span>
        <input
          ref={ref}
          {...props}
          className="w-full rounded-xl border border-bordure bg-white px-4 py-2.5 text-sm text-marine-900 transition placeholder:text-texte-doux/60 focus:border-sarcelle-600 focus:outline-none focus:ring-4 focus:ring-sarcelle-600/15"
        />
        {aide ? (
          <span className="mt-1 block text-xs text-texte-doux">{aide}</span>
        ) : null}
      </label>
    );
  }
);

// Variante zone de saisieOTP : lettres espacées, centré.
export const ChampCode = forwardRef<
  HTMLInputElement,
  React.InputHTMLAttributes<HTMLInputElement>
>(function ChampCode(props, ref) {
  return (
    <input
      ref={ref}
      {...props}
      className="w-full rounded-xl border border-bordure bg-white px-4 py-2.5 text-center text-lg font-bold tracking-[0.4em] text-marine-900 transition placeholder:font-normal placeholder:tracking-normal placeholder:text-texte-doux/60 focus:border-sarcelle-600 focus:outline-none focus:ring-4 focus:ring-sarcelle-600/15"
    />
  );
});

// Bannière d'erreur sémantique (rouge discret, coins doux).
export function BanniereErreur({ message }: { message: string }) {
  return (
    <p
      role="alert"
      className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-semibold text-red-800"
    >
      {message}
    </p>
  );
}

// Bannière de succès aux couleurs de la marque.
export function BanniereSucces({ message }: { message: string }) {
  return (
    <p
      role="status"
      className="rounded-xl border border-sarcelle-200 bg-sarcelle-50 px-4 py-3 text-sm font-semibold text-sarcelle-800"
    >
      {message}
    </p>
  );
}
'''

CONNEXION = r'''"use client";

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
'''

INSCRIPTION = r'''"use client";

// Lot 5 — page inscription redessinée : cartes de rôle cliquables
// (acheteur / vendeur) puis formulaire d'inscription.
// Logique du lot 4b conservée : une seule mutation TanStack
// (inscription puis connexion automatique, profil placé en cache).

import Link from "next/link";
import { FormEvent, useState } from "react";
import { useInscription, useProfil } from "@/hooks/useAuth";
import DispositionAuth from "@/components/auth/DispositionAuth";
import {
  BanniereErreur,
  BanniereSucces,
  Champ,
} from "@/components/auth/Champ";

type Role = "acheteur" | "vendeur";

const ROLES: { valeur: Role; titre: string; detail: string; icone: React.ReactNode }[] = [
  {
    valeur: "acheteur",
    titre: "Acheteur",
    detail: "Commandez, payez protégé, suivez votre livraison.",
    icone: (
      <svg
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth={1.7}
        strokeLinecap="round"
        strokeLinejoin="round"
        className="h-6 w-6"
        aria-hidden="true"
      >
        <path d="M15.75 10.5V6a3.75 3.75 0 1 0-7.5 0v4.5" />
        <path d="M19.606 8.507l1.36 12.093A1.125 1.125 0 0 1 19.85 21.8H4.15a1.125 1.125 0 0 1-1.117-1.2l1.36-12.093A1.125 1.125 0 0 1 5.51 7.5h12.98c.576 0 1.059.435 1.117 1.007Z" />
      </svg>
    ),
  },
  {
    valeur: "vendeur",
    titre: "Vendeur",
    detail: "Ouvrez votre boutique et vendez sans stock à gérer.",
    icone: (
      <svg
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth={1.7}
        strokeLinecap="round"
        strokeLinejoin="round"
        className="h-6 w-6"
        aria-hidden="true"
      >
        <path d="M13.5 21v-7.5a.75.75 0 01.75-.75h3a.75.75 0 01.75.75V21m-4.5 0H2.36m11.14 0H18m0 0h3.64m-1.39 0V9.349m-16.5 11.65V9.35m0 0a3.001 3.001 0 003.75-.615A3.001 3.001 0 009.75 9.75c.896 0 1.7-.393 2.25-1.016a3.001 3.001 0 002.25 1.016c.896 0 1.7-.393 2.25-1.016a3.001 3.001 0 003.75.614m-16.5 0a3.004 3.004 0 01-.621-4.72L4.318 3.44A1.5 1.5 0 015.378 3h13.243a1.5 1.5 0 011.06.44l1.19 1.189a3 3 0 01-.621 4.72" />
      </svg>
    ),
  },
];

export default function PageInscription() {
  const inscriptionM = useInscription();
  const { data: utilisateur } = useProfil();

  const [role, setRole] = useState<Role>("acheteur");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");

  const occupe = inscriptionM.isPending;
  const erreur = inscriptionM.error?.message ?? "";

  function soumettre(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    inscriptionM.mutate(
      { username, password, role, email, phone },
      { onSuccess: () => setPassword("") }
    );
  }

  return (
    <DispositionAuth
      titre={utilisateur ? "Bienvenue chez Hoolaare Shop" : "Rejoindre Hoolaare Shop"}
      sousTitre={
        utilisateur
          ? "Votre compte est créé et vous êtes connecté."
          : "Choisissez votre rôle, puis créez votre compte en une minute. Le rôle « admin » ne s'obtient que via l'interface d'administration."
      }
    >
      {utilisateur ? (
        <div className="mt-8 space-y-4">
          <BanniereSucces
            message={"Compte créé — bienvenue " + utilisateur.username + " !"}
          />
          {utilisateur.role === "vendeur" ? (
            <>
              <p className="text-sm text-texte-doux">
                Prochaine étape : créez votre boutique pour publier vos produits.
              </p>
              <Link
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-sarcelle-600 px-4 py-3 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
                href="/vendeur"
              >
                Créer ma boutique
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
            </>
          ) : (
            <Link
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-sarcelle-600 px-4 py-3 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
              href="/"
            >
              Aller au catalogue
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
        </div>
      ) : (
        <form className="mt-8 space-y-5" onSubmit={soumettre}>
          {erreur ? <BanniereErreur message={erreur} /> : null}

          {/* Cartes de rôle — le cœur du choix acheteur / vendeur */}
          <fieldset>
            <legend className="mb-2 block text-sm font-bold text-marine-900">
              Je m'inscris comme
            </legend>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {ROLES.map((r) => {
                const actif = role === r.valeur;
                return (
                  <button
                    key={r.valeur}
                    type="button"
                    aria-pressed={actif}
                    onClick={() => setRole(r.valeur)}
                    className={
                      "relative flex flex-col gap-2 rounded-2xl border p-4 text-left transition " +
                      (actif
                        ? "border-sarcelle-600 bg-sarcelle-50 ring-2 ring-sarcelle-600/30"
                        : "border-bordure bg-white hover:border-marine-300 hover:bg-marine-50/60")
                    }
                  >
                    {actif ? (
                      <span className="absolute right-3 top-3 flex h-5 w-5 items-center justify-center rounded-full bg-sarcelle-600 text-white">
                        <svg
                          viewBox="0 0 24 24"
                          fill="none"
                          stroke="currentColor"
                          strokeWidth={3}
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          className="h-3 w-3"
                          aria-hidden="true"
                        >
                          <path d="M4.5 12.75l6 6 9-13.5" />
                        </svg>
                      </span>
                    ) : null}
                    <span
                      className={
                        "flex h-11 w-11 items-center justify-center rounded-xl " +
                        (actif
                          ? "bg-sarcelle-600 text-white"
                          : "bg-marine-50 text-marine-700")
                      }
                    >
                      {r.icone}
                    </span>
                    <span className="text-sm font-extrabold text-marine-900">
                      {r.titre}
                    </span>
                    <span className="text-xs leading-snug text-texte-doux">
                      {r.detail}
                    </span>
                  </button>
                );
              })}
            </div>
          </fieldset>

          <Champ
            label="Nom d'utilisateur"
            autoComplete="username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
          />
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
            <Champ
              label="Email (facultatif)"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
            <Champ
              label="Téléphone (facultatif)"
              autoComplete="tel"
              placeholder="+221770000001"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
            />
          </div>
          <Champ
            label="Mot de passe"
            type="password"
            autoComplete="new-password"
            aide="8 caractères minimum, majuscule + chiffre conseillés."
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            minLength={8}
          />
          <button
            className="inline-flex w-full items-center justify-center rounded-xl bg-sarcelle-600 px-4 py-3 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700 disabled:cursor-not-allowed disabled:opacity-50"
            type="submit"
            disabled={occupe}
          >
            {occupe
              ? "Création..."
              : "Créer mon compte " +
                (role === "vendeur" ? "vendeur" : "acheteur")}
          </button>
          <p className="text-center text-xs leading-relaxed text-texte-doux">
            En créant un compte, vous acceptez les conditions d'utilisation de
            Hoolaare Shop : intermédiation, paiement protégé et litiges.
          </p>
          <p className="text-center text-sm text-texte-doux">
            Déjà inscrit ?{" "}
            <Link
              href="/connexion"
              className="font-bold text-sarcelle-700 hover:text-sarcelle-800 hover:underline"
            >
              Se connecter
            </Link>
          </p>
        </form>
      )}
    </DispositionAuth>
  );
}
'''

CONTENTS_PAR_CHEMIN = {
    "components/auth/DispositionAuth.tsx": DISPOSITION,
    "components/auth/Champ.tsx": CHAMP,
    "app/connexion/page.tsx": CONNEXION,
    "app/inscription/page.tsx": INSCRIPTION,
}

NOTE_HOOLAARE_ANCIENNE = "les pages pas encore migrées (lots 5 et 6)."
NOTE_HOOLAARE_NOUVELLE = "la page espace vendeur (migration lot 6)."

# ---------------------------------------------------------------- outils
def trouver_front():
    for nom in ("frontend", "front", "web"):
        dossier = RACINE / nom
        fichier = dossier / "package.json"
        if fichier.exists() and '"next"' in fichier.read_text(encoding="utf-8"):
            return dossier
    for dossier in sorted(RACINE.iterdir()):
        fichier = dossier / "package.json"
        if dossier.is_dir() and fichier.exists() and '"next"' in fichier.read_text(encoding="utf-8"):
            return dossier
    return None


def trouver_base_app(front):
    """Code App Router dans app/ ou src/app/."""
    if (front / "app").is_dir():
        return front
    if (front / "src" / "app").is_dir():
        return front / "src"
    return None


def ecrire(chemin, contenu):
    if chemin.exists() and chemin.read_text(encoding="utf-8") == contenu:
        print(f"[SKIP] {chemin.relative_to(RACINE)} — déjà à jour")
        return
    chemin.parent.mkdir(parents=True, exist_ok=True)
    bak = chemin.with_suffix(chemin.suffix + ".bak")
    if chemin.exists():
        if not bak.exists():
            shutil.copy2(chemin, bak)  # garde TOUJOURS la version d'origine
        note = "(ancien gardé en .bak)"
    else:
        note = "(nouveau)"
    chemin.write_text(contenu, encoding="utf-8")
    print(f"[OK] {chemin.relative_to(RACINE)} — {len(contenu)} caractères {note}")


def remplacer(chemin, ancien, nouveau):
    """Édition chirurgicale avec vérification d'ancre unique."""
    if not chemin.exists():
        print(f"[ATTENTION] {chemin.relative_to(RACINE)} absent — édition ignorée")
        return
    texte = chemin.read_text(encoding="utf-8")
    if nouveau in texte:
        print(f"[SKIP] {chemin.relative_to(RACINE)} — édition déjà appliquée")
        return
    n = texte.count(ancien)
    if n != 1:
        raise SystemExit(
            f"[ERREUR] {chemin.relative_to(RACINE)} : l'ancien bloc apparaît {n} fois"
            f" (attendu 1). Le fichier a peut-être été modifié hors lot.py.\n"
            f"---- bloc attendu ----\n{ancien[:200]}"
        )
    chemin.write_text(texte.replace(ancien, nouveau), encoding="utf-8")
    print(f"[OK] {chemin.relative_to(RACINE)} — édition appliquée")


def main():
    print(f"Racine du monorepo : {RACINE}\n")

    front = trouver_front()
    if front is None:
        print("[ATTENTION] dossier front introuvable (package.json sans 'next').")
        raise SystemExit(1)
    base = trouver_base_app(front)
    if base is None:
        print(f"[ATTENTION] ni {front.name}/app/ ni {front.name}/src/app/ introuvables.")
        raise SystemExit(1)
    print(f"Front détecté : {front} (code App Router : {base.relative_to(front)}/)\n")

    # 0. garde-fou : les hooks TanStack du lot 4b doivent être présents
    hooks = base / "hooks/useAuth.ts"
    if hooks.exists() and "useQueryClient" in hooks.read_text(encoding="utf-8"):
        print("Prérequis lot 4b détecté (hooks TanStack) : OK\n")
    else:
        print("[ATTENTION] hooks TanStack absents — applique d'abord ton lot4.py :")
        print("           python lot4.py && cd frontend && npm install && cd ..\n")

    # 1. fichiers nouveaux / remplacés
    for dest, contenu in CONTENTS_PAR_CHEMIN.items():
        ecrire(base / dest, contenu)
    print()

    # 2. édition chirurgicale du commentaire hoolaare.css
    remplacer(base / "app/hoolaare.css", NOTE_HOOLAARE_ANCIENNE, NOTE_HOOLAARE_NOUVELLE)

    print()
    print("=" * 62)
    print("Lot 5 appliqué. Étapes suivantes :")
    print("  cd frontend")
    print("  npm run build      # vérification TypeScript + build de prod")
    print("  npm run dev        # http://localhost:3000")
    print("  git add -A")
    print('  git commit -m "lot 5: refonte connexion + inscription (cartes de rôle)"')
    print("  git push")
    print("Le backend doit tourner : python manage.py runserver (port 8000)")
    print("=" * 62)


if __name__ == "__main__":
    main()