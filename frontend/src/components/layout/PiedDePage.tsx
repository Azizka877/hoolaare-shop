// Lot 4 — pied de page global : marine profond, 3 colonnes responsive.
// Composant serveur : aucune dépendance à l'état client.

import Link from "next/link";
import { NOM_APPLICATION, SLOGAN } from "@/config";
import { AnneeCourante } from "./AnneeCourante";

const POINTS_CONFIANCE = [
  "Paiement sous séquestre",
  "Vendeurs vérifiés",
  "Livraison suivie",
];

const LIENS_NAVIGATION = [
  { href: "/", libelle: "Catalogue" },
  { href: "/boutiques", libelle: "Boutiques" },
  { href: "/comment-ca-marche", libelle: "Comment ça marche" },
  { href: "/inscription", libelle: "Créer un compte" },
  { href: "/connexion", libelle: "Se connecter" },
  { href: "/vendeur", libelle: "Espace vendeur" },
];

// Pages légales — Meta (application WhatsApp Business, 3.2) et
// transparence vis-à-vis des utilisateurs.
const LIENS_LEGAUX = [
  { href: "/politique-confidentialite", libelle: "Confidentialité" },
  { href: "/cgu", libelle: "Conditions générales" },
];

export default function PiedDePage() {
  return (
    <footer className="bg-marine-900 text-white/80">
      <div className="mx-auto grid w-full max-w-6xl gap-10 px-4 py-12 sm:grid-cols-2 sm:px-6 lg:grid-cols-3">
        {/* Marque */}
        <div>
          <p className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-sarcelle-600 text-white">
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
              Hoolaare<span className="text-sarcelle-400">&nbsp;Shop</span>
            </span>
          </p>
          <p className="mt-3 max-w-xs text-sm leading-relaxed">
            {SLOGAN}. Publiez, vendez et achetez en toute confiance — le
            paiement est protégé jusqu&apos;à la livraison.
          </p>
        </div>

        {/* Navigation */}
        <div>
          <p className="text-sm font-bold uppercase tracking-wider text-white">
            Navigation
          </p>
          <ul className="mt-3 space-y-2 text-sm">
            {LIENS_NAVIGATION.map((lien) => (
              <li key={lien.href}>
                <Link
                  href={lien.href}
                  className="transition hover:text-sarcelle-300"
                >
                  {lien.libelle}
                </Link>
              </li>
            ))}
            {LIENS_LEGAUX.map((lien) => (
              <li key={lien.href}>
                <Link
                  href={lien.href}
                  className="transition hover:text-sarcelle-300"
                >
                  {lien.libelle}
                </Link>
              </li>
            ))}
          </ul>
        </div>

        {/* Confiance */}
        <div>
          <p className="text-sm font-bold uppercase tracking-wider text-white">
            La confiance Hoolaare
          </p>
          <ul className="mt-3 space-y-2 text-sm">
            {POINTS_CONFIANCE.map((point) => (
              <li key={point} className="flex items-center gap-2">
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={2}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="h-4 w-4 shrink-0 text-sarcelle-400"
                  aria-hidden="true"
                >
                  <path d="M4.5 12.75l6 6 9-13.5" />
                </svg>
                {point}
              </li>
            ))}
          </ul>
        </div>
      </div>

      <div className="border-t border-white/10">
        <p className="mx-auto w-full max-w-6xl px-4 py-4 text-xs text-white/50 sm:px-6">
          © <AnneeCourante /> {NOM_APPLICATION} — Tous droits réservés.
        </p>
      </div>
    </footer>
  );
}
