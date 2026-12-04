# -*- coding: utf-8 -*-
"""
lot9b.py — Lot 9b : complément visuel du lot 9, aligné sur les maquettes
validées (bandeau de confiance, hero « en toute confiance », progression
Payé → Préparé → Expédié → Livré, code de remise en pastilles).

À placer À LA RACINE du monorepo (aux côtés de lot9.py) puis :
    python lot9b.py
Prérequis : lot9.py doit avoir été exécuté (la page de suivi doit exister).
Le script est IDEMPOTENT : relancé, il ne change rien (contrôle d'octets).
Chaque fichier modifié est d'abord sauvegardé en .bak.

Ce que le script installe (frontend uniquement, aucune logique touchée) :

  components/layout/EnTete.tsx
      Bandeau « Paiement protégé : vos fonds ne sont versés au vendeur
      qu'après votre validation » au-dessus de l'en-tête (maquettes 1 & 2).
  app/page.tsx
      Hero confiance : recherche en tête, badge « La marketplace de
      confiance au Sénégal », titre « Achetez et vendez en toute
      confiance. », paragraphe sur les quatre protections, CTA « Découvrir
      les produits » (ancre #catalogue) et lien « Devenir vendeur ».
      Le catalogue reste sous le hero.
  app/commandes/[reference]/page.tsx
      Progression horizontale Payé → Préparé → Expédié → Livré (pastilles
      sarcelle / étape courante ambre), chips « Livraison estimée : sous
      24–48 h » et « Inspection : {fenetre_heures} h après la livraison »
      (valeur réelle du backend), code de remise affiché en pastilles
      4 · 8 · 2 · 5 · 9 · 1. La révélation en un clic et la règle RG-07
      restent inchangées.

  Aucune dépendance nouvelle, aucun changement backend, aucun changement
  d'API. Après le script :
      cd frontend && pnpm run build && pnpm start

  commit : lot 9b: interface alignée sur les maquettes — bandeau, hero
           confiance, progression de livraison, pastilles OTP
"""

from pathlib import Path

MARQUE = "[lot9b]"


def trouver_backend():
    ici = Path.cwd()
    candidats = [ici / "backend", ici]
    for c in candidats:
        if (c / "manage.py").exists():
            return c
    raise SystemExit(MARQUE + " ERREUR : backend/ introuvable (lancer depuis la racine du monorepo)")


def trouver_front(back: Path):
    ici = Path.cwd()
    candidats = [
        ici / "frontend" / "src",
        ici / "src",
        ici,
        back.parent / "frontend" / "src",
    ]
    for c in candidats:
        if (c / "app" / "layout.tsx").exists():
            return c
    raise SystemExit(MARQUE + " ERREUR : frontend/src introuvable")


BACK = trouver_backend()
FRONT = trouver_front(BACK)

# ----------------------------------------------------------------------------
# REMPLACEMENTS : (fichier, titre, marqueur_final, ancien, nouveau)
#   - marqueur_final : chaîne présente UNIQUEMENT dans l'état final ; si elle
#     existe déjà, le remplacement est considéré « déjà appliqué » ;
#   - ancien : chaîne d'ancrage dans l'état « lot 9 appliqué » ;
#   - nouveau : état final. Remplacement unique (count=1), ancrage vérifié.
# ----------------------------------------------------------------------------
REMPLACEMENTS = [
    # -- 1. En-tête : bandeau de confiance au-dessus du header ---------------
    (
        "components/layout/EnTete.tsx",
        "bandeau paiement protégé au-dessus de l'en-tête (maquettes)",
        "Lot 9b — bandeau de confiance",
        """  return (
    <header className="sticky top-0 z-40 border-b border-marine-950/40 bg-marine-700 shadow-lg shadow-marine-950/20">""",
        """  return (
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
            Paiement protégé : vos fonds ne sont versés au vendeur
            qu&apos;après votre validation.
          </p>
        </div>
      </div>
      <header className="sticky top-0 z-40 border-b border-marine-950/40 bg-marine-700 shadow-lg shadow-marine-950/20">""",
    ),
    (
        "components/layout/EnTete.tsx",
        "fermeture du fragment du bandeau",
        "    </header>\n    </>",
        """    </header>
  );
}""",
        """    </header>
    </>
  );
}""",
    ),
    # -- 2. Accueil : hero confiance (maquette 1) -----------------------------
    (
        "app/page.tsx",
        "import Link pour le CTA « Devenir vendeur »",
        'import Link from "next/link";\nimport CarteProduit',
        """import CarteProduit from "@/components/produits/CarteProduit";""",
        """import Link from "next/link";
import CarteProduit from "@/components/produits/CarteProduit";""",
    ),
    (
        "app/page.tsx",
        "conteneur du hero : section claire (maquette)",
        "Hero confiance (lot 9b, maquettes)",
        """      {/* --- Hero : recherche principale --- */}
      <section className="bg-gradient-to-br from-marine-900 via-marine-700 to-marine-600 text-white">
        <div className="mx-auto w-full max-w-6xl px-4 pb-14 pt-10 sm:px-6 sm:pb-16 sm:pt-14">""",
        """      {/* --- Hero confiance (lot 9b, maquettes) : la promesse avant le catalogue --- */}
      <section className="border-b border-bordure bg-gradient-to-b from-white via-white to-sarcelle-50/70">
        <div className="mx-auto w-full max-w-6xl px-4 pb-10 pt-6 sm:px-6 sm:pb-14 sm:pt-10">""",
    ),
    (
        "app/page.tsx",
        "contenu du hero : recherche en tête, badge, promesse, CTA (maquette)",
        "La marketplace de confiance au Sénégal",
        """          <p className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1 text-xs font-semibold text-sarcelle-300">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={2}
              strokeLinecap="round"
              strokeLinejoin="round"
              className="h-3.5 w-3.5"
              aria-hidden="true"
            >
              <path d="M4.5 12.75l6 6 9-13.5" />
            </svg>
            Paiement sous séquestre · Vendeurs vérifiés
          </p>
          <h1 className="mt-4 max-w-2xl text-3xl font-extrabold tracking-tight sm:text-4xl">
            Ce que vous cherchez est déjà{" "}
            <span className="text-sarcelle-300">ici</span>.
          </h1>
          <p className="mt-3 max-w-xl text-sm leading-relaxed text-white/80 sm:text-base">
            Parcourez les produits publiés par les boutiques de la plateforme —
            neuf ou occasion, au juste prix, en francs CFA.
          </p>
          <div className="relative mt-6 max-w-xl">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={2}
              strokeLinecap="round"
              strokeLinejoin="round"
              className="pointer-events-none absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-marine-400"
              aria-hidden="true"
            >
              <path d="M21 21l-5.197-5.197m0 0A7.5 7.5 0 105.196 5.196a7.5 7.5 0 0010.607 10.607z" />
            </svg>
            <input
              type="search"
              value={recherche}
              onChange={(e) => setRecherche(e.target.value)}
              placeholder="Rechercher un produit…"
              aria-label="Rechercher un produit"
              className="w-full rounded-xl border-0 bg-white py-3.5 pl-11 pr-4 text-sm text-marine-900 shadow-xl shadow-marine-950/30 placeholder:text-texte-doux focus:outline-none focus:ring-2 focus:ring-sarcelle-500"
            />
          </div>""",
        """          <div className="relative max-w-xl">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={2}
              strokeLinecap="round"
              strokeLinejoin="round"
              className="pointer-events-none absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-marine-400"
              aria-hidden="true"
            >
              <path d="M21 21l-5.197-5.197m0 0A7.5 7.5 0 105.196 5.196a7.5 7.5 0 0010.607 10.607z" />
            </svg>
            <input
              type="search"
              value={recherche}
              onChange={(e) => setRecherche(e.target.value)}
              placeholder="Rechercher un produit…"
              aria-label="Rechercher un produit"
              className="w-full rounded-xl border border-bordure bg-white py-3.5 pl-11 pr-4 text-sm text-marine-900 shadow-md shadow-marine-900/5 placeholder:text-texte-doux focus:outline-none focus:ring-2 focus:ring-sarcelle-500"
            />
          </div>
          <p className="mt-6 inline-flex items-center gap-1.5 rounded-full border border-sarcelle-200 bg-sarcelle-50 px-3 py-1 text-xs font-semibold text-sarcelle-700">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={2}
              strokeLinecap="round"
              strokeLinejoin="round"
              className="h-3.5 w-3.5"
              aria-hidden="true"
            >
              <path d="M4.5 12.75l6 6 9-13.5" />
            </svg>
            La marketplace de confiance au Sénégal
          </p>
          <h1 className="mt-4 max-w-2xl text-3xl font-extrabold tracking-tight text-marine-900 sm:text-4xl">
            Achetez et vendez{" "}
            <span className="text-sarcelle-600">en toute confiance.</span>
          </h1>
          <p className="mt-3 max-w-xl text-sm leading-relaxed text-texte-doux sm:text-base">
            Paiement protégé, preuve de préparation, code de remise à la
            livraison et fenêtre d&apos;inspection : votre argent
            n&apos;est versé au vendeur qu&apos;après votre validation. Et le
            vendeur est protégé contre les refus abusifs.
          </p>
          {/* CTA (maquettes) : vers le catalogue, et l'espace vendeur */}
          <div className="mt-6 flex flex-col items-stretch gap-3 sm:flex-row sm:items-center sm:gap-5">
            <a
              href="#catalogue"
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-sarcelle-600 px-6 py-3 text-sm font-extrabold text-white shadow-lg shadow-sarcelle-600/30 transition hover:bg-sarcelle-700"
            >
              Découvrir les produits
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
                <path d="M19.5 13.5L12 21m0 0l-7.5-7.5M12 21V3" />
              </svg>
            </a>
            <Link
              href="/inscription"
              className="inline-flex items-center justify-center text-sm font-bold text-marine-700 underline decoration-sarcelle-400 decoration-2 underline-offset-4 transition hover:text-sarcelle-700"
            >
              Devenir vendeur
            </Link>
          </div>""",
    ),
    (
        "app/page.tsx",
        "ancre #catalogue pour le défilement du CTA",
        'id="catalogue"',
        """      <main className="mx-auto w-full max-w-6xl px-4 pb-16 pt-8 sm:px-6">""",
        """      <main
        id="catalogue"
        className="mx-auto w-full max-w-6xl scroll-mt-24 px-4 pb-16 pt-8 sm:px-6"
      >""",
    ),
    # -- 3. Suivi de commande : progression + chips + pastilles OTP -----------
    (
        "app/commandes/[reference]/page.tsx",
        "import Fragment pour les pastilles du code",
        'import { Fragment, Suspense, useEffect, useState } from "react";',
        """import { Suspense, useEffect, useState } from "react";""",
        """import { Fragment, Suspense, useEffect, useState } from "react";""",
    ),
    (
        "app/commandes/[reference]/page.tsx",
        "progression Payé → Préparé → Expédié → Livré sous l'en-tête de carte",
        "<EtapesSuivi",
        """          {livraison ? (
            <span className="text-xs font-bold text-marine-600">
              {livraison.reference} · {livraison.statut_affiche}
            </span>
          ) : null}
        </div>""",
        """          {livraison ? (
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
        ) : null}""",
    ),
    (
        "app/commandes/[reference]/page.tsx",
        "code de remise en pastilles (maquette)",
        "code en pastilles (maquettes)",
        """                    <p className="mt-2 select-all font-mono text-3xl font-extrabold tracking-[0.35em] text-sarcelle-700">
                      {codeAffiche}
                    </p>""",
        """                    {/* Lot 9b — code en pastilles (maquettes) */}
                    <p className="mt-3 flex select-all flex-wrap items-center justify-center gap-x-2.5 font-mono text-4xl font-extrabold text-sarcelle-700 sm:text-5xl">
                      {codeAffiche.split("").map((chiffre, index) => (
                        <Fragment key={index}>
                          {index > 0 ? (
                            <span className="text-sarcelle-300">·</span>
                          ) : null}
                          <span>{chiffre}</span>
                        </Fragment>
                      ))}
                    </p>""",
    ),
    (
        "app/commandes/[reference]/page.tsx",
        "composant EtapesSuivi (progression + chips)",
        "const LIBELLES_SUIVI",
        """/** Le clic (re)génère le code : le backend renvoie le code une seule
 * fois ; l'affichage reste dans l'état de la page, jamais en cache. */""",
        """// Lot 9b — progression horizontale Payé → Préparé → Expédié → Livré,
// reprenant la maquette mobile : étapes franchies en sarcelle, étape
// courante en ambre, chips d'information (livraison estimée, inspection).
const LIBELLES_SUIVI = ["Payé", "Préparé", "Expédié", "Livré"] as const;

function indicesSuivi(
  commandeStatut: string,
  livraisonStatut: string | null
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
 * fois ; l'affichage reste dans l'état de la page, jamais en cache. */""",
    ),
]


def remplacer(fichier: Path, final: str, ancien: str, nouveau: str) -> str:
    texte = fichier.read_text(encoding="utf-8")
    if final in texte:
        return "déjà appliqué"
    if ancien not in texte:
        return "ERREUR : ancre introuvable — le fichier a divergé"
    fichier.with_suffix(fichier.suffix + ".bak").write_text(
        texte, encoding="utf-8"
    )
    fichier.write_text(texte.replace(ancien, nouveau, 1), encoding="utf-8")
    return "modifié"


def principal():
    print(f"{MARQUE} backend   : {BACK}")
    print(f"{MARQUE} frontend  : {FRONT}")
    print(f"{MARQUE} --- complément visuel (maquettes) ---")
    echecs = []
    for chemin, titre, final, ancien, nouveau in REMPLACEMENTS:
        fichier = FRONT / chemin
        if not fichier.exists():
            resultat = "ERREUR : fichier introuvable (lot 9 exécuté ?)"
        else:
            resultat = remplacer(fichier, final, ancien, nouveau)
        print(f"{MARQUE} {resultat:<16}: {titre}")
        if resultat.startswith("ERREUR"):
            echecs.append((chemin, titre, resultat))
    if echecs:
        print()
        for chemin, titre, resultat in echecs:
            print(f"{MARQUE} ! {chemin} — {titre} : {resultat}")
        raise SystemExit(
            MARQUE + " ERREUR : des ancres n'ont pas correspondu — "
            "vérifie que lot9.py a été exécuté et que le dépôt est à jour."
        )
    print()
    print(f"{MARQUE} Lot 9b installé. Étapes :")
    print(f"{MARQUE}   1) cd frontend && pnpm run build && pnpm start")
    print(f"{MARQUE}   2) commit : lot 9b: interface alignée sur les maquettes "
          "— bandeau, hero confiance, progression, pastilles OTP")


if __name__ == "__main__":
    principal()