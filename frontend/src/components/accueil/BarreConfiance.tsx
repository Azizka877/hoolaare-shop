// Lot 14 — barre des quatre garanties, d'après les maquettes (TrustBar).
// Contenu statique aligné sur le cahier des charges : séquestre, preuve de
// préparation, OTP de livraison, fenêtre d'inspection.

import { Icone, type IconeNom } from "./icones";
import Reveal from "./Reveal";

const GARANTIES: { titre: string; texte: string; icone: IconeNom }[] = [
  {
    titre: "Paiement protégé",
    texte:
      "Vos fonds restent bloqués chez le prestataire partenaire jusqu'à la validation de la réception.",
    icone: "shield-check",
  },
  {
    titre: "Preuve de préparation",
    texte:
      "Photo ou vidéo du produit et de son emballage avant chaque expédition.",
    icone: "package-check",
  },
  {
    titre: "Code OTP de livraison",
    texte:
      "Un code unique confirme la remise réelle du colis : fini les fausses confirmations.",
    icone: "key-round",
  },
  {
    titre: "Fenêtre d'inspection",
    texte:
      "Un délai défini pour vérifier le produit avant le reversement au vendeur.",
    icone: "timer",
  },
];

export default function BarreConfiance() {
  return (
    <section aria-label="Garanties Hoolaare" className="bg-marine-50/70">
      <div className="mx-auto w-full max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {GARANTIES.map((garantie, index) => (
            <Reveal key={garantie.titre} delay={index * 0.08}>
              <div className="group flex h-full gap-3.5 rounded-2xl border border-bordure bg-white p-5 transition-all hover:-translate-y-0.5 hover:border-sarcelle-400/50 hover:shadow-lg hover:shadow-marine-900/5">
                <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-sarcelle-50 text-sarcelle-600 transition-colors group-hover:bg-sarcelle-600 group-hover:text-white">
                  <Icone nom={garantie.icone} className="h-5 w-5" />
                </span>
                <div>
                  <h3 className="text-sm font-bold text-marine-900">
                    {garantie.titre}
                  </h3>
                  <p className="mt-1 text-xs leading-relaxed text-texte-doux">
                    {garantie.texte}
                  </p>
                </div>
              </div>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  );
}
