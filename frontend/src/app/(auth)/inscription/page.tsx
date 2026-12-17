"use client";

// Lot 5 — page inscription redessinée : cartes de rôle cliquables
// (acheteur / vendeur) puis formulaire d'inscription.
// Logique du lot 4b conservée : une seule mutation TanStack
// (inscription puis connexion automatique, profil placé en cache).

import Link from "next/link";
import { FormEvent, useState } from "react";
import { useInscription, useProfil } from "@/hooks/useAuth";
import DispositionAuth from "@/components/auth/DispositionAuth";
import { BanniereErreur, BanniereSucces, Champ } from "@/components/auth/Champ";
import ChampTelephone from "@/components/auth/ChampTelephone";

type Role = "acheteur" | "vendeur";

const ROLES: {
  valeur: Role;
  titre: string;
  detail: string;
  icone: React.ReactNode;
}[] = [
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
      { onSuccess: () => setPassword("") },
    );
  }

  return (
    <DispositionAuth
      titre={
        utilisateur ? "Bienvenue chez Hoolaare Shop" : "Rejoindre Hoolaare Shop"
      }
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
                Prochaine étape : créez votre boutique pour publier vos
                produits.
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
              Je m&apos;inscris comme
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
            <ChampTelephone
              label="Téléphone (facultatif)"
              aide="Choisissez votre pays puis tapez le numéro — l'indicatif s'ajoute seul."
              value={phone}
              onChange={setPhone}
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
            En créant un compte, vous acceptez les conditions d&apos;utilisation
            de Hoolaare Shop : intermédiation, paiement protégé et litiges.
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
