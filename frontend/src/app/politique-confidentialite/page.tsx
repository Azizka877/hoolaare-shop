// Page publique « Politique de confidentialité » — requise par Meta pour
// l'application WhatsApp Business (3.2) et par la loi sénégalaise sur la
// protection des données personnelles (n° 2008-12 du 25 février 2008).
// Rendu SERVEUR : aucune donnée personnelle n'est collectée sur cette
// page. Textes dans des constantes (règle react/no-unescaped-entities).

import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Politique de confidentialité — Hoolaare Shop",
  description:
    "Comment Hoolaare Shop collecte, utilise et protège tes données " +
    "personnelles : compte, commandes, paiements, notifications et tes " +
    "droits (accès, rectification, suppression).",
};

const MIS_A_JOUR = "2 janvier 2027";

const SECTIONS: { titre: string; paragraphes: string[] }[] = [
  {
    titre: "1. Qui sommes-nous",
    paragraphes: [
      "Hoolaare Shop est une place de marché en ligne qui met en relation " +
        "des acheteurs et des vendeurs au Sénégal. Nous sommes responsable " +
        "du traitement des données décrit dans cette politique. " +
        "Pour toute question : hoolaare.shop@gmail.com.",
    ],
  },
  {
    titre: "2. Quelles données collectons-nous",
    paragraphes: [
      "Ton compte : nom d'utilisateur, numéro de téléphone, adresse " +
        "e-mail (facultative) et un mot de passe qui n'est JAMAIS stocké " +
        "en clair (il est haché de façon irréversible).",
      "Tes commandes et livraisons : adresse de livraison, téléphone de " +
        "contact, notes, produits commandés et leur suivi (expédition, " +
        "remise par code OTP, inspection).",
      "Tes paiements : ils passent par notre prestataire agréé (PayDunya) " +
        "sous forme de paiement protégé. Nous ne voyons et ne stockons " +
        "JAMAIS tes codes secrets, ton solde ni tes données bancaires — " +
        "seule la référence et le statut du paiement sont conservés.",
      "Tes échanges : messages du chat produits, offres de négociation " +
        "(barga), avis vérifiés, signalements et litiges (avec preuves " +
        "photos/vidéos que TU choisis de déposer).",
      "Tes préférences : favoris, boutiques suivies, points de fidélité " +
        "et parrainage.",
      "Ton téléphone vérifié (optionnel) : si tu le vérifies par code " +
        "OTP, il permet de te notifier des mises à jour de tes commandes, " +
        "notamment par SMS ou WhatsApp.",
      "Sur ton appareil : un jeton de session conservé dans le " +
        "stockage local de ton navigateur pour te garder connecté — " +
        "aucun traceur publicitaire n'est déposé.",
    ],
  },
  {
    titre: "3. Pourquoi traitons-nous ces données",
    paragraphes: [
      "Fournir le service : créer ton compte, gérer ton panier, tes " +
        "commandes, les livraisons et le paiement protégé.",
      "Sécurité et confiance : vérifier les téléphones, sécuriser les " +
        "remises par code OTP, organiser les litiges, détecter les " +
        "comportements frauduleux (limitation de tentatives, journal des " +
        "actions sensibles).",
      "Te tenir informé : notifications in-app et, si tu as vérifié ton " +
        "numéro, messages de suivi de commande (expédition, livraison, " +
        "litige, décision) — jamais de publicité non sollicitée.",
      "Nos obligations : comptabilité des reversements et commissions, " +
        "réponse aux réclamations et aux autorités compétentes.",
    ],
  },
  {
    titre: "4. Avec qui partageons-nous ces données",
    paragraphes: [
      "Les vendeurs des produits que tu commandes : ils voient ton nom " +
        "d'utilisateur, l'adresse de livraison et le téléphone de contact " +
        "de LA commande concernée — rien d'autre.",
      "Nos prestataires techniques : l'hébergeur du site et de l'API, " +
        "l'hébergeur de la base de données et le stockage des médias " +
        "(photos, vidéos). Ils agissent sur nos instructions uniquement.",
      "Le prestataire de paiement (PayDunya) : pour encaisser et " +
        "reverser les fonds sous paiement protégé ; il traite tes " +
        "paiements sous ses propres conditions.",
      "WhatsApp (Meta Platforms Ireland Ltd) : UNIQUEMENT si ton numéro " +
        "est vérifié — pour t'envoyer les mises à jour de TES commandes, " +
        "via des messages de suivi. Tu peux désactiver ce canal en nous " +
        "écrivant.",
      "Aucune vente de données. Aucun partage publicitaire.",
    ],
  },
  {
    titre: "5. Combien de temps conservons-nous les données",
    paragraphes: [
      "Le temps de ton compte, et jusqu'à 10 ans pour les documents " +
        "financiers (commandes, paiements, reversements, litiges) pour " +
        "répondre aux obligations légales. Les données de commandes " +
        "servent aussi à prouver les transactions en cas de litige ou de " +
        "réclamation tardive.",
    ],
  },
  {
    titre: "6. Tes droits",
    paragraphes: [
      "Tu peux à tout moment : accéder à tes données, les rectifier " +
        "depuis ton profil, demander leur suppression ou te désabonner " +
        "des notifications par téléphone. Écris-nous à " +
        "hoolaare.shop@gmail.com depuis le numéro ou l'adresse de ton " +
        "compte : nous répondons dans un délai raisonnable.",
      "Conformément à la loi sénégalaise n° 2008-12 du 25 février 2008 " +
        "sur la protection des données à caractère personnel, tu peux " +
        "aussi saisir la Commission de protection des Données " +
        "Personnelles (CDP) du Sénégal.",
    ],
  },
  {
    titre: "7. Sécurité",
    paragraphes: [
      "Communications chiffrées (HTTPS), mots de passe hachés, jetons de " +
        "session à durée limitée, vérification des téléphones par code " +
        "OTP à usage unique, limitation des tentatives (anti-force " +
        "brute), journalisation des actions sensibles et rôles " +
        "d'administration restreints. Aucun système n'est parfait : en " +
        "cas d'incident affectant tes données, nous t'en informerions et " +
        "le déclarerions aux autorités compétentes.",
    ],
  },
  {
    titre: "8. Évolutions de cette politique",
    paragraphes: [
      "Cette politique peut évoluer avec le service ; la date de " +
        "dernière mise à jour figure en haut de la page et les " +
        "changements importants te seraient notifiés dans l'application.",
    ],
  },
];

export default function PagePolitiqueConfidentialite() {
  return (
    <div className="mx-auto w-full max-w-3xl px-4 py-10">
      <p className="text-xs font-extrabold uppercase tracking-widest text-sarcelle-600">
        Transparence
      </p>
      <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-marine-900 sm:text-3xl">
        Politique de confidentialité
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
