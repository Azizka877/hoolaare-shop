"use client";


import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import PopoverNotifications from "@/components/layout/PopoverNotifications";
import { useAuth } from "@/hooks/useAuth";
import { usePanier } from "@/hooks/usePanier";
import { usePanierInvite } from "@/lib/panierInvite";
import { useConversations } from "@/hooks/useChat";
import type { RoleUtilisateur } from "@/types";

const LIBELLES_ROLE: Record<string, string> = {
  acheteur: "Acheteur",
  vendeur: "Vendeur",
  admin: "Admin",
};

function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <Link href="/" className="flex items-center gap-2.5">
      <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-sarcelle-600 text-white shadow-md shadow-sarcelle-600/30">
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
      {!compact && (
        <span className="text-lg font-extrabold tracking-tight text-white">
          Hoolaare
          <span className="text-sarcelle-400">&nbsp;Shop</span>
        </span>
      )}
    </Link>
  );
}

const CLASSES_LIEN = (actif: boolean) =>
  "rounded-lg px-3 py-1.5 text-sm font-semibold whitespace-nowrap transition " +
  (actif
    ? "bg-white/15 text-white"
    : "text-white/80 hover:bg-white/10 hover:text-white");

export default function EnTete() {
  const { utilisateur, statut, seDeconnecter } = useAuth();
  const panierQ = usePanier();
  // Feuille de route 3.3 : le badge affiche le panier serveur du compte
  // connecté ET le panier d'invité du visiteur (les deux coexistent :
  // un visiteur qui se connecte garde son local jusqu'à sa commande).
  // usePanierInvite est un useSyncExternalStore : le badge réagit tout
  // de suite à un ajout local (même mécanisme que le panier serveur).
  const articlesInvites = usePanierInvite();
  const nbInvites = articlesInvites.reduce((n, a) => n + a.quantite, 0);
  const nbArticles = (panierQ.data?.nb_articles ?? 0) + nbInvites;
  const [menuOuvert, setMenuOuvert] = useState(false);
  const chemin = usePathname();
  const router = useRouter();

  const estConnecte = statut === "connecte" && utilisateur !== null;

  // Lot 18 — badge de l'enveloppe : somme des messages non lus, avec
  // le même polling 15 s que la page /messages ; ne sonde que si
  // connecté (option `enabled` ajoutée au hook dans ce lot).
  const conversationsQ = useConversations({ enabled: estConnecte });
  const nbNonLus = (conversationsQ.data ?? []).reduce(
    (total, conversation) => total + conversation.non_lus,
    0,
  );

  // Lot 17 — pages publiques (CDC §15) : l'annuaire des boutiques est
  // visible des visiteurs comme des connectés, en tête de liste.
  // Lot 18 — navbar épurée : « Comment ça marche » reste au pied de
  // page et sur l'accueil ; « Messages » sort de la liste texte —
  // icône enveloppe à badge côté bureau, entrée dédiée en mobile.
  // Favoris suit le même traitement : « Favoris » ne figure plus dans
  // la liste texte (il y doublonnait avec l'icône cœur côté bureau et
  // avec l'entrée « Mes favoris » du menu mobile) — un seul point
  // d'entrée par support : icône cœur au bureau, entrée dédiée en mobile.
  const liens: { href: string; libelle: string }[] = [
    { href: "/", libelle: "Catalogue" },
    { href: "/boutiques", libelle: "Boutiques" },
  ];
  if (estConnecte) {
    liens.push({ href: "/commandes", libelle: "Mes commandes" });
    // Gamification (3.7) : points de fidélité + parrainage.
    liens.push({ href: "/points", libelle: "Mes points" });
  }
  if (utilisateur?.role === "vendeur") {
    liens.push({ href: "/vendeur", libelle: "Espace vendeur" });
  }
  // Lot 15 — console d'administration (RG-10) : lien réservé aux admins.
  if (utilisateur?.role === "admin") {
    liens.push({ href: "/admin", libelle: "Administration" });
  }

  function deconnecter() {
    setMenuOuvert(false);
    seDeconnecter();
    router.push("/");
  }

  const badgeCompteur = (n: number) => (
    <span className="absolute -right-1.5 -top-1.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-sarcelle-600 px-1 text-[10px] font-extrabold leading-none text-white">
      {n > 99 ? "99+" : n}
    </span>
  );

  return (
    <>
      {/* Lot 9b — bandeau de confiance (maquettes) : rappel permanent que
          les fonds ne partent qu'après la validation de l'acheteur. */}
      <div className="bg-marine-900 text-white">
        <div className="mx-auto flex w-full max-w-6xl items-center gap-2.5 px-4 py-2 sm:px-6">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth={1.8}
            strokeLinecap="round"
            strokeLinejoin="round"
            className="h-4 w-4 shrink-0 text-sarcelle-300"
            aria-hidden="true"
          >
            <path d="M9 12.75L11.25 15 15 9.75m-3-7.036A11.959 11.959 0 013.598 6 11.99 11.99 0 003 9.749c0 5.592 3.824 10.29 9 11.623 5.176-1.332 9-6.03 9-11.622 0-1.31-.21-2.571-.598-3.751h-.152c-3.196 0-6.1-1.248-8.25-3.285z" />
          </svg>
          <p className="text-[11px] font-semibold leading-snug text-white/90 sm:text-xs">
            Paiement protégé : vos fonds ne sont versés au vendeur qu&apos;après
            votre validation.
          </p>
        </div>
      </div>
      <header className="sticky top-0 z-40 border-b border-marine-950/40 bg-marine-700 shadow-lg shadow-marine-950/20">
        <div className="mx-auto flex h-16 w-full max-w-6xl items-center justify-between gap-4 px-4 sm:px-6">
          <Logo />

          {/* Liens principaux — bureau */}
          <nav
            className="hidden items-center gap-1 lg:flex"
            aria-label="Principal"
          >
            {liens.map((lien) => (
              <Link
                key={lien.href}
                href={lien.href}
                className={CLASSES_LIEN(chemin === lien.href)}
              >
                {lien.libelle}
              </Link>
            ))}
          </nav>

          {/* Zone auth — bureau */}
          <div className="hidden items-center gap-1 lg:flex">
            {statut === "chargement" ? (
              <span
                className="h-8 w-40 animate-pulse rounded-lg bg-white/10"
                aria-hidden="true"
              />
            ) : estConnecte ? (
              <>
                {/* Panier avec badge (lot 7) */}
                <Link
                  href="/panier"
                  className="relative flex h-10 w-10 items-center justify-center rounded-lg text-white transition hover:bg-white/10"
                  aria-label={
                    "Mon panier, " +
                    nbArticles +
                    " article" +
                    (nbArticles > 1 ? "s" : "")
                  }
                >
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
                    <path d="M2.25 3h1.386c.51 0 .955.343 1.087.835l.383 1.437M7.5 14.25a3 3 0 00-3 3h15.75m-12.75-3h11.218c1.121-2.3 2.1-4.684 2.924-7.138a60.114 60.114 0 00-16.536-1.84M7.5 14.25L5.106 5.272M6 20.25a.75.75 0 11-1.5 0 .75.75 0 011.5 0zm12.75 0a.75.75 0 11-1.5 0 .75.75 0 011.5 0z" />
                  </svg>
                  {nbArticles > 0 ? badgeCompteur(nbArticles) : null}
                </Link>
                {/* Favoris — icône cœur, unique point d'entrée bureau
                    (la liste texte de la navbar ne le répète plus). */}
                <Link
                  href="/favoris"
                  className="flex h-10 w-10 items-center justify-center rounded-lg text-white transition hover:bg-white/10"
                  aria-label="Mes favoris"
                  title="Mes favoris"
                >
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
                    <path d="M21 8.25c0-2.485-2.099-4.5-4.688-4.5-1.935 0-3.597 1.126-4.312 2.733-.715-1.607-2.377-2.733-4.313-2.733C5.1 3.75 3 5.765 3 8.25c0 7.22 9 12 9 12s9-4.78 9-12z" />
                  </svg>
                </Link>
                {/* Barga — négociations en cours (Niveau 3.1). */}
                <Link
                  href="/barga"
                  className="flex h-10 w-10 items-center justify-center rounded-lg text-white transition hover:bg-white/10"
                  aria-label="Négociations"
                  title="Négociations (barga)"
                >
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
                    <path d="M12.75 3.75v3m-1.5-1.5h3M2.25 14.25h20.5M3.75 14.25l7.46-8.1a2.25 2.25 0 013.34 0l7.46 8.1M6.75 14.25v5.25a.75.75 0 00.75.75h9a.75.75 0 00.75-.75v-5.25M10.5 20.25v-3.75h3v3.75" />
                  </svg>
                </Link>
                {/* Messages — icône enveloppe à badge de non-lus (lot 18) */}
                <Link
                  href="/messages"
                  className="relative flex h-10 w-10 items-center justify-center rounded-lg text-white transition hover:bg-white/10"
                  aria-label={
                    "Messages, " +
                    nbNonLus +
                    " non lu" +
                    (nbNonLus > 1 ? "s" : "")
                  }
                  title="Messages"
                >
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
                    <path d="M21.75 6.75v10.5a2.25 2.25 0 01-2.25 2.25h-15a2.25 2.25 0 01-2.25-2.25V6.75m19.5 0A2.25 2.25 0 0019.5 4.5h-15a2.25 2.25 0 00-2.25 2.25m19.5 0v.243a2.25 2.25 0 01-1.07 1.916l-7.5 4.615a2.25 2.25 0 01-2.36 0L3.32 8.91a2.25 2.25 0 01-1.07-1.916V6.75" />
                  </svg>
                  {nbNonLus > 0 ? badgeCompteur(nbNonLus) : null}
                </Link>
                <PopoverNotifications />
              
                <span
                  className="flex min-w-0 items-center gap-2 rounded-lg bg-white/10 py-1 pl-1 pr-3"
                  title={
                    "Connecté en tant que " +
                    utilisateur.username +
                    " (" +
                    (LIBELLES_ROLE[utilisateur.role] ?? utilisateur.role) +
                    ")"
                  }
                >
                  <span className="flex h-7 w-7 items-center justify-center rounded-full bg-sarcelle-500 text-xs font-bold text-white">
                    {utilisateur.username.charAt(0).toUpperCase()}
                  </span>
                  <span className="max-w-28 truncate text-sm font-semibold text-white">
                    {utilisateur.username}
                  </span>
                  <span className="hidden rounded-full bg-marine-900/60 px-2 py-0.5 text-[11px] font-bold uppercase tracking-wide text-sarcelle-300 xl:inline">
                    {LIBELLES_ROLE[utilisateur.role] ?? utilisateur.role}
                  </span>
                </span>
               
                <button
                  onClick={deconnecter}
                  className="flex h-10 w-10 items-center justify-center rounded-lg text-white transition hover:bg-white/10"
                  aria-label="Se déconnecter"
                  title="Se déconnecter"
                >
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
                    <path d="M8.25 9V5.25A2.25 2.25 0 0110.5 3h6a2.25 2.25 0 012.25 2.25v13.5A2.25 2.25 0 0116.5 21h-6a2.25 2.25 0 01-2.25-2.25V15M12 9l3 3m0 0l-3 3m3-3H2.25" />
                  </svg>
                </button>
              </>
            ) : (
              <>
                <Link
                  href="/connexion"
                  className="rounded-lg px-3 py-1.5 text-sm font-semibold text-white/85 transition hover:bg-white/10 hover:text-white"
                >
                  Se connecter
                </Link>
                <Link
                  href="/inscription"
                  className="rounded-lg bg-sarcelle-600 px-3.5 py-1.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/30 transition hover:bg-sarcelle-500"
                >
                  Créer un compte
                </Link>
              </>
            )}
          </div>

          {/* Panier compact + hamburger — mobile */}
          <div className="flex items-center gap-1 lg:hidden">
            {estConnecte ? (
              <Link
                href="/panier"
                className="relative flex h-10 w-10 items-center justify-center rounded-lg text-white transition hover:bg-white/10"
                aria-label={
                  "Mon panier, " +
                  nbArticles +
                  " article" +
                  (nbArticles > 1 ? "s" : "")
                }
              >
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
                  <path d="M2.25 3h1.386c.51 0 .955.343 1.087.835l.383 1.437M7.5 14.25a3 3 0 00-3 3h15.75m-12.75-3h11.218c1.121-2.3 2.1-4.684 2.924-7.138a60.114 60.114 0 00-16.536-1.84M7.5 14.25L5.106 5.272M6 20.25a.75.75 0 11-1.5 0 .75.75 0 011.5 0zm12.75 0a.75.75 0 11-1.5 0 .75.75 0 011.5 0z" />
                </svg>
                {nbArticles > 0 ? badgeCompteur(nbArticles) : null}
              </Link>
            ) : null}
            {estConnecte ? <PopoverNotifications /> : null}
            <button
              onClick={() => setMenuOuvert((o) => !o)}
              className="flex h-10 w-10 items-center justify-center rounded-lg text-white transition hover:bg-white/10"
              aria-expanded={menuOuvert}
              aria-label="Ouvrir le menu"
            >
              {menuOuvert ? (
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={2}
                  strokeLinecap="round"
                  className="h-6 w-6"
                  aria-hidden="true"
                >
                  <path d="M6 6l12 12M6 18L18 6" />
                </svg>
              ) : (
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={2}
                  strokeLinecap="round"
                  className="h-6 w-6"
                  aria-hidden="true"
                >
                  <path d="M4 7h16M4 12h16M4 17h16" />
                </svg>
              )}
            </button>
          </div>
        </div>

        {/* Menu mobile */}
        {menuOuvert ? (
          <div className="border-t border-white/10 bg-marine-800 px-4 pb-4 pt-2 lg:hidden">
            <nav className="flex flex-col gap-1" aria-label="Menu mobile">
              {liens.map((lien) => (
                <Link
                  key={lien.href}
                  href={lien.href}
                  onClick={() => setMenuOuvert(false)}
                  className={CLASSES_LIEN(chemin === lien.href)}
                >
                  {lien.libelle}
                </Link>
              ))}
              {estConnecte ? (
                <Link
                  href="/panier"
                  onClick={() => setMenuOuvert(false)}
                  className={CLASSES_LIEN(chemin === "/panier")}
                >
                  Mon panier {nbArticles > 0 ? "(" + nbArticles + ")" : ""}
                </Link>
              ) : null}
              {/* Messages reste joignable sur mobile via le menu (lot 18) */}
              {estConnecte ? (
                <Link
                  href="/messages"
                  onClick={() => setMenuOuvert(false)}
                  className={CLASSES_LIEN(chemin === "/messages")}
                >
                  Messages {nbNonLus > 0 ? "(" + nbNonLus + ")" : ""}
                </Link>
                
              ) : null}
              {/* Favoris — entrée dédiée du menu mobile : c'est le seul
                  point d'entrée mobile (pas d'icône cœur dans la barre). */}
              {estConnecte ? (
                <Link
                  href="/favoris"
                  onClick={() => setMenuOuvert(false)}
                  className={CLASSES_LIEN(chemin === "/favoris")}
                >
                  Mes favoris
                </Link>
              ) : null}
              {estConnecte ? (
                <Link
                  href="/points"
                  onClick={() => setMenuOuvert(false)}
                  className={CLASSES_LIEN(chemin === "/points")}
                >
                  Mes points
                </Link>
              ) : null}
              {estConnecte ? (
                <Link
                  href="/barga"
                  onClick={() => setMenuOuvert(false)}
                  className={CLASSES_LIEN(chemin === "/barga")}
                >
                  Négociations
                </Link>
              ) : null}
            </nav>
            <div className="mt-3 flex flex-col gap-2 border-t border-white/10 pt-3">
              {estConnecte ? (
                <>
                  <p className="text-sm font-semibold text-white">
                    {utilisateur.username}{" "}
                    <span className="ml-1 rounded-full bg-marine-900/60 px-2 py-0.5 text-[11px] font-bold uppercase tracking-wide text-sarcelle-300">
                      {LIBELLES_ROLE[utilisateur.role as RoleUtilisateur] ??
                        utilisateur.role}
                    </span>
                  </p>
                  {/* Lot 22 — menu mobile : icône + libellé court. Une cible
                    tactile icône-seule, sans contexte, serait ambiguë ;
                    l'icône apporte l'esthétique, le libellé la clarté. */}
                  <button
                    onClick={deconnecter}
                    className="flex items-center gap-2 rounded-lg bg-white/10 px-3 py-2 text-sm font-semibold text-white transition hover:bg-white/20"
                  >
                    <svg
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth={1.8}
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      className="h-4 w-4"
                      aria-hidden="true"
                    >
                      <path d="M8.25 9V5.25A2.25 2.25 0 0110.5 3h6a2.25 2.25 0 012.25 2.25v13.5A2.25 2.25 0 0116.5 21h-6a2.25 2.25 0 01-2.25-2.25V15M12 9l3 3m0 0l-3 3m3-3H2.25" />
                    </svg>
                    Se déconnecter
                  </button>
                </>
              ) : (
                <>
                  <Link
                    href="/connexion"
                    onClick={() => setMenuOuvert(false)}
                    className="rounded-lg bg-white/10 px-3 py-2 text-sm font-semibold text-white transition hover:bg-white/20"
                  >
                    Se connecter
                  </Link>
                  <Link
                    href="/inscription"
                    onClick={() => setMenuOuvert(false)}
                    className="rounded-lg bg-sarcelle-600 px-3 py-2 text-sm font-bold text-white transition hover:bg-sarcelle-500"
                  >
                    Créer un compte
                  </Link>
                </>
              )}
            </div>
          </div>
        ) : null}
      </header>
    </>
  );
}
