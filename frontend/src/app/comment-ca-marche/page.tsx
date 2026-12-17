// Lot 17 — page publique « Comment ça marche ? » (CDC §15 : étapes achat
// protégé, livraison, inspection et remboursement). Rendu SERVEUR (SEO) :
// la section d'accueil est réutilisée, puis garanties détaillées, FAQ en
// accordéons natifs <details> (aucun JavaScript) et appels à l'action.
// Les textes longs vivent dans des constantes : aucun apostrophe brut
// dans les nœuds JSX (règle react/no-unescaped-entities).

import Link from "next/link";
import CommentCaMarche from "@/components/accueil/CommentCaMarche";

export const metadata = {
  title: "Comment ça marche — Hoolaare Shop",
  description:
    "Étapes de l'achat protégé Hoolaare Shop : paiement bloqué chez le " +
    "prestataire, preuve de préparation, code OTP à la remise, inspection " +
    "de 48 h, puis reversement au vendeur ou remboursement.",
};

const INTRO =
  "Tu paies, le vendeur prépare avec preuve, le livreur présente un code " +
  "OTP, tu inspectes pendant 48 h. Tant que tu n'as pas validé, tes fonds " +
  "restent bloqués.";

const GARANTIES = [
  {
    titre: "Paiement sous séquestre",
    texte:
      "Tu paies via Wave ou Orange Money chez le prestataire partenaire. " +
      "Tes fonds restent bloqués : le vendeur ne peut pas les toucher tant " +
      "que tu n'as pas validé la réception.",
  },
  {
    titre: "Preuve de préparation",
    texte:
      "Le vendeur archive une photo ou vidéo du produit et du colis scellé " +
      "avant expédition — en cas de problème, la preuve existe déjà.",
  },
  {
    titre: "Remise par code OTP",
    texte:
      "À la livraison, un code unique à usage unique est présenté par le " +
      "livreur. Sans ce code, aucune remise n'est confirmée.",
  },
  {
    titre: "Inspection de 48 heures",
    texte:
      "Tu inspectes le colis pendant la fenêtre d'inspection. Conforme → " +
      "le vendeur est payé. Problème → tu ouvres un litige avec photos, " +
      "les fonds restent bloqués le temps de l'examen.",
  },
];

const FAQ = [
  {
    q: "Quand le vendeur reçoit-il son argent ?",
    a:
      "Uniquement après ta validation, ou après la fenêtre d'inspection de " +
      "48 h sans litige ouvert. C'est le principe du paiement protégé : " +
      "les fonds ne sortent du séquestre qu'une fois la livraison confirmée.",
  },
  {
    q: "Que se passe-t-il si le produit ne correspond pas à l'annonce ?",
    a:
      "Tu refuses la remise ou tu ouvres un litige pendant l'inspection, " +
      "avec photos ou vidéos à l'appui. L'équipe Hoolaare examine les " +
      "preuves des deux parties puis tranche : remboursement intégral, " +
      "partiel, ou retour du produit.",
  },
  {
    q: "Puis-je changer d'avis après avoir payé ?",
    a:
      "Avant l'expédition, la commande peut encore être annulée selon son " +
      "statut. Après la livraison, un changement d'avis est un motif de " +
      "litige particulier : les frais de retour sont définis à l'avance et " +
      "l'historique des refus est conservé.",
  },
  {
    q: "Comment savoir si un vendeur est fiable ?",
    a:
      "Chaque boutique affiche des indicateurs de confiance : téléphone " +
      "vérifié, identité vérifiée, boutique contrôlée, ancienneté et " +
      "catalogue réel. L'annuaire /boutiques liste toutes les boutiques " +
      "visibles avec leurs badges.",
  },
  {
    q: "Les avis sont-ils authentiques ?",
    a:
      "Oui — c'est la règle RG-09 de la plateforme : un avis ne peut être " +
      "publié que par un acheteur dont la commande a été effectivement " +
      "réalisée. Les avis vérifiés arrivent dans le prochain lot.",
  },
];

const CTA_TITRE = "Prêt à essayer l'achat protégé ?";
const CTA_SOUS_TITRE =
  "Parcourez le catalogue ou ouvrez votre boutique — les vendeurs " +
  "publient gratuitement dès la création du compte.";

export default function PageCommentCaMarche() {
  return (
    <main>
      {/* Bandeau d'intro */}
      <section className="bg-marine-900 text-white">
        <div className="mx-auto w-full max-w-6xl px-4 py-14 sm:px-6">
          <p className="text-xs font-bold uppercase tracking-widest text-sarcelle-300">
            Achat protégé
          </p>
          <h1 className="mt-2 max-w-2xl text-3xl font-extrabold tracking-tight sm:text-4xl">
            Acheter sur Hoolaare Shop, sans stress
          </h1>
          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-white/80 sm:text-base">
            {INTRO}
          </p>
        </div>
      </section>

      {/* Les 4 étapes — section réutilisée de l'accueil (lot 14) */}
      <CommentCaMarche />

      {/* Garanties détaillées */}
      <section className="bg-marine-50">
        <div className="mx-auto w-full max-w-6xl px-4 py-14 sm:px-6">
          <div className="mx-auto max-w-2xl text-center">
            <p className="text-xs font-bold uppercase tracking-widest text-sarcelle-600">
              Nos garanties
            </p>
            <h2 className="mt-2 text-2xl font-bold tracking-tight text-marine-900 sm:text-3xl">
              Ce que Hoolaare Shop protège, à chaque étape
            </h2>
          </div>
          <div className="mt-10 grid gap-5 sm:grid-cols-2">
            {GARANTIES.map((garantie) => (
              <div
                key={garantie.titre}
                className="rounded-2xl border border-bordure bg-white p-6 shadow-sm"
              >
                <div className="flex items-center gap-2.5">
                  <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-sarcelle-50">
                    <svg
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth={2}
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      className="h-4.5 w-4.5 text-sarcelle-700"
                      aria-hidden="true"
                    >
                      <path d="M4.5 12.75l6 6 9-13.5" />
                    </svg>
                  </span>
                  <h3 className="text-sm font-extrabold text-marine-900">
                    {garantie.titre}
                  </h3>
                </div>
                <p className="mt-3 text-sm leading-relaxed text-texte-doux">
                  {garantie.texte}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* FAQ — accordéons natifs, sans JavaScript (SEO) */}
      <section className="bg-white">
        <div className="mx-auto w-full max-w-3xl px-4 py-14 sm:px-6">
          <h2 className="text-center text-2xl font-bold tracking-tight text-marine-900 sm:text-3xl">
            Questions fréquentes
          </h2>
          <div className="mt-8 space-y-3">
            {FAQ.map((entree) => (
              <details
                key={entree.q}
                className="rounded-2xl border border-bordure bg-white p-5 shadow-sm"
              >
                <summary className="cursor-pointer list-none text-sm font-extrabold text-marine-900">
                  {entree.q}
                </summary>
                <p className="mt-3 text-sm leading-relaxed text-texte-doux">
                  {entree.a}
                </p>
              </details>
            ))}
          </div>
        </div>
      </section>

      {/* Appels à l'action */}
      <section className="bg-gradient-to-br from-marine-900 via-marine-800 to-sarcelle-800 text-white">
        <div className="mx-auto w-full max-w-6xl px-4 py-14 text-center sm:px-6">
          <h2 className="text-2xl font-extrabold tracking-tight sm:text-3xl">
            {CTA_TITRE}
          </h2>
          <p className="mx-auto mt-3 max-w-xl text-sm leading-relaxed text-white/80">
            {CTA_SOUS_TITRE}
          </p>
          <div className="mt-7 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <Link
              href="/"
              className="w-full rounded-xl bg-sarcelle-600 px-6 py-3 text-sm font-extrabold text-white shadow-lg shadow-sarcelle-600/30 transition hover:bg-sarcelle-500 sm:w-auto"
            >
              Découvrir le catalogue
            </Link>
            <Link
              href="/inscription"
              className="w-full rounded-xl border border-white/30 bg-white/10 px-6 py-3 text-sm font-extrabold text-white transition hover:bg-white/20 sm:w-auto"
            >
              Devenir vendeur
            </Link>
          </div>
        </div>
      </section>
    </main>
  );
}
