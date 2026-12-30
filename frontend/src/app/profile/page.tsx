"use client";

import Link from "next/link";
import { FormEvent, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ErreurApi,
  Signalement,
  StatutVerification,
  Utilisateur,
  apiFetch,
  effacerTokens,
  envoyerCodeTelephone,
  mesSignalements,
  profil,
  statutVerification,
  verifierCodeTelephone,
} from "../../lib/api";

type InfosProfil = Utilisateur & {
  first_name?: string | null;
  last_name?: string | null;
  date_joined?: string | null;
  last_login?: string | null;
};

interface Adresse {
  id: number;
  libelle: string;
  destinataire: string;
  telephone: string;
  ville: string;
  quartier: string;
  principale: boolean;
}

type Onglet = "profil" | "adresses" | "securite" | "signalements";
type ErreursChamps = Record<string, string>;
type EtatPage = "chargement" | "pret" | "nonConnecte" | "erreur";

interface FormAdresse {
  id?: number;
  libelle: string;
  destinataire: string;
  telephone: string;
  ville: string;
  quartier: string;
  principale: boolean;
}

const VILLES = [
  "Dakar",
  "Thiès",
  "M'Bour",
  "Saint-Louis",
  "Ziguinchor",
  "Kaolack",
  "Touba",
  "Diourbel",
  "Louga",
  "Autre",
];

function lireErreurs400(corps: unknown): {
  champs: ErreursChamps;
  globale: string;
} {
  const champs: ErreursChamps = {};
  let globale = "";
  if (corps && typeof corps === "object" && !Array.isArray(corps)) {
    for (const [cle, valeur] of Object.entries(
      corps as Record<string, unknown>,
    )) {
      const message = Array.isArray(valeur)
        ? String(valeur[0])
        : String(valeur);
      if (cle === "detail" || cle === "non_field_errors") {
        if (!globale) globale = message;
      } else {
        champs[cle] = message;
      }
    }
  }
  return { champs, globale };
}

function formaterDate(valeur?: string | null): string {
  if (!valeur) return "";
  const date = new Date(valeur);
  if (isNaN(date.getTime())) return "";
  return date.toLocaleDateString("fr-FR", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

function libelleConnexion(valeur?: string | null): string {
  if (!valeur) return "—";
  const date = new Date(valeur);
  if (isNaN(date.getTime())) return "—";
  const aujourdhui = new Date();
  const hier = new Date();
  hier.setDate(hier.getDate() - 1);
  const memeJour = (a: Date, b: Date) =>
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate();
  if (memeJour(date, aujourdhui)) return "Aujourd'hui";
  if (memeJour(date, hier)) return "Hier";
  return formaterDate(valeur);
}

function initiales(u: InfosProfil): string {
  const p = (u.first_name || "").trim();
  const n = (u.last_name || "").trim();
  const lettres = ((p[0] || "") + (n[0] || "")).toUpperCase();
  if (lettres) return lettres;
  return (u.username || "..").slice(0, 2).toUpperCase();
}

function masqueTelephone(numero?: string | null): string {
  const net = (numero || "").replace(/\s+/g, "");
  if (!net) return "votre numéro";
  if (net.length <= 5) return net;
  return net.slice(0, 5) + " *** ** **";
}

function infosAppareil(): { navigateur: string; systeme: string } {
  if (typeof navigator === "undefined")
    return { navigateur: "Navigateur", systeme: "" };
  const ua = navigator.userAgent;
  let navigateur = "Navigateur";
  if (ua.includes("Edg/")) navigateur = "Edge";
  else if (ua.includes("OPR/")) navigateur = "Opera";
  else if (ua.includes("Chrome/")) navigateur = "Chrome";
  else if (ua.includes("Firefox/")) navigateur = "Firefox";
  else if (ua.includes("Safari/")) navigateur = "Safari";
  let systeme = "";
  if (ua.includes("Windows")) systeme = "Windows";
  else if (ua.includes("Android")) systeme = "Android";
  else if (ua.includes("iPhone") || ua.includes("iPad")) systeme = "iOS";
  else if (ua.includes("Mac OS")) systeme = "macOS";
  else if (ua.includes("Linux")) systeme = "Linux";
  return { navigateur, systeme };
}

function Icone(props: { nom: string; taille?: number }) {
  const taille = props.taille || 18;
  const traits = {
    width: taille,
    height: taille,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 2,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true,
  };
  if (props.nom === "utilisateur") {
    return (
      <svg {...traits}>
        <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
        <circle cx="12" cy="7" r="4" />
      </svg>
    );
  }
  if (props.nom === "epingle") {
    return (
      <svg {...traits}>
        <path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0Z" />
        <circle cx="12" cy="10" r="3" />
      </svg>
    );
  }
  if (props.nom === "bouclier") {
    return (
      <svg {...traits}>
        <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z" />
      </svg>
    );
  }
  if (props.nom === "cle") {
    return (
      <svg {...traits}>
        <circle cx="7.5" cy="15.5" r="4.5" />
        <path d="m21 2-9.6 9.6" />
        <path d="m15.5 7.5 3 3L22 7l-3-3" />
      </svg>
    );
  }
  if (props.nom === "smartphone") {
    return (
      <svg {...traits}>
        <rect x="5" y="2" width="14" height="20" rx="2" ry="2" />
        <line x1="12" y1="18" x2="12.01" y2="18" />
      </svg>
    );
  }
  if (props.nom === "courriel") {
    return (
      <svg {...traits}>
        <rect x="2" y="4" width="20" height="16" rx="2" />
        <path d="m22 7-10 6L2 7" />
      </svg>
    );
  }
  if (props.nom === "plus") {
    return (
      <svg {...traits}>
        <line x1="12" y1="5" x2="12" y2="19" />
        <line x1="5" y1="12" x2="19" y2="12" />
      </svg>
    );
  }
  if (props.nom === "coche") {
    return (
      <svg {...traits}>
        <path d="M20 6 9 17l-5-5" />
      </svg>
    );
  }
  if (props.nom === "alerte") {
    return (
      <svg {...traits}>
        <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0Z" />
        <line x1="12" y1="9" x2="12" y2="13" />
        <line x1="12" y1="17" x2="12.01" y2="17" />
      </svg>
    );
  }
  if (props.nom === "chevron") {
    return (
      <svg {...traits}>
        <path d="m9 18 6-6-6-6" />
      </svg>
    );
  }
  if (props.nom === "ordinateur") {
    return (
      <svg {...traits}>
        <rect x="2" y="3" width="20" height="14" rx="2" ry="2" />
        <line x1="8" y1="21" x2="16" y2="21" />
        <line x1="12" y1="17" x2="12" y2="21" />
      </svg>
    );
  }
  if (props.nom === "drapeau") {
    return (
      <svg {...traits}>
        <path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1Z" />
        <line x1="4" y1="22" x2="4" y2="15" />
      </svg>
    );
  }
  return null;
}

export default function PageProfil() {
  const [etat, setEtat] = useState<EtatPage>("chargement");
  const [messageErreur, setMessageErreur] = useState("");
  const [infos, setInfos] = useState<InfosProfil | null>(null);
  const [adresses, setAdresses] = useState<Adresse[]>([]);
  const [onglet, setOnglet] = useState<Onglet>("profil");
  const router = useRouter();
  // Onglet Profil
  const [form, setForm] = useState({
    prenom: "",
    nom: "",
    email: "",
    telephone: "",
  });
  const [erreursInfos, setErreursInfos] = useState<ErreursChamps>({});
  const [erreurGlobaleInfos, setErreurGlobaleInfos] = useState("");
  const [succesInfos, setSuccesInfos] = useState("");
  const [infosEnCours, setInfosEnCours] = useState(false);

  // Onglet Adresses
  const [formAdresse, setFormAdresse] = useState<FormAdresse | null>(null);
  const [erreursAdresse, setErreursAdresse] = useState<ErreursChamps>({});
  const [messageAdresses, setMessageAdresses] = useState("");
  const [adresseEnCours, setAdresseEnCours] = useState(false);
  const [suppressionAdresse, setSuppressionAdresse] = useState<number | null>(
    null,
  );
  const minuteurSuppression = useRef<ReturnType<typeof setTimeout> | null>(
    null,
  );

  // Onglet Signalements (fonctionnalité n°2 — S-5 : historique personnel)
  const [signalements, setSignalements] = useState<Signalement[]>([]);
  const [signalementsCharges, setSignalementsCharges] = useState(false);

  async function chargerSignalements() {
    if (signalementsCharges) return;
    try {
      const page = await mesSignalements();
      setSignalements(page.results);
    } catch {
      setSignalements([]);
    } finally {
      setSignalementsCharges(true);
    }
  }

  // Onglet Sécurité
  const [panneauMdp, setPanneauMdp] = useState(false);
  const [mdp, setMdp] = useState({ ancien: "", nouveau: "", confirmation: "" });
  const [erreursMdp, setErreursMdp] = useState<ErreursChamps>({});
  const [erreurGlobaleMdp, setErreurGlobaleMdp] = useState("");
  const [succesMdp, setSuccesMdp] = useState("");
  const [mdpEnCours, setMdpEnCours] = useState(false);

  const [panneauOtp, setPanneauOtp] = useState(false);
  const [messageOtp, setMessageOtp] = useState("");
  const [codeDev, setCodeDev] = useState("");
  const [codeOtp, setCodeOtp] = useState("");
  const [erreurOtp, setErreurOtp] = useState("");
  const [otpEnCours, setOtpEnCours] = useState(false);

  // Lot 34 : badges de vérification vendeur (téléphone / identité / boutique)
  const [statutVerif, setStatutVerif] = useState<StatutVerification | null>(
    null,
  );

  const [panneauSuppression, setPanneauSuppression] = useState(false);
  const [confirmation, setConfirmation] = useState("");
  const [erreurSuppression, setErreurSuppression] = useState("");
  const [suppressionEnCours, setSuppressionEnCours] = useState(false);

  async function chargerAdresses(): Promise<boolean> {
    try {
      const reponse = await apiFetch("/auth/adresses/");
      if (!reponse.ok)
        throw new ErreurApi(reponse.status, "Chargement impossible.");
      setAdresses((await reponse.json()) as Adresse[]);
      return true;
    } catch {
      setMessageAdresses(
        "Impossible de charger les adresses depuis le serveur.",
      );
      return false;
    }
  }

  async function charger(): Promise<boolean> {
    try {                      
      const u: InfosProfil = await profil();
      setInfos(u);
      setForm({
        prenom: u.first_name || "",
        nom: u.last_name || "",
        email: u.email || "",
        telephone: u.phone || "",
      });
      const reponse = await apiFetch("/auth/adresses/");
      if (reponse.ok) setAdresses((await reponse.json()) as Adresse[]);
      if (u.role === "vendeur") {
        try {
          setStatutVerif(await statutVerification());
        } catch {
          setStatutVerif(null);
        }
      } else {
        setStatutVerif(null);
      }
      setEtat("pret");
      setMessageErreur("");
      return true;
    } catch (e) {
      if (e instanceof ErreurApi && e.statut === 401) {
        setEtat("nonConnecte");
      } else {
        setMessageErreur(
          e instanceof Error ? e.message : "Le serveur ne répond pas.",
        );
        setEtat("erreur");
        
      }
      return false;
    }
  }

    useEffect(() => {
    // Faux positif : `charger` est async, ses setState ne partent qu'après le
    // premier `await` (réponse réseau). La règle ne trace pas à travers les
    // frontières async et croit à un setState synchrone. Fetch initial voulu.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    charger()
    return () => {
      if (minuteurSuppression.current)
        clearTimeout(minuteurSuppression.current);
    };
  }, []);

  if (etat === "chargement") {
    return (
      <div className="hp31-page">
        <div className="hp31-conteneur">
          <div className="hp31-carte hp31-attente">
            Chargement de votre compte…
          </div>
        </div>
      </div>
    );
  }

  if (etat === "nonConnecte") {
    return (
      <div className="hp31-page">
        <div className="hp31-conteneur hp31-conteneur-etroit">
          <div className="hp31-carte hp31-etat">
            <span className="hp31-icone-rond">
              <Icone nom="utilisateur" />
            </span>
            <h2>Connectez-vous pour accéder à votre compte</h2>
            <p>
              Gérez vos informations, vos adresses de livraison et votre
              sécurité.
            </p>
            <Link href="/connexion" className="hp31-btn">
              Se connecter
            </Link>
          </div>
        </div>
      </div>
    );
  }

  if (etat === "erreur") {
    return (
      <div className="hp31-page">
        <div className="hp31-conteneur hp31-conteneur-etroit">
          <div className="hp31-carte hp31-etat">
            <span className="hp31-icone-rond hp31-icone-rouge">
              <Icone nom="alerte" />
            </span>
            <h2>Impossible de joindre le serveur</h2>
            <p>{messageErreur}</p>
            <button className="hp31-btn" onClick={() => charger()}>
              Réessayer
            </button>
          </div>
        </div>
      </div>
    );
  }

  const u = infos as InfosProfil;
  const appareil = infosAppareil();
  const aujourdhui = formaterDate(new Date().toISOString());
  const nomComplet = ((u.first_name || "") + " " + (u.last_name || "")).trim();

  const criteres = [
    { nom: "Téléphone vérifié", ok: u.is_phone_verified },
    { nom: "Adresse de livraison", ok: adresses.length > 0 },
    { nom: "E-mail renseigné", ok: Boolean((u.email || "").trim()) },
  ];
  if (u.role === "vendeur" && statutVerif) {
    criteres.push(
      { nom: "Identité vérifiée", ok: statutVerif.identite.verifie },
      { nom: "Boutique contrôlée", ok: statutVerif.boutique_controlee.verifie },
    );
  }
  const pourcentage = Math.round(
    (criteres.filter((c) => c.ok).length / criteres.length) * 100,
  );

  const formInitial = JSON.stringify({
    prenom: u.first_name || "",
    nom: u.last_name || "",
    email: u.email || "",
    telephone: u.phone || "",
  });
  const formulaireModifie = JSON.stringify(form) !== formInitial;

  const attenduConfirmation =
    (u.email || "").trim().toLowerCase() ||
    "@" + (u.username || "").toLowerCase();

  async function enregistrerProfil(e: FormEvent) {
    e.preventDefault();
    setInfosEnCours(true);
    setErreursInfos({});
    setErreurGlobaleInfos("");
    setSuccesInfos("");
    try {
      const reponse = await apiFetch("/auth/me/", {
        method: "PATCH",
        body: JSON.stringify({
          first_name: form.prenom,
          last_name: form.nom,
          email: form.email,
          phone: form.telephone,
        }),
      });
      const corps = await reponse.json().catch(() => null);
      if (!reponse.ok) {
        const analyse = lireErreurs400(corps);
        setErreursInfos(analyse.champs);
        setErreurGlobaleInfos(analyse.globale || "Modification refusée.");
        return;
      }
      const misAJour = corps as InfosProfil;
      setInfos(misAJour);
      setSuccesInfos("Modifications enregistrées.");
    } catch (err) {
      setErreurGlobaleInfos(
        err instanceof ErreurApi ? err.message : "Le serveur ne répond pas.",
      );
    } finally {
      setInfosEnCours(false);
    }
  }

  function annulerProfil() {
    if (!infos) return;
    setForm({
      prenom: infos.first_name || "",
      nom: infos.last_name || "",
      email: infos.email || "",
      telephone: infos.phone || "",
    });
    setErreursInfos({});
    setErreurGlobaleInfos("");
    setSuccesInfos("");
  }

  function ouvrirFormulaireAdresse(a: Adresse | null) {
    setErreursAdresse({});
    setMessageAdresses("");
    if (a) {
      setFormAdresse({
        id: a.id,
        libelle: a.libelle,
        destinataire: a.destinataire,
        telephone: a.telephone,
        ville: a.ville,
        quartier: a.quartier,
        principale: a.principale,
      });
    } else {
      setFormAdresse({
        libelle: "",
        destinataire: nomComplet || u.username,
        telephone: u.phone || "",
        ville: "Dakar",
        quartier: "",
        principale: adresses.length === 0,
      });
    }
  }

  async function enregistrerAdresse(e: FormEvent) {
    e.preventDefault();
    if (!formAdresse) return;
    setAdresseEnCours(true);
    setErreursAdresse({});
    setMessageAdresses("");
    const corps = {
      libelle: formAdresse.libelle,
      destinataire: formAdresse.destinataire,
      telephone: formAdresse.telephone,
      ville: formAdresse.ville,
      quartier: formAdresse.quartier,
      principale: formAdresse.principale,
    };
    try {
      const reponse = formAdresse.id
        ? await apiFetch("/auth/adresses/" + formAdresse.id + "/", {
            method: "PATCH",
            body: JSON.stringify(corps),
          })
        : await apiFetch("/auth/adresses/", {
            method: "POST",
            body: JSON.stringify(corps),
          });
      const analyse = lireErreurs400(await reponse.json().catch(() => null));
      if (!reponse.ok) {
        setErreursAdresse(analyse.champs);
        setMessageAdresses(
          analyse.globale || "Adresse refusée — vérifiez les champs.",
        );
        return;
      }
      setFormAdresse(null);
      await chargerAdresses();
      await charger();
    } catch (err) {
      setMessageAdresses(
        err instanceof ErreurApi ? err.message : "Le serveur ne répond pas.",
      );
    } finally {
      setAdresseEnCours(false);
    }
  }

  async function definirPrincipale(a: Adresse) {
    setMessageAdresses("");
    try {
      const reponse = await apiFetch("/auth/adresses/" + a.id + "/", {
        method: "PATCH",
        body: JSON.stringify({ principale: true }),
      });
      if (!reponse.ok) {
        setMessageAdresses("Impossible de changer l'adresse principale.");
        return;
      }
      await chargerAdresses();
    } catch {
      setMessageAdresses("Le serveur ne répond pas.");
    }
  }

  function supprimerAdresse(a: Adresse) {
    setMessageAdresses("");
    if (suppressionAdresse !== a.id) {
      setSuppressionAdresse(a.id);
      if (minuteurSuppression.current)
        clearTimeout(minuteurSuppression.current);
      minuteurSuppression.current = setTimeout(
        () => setSuppressionAdresse(null),
        5000,
      );
      return;
    }
    if (minuteurSuppression.current) clearTimeout(minuteurSuppression.current);
    setSuppressionAdresse(null);
    apiFetch("/auth/adresses/" + a.id + "/", { method: "DELETE" })
      .then((reponse) => {
        if (!reponse.ok) {
          setMessageAdresses("Impossible de supprimer cette adresse.");
          return null;
        }
        return chargerAdresses();
      })
      .then(() => charger())
      .catch(() => setMessageAdresses("Le serveur ne répond pas."));
  }

  async function enregistrerMdp(e: FormEvent) {
    e.preventDefault();
    setMdpEnCours(true);
    setErreursMdp({});
    setErreurGlobaleMdp("");
    setSuccesMdp("");
    try {
      const reponse = await apiFetch("/auth/changer-mot-de-passe/", {
        method: "POST",
        body: JSON.stringify(mdp),
      });
      const corps = await reponse.json().catch(() => null);
      if (!reponse.ok) {
        const analyse = lireErreurs400(corps);
        setErreursMdp(analyse.champs);
        setErreurGlobaleMdp(analyse.globale || "Changement refusé.");
        return;
      }
      setSuccesMdp("Mot de passe mis à jour avec succès.");
      setMdp({ ancien: "", nouveau: "", confirmation: "" });
    } catch (err) {
      setErreurGlobaleMdp(
        err instanceof ErreurApi ? err.message : "Le serveur ne répond pas.",
      );
    } finally {
      setMdpEnCours(false);
    }
  }

  async function demanderCode() {
    setOtpEnCours(true);
    setErreurOtp("");
    setMessageOtp("");
    try {
      const donnees = await envoyerCodeTelephone();
      setMessageOtp(donnees.detail);
      setCodeDev(donnees.code_dev || "");
    } catch (err) {
      setErreurOtp(
        err instanceof ErreurApi
          ? err.message
          : "Impossible d'émettre le code.",
      );
    } finally {
      setOtpEnCours(false);
    }
  }

  async function validerCode() {
    setOtpEnCours(true);
    setErreurOtp("");
    try {
      const message = await verifierCodeTelephone(codeOtp);
      setMessageOtp(message);
      setCodeDev("");
      setCodeOtp("");
      await charger();
    } catch (err) {
      setErreurOtp(
        err instanceof ErreurApi
          ? err.message
          : "Code refusé — vérifiez et réessayez.",
      );
    } finally {
      setOtpEnCours(false);
    }
  }

  async function supprimerCompte() {
    setSuppressionEnCours(true);
    setErreurSuppression("");
    try {
      const reponse = await apiFetch("/auth/supprimer-compte/", {
        method: "POST",
        body: JSON.stringify({ confirmation: confirmation.trim() }),
      });
      const corps = await reponse.json().catch(() => null);
      if (!reponse.ok) {
        const analyse = lireErreurs400(corps);
        setErreurSuppression(
          analyse.globale || "Suppression refusée — vérifiez la confirmation.",
        );
        return;
      }
      effacerTokens();
      router.push("/");
    } catch (err) {
      setErreurSuppression(
        err instanceof ErreurApi ? err.message : "Le serveur ne répond pas.",
      );
    } finally {
      setSuppressionEnCours(false);
    }
  }

  return (
    <div className="hp31-page">
      <div className="hp31-conteneur">
        <header className="hp31-hero">
          <div className="hp31-hero-principal">
            <div className="hp31-hero-avatar">
              {initiales(u)}
              {u.is_phone_verified ? (
                <span className="hp31-hero-avatar-badge">
                  <Icone nom="coche" taille={11} />
                </span>
              ) : null}
            </div>
            <div className="hp31-hero-infos">
              <div className="hp31-hero-titre-ligne">
                <h1>{nomComplet || u.username}</h1>
                <span className="hp31-pilule-hero">@{u.username}</span>
                <span className="hp31-pilule-hero hp31-pilule-role">
                  {(u.role || "acheteur").toUpperCase()}
                </span>
              </div>
              <p className="hp31-hero-texte">
                Gérez vos informations personnelles, vos adresses de livraison
                et la sécurité de votre compte.
              </p>
              <div className="hp31-hero-chips">
                <span
                  className={
                    "hp31-chip" +
                    (u.is_phone_verified ? "" : " hp31-chip-attention")
                  }
                >
                  <Icone nom="smartphone" taille={14} />
                  {u.is_phone_verified
                    ? "Téléphone vérifié"
                    : "Téléphone non vérifié"}
                </span>
                <span className="hp31-chip">
                  <Icone nom="bouclier" taille={14} /> Fonds protégés par OTP
                </span>
                <span className="hp31-chip">
                  <Icone nom="coche" taille={14} /> Compte actif
                </span>
                {u.role === "vendeur" && statutVerif ? (
                  <span
                    className={
                      "hp31-chip" +
                      (statutVerif.vendeur_verifie
                        ? ""
                        : " hp31-chip-attention")
                    }
                  >
                    <Icone nom="bouclier" taille={14} />
                    {statutVerif.vendeur_verifie
                      ? "Vendeur vérifié"
                      : "Vendeur en cours de vérification"}
                  </span>
                ) : null}
              </div>
            </div>
          </div>
          <div className="hp31-hero-stats">
            <div>
              <strong>{formaterDate(u.date_joined) || "—"}</strong>
              <span>Membre depuis</span>
            </div>
            <div>
              <strong>{libelleConnexion(u.last_login)}</strong>
              <span>Dernière connexion</span>
            </div>
            <div>
              <strong>{String(adresses.length)}</strong>
              <span>
                Adresse{adresses.length > 1 ? "s" : ""} enregistrée
                {adresses.length > 1 ? "s" : ""}
              </span>
            </div>
          </div>
        </header>

        <div className="hp31-grille">
          <aside className="hp31-colonne">
            <nav
              className="hp31-carte hp31-nav"
              aria-label="Sections du compte"
            >
              <button
                type="button"
                className={
                  onglet === "profil"
                    ? "hp31-nav-item hp31-actif"
                    : "hp31-nav-item"
                }
                onClick={() => setOnglet("profil")}
              >
                <Icone nom="utilisateur" />
                <span>Mon profil</span>
                <Icone nom="chevron" taille={15} />
              </button>
              <button
                type="button"
                className={
                  onglet === "adresses"
                    ? "hp31-nav-item hp31-actif"
                    : "hp31-nav-item"
                }
                onClick={() => setOnglet("adresses")}
              >
                <Icone nom="epingle" />
                <span>Mes adresses</span>
                <span className="hp31-nav-compteur">{adresses.length}</span>
                <Icone nom="chevron" taille={15} />
              </button>
              <button
                type="button"
                className={
                  onglet === "signalements"
                    ? "hp31-nav-item hp31-actif"
                    : "hp31-nav-item"
                }
                onClick={() => {
                  setOnglet("signalements");
                  void chargerSignalements();
                }}
              >
                <Icone nom="drapeau" />
                <span>Mes signalements</span>
                <span className="hp31-nav-compteur">{signalements.length}</span>
                <Icone nom="chevron" taille={15} />
              </button>
              <button
                type="button"
                className={
                  onglet === "securite"
                    ? "hp31-nav-item hp31-actif"
                    : "hp31-nav-item"
                }
                onClick={() => setOnglet("securite")}
              >
                <Icone nom="bouclier" />
                <span>Sécurité &amp; protection</span>
                <span
                  className={
                    u.is_phone_verified
                      ? "hp31-nav-pill hp31-nav-pill-otp"
                      : "hp31-nav-pill hp31-nav-pill-attention"
                  }
                >
                  {u.is_phone_verified ? "OTP" : "À activer"}
                </span>
                <Icone nom="chevron" taille={15} />
              </button>
            </nav>

            <section className="hp31-carte hp31-confiance">
              <div className="hp31-confiance-entete">
                <h2>Confiance &amp; vérification</h2>
                <strong>{pourcentage} %</strong>
              </div>
              <p className="hp31-confiance-sous">
                Complétez votre profil pour commander en toute confiance.
              </p>
              <div className="hp31-barre">
                <span style={{ width: pourcentage + "%" }} />
              </div>
              <ul>
                {criteres.map((critere) => (
                  <li key={critere.nom}>
                    <span
                      className={
                        critere.ok ? "hp31-cercle-ok" : "hp31-cercle-vide"
                      }
                    >
                      {critere.ok ? <Icone nom="coche" taille={11} /> : null}
                    </span>
                    <span className="hp31-critere-nom">{critere.nom}</span>
                    <span
                      className={
                        critere.ok
                          ? "hp31-critere-etat hp31-etat-ok"
                          : "hp31-critere-etat hp31-etat-attente"
                      }
                    >
                      {critere.ok ? "Validé" : "À faire"}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          </aside>

          <main className="hp31-contenu">
            {onglet === "profil" && (
              <section className="hp31-carte">
                <div className="hp31-carte-entete">
                  <div>
                    <h2>Informations personnelles</h2>
                    <p>Ces informations identifient votre compte Hoolaare.</p>
                  </div>
                  <span className="hp31-pilule-neutre">Profil Hoolaare</span>
                </div>
                <form onSubmit={enregistrerProfil} noValidate>
                  <div className="hp31-form-grille">
                    <div>
                      <label htmlFor="hp31-prenom">Prénom</label>
                      <input
                        id="hp31-prenom"
                        value={form.prenom}
                        onChange={(e) =>
                          setForm({ ...form, prenom: e.target.value })
                        }
                        placeholder="Votre prénom"
                      />
                      {erreursInfos.first_name && (
                        <p className="hp31-erreur-champ">
                          {erreursInfos.first_name}
                        </p>
                      )}
                    </div>
                    <div>
                      <label htmlFor="hp31-nom">Nom</label>
                      <input
                        id="hp31-nom"
                        value={form.nom}
                        onChange={(e) =>
                          setForm({ ...form, nom: e.target.value })
                        }
                        placeholder="Votre nom"
                      />
                      {erreursInfos.last_name && (
                        <p className="hp31-erreur-champ">
                          {erreursInfos.last_name}
                        </p>
                      )}
                    </div>
                    <div>
                      <label htmlFor="hp31-email">Adresse e-mail</label>
                      <div className="hp31-champ-icone">
                        <span>
                          <Icone nom="courriel" taille={15} />
                        </span>
                        <input
                          id="hp31-email"
                          type="email"
                          value={form.email}
                          onChange={(e) =>
                            setForm({ ...form, email: e.target.value })
                          }
                          placeholder="vous@exemple.sn"
                        />
                      </div>
                      {erreursInfos.email && (
                        <p className="hp31-erreur-champ">
                          {erreursInfos.email}
                        </p>
                      )}
                    </div>
                    <div>
                      <div className="hp31-label-ligne">
                        <label htmlFor="hp31-telephone">Téléphone mobile</label>
                        <span
                          className={
                            u.is_phone_verified
                              ? "hp31-note-verifie"
                              : "hp31-note-attention"
                          }
                        >
                          {u.is_phone_verified ? "Vérifié" : "Non vérifié"}
                        </span>
                      </div>
                      <div className="hp31-champ-icone">
                        <span>
                          <Icone nom="smartphone" taille={15} />
                        </span>
                        <input
                          id="hp31-telephone"
                          value={form.telephone}
                          onChange={(e) =>
                            setForm({ ...form, telephone: e.target.value })
                          }
                          placeholder="+221 77 000 00 00"
                        />
                      </div>
                      {erreursInfos.phone && (
                        <p className="hp31-erreur-champ">
                          {erreursInfos.phone}
                        </p>
                      )}
                    </div>
                    <div className="hp31-champ-large">
                      <label htmlFor="hp31-username">Identifiant</label>
                      <input
                        id="hp31-username"
                        value={"@" + u.username}
                        disabled
                        readOnly
                      />
                      <p className="hp31-note-champ">
                        Votre identifiant est votre nom d&apos;utilisateur
                        public — non modifiable.
                      </p>
                    </div>
                  </div>
                  {succesInfos && (
                    <p className="hp31-succes-ligne">{succesInfos}</p>
                  )}
                  {erreurGlobaleInfos && (
                    <p className="hp31-erreur-globale">{erreurGlobaleInfos}</p>
                  )}
                  <div className="hp31-form-footer">
                    <span>
                      Membre depuis le {formaterDate(u.date_joined) || "—"}
                    </span>
                    <div className="hp31-boutons-droite">
                      <button
                        type="button"
                        className="hp31-btn-blanc"
                        onClick={annulerProfil}
                      >
                        Annuler
                      </button>
                      <button
                        className="hp31-btn"
                        disabled={!formulaireModifie || infosEnCours}
                      >
                        {infosEnCours
                          ? "Enregistrement…"
                          : "Enregistrer les modifications"}
                      </button>
                    </div>
                  </div>
                </form>
              </section>
            )}

            {onglet === "adresses" && (
              <section className="hp31-carte">
                <div className="hp31-carte-entete">
                  <div>
                    <h2>Adresses de livraison</h2>
                    <p>
                      Lieux de livraison et points de retrait de vos commandes.
                    </p>
                  </div>
                  <button
                    className="hp31-btn"
                    onClick={() => ouvrirFormulaireAdresse(null)}
                  >
                    <Icone nom="plus" taille={15} /> Ajouter une adresse
                  </button>
                </div>

                {formAdresse && (
                  <form
                    className="hp31-form-adresse"
                    onSubmit={enregistrerAdresse}
                    noValidate
                  >
                    <h3>
                      {formAdresse.id
                        ? "Modifier l'adresse"
                        : "Nouvelle adresse"}
                    </h3>
                    <div className="hp31-form-grille">
                      <div>
                        <label htmlFor="hp31-ad-libelle">Libellé</label>
                        <input
                          id="hp31-ad-libelle"
                          value={formAdresse.libelle}
                          onChange={(e) =>
                            setFormAdresse({
                              ...formAdresse,
                              libelle: e.target.value,
                            })
                          }
                          placeholder="Maison, Atelier, Dépôt…"
                        />
                        {erreursAdresse.libelle && (
                          <p className="hp31-erreur-champ">
                            {erreursAdresse.libelle}
                          </p>
                        )}
                      </div>
                      <div>
                        <label htmlFor="hp31-ad-destinataire">
                          Destinataire
                        </label>
                        <input
                          id="hp31-ad-destinataire"
                          value={formAdresse.destinataire}
                          onChange={(e) =>
                            setFormAdresse({
                              ...formAdresse,
                              destinataire: e.target.value,
                            })
                          }
                          placeholder="Nom du destinataire"
                        />
                        {erreursAdresse.destinataire && (
                          <p className="hp31-erreur-champ">
                            {erreursAdresse.destinataire}
                          </p>
                        )}
                      </div>
                      <div>
                        <label htmlFor="hp31-ad-telephone">Téléphone</label>
                        <input
                          id="hp31-ad-telephone"
                          value={formAdresse.telephone}
                          onChange={(e) =>
                            setFormAdresse({
                              ...formAdresse,
                              telephone: e.target.value,
                            })
                          }
                          placeholder="+221 77 000 00 00"
                        />
                        {erreursAdresse.telephone && (
                          <p className="hp31-erreur-champ">
                            {erreursAdresse.telephone}
                          </p>
                        )}
                      </div>
                      <div>
                        <label htmlFor="hp31-ad-ville">Ville</label>
                        <select
                          id="hp31-ad-ville"
                          value={formAdresse.ville}
                          onChange={(e) =>
                            setFormAdresse({
                              ...formAdresse,
                              ville: e.target.value,
                            })
                          }
                        >
                          {VILLES.map((ville) => (
                            <option key={ville} value={ville}>
                              {ville}
                            </option>
                          ))}
                        </select>
                        {erreursAdresse.ville && (
                          <p className="hp31-erreur-champ">
                            {erreursAdresse.ville}
                          </p>
                        )}
                      </div>
                      <div className="hp31-champ-large">
                        <label htmlFor="hp31-ad-quartier">Quartier / rue</label>
                        <input
                          id="hp31-ad-quartier"
                          value={formAdresse.quartier}
                          onChange={(e) =>
                            setFormAdresse({
                              ...formAdresse,
                              quartier: e.target.value,
                            })
                          }
                          placeholder="Rue 14 X Avenue Blaise Diagne, Médina…"
                        />
                        {erreursAdresse.quartier && (
                          <p className="hp31-erreur-champ">
                            {erreursAdresse.quartier}
                          </p>
                        )}
                      </div>
                    </div>
                    <label className="hp31-interrupteur-ligne">
                      <input
                        type="checkbox"
                        checked={formAdresse.principale}
                        onChange={(e) =>
                          setFormAdresse({
                            ...formAdresse,
                            principale: e.target.checked,
                          })
                        }
                      />
                      <span>Définir comme adresse principale</span>
                    </label>
                    {messageAdresses && (
                      <p className="hp31-erreur-globale">{messageAdresses}</p>
                    )}
                    <div className="hp31-boutons-droite hp31-form-footer-fin">
                      <button
                        type="button"
                        className="hp31-btn-blanc"
                        onClick={() => setFormAdresse(null)}
                      >
                        Annuler
                      </button>
                      <button className="hp31-btn" disabled={adresseEnCours}>
                        {adresseEnCours
                          ? "Enregistrement…"
                          : "Enregistrer l'adresse"}
                      </button>
                    </div>
                  </form>
                )}

                {adresses.length === 0 && !formAdresse ? (
                  <div className="hp31-vide">
                    <span className="hp31-icone-rond">
                      <Icone nom="epingle" />
                    </span>
                    <p>Aucune adresse enregistrée pour le moment.</p>
                    <p className="hp31-vide-sous">
                      Ajoutez-en une pour accélérer vos prochaines commandes.
                    </p>
                  </div>
                ) : (
                  <div className="hp31-grille-adresses">
                    {adresses.map((a) => (
                      <article
                        key={a.id}
                        className={
                          "hp31-carte-adresse" +
                          (a.principale ? " hp31-carte-adresse-principale" : "")
                        }
                      >
                        <header>
                          <h3>{a.libelle}</h3>
                          <span
                            className={
                              a.principale
                                ? "hp31-pilule-principale"
                                : "hp31-pilule-neutre"
                            }
                          >
                            {a.principale ? "Principale" : "Adresse"}
                          </span>
                        </header>
                        <p>{a.destinataire}</p>
                        <p>
                          {a.quartier} — {a.ville}
                        </p>
                        <footer>
                          <strong>{a.telephone}</strong>
                          <div className="hp31-actions-adresse">
                            {!a.principale && (
                              <button
                                type="button"
                                onClick={() => definirPrincipale(a)}
                              >
                                Définir principale
                              </button>
                            )}
                            <button
                              type="button"
                              onClick={() => ouvrirFormulaireAdresse(a)}
                            >
                              Modifier
                            </button>
                            <button
                              type="button"
                              className={
                                suppressionAdresse === a.id
                                  ? "hp31-lien-rouge-fort"
                                  : "hp31-lien-rouge"
                              }
                              onClick={() => supprimerAdresse(a)}
                            >
                              {suppressionAdresse === a.id
                                ? "Confirmer la suppression"
                                : "Supprimer"}
                            </button>
                          </div>
                        </footer>
                      </article>
                    ))}
                  </div>
                )}

                {!formAdresse && messageAdresses && (
                  <p className="hp31-erreur-globale">{messageAdresses}</p>
                )}
              </section>
            )}

            {onglet === "signalements" && (
              <section className="hp31-carte">
                <div className="hp31-carte-entete">
                  <div>
                    <h2>Mes signalements</h2>
                    <p>
                      Les contenus que vous avez signalés et leur traitement par
                      la modération — l&apos;auteur d&apos;un signalement n&apos;est
                      jamais révélé au vendeur.
                    </p>
                  </div>
                  <span className="hp31-pilule-neutre">Confidentiel</span>
                </div>
                {!signalementsCharges ? (
                  <p style={{ margin: 0, fontSize: 13, color: "var(--hp31-mute)" }}>
                    Chargement…
                  </p>
                ) : signalements.length === 0 ? (
                  <p style={{ margin: 0, fontSize: 13, color: "var(--hp31-mute)" }}>
                    Aucun signalement pour le moment. Un produit ou un avis
                    douteux ? Le bouton « Signaler » est sur chaque fiche.
                  </p>
                ) : (
                  <ul style={{ display: "grid", gap: "12px" }}>
                    {signalements.map((s) => (
                      <li
                        key={s.id}
                        className="hp31-ligne-securite"
                        style={{ alignItems: "center" }}
                      >
                        <span className="hp31-icone-rond">
                          <Icone nom="drapeau" />
                        </span>
                        <div className="hp31-ligne-texte">
                          <h3>
                            {s.cible_libelle} —{" "}
                            {s.motif === "arnaque"
                              ? "Arnaque / prix trompeur"
                              : s.motif === "non_conforme"
                                ? "Description non conforme"
                                : s.motif === "contenu_interdit"
                                  ? "Contenu interdit"
                                  : s.motif === "contrefacon"
                                    ? "Contrefaçon suspectée"
                                    : s.motif === "spam"
                                      ? "Spam / publicité"
                                      : "Autre"}
                          </h3>
                          <p>
                            {s.statut === "en_attente"
                              ? "En attente de traitement par la modération."
                              : s.statut === "traite"
                                ? "Traité" +
                                  (s.decision_motif
                                    ? " — « " + s.decision_motif + " »"
                                    : "")
                                : "Rejeté" +
                                  (s.decision_motif
                                    ? " — « " + s.decision_motif + " »"
                                    : "")}
                            {" · déposé le "}
                            {formaterDate(s.created_at)}
                          </p>
                        </div>
                        <span
                          className={
                            s.statut === "en_attente"
                              ? "hp31-nav-pill hp31-nav-pill-attention"
                              : "hp31-nav-pill hp31-nav-pill-otp"
                          }
                        >
                          {s.statut === "en_attente" ? "En attente" : "Clos"}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            )}

            {onglet === "securite" && (
              <>
                <section className="hp31-carte">
                  <div className="hp31-carte-entete">
                    <div>
                      <h2>Sécurité &amp; protection du compte</h2>
                      <p>Sécurisez vos connexions et vos transactions.</p>
                    </div>
                  </div>

                  <div className="hp31-ligne-securite">
                    <span className="hp31-icone-rond">
                      <Icone nom="cle" />
                    </span>
                    <div className="hp31-ligne-texte">
                      <h3>Mot de passe</h3>
                      <p>
                        Modifiez régulièrement votre mot de passe pour protéger
                        votre compte.
                      </p>
                    </div>
                    <button
                      type="button"
                      className="hp31-btn-blanc"
                      onClick={() => {
                        setPanneauMdp(!panneauMdp);
                        setPanneauOtp(false);
                      }}
                    >
                      Modifier le mot de passe
                    </button>
                  </div>

                  {panneauMdp && (
                    <form
                      className="hp31-panneau"
                      onSubmit={enregistrerMdp}
                      noValidate
                    >
                      <div className="hp31-form-grille">
                        <div>
                          <label htmlFor="hp31-mdp-ancien">
                            Mot de passe actuel
                          </label>
                          <input
                            id="hp31-mdp-ancien"
                            type="password"
                            value={mdp.ancien}
                            onChange={(e) =>
                              setMdp({ ...mdp, ancien: e.target.value })
                            }
                            autoComplete="current-password"
                          />
                          {erreursMdp.ancien && (
                            <p className="hp31-erreur-champ">
                              {erreursMdp.ancien}
                            </p>
                          )}
                        </div>
                        <div>
                          <label htmlFor="hp31-mdp-nouveau">
                            Nouveau mot de passe
                          </label>
                          <input
                            id="hp31-mdp-nouveau"
                            type="password"
                            value={mdp.nouveau}
                            onChange={(e) =>
                              setMdp({ ...mdp, nouveau: e.target.value })
                            }
                            autoComplete="new-password"
                          />
                          {erreursMdp.nouveau && (
                            <p className="hp31-erreur-champ">
                              {erreursMdp.nouveau}
                            </p>
                          )}
                        </div>
                        <div>
                          <label htmlFor="hp31-mdp-confirmation">
                            Confirmer le nouveau mot de passe
                          </label>
                          <input
                            id="hp31-mdp-confirmation"
                            type="password"
                            value={mdp.confirmation}
                            onChange={(e) =>
                              setMdp({ ...mdp, confirmation: e.target.value })
                            }
                            autoComplete="new-password"
                          />
                          {erreursMdp.confirmation && (
                            <p className="hp31-erreur-champ">
                              {erreursMdp.confirmation}
                            </p>
                          )}
                        </div>
                      </div>
                      {succesMdp && (
                        <p className="hp31-succes-ligne">{succesMdp}</p>
                      )}
                      {erreurGlobaleMdp && (
                        <p className="hp31-erreur-globale">
                          {erreurGlobaleMdp}
                        </p>
                      )}
                      <div className="hp31-boutons-droite">
                        <button
                          type="button"
                          className="hp31-btn-blanc"
                          onClick={() => {
                            setPanneauMdp(false);
                            setErreursMdp({});
                            setErreurGlobaleMdp("");
                            setSuccesMdp("");
                          }}
                        >
                          Annuler
                        </button>
                        <button className="hp31-btn" disabled={mdpEnCours}>
                          {mdpEnCours ? "Mise à jour…" : "Mettre à jour"}
                        </button>
                      </div>
                    </form>
                  )}

                  <div className="hp31-ligne-securite">
                    <span className="hp31-icone-rond">
                      <Icone nom="smartphone" />
                    </span>
                    <div className="hp31-ligne-texte">
                      <h3>
                        Double authentification (OTP SMS)
                        <span
                          className={
                            u.is_phone_verified
                              ? "hp31-pilule-validee"
                              : "hp31-pilule-attente"
                          }
                        >
                          {u.is_phone_verified ? "Activée" : "À activer"}
                        </span>
                      </h3>
                      <p>
                        Un code unique est envoyé au {masqueTelephone(u.phone)}{" "}
                        à chaque nouvelle connexion.
                      </p>
                    </div>
                    <button
                      type="button"
                      className="hp31-btn-blanc"
                      onClick={() => {
                        setPanneauOtp(!panneauOtp);
                        setPanneauMdp(false);
                      }}
                    >
                      {u.is_phone_verified ? "Gérer" : "Vérifier maintenant"}
                    </button>
                  </div>

                  {panneauOtp && (
                    <div className="hp31-panneau">
                      <p className="hp31-panneau-texte">
                        Recevez un code à 6 chiffres, puis saisissez-le pour
                        vérifier votre numéro de téléphone.
                      </p>
                      <div className="hp31-boutons-droite">
                        <button
                          className="hp31-btn-blanc"
                          onClick={demanderCode}
                          disabled={otpEnCours}
                        >
                          {otpEnCours ? "Envoi…" : "Recevoir un code"}
                        </button>
                      </div>
                      {messageOtp && (
                        <p className="hp31-succes-ligne">{messageOtp}</p>
                      )}
                      {codeDev && (
                        <p className="hp31-note-dev">
                          Mode développement — code OTP :{" "}
                          <strong>{codeDev}</strong>
                        </p>
                      )}
                      {codeDev && (
                        <div className="hp31-otp-ligne">
                          <input
                            value={codeOtp}
                            onChange={(e) =>
                              setCodeOtp(
                                e.target.value.replace(/\D/g, "").slice(0, 6),
                              )
                            }
                            placeholder="Code à 6 chiffres"
                            inputMode="numeric"
                            maxLength={6}
                          />
                          <button
                            className="hp31-btn"
                            onClick={validerCode}
                            disabled={otpEnCours || codeOtp.length !== 6}
                          >
                            Valider le code
                          </button>
                        </div>
                      )}
                      {erreurOtp && (
                        <p className="hp31-erreur-globale">{erreurOtp}</p>
                      )}
                    </div>
                  )}

                  <div className="hp31-ligne-securite">
                    <span className="hp31-icone-rond hp31-icone-neutre">
                      <Icone nom="bouclier" />
                    </span>
                    <div className="hp31-ligne-texte">
                      <h3>
                        Confirmation OTP avant retrait Wave / Orange Money
                        <span className="hp31-pilule-bientot">Bientôt</span>
                      </h3>
                      <p>
                        Empêche tout changement de numéro de versement sans
                        validation par SMS.
                      </p>
                    </div>
                    <span
                      className="hp31-interrupteur hp31-interrupteur-off"
                      aria-hidden="true"
                    >
                      <span />
                    </span>
                  </div>

                  <div className="hp31-appareils">
                    <h3>Appareils connectés récemment</h3>
                    <div className="hp31-ligne-appareil">
                      <span className="hp31-icone-rond">
                        <Icone nom="ordinateur" />
                      </span>
                      <div>
                        <strong>
                          {appareil.navigateur}
                          {appareil.systeme ? " · " + appareil.systeme : ""}
                        </strong>
                        <span className="hp31-lien-teal">Session actuelle</span>
                      </div>
                      <time>{aujourdhui}</time>
                    </div>
                    <p className="hp31-appareils-note">
                      Les autres sessions apparaîtront ici prochainement.
                    </p>
                  </div>
                </section>

                <section className="hp31-carte hp31-carte-danger">
                  <div className="hp31-carte-entete">
                    <div className="hp31-danger-entete">
                      <span className="hp31-icone-rond hp31-icone-rouge">
                        <Icone nom="alerte" />
                      </span>
                      <div>
                        <h2>Supprimer le compte</h2>
                        <p>La suppression est définitive et irréversible.</p>
                      </div>
                    </div>
                    {!panneauSuppression && (
                      <button
                        type="button"
                        className="hp31-btn-rouge-bord"
                        onClick={() => {
                          setPanneauSuppression(true);
                          setErreurSuppression("");
                        }}
                      >
                        Supprimer mon compte
                      </button>
                    )}
                  </div>
                  <p className="hp31-danger-texte">
                    Comme sur GitHub ou Vercel, cette action efface
                    définitivement votre compte : informations personnelles,
                    adresses et données associées. Elle ne peut pas être
                    annulée.
                  </p>
                  {panneauSuppression && (
                    <div className="hp31-panneau-danger">
                      <label htmlFor="hp31-confirmation">
                        Tapez <strong>{attenduConfirmation}</strong> pour
                        confirmer
                      </label>
                      <input
                        id="hp31-confirmation"
                        value={confirmation}
                        onChange={(e) => setConfirmation(e.target.value)}
                        placeholder={
                          u.email ? "Votre adresse e-mail" : "@" + u.username
                        }
                      />
                      <div className="hp31-boutons-droite">
                        <button
                          type="button"
                          className="hp31-btn-blanc"
                          onClick={() => {
                            setPanneauSuppression(false);
                            setConfirmation("");
                            setErreurSuppression("");
                          }}
                        >
                          Annuler
                        </button>
                        <button
                          className="hp31-btn-rouge"
                          disabled={
                            confirmation.trim().toLowerCase() !==
                              attenduConfirmation || suppressionEnCours
                          }
                          onClick={supprimerCompte}
                        >
                          {suppressionEnCours
                            ? "Suppression…"
                            : "Je confirme la suppression définitive"}
                        </button>
                      </div>
                      {erreurSuppression && (
                        <p className="hp31-erreur-globale">
                          {erreurSuppression}
                        </p>
                      )}
                    </div>
                  )}
                </section>
              </>
            )}
          </main>
        </div>
      </div>
    </div>
  );
}
