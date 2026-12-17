// Lot 14 — appel aux vendeurs sur fond marine, d'après les maquettes
// (SellerCta). Double CTA : création de compte (lien réel /inscription) et
// renvoi vers l'explication du parcours protégé.

import Link from "next/link";
import { Icone, type IconeNom } from "./icones";
import Reveal from "./Reveal";

const AVANTAGES: { titre: string; texte: string; icone: IconeNom }[] = [
  {
    titre: "Votre vitrine en ligne",
    texte:
      "Boutique personnalisée : nom, logo, bannière, catalogue et zones desservies.",
    icone: "store",
  },
  {
    titre: "Revenus sécurisés",
    texte:
      "Protection contre les refus de réception abusifs grâce aux preuves horodatées.",
    icone: "wallet",
  },
  {
    titre: "Badge de vérification",
    texte:
      "Téléphone vérifié, identité vérifiée, boutique contrôlée : inspirez confiance.",
    icone: "badge-check",
  },
  {
    titre: "Tableau de bord vendeur",
    texte:
      "Commandes, chiffre d'affaires, produits actifs, litiges et évaluations en un coup d'œil.",
    icone: "trending-up",
  },
];

export default function AppelVendeur() {
  return (
    <section id="boutiques" className="scroll-mt-24 bg-white pb-16 lg:pb-24">
      <div className="mx-auto w-full max-w-7xl px-4 sm:px-6 lg:px-8">
        <Reveal>
          <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-marine-900 via-marine-800 to-sarcelle-700 px-6 py-12 sm:px-10 lg:px-14 lg:py-16">
            {/* Motifs décoratifs */}
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-0"
            >
              <div className="absolute -right-20 -top-20 h-64 w-64 rounded-full bg-white/5" />
              <div className="absolute -bottom-24 right-32 h-56 w-56 rounded-full bg-sarcelle-400/10" />
              <div className="absolute left-1/2 top-0 h-px w-2/3 bg-gradient-to-r from-transparent via-sarcelle-300/40 to-transparent" />
            </div>

            <div className="relative grid items-center gap-10 lg:grid-cols-2">
              <div>
                <p className="text-xs font-bold uppercase tracking-widest text-sarcelle-300">
                  Espace vendeur
                </p>
                <h2 className="mt-3 text-2xl font-bold tracking-tight text-white sm:text-3xl lg:text-4xl">
                  Vendez sans boutique physique,
                  <br />
                  <span className="text-sarcelle-300">
                    sans stress de paiement.
                  </span>
                </h2>
                <p className="mt-4 max-w-lg text-sm leading-relaxed text-marine-100 sm:text-base">
                  Publiez vos produits en quelques minutes. Vous recevez les
                  commandes, préparez avec preuve, et vos fonds sont reversés
                  dès que l&apos;acheteur valide la réception.
                </p>
                <div className="mt-7 flex flex-col gap-3 sm:flex-row">
                  <Link
                    href="/inscription"
                    className="inline-flex h-12 items-center justify-center rounded-full bg-white px-7 text-sm font-semibold text-marine-900 shadow-xl transition hover:bg-sarcelle-50"
                  >
                    Ouvrir ma boutique gratuitement
                  </Link>
                  <a
                    href="#comment-ca-marche"
                    className="inline-flex h-12 items-center justify-center rounded-full border border-white/30 bg-transparent px-7 text-sm font-semibold text-white transition hover:bg-white/10"
                  >
                    En savoir plus
                  </a>
                </div>
                <p className="mt-4 text-xs text-marine-300">
                  0 FCFA pour créer la boutique — commission uniquement sur les
                  ventes réussies.
                </p>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                {AVANTAGES.map((avantage) => (
                  <div
                    key={avantage.titre}
                    className="rounded-2xl border border-white/10 bg-white/5 p-4 transition-colors hover:bg-white/10"
                  >
                    <Icone
                      nom={avantage.icone}
                      className="h-5 w-5 text-sarcelle-300"
                    />
                    <h3 className="mt-2.5 text-sm font-bold text-white">
                      {avantage.titre}
                    </h3>
                    <p className="mt-1.5 text-xs leading-relaxed text-marine-100">
                      {avantage.texte}
                    </p>
                  </div>
                ))}
                <div className="flex items-center gap-2.5 rounded-2xl border border-sarcelle-300/20 bg-sarcelle-400/10 p-4 sm:col-span-2">
                  <Icone
                    nom="headset"
                    className="h-5 w-5 shrink-0 text-sarcelle-300"
                  />
                  <p className="text-xs leading-relaxed text-marine-100">
                    Accompagnement dédié : notre équipe vous aide à créer vos
                    premières annonces et à définir vos zones de livraison.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </Reveal>
      </div>
    </section>
  );
}
