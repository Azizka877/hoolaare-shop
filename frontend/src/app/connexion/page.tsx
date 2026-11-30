"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import {
  Utilisateur,
  connexion,
  deconnexion,
  demanderOtp,
  profil,
  verifierOtp,
} from "../../lib/api";
import { useAuthStore } from "@/stores/authStore";
import "../hoolaare.css";

export default function PageConnexion() {
  const definirUtilisateur = useAuthStore((s) => s.definirUtilisateur);
  const [utilisateur, setUtilisateur] = useState<Utilisateur | null>(null);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [erreur, setErreur] = useState("");
  const [occupe, setOccupe] = useState(false);

  const [otpMessage, setOtpMessage] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [otpErreur, setOtpErreur] = useState("");

  useEffect(() => {
    profil()
      .then((u) => {
        setUtilisateur(u);
        definirUtilisateur(u);
      })
      .catch(() => setUtilisateur(null));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function seConnecter(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setOccupe(true);
    setErreur("");
    try {
      const u = await connexion(username, password);
      setUtilisateur(u);
      definirUtilisateur(u); // l'EnTete se met à jour immédiatement
      setPassword("");
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Connexion impossible.");
    } finally {
      setOccupe(false);
    }
  }

  async function recevoirCode() {
    setOtpErreur("");
    setOtpMessage("");
    if (!utilisateur) return;
    try {
      const r = await demanderOtp(utilisateur.username);
      if (r.code_dev) {
        setOtpMessage(r.detail + " Code de développement : " + r.code_dev);
      } else {
        setOtpMessage(r.detail + " (code envoyé par SMS)");
      }
    } catch (err) {
      setOtpErreur(err instanceof Error ? err.message : "Échec de la demande.");
    }
  }

  async function validerCode(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setOtpErreur("");
    if (!utilisateur) return;
    try {
      const detail = await verifierOtp(utilisateur.username, otpCode);
      const u = await profil();
      setUtilisateur(u);
      definirUtilisateur(u);
      setOtpMessage(detail);
    } catch (err) {
      setOtpErreur(err instanceof Error ? err.message : "Échec de la vérification.");
    }
  }

  function sortir() {
    deconnexion();
    definirUtilisateur(null); // l'EnTete repasse en mode visiteur
    setUtilisateur(null);
    setUsername("");
    setPassword("");
  }

  return (
    <div className="h-page">
      <h1 className="h-title">Connexion</h1>
      <p className="h-mut">Nom d&apos;utilisateur ou téléphone + mot de passe (compte OTP intégré).</p>

      {utilisateur ? (
        <div className="h-form">
          <p>
            Connecté en tant que <strong>{utilisateur.username}</strong> — rôle :{" "}
            <span className="h-badge">{utilisateur.role}</span>
          </p>
          <p className="h-row" style={{ marginBottom: 0 }}>
            Téléphone vérifié :{" "}
            {utilisateur.is_phone_verified ? (
              <span className="h-badge h-badge-verifiee">Oui</span>
            ) : (
              <span className="h-badge h-badge-en_attente">Non</span>
            )}
          </p>
          {utilisateur.role === "vendeur" ? (
            <Link className="h-btn" href="/vendeur">
              Aller à mon espace vendeur
            </Link>
          ) : null}
          {!utilisateur.is_phone_verified ? (
            <div className="h-form">
              <strong>Vérifier mon téléphone</strong>
              <button type="button" className="h-btn h-btn-sec" onClick={recevoirCode}>
                Recevoir un code OTP
              </button>
              {otpMessage ? <p className="h-succes">{otpMessage}</p> : null}
              <form onSubmit={validerCode} className="h-form" style={{ maxWidth: "100%" }}>
                <input
                  className="h-input"
                  placeholder="Code à 6 chiffres"
                  value={otpCode}
                  onChange={(e) => setOtpCode(e.target.value)}
                />
                <button className="h-btn" type="submit">
                  Vérifier
                </button>
              </form>
              {otpErreur ? <p className="h-erreur">{otpErreur}</p> : null}
            </div>
          ) : null}
          <button type="button" className="h-btn h-btn-sec" onClick={sortir}>
            Se déconnecter
          </button>
        </div>
      ) : (
        <form className="h-form" onSubmit={seConnecter}>
          {erreur ? <p className="h-erreur">{erreur}</p> : null}
          <label className="h-label">
            Nom d&apos;utilisateur
            <input
              className="h-input"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
            />
          </label>
          <label className="h-label">
            Mot de passe
            <input
              className="h-input"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </label>
          <button className="h-btn" type="submit" disabled={occupe}>
            {occupe ? "Connexion..." : "Se connecter"}
          </button>
          <p className="h-mut" style={{ marginBottom: 0 }}>
            Pas encore de compte ? <Link href="/inscription">S&apos;inscrire</Link>
          </p>
        </form>
      )}
    </div>
  );
}
