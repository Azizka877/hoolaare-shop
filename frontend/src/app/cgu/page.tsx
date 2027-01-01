// Page publique « Conditions générales d'utilisation » — Meta demande
// souvent cette page en complément de la politique de confidentialité
// pour l'application WhatsApp Business (3.2). Rendu SERVEUR, textes
// dans des constantes (règle react/no-unescaped-entities).

import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Conditions générales — Hoolaare Shop",
  description:
    "Les conditions d'utilisation de Hoolaare Shop : comptes, paiement " +
    "protégé, livraisons, litiges, commissions de la plateforme et " +
    "règles de la communauté.",
};

const MIS_A_JOUR = "2 janvier 2027";

const SECTIONS: { titre: string; paragraphes: string[] }[] = [
  {
    titre: "1. Objet",
    paragraphes: [
      "Hoolaare Shop est une place de marché en ligne qui met en " +
        "relation des acheteurs et des vendeurs au Sénégal. Nous ne " +
        "sommes ni l'auteur ni le vendeur des produits : nous fournissons " +
        "la plateforme, le paiement protégé et l'arbitrage des litiges.",
    ],
  },
  {
    titre: "2. Ton compte",
    paragraphes: [
      "Tu es responsable de ton compte, de ton mot de passe et des " +
        "activités qui s'y déroulent. Un compte par personne, avec des " +
        "informations exactes. Nous pouvons suspendre un compte en cas " +
        "de fraude, de multi-comptes ou de manquement grave à ces " +
        "conditions.",
    ],
  },
  {
    titre: "3. Le paiement protégé (escrow)",
    paragraphes: [
      "L'acheteur paie via le prestataire partenaire ; les fonds restent " +
        "bloqués. Le vendeur est payé après la validation de l'acheteur, " +
        "ou après la fenêtre d'inspection sans litige ouvert. En cas de " +
        "litige, les fonds restent bloqués jusqu'à la décision motivée " +
        "d'un arbitre de la plateforme.",
    ],
  },
  {
    titre: "4. Les vendeurs",
    paragraphes: [
      "Le vendeur décrit ses produits honnêtement (photos et vidéos " +
        "réelles), tient son stock à jour, prépare la commande avec " +
        "preuve et la remise contre code OTP. La vérification en trois " +
        "niveaux (téléphone, identité, boutique) est nécessaire pour " +
        "certains avantages ; un faux document entraîne la suspension " +
        "définitive.",
    ],
  },
  {
    titre: "5. Les acheteurs",
    paragraphes: [
      "L'acheteur inspecte le colis à la livraison et pendant la " +
        "fenêtre d'inspection (48 h par défaut) : conforme → il " +
        "confirme ; problème → il ouvre un litige avec photos. Abuser du " +
        "litige (commandes répétées contestées de mauvaise foi) peut " +
        "entraîner la suspension.",
    ],
  },
  {
    titre: "6. Commissions de la plateforme",
    paragraphes: [
      "Pour financer le service, Hoolaare Shop retient une commission " +
        "sur chaque vente au moment du reversement : 5 % du montant des " +
        "produits (frais de livraison exclus), avec un minimum de 300 " +
        "FCFA et un plafond de 25 000 FCFA par commande. Les vendeurs " +
        "vérifiés au niveau 3 (téléphone, identité et boutique " +
        "contrôlée) bénéficient d'un taux réduit à 3 %. Le détail " +
        "figure sur chaque reversement dans l'espace vendeur.",
    ],
  },
  {
    titre: "7. Litiges et arbitrage",
    paragraphes: [
      "Les litiges sont tranchés par la plateforme sur preuves des deux " +
        "parties, avec une décision motivée et opposable. Les issues " +
        "possibles : reversement au vendeur ou remboursement de " +
        "l'acheteur (avec retour du colis). La décision tient compte des " +
        "délais et des preuves fournies par chacun.",
    ],
  },
  {
    titre: "8. Usages interdits",
    paragraphes: [
      "Produits interdits par la loi sénégalaise, contrefaçons, " +
        "annonces trompeuses, revente de données, harcèlement, tentatives " +
        "de contourner le paiement protégé (demander un paiement direct " +
        "hors plateforme annule toute protection), ou manipulation des " +
        "avis et évaluations. Les signalements de la communauté sont " +
        "examinés par la modération.",
    ],
  },
  {
    titre: "9. Responsabilité",
    paragraphes: [
      "Hoolaare Shop met tout en œuvre pour la disponibilité du service, " +
        "sans garantie d'accessibilité ininterrompue. Notre " +
        "responsabilité est limitée aux montants des transactions " +
        "concernées, sauf faute grave. Le contenu des fiches produits " +
        "relève de la responsabilité de leurs vendeurs.",
    ],
  },
  {
    titre: "10. Droit applicable",
    paragraphes: [
      "Ces conditions sont régies par le droit sénégalais. Contact : " +
        "hoolaare.shop@gmail.com.",
    ],
  },
];

export default function PageCGU() {
  return (
    <div className="mx-auto w-full max-w-3xl px-4 py-10">
      <p className="text-xs font-extrabold uppercase tracking-widest text-sarcelle-600">
        Règles du jeu
      </p>
      <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-marine-900 sm:text-3xl">
        Conditions générales d&apos;utilisation
      </h1>
      <p className="mt-2 text-sm text-texte-doux">
        Dernière mise à jour : {MIS_A_JOUR} · Hoolaare Shop, Dakar, Sénégal
      </p>

      <div className="mt-8 space-y-5">
        {SECTIONS.map((section) => (
          <section
            key={section.titre}
            className="rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5"
          >
            <h2 className="text-base font-extrabold text-marine-900">
              {section.titre}
            </h2>
            <div className="mt-3 space-y-3">
              {section.paragraphes.map((paragraphe, indice) => (
                <p
                  key={indice}
                  className="text-sm leading-relaxed text-texte-doux"
                >
                  {paragraphe}
                </p>
              ))}
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}
