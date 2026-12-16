"use client";

// Lot 6 — espace vendeur redessiné : TanStack Query pour l'état serveur
// (['profil'], ['boutique'], ['mes-produits']), useState pour l'interface.
// Trois états : invitation à se connecter, création de boutique (aucune
// boutique), tableau de bord (boutique + produits).
// Les classes h-* du lot 3 et la nav dupliquée sont retirées : l'EnTete
// du layout suffit et hoolaare.css est supprimé.

import Link from "next/link";
import { useState } from "react";
import { useProfil } from "@/hooks/useAuth";
import { useMaBoutique, useMesProduits } from "@/hooks/useVendeur";
import PanneauBoutique from "@/components/vendeur/PanneauBoutique";
import PanneauLivraisons from "@/components/vendeur/PanneauLivraisons";
import PanneauLitiges from "@/components/vendeur/PanneauLitiges";
import TableauDeBord from "@/components/vendeur/TableauDeBord";
import FormulaireBoutique from "@/components/vendeur/FormulaireBoutique";
import FormulaireProduit from "@/components/vendeur/FormulaireProduit";
import ListeMesProduits from "@/components/vendeur/ListeMesProduits";
import { BanniereErreur } from "@/components/auth/Champ";
import PanneauVerification from "@/components/vendeur/PanneauVerification";

const POINTS_CONFIANCE = [
  {
    titre: "Vitrine gratuite",
    detail:
      "Nom, description, localité, logo et bannière — prêt en une minute.",
  },
  {
    titre: "Vérification par l'équipe",
    detail:
      "Un administrateur valide ta boutique avant l'insigne « Vérifiée ».",
  },
  {
    titre: "Paiement sous séquestre",
    detail:
      "Les fonds de l'acheteur restent protégés jusqu'à la livraison.",
  },
];

export default function PageVendeur() {
  const profilQ = useProfil();
  const boutiqueQ = useMaBoutique();
  const produitsQ = useMesProduits();
  const [editionBoutique, setEditionBoutique] = useState(false);

 
  function ouvrirEditionBoutique() {
    setEditionBoutique(true);
    window.setTimeout(() => {
      document
        .getElementById("modifier-boutique")
        ?.scrollIntoView({ behavior: "smooth", block: "start" });
    }, 60);
  }
  const utilisateur = profilQ.data ?? null;
  const boutique = boutiqueQ.data ?? null;
  const estVendeur = utilisateur?.role === "vendeur";
  const chargement =
    profilQ.isPending || (estVendeur && boutiqueQ.isPending);

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-8">
      <p className="text-xs font-extrabold uppercase tracking-widest text-sarcelle-600">
        Espace vendeur
      </p>
      <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-marine-900 sm:text-3xl">
        {boutique ? boutique.name : "Ma boutique Hoolaare"}
      </h1>
      <p className="mt-1 text-sm text-texte-doux">
        Ta vitrine, tes produits, tes publications — tout au même endroit.
      </p>

      {/* Chargement : squelettes aux couleurs de la marque */}
      {chargement ? (
        <div className="mt-8 space-y-4" aria-hidden="true">
          <div className="h-40 animate-pulse rounded-3xl bg-marine-50" />
          <div className="h-24 animate-pulse rounded-2xl bg-marine-50" />
        </div>
      ) : null}

      {/* 1. Visiteur : invitation à se connecter */}
      {!chargement && !utilisateur ? (
        <div className="mt-8 rounded-3xl border border-bordure bg-white p-10 text-center shadow-xl shadow-marine-900/5">
          <h2 className="text-lg font-extrabold text-marine-900">
            Connecte-toi avec un compte vendeur
          </h2>
          <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-texte-doux">
            L&apos;espace vendeur est réservé aux comptes « vendeur ».
            Connecte-toi, ou crée un compte vendeur en une minute.
          </p>
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <Link
              href="/connexion"
              className="rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
            >
              Se connecter
            </Link>
            <Link
              href="/inscription"
              className="rounded-xl border border-bordure bg-white px-5 py-2.5 text-sm font-bold text-marine-700 transition hover:bg-marine-50"
            >
              Créer un compte vendeur
            </Link>
          </div>
        </div>
      ) : null}

      {/* 2. Acheteur ou admin : explication claire */}
      {!chargement && utilisateur && utilisateur.role !== "vendeur" ? (
        <div className="mt-8 rounded-3xl border border-bordure bg-white p-10 text-center shadow-xl shadow-marine-900/5">
          <h2 className="text-lg font-extrabold text-marine-900">
            Ton compte est un compte {utilisateur.role}
          </h2>
          <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-texte-doux">
            Seuls les vendeurs peuvent ouvrir une boutique. La création
            d&apos;un compte vendeur prend une minute — tu pourras toujours
            revenir au catalogue avec ton compte actuel.
          </p>
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <Link
              href="/inscription"
              className="rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
            >
              Créer un compte vendeur
            </Link>
            <Link
              href="/"
              className="rounded-xl border border-bordure bg-white px-5 py-2.5 text-sm font-bold text-marine-700 transition hover:bg-marine-50"
            >
              Retour au catalogue
            </Link>
          </div>
        </div>
      ) : null}

      {/* 3. Vendeur */}
      {!chargement && estVendeur && boutique ? (
        <div className="mt-8 space-y-6">
          {boutiqueQ.isError ? (
            <BanniereErreur message="Impossible de charger ta boutique (backend allumé ?)." />
          ) : null}

          <PanneauBoutique
            boutique={boutique}
            onModifier={ouvrirEditionBoutique}
          />

          {/* Lot 35 — vérification du vendeur : numéro + identité + boutique */}
          <PanneauVerification />

          {/* Lot 21 — tableau de bord (CDC §7) : commandes, chiffre
          d'affaires, produits actifs, taux d'annulation, litiges,
          évaluations et suivi des paiements. Les montants sont
          recalculés en base à chaque chargement. */}
          <TableauDeBord />

          {/* Lot 9 — commandes payées à expédier, colis en route, code de
          remise (RG-07 : la livraison exige la preuve de l'acheteur). */}
          <PanneauLivraisons />

          {/* Lot 10 — litiges : réponds avec preuves, le reversement reste
          bloqué jusqu'à la décision motivée du support (RG-05, RG-10). */}
          <PanneauLitiges />

          {editionBoutique ? (
            <section
              id="modifier-boutique"
              className="scroll-mt-24 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5 sm:p-8"
            >
              <h2 className="text-lg font-extrabold text-marine-900">
                Modifier ma boutique
              </h2>
              <FormulaireBoutique
                boutique={boutique}
                annuler={() => setEditionBoutique(false)}
              />
            </section>
          ) : null}

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-[7fr_5fr]">
            <section className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-lg font-extrabold text-marine-900">
                  Mes produits
                </h2>
                <span className="rounded-full bg-marine-50 px-3 py-1 text-xs font-bold text-marine-700">
                  {produitsQ.data?.length ?? 0}
                </span>
              </div>
              {produitsQ.isError ? (
                <BanniereErreur message="Impossible de charger tes produits (backend allumé ?)." />
              ) : null}
              {produitsQ.isPending ? (
                <div
                  className="h-24 animate-pulse rounded-2xl bg-marine-50"
                  aria-hidden="true"
                />
              ) : (
                <ListeMesProduits produits={produitsQ.data ?? []} />
              )}
            </section>

            <section className="rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5">
              <h2 className="text-lg font-extrabold text-marine-900">
                Nouveau produit
              </h2>
              <p className="mt-1 text-xs leading-relaxed text-texte-doux">
                Prix en FCFA, état, stock et photos — il est visible au
                catalogue dès sa publication.
              </p>
              <FormulaireProduit />
            </section>
          </div>
        </div>
      ) : null}

      {/* Lot 35 — vérification du vendeur, visible avant la création de
      boutique : le numéro et l'identité peuvent être confirmés d'abord */}
      {!chargement && estVendeur && !boutique ? <PanneauVerification /> : null}

      {/* 3 bis. Vendeur sans boutique : création */}
      {!chargement && estVendeur && !boutique ? (
        <div className="mt-8 overflow-hidden rounded-3xl border border-bordure bg-white shadow-xl shadow-marine-900/5 lg:grid lg:grid-cols-[5fr_6fr]">
          <aside className="relative overflow-hidden bg-marine-700 p-7 sm:p-10">
            <div
              className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-sarcelle-500/20 blur-2xl"
              aria-hidden="true"
            />
            <div className="relative">
              <p className="text-xl font-extrabold leading-snug text-white sm:text-2xl">
                Ouvre ta vitrine.
                <br />
                Vends en confiance.
              </p>
              <ul className="mt-8 space-y-4">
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
                      <p className="text-sm font-bold text-white">
                        {point.titre}
                      </p>
                      <p className="mt-0.5 text-sm leading-snug text-marine-100/90">
                        {point.detail}
                      </p>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          </aside>

          <div className="p-6 sm:p-10">
            <h2 className="text-xl font-extrabold tracking-tight text-marine-900">
              Créer ma boutique
            </h2>
            <p className="mt-1.5 text-sm leading-snug text-texte-doux">
              Une seule boutique par vendeur — choisis bien son nom : il
              devient son adresse publique.
            </p>
            <FormulaireBoutique boutique={null} />
          </div>
        </div>
      ) : null}
    </div>
  );
}
