// Lot 14 — « Comment fonctionne l'achat protégé ? », d'après les maquettes
// (HowItWorks). Quatre étapes du parcours d'achat avec ligne pointillée de
// connexion sur desktop.

import { Icone, type IconeNom } from "./icones";
import Reveal from "./Reveal";

const ETAPES: {
  numero: string;
  titre: string;
  texte: string;
  icone: IconeNom;
}[] = [
  {
    numero: "1",
    titre: "Commandez et payez en sécurité",
    texte:
      "Vous payez via le prestataire partenaire : les fonds sont bloqués et le vendeur ne les touche pas encore.",
    icone: "lock",
  },
  {
    numero: "2",
    titre: "Le vendeur prépare avec preuve",
    texte:
      "Photo ou vidéo du produit et du colis scellé avant expédition : la preuve de préparation est archivée.",
    icone: "camera",
  },
  {
    numero: "3",
    titre: "Livraison avec code OTP",
    texte:
      "À la remise, un code unique à usage unique confirme que le colis vous est bien présenté.",
    icone: "key-round",
  },
  {
    numero: "4",
    titre: "Inspectez, puis validez",
    texte:
      "Conforme → les fonds sont reversés au vendeur. Problème → vous ouvrez un litige avec preuves.",
    icone: "badge-check",
  },
];

export default function CommentCaMarche() {
  return (
    <section id="comment-ca-marche" className="scroll-mt-24 bg-white">
      <div className="mx-auto w-full max-w-7xl px-4 py-14 sm:px-6 lg:px-8 lg:py-20">
        <Reveal className="mx-auto max-w-2xl text-center">
          <p className="text-xs font-bold uppercase tracking-widest text-sarcelle-600">
            Protection intégrée
          </p>
          <h2 className="mt-2 text-2xl font-bold tracking-tight text-marine-900 sm:text-3xl">
            Comment fonctionne l&apos;achat protégé ?
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-texte-doux sm:text-base">
            Chaque étape importante laisse une trace horodatée : annonce,
            commande, paiement, préparation, expédition, remise, inspection,
            puis libération ou remboursement des fonds.
          </p>
        </Reveal>

        <div className="relative mt-12 grid gap-8 sm:grid-cols-2 lg:grid-cols-4 lg:gap-6">
          {/* Ligne de connexion desktop */}
          <div
            aria-hidden="true"
            className="absolute left-0 right-0 top-7 hidden h-px lg:block"
            style={{
              background:
                "repeating-linear-gradient(to right, #cbd5e1 0 6px, transparent 6px 12px)",
            }}
          />
          {ETAPES.map((etape, index) => (
            <Reveal key={etape.numero} delay={index * 0.1} className="relative">
              <div className="flex h-full flex-col items-start rounded-2xl border border-bordure bg-white p-5 transition-all hover:-translate-y-1 hover:shadow-lg hover:shadow-marine-900/5">
                <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-marine-900 to-sarcelle-700 text-lg font-extrabold text-white shadow-lg shadow-marine-900/20">
                  {etape.numero}
                </span>
                <Icone
                  nom={etape.icone}
                  className="mt-4 h-5 w-5 text-sarcelle-600"
                />
                <h3 className="mt-2 text-sm font-bold text-marine-900">
                  {etape.titre}
                </h3>
                <p className="mt-2 text-xs leading-relaxed text-texte-doux">
                  {etape.texte}
                </p>
              </div>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  );
}
