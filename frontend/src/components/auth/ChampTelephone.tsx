"use client";

// Lot 13 — champ téléphone avec indicatif pays (adapté de Wuro Am).
// Le projet n'ajoute AUCUNE dépendance (convention des lots 6-12 :
// l'écosystème reste next/react/tanstack) — la table des indicatifs est
// donc statique, en dur, limitée aux pays utiles à la communauté
// (Sénégal en tête, Afrique de l'Ouest et centrale, Maghreb, diaspora
// Europe / Amérique du Nord / Golfe). La valeur émise est en E.164
// (« +221771234567 ») : le format attendu par User.phone (20 caractères
// max) et par la vérification OTP du lot 5.

import { useEffect, useMemo, useRef, useState } from "react";

interface PaysOption {
  code: string;
  nom: string;
  indicatif: string;
}

// (code ISO, nom français, indicatif) — l'ordre d'affichage est calculé
// en dessous : Sénégal d'abord, puis tri alphabétique par nom français.
const PAYS_BRUT: PaysOption[] = [
  { code: "SN", nom: "Sénégal", indicatif: "+221" },
  { code: "GM", nom: "Gambie", indicatif: "+220" },
  { code: "GN", nom: "Guinée", indicatif: "+224" },
  { code: "GW", nom: "Guinée-Bissau", indicatif: "+245" },
  { code: "ML", nom: "Mali", indicatif: "+223" },
  { code: "BF", nom: "Burkina Faso", indicatif: "+226" },
  { code: "CI", nom: "Côte d'Ivoire", indicatif: "+225" },
  { code: "GH", nom: "Ghana", indicatif: "+233" },
  { code: "TG", nom: "Togo", indicatif: "+228" },
  { code: "BJ", nom: "Bénin", indicatif: "+229" },
  { code: "NG", nom: "Nigeria", indicatif: "+234" },
  { code: "LR", nom: "Liberia", indicatif: "+231" },
  { code: "SL", nom: "Sierra Leone", indicatif: "+232" },
  { code: "MR", nom: "Mauritanie", indicatif: "+222" },
  { code: "NE", nom: "Niger", indicatif: "+227" },
  { code: "TD", nom: "Tchad", indicatif: "+235" },
  { code: "CM", nom: "Cameroun", indicatif: "+237" },
  { code: "GA", nom: "Gabon", indicatif: "+241" },
  { code: "CG", nom: "Congo-Brazzaville", indicatif: "+242" },
  { code: "CD", nom: "RD Congo", indicatif: "+243" },
  { code: "AO", nom: "Angola", indicatif: "+244" },
  { code: "CV", nom: "Cap-Vert", indicatif: "+238" },
  { code: "GQ", nom: "Guinée équatoriale", indicatif: "+240" },
  { code: "ST", nom: "Sao Tomé-et-Principe", indicatif: "+239" },
  { code: "MA", nom: "Maroc", indicatif: "+212" },
  { code: "DZ", nom: "Algérie", indicatif: "+213" },
  { code: "TN", nom: "Tunisie", indicatif: "+216" },
  { code: "LY", nom: "Libye", indicatif: "+218" },
  { code: "EG", nom: "Égypte", indicatif: "+20" },
  { code: "KE", nom: "Kenya", indicatif: "+254" },
  { code: "TZ", nom: "Tanzanie", indicatif: "+255" },
  { code: "UG", nom: "Ouganda", indicatif: "+256" },
  { code: "ET", nom: "Éthiopie", indicatif: "+251" },
  { code: "ZA", nom: "Afrique du Sud", indicatif: "+27" },
  { code: "NA", nom: "Namibie", indicatif: "+264" },
  { code: "BW", nom: "Botswana", indicatif: "+267" },
  { code: "ZW", nom: "Zimbabwe", indicatif: "+263" },
  { code: "ZM", nom: "Zambie", indicatif: "+260" },
  { code: "MW", nom: "Malawi", indicatif: "+265" },
  { code: "MZ", nom: "Mozambique", indicatif: "+258" },
  { code: "MG", nom: "Madagascar", indicatif: "+261" },
  { code: "MU", nom: "Maurice", indicatif: "+230" },
  { code: "RW", nom: "Rwanda", indicatif: "+250" },
  { code: "BI", nom: "Burundi", indicatif: "+257" },
  { code: "DJ", nom: "Djibouti", indicatif: "+253" },
  { code: "SO", nom: "Somalie", indicatif: "+252" },
  { code: "SD", nom: "Soudan", indicatif: "+249" },
  { code: "FR", nom: "France", indicatif: "+33" },
  { code: "BE", nom: "Belgique", indicatif: "+32" },
  { code: "IT", nom: "Italie", indicatif: "+39" },
  { code: "ES", nom: "Espagne", indicatif: "+34" },
  { code: "PT", nom: "Portugal", indicatif: "+351" },
  { code: "DE", nom: "Allemagne", indicatif: "+49" },
  { code: "NL", nom: "Pays-Bas", indicatif: "+31" },
  { code: "GB", nom: "Royaume-Uni", indicatif: "+44" },
  { code: "CH", nom: "Suisse", indicatif: "+41" },
  { code: "AT", nom: "Autriche", indicatif: "+43" },
  { code: "LU", nom: "Luxembourg", indicatif: "+352" },
  { code: "GR", nom: "Grèce", indicatif: "+30" },
  { code: "PL", nom: "Pologne", indicatif: "+48" },
  { code: "RO", nom: "Roumanie", indicatif: "+40" },
  { code: "TR", nom: "Turquie", indicatif: "+90" },
  { code: "RU", nom: "Russie", indicatif: "+7" },
  { code: "US", nom: "États-Unis", indicatif: "+1" },
  { code: "CA", nom: "Canada", indicatif: "+1" },
  { code: "MX", nom: "Mexique", indicatif: "+52" },
  { code: "BR", nom: "Brésil", indicatif: "+55" },
  { code: "SA", nom: "Arabie Saoudite", indicatif: "+966" },
  { code: "AE", nom: "Émirats Arabes Unis", indicatif: "+971" },
  { code: "QA", nom: "Qatar", indicatif: "+974" },
  { code: "KW", nom: "Koweït", indicatif: "+965" },
  { code: "OM", nom: "Oman", indicatif: "+968" },
  { code: "BH", nom: "Bahreïn", indicatif: "+973" },
  { code: "LB", nom: "Liban", indicatif: "+961" },
  { code: "JO", nom: "Jordanie", indicatif: "+962" },
  { code: "IQ", nom: "Irak", indicatif: "+964" },
  { code: "IN", nom: "Inde", indicatif: "+91" },
  { code: "PK", nom: "Pakistan", indicatif: "+92" },
  { code: "BD", nom: "Bangladesh", indicatif: "+880" },
  { code: "CN", nom: "Chine", indicatif: "+86" },
  { code: "JP", nom: "Japon", indicatif: "+81" },
  { code: "KR", nom: "Corée du Sud", indicatif: "+82" },
  { code: "MY", nom: "Malaisie", indicatif: "+60" },
  { code: "SG", nom: "Singapour", indicatif: "+65" },
  { code: "ID", nom: "Indonésie", indicatif: "+62" },
  { code: "TH", nom: "Thaïlande", indicatif: "+66" },
  { code: "VN", nom: "Viêt Nam", indicatif: "+84" },
  { code: "PH", nom: "Philippines", indicatif: "+63" },
  { code: "HK", nom: "Hong Kong", indicatif: "+852" },
  { code: "AU", nom: "Australie", indicatif: "+61" },
  { code: "NZ", nom: "Nouvelle-Zélande", indicatif: "+64" },
];

const SENEGAL = PAYS_BRUT[0];

interface ProprietesChampTelephone {
  /** E.164 complet (ex : « +221771234567 ») ou « » — état du parent. */
  value: string;
  onChange: (value: string) => void;
  label?: string;
  aide?: string;
}

export default function ChampTelephone({
  value,
  onChange,
  label = "Téléphone",
  aide,
}: ProprietesChampTelephone) {
  const [pays, setPays] = useState<PaysOption>(SENEGAL);
  const [numero, setNumero] = useState("");
  const [ouvert, setOuvert] = useState(false);
  const [recherche, setRecherche] = useState("");
  const conteneurRef = useRef<HTMLDivElement>(null);

  // Tri : Sénégal d'abord, puis ordre alphabétique français (calculé
  // une seule fois — la table est constante).
  const options = useMemo<PaysOption[]>(() => {
    const tries = [...PAYS_BRUT].sort((a, b) =>
      a.nom.localeCompare(b.nom, "fr"),
    );
    return [SENEGAL, ...tries.filter((p) => p.code !== "SN")];
  }, []);

  const resultats = useMemo<PaysOption[]>(() => {
    const q = recherche.trim().toLowerCase().replace("+", "");
    if (!q) return options;
    return options.filter(
      (p) =>
        p.nom.toLowerCase().includes(q) ||
        p.indicatif.replace("+", "").includes(q),
    );
  }, [options, recherche]);

  // Le parent vide le formulaire (envoi réussi) → repartir de zéro.
  // Ajustement d'état PENDANT le rendu (pattern React « you might
  // not need an effect ») : eslint react-hooks v6 interdit le
  // setState synchrone dans un effet (set-state-in-effect).
  const [valuePrecedent, setValuePrecedent] = useState(value);
  if (value !== valuePrecedent) {
    setValuePrecedent(value);
    if (value === "") {
      setNumero("");
    }
  }

  // Fermer le dropdown au clic extérieur (sans bibliothèque).
  useEffect(() => {
    if (!ouvert) return;
    const fermer = (e: MouseEvent) => {
      if (!conteneurRef.current?.contains(e.target as Node)) {
        setOuvert(false);
        setRecherche("");
      }
    };
    document.addEventListener("mousedown", fermer);
    return () => document.removeEventListener("mousedown", fermer);
  }, [ouvert]);

  function emettre(paysChoisi: PaysOption, num: string) {
    const chiffres = num.replace(/[^0-9]/g, "").replace(/^0+/, "");
    onChange(chiffres === "" ? "" : paysChoisi.indicatif + chiffres);
  }

  function choisirPays(nouveauPays: PaysOption) {
    setPays(nouveauPays);
    setOuvert(false);
    setRecherche("");
    emettre(nouveauPays, numero);
  }

  const chiffres = numero.replace(/[^0-9]/g, "").replace(/^0+/, "");
  // Sans libphonenumber-js (zéro dépendance), la garde est la longueur :
  // un numéro national plausible fait 6 à 14 chiffres. On ne gronde pas
  // pendant la frappe (dès 4 chiffres seulement).
  const invalide =
    chiffres.length >= 4 && (chiffres.length < 6 || chiffres.length > 14);

  return (
    <div ref={conteneurRef} className="relative">
      <label className="relative block">
        <span className="mb-1.5 block text-sm font-bold text-marine-900">
          {label}
        </span>
        <div
          className={
            "flex w-full items-stretch overflow-hidden rounded-xl border bg-white transition " +
            (invalide
              ? "border-red-400"
              : "border-bordure focus-within:border-sarcelle-600")
          }
        >
          {/* Sélecteur d'indicatif */}
          <button
            type="button"
            onClick={() => setOuvert((o) => !o)}
            className="flex shrink-0 items-center gap-1 border-r border-bordure px-3 text-sm font-semibold text-marine-900 transition hover:bg-marine-50"
            aria-label={"Indicatif pays : " + pays.nom}
            aria-expanded={ouvert}
          >
            <span>{pays.indicatif}</span>
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={2}
              strokeLinecap="round"
              strokeLinejoin="round"
              className="h-3.5 w-3.5 text-texte-doux"
              aria-hidden="true"
            >
              <path d="m6 9 6 6 6-6" />
            </svg>
          </button>

          {/* Numéro national */}
          <input
            type="tel"
            inputMode="tel"
            autoComplete="tel"
            value={numero}
            onChange={(e) => {
              setNumero(e.target.value);
              emettre(pays, e.target.value);
            }}
            placeholder="77 123 45 67"
            className="w-full bg-transparent px-3 py-2.5 text-sm text-marine-900 placeholder:text-texte-doux/60 focus:outline-none"
          />
        </div>
        {invalide ? (
          <span className="mt-1 block text-xs text-red-500">
            Numéro incomplet pour l&apos;indicatif choisi.
          </span>
        ) : aide ? (
          <span className="mt-1 block text-xs text-texte-doux">{aide}</span>
        ) : null}
      </label>

      {/* Dropdown recherche de pays */}
      {ouvert && (
        <div className="absolute z-30 mt-1 w-full overflow-hidden rounded-xl border border-bordure bg-white shadow-lg">
          <div className="border-b border-bordure p-2">
            <div className="flex items-center gap-2 rounded-lg bg-marine-50 px-3 py-2">
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth={2}
                strokeLinecap="round"
                strokeLinejoin="round"
                className="h-4 w-4 shrink-0 text-texte-doux"
                aria-hidden="true"
              >
                <circle cx="11" cy="11" r="8" />
                <path d="m21 21-4.35-4.35" />
              </svg>
              <input
                autoFocus
                value={recherche}
                onChange={(e) => setRecherche(e.target.value)}
                placeholder="Rechercher un pays ou un indicatif…"
                className="w-full bg-transparent text-sm text-marine-900 placeholder:text-texte-doux/60 focus:outline-none"
              />
            </div>
          </div>
          <ul className="max-h-64 overflow-y-auto">
            {resultats.map((p) => (
              <li key={p.code}>
                <button
                  type="button"
                  onClick={() => choisirPays(p)}
                  className={
                    "flex w-full items-center justify-between px-3 py-2 text-left text-sm transition hover:bg-marine-50 " +
                    (p.code === pays.code
                      ? "font-semibold text-sarcelle-600"
                      : "text-marine-900")
                  }
                >
                  <span>{p.nom}</span>
                  <span className="text-texte-doux">{p.indicatif}</span>
                </button>
              </li>
            ))}
            {resultats.length === 0 && (
              <li className="px-3 py-4 text-center text-sm text-texte-doux">
                Aucun pays trouvé.
              </li>
            )}
          </ul>
        </div>
      )}
    </div>
  );
}
