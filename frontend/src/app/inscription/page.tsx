"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";
import { connexion, inscription, Utilisateur } from "../../lib/api";
import "../hoolaare.css";

export default function PageInscription() {
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [role, setRole] = useState("acheteur");
  const [password, setPassword] = useState("");
  const [utilisateur, setUtilisateur] = useState<Utilisateur | null>(null);
  const [erreur, setErreur] = useState("");
  const [occupe, setOccupe] = useState(false);

  async function soumettre(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setOccupe(true);
    setErreur("");
    try {
      const u = await inscription({ username, password, role, email, phone });
      await connexion(username, password); // connexion automatique après l'inscription
      setUtilisateur(u);
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Inscription impossible.");
    } finally {
      setOccupe(false);
    }
  }

  return (
    <main className="h-page">
      <nav className="h-nav">
        <Link className="h-brand" href="/">
          Hoolaare Shop
        </Link>
        <div className="h-nav-liens">
          <Link href="/">Catalogue</Link>
          <Link href="/connexion">Connexion</Link>
          <Link href="/inscription">Inscription</Link>
          <Link href="/vendeur">Espace vendeur</Link>
        </div>
      </nav>

      <h1 className="h-title">Inscription</h1>
      <p className="h-mut">
        Choisis ton rôle : acheteur pour commander, vendeur pour ouvrir une boutique.
        Le rôle « admin » ne s&apos;obtient que via l&apos;interface d&apos;administration.
      </p>

      {utilisateur ? (
        <div className="h-form">
          <p className="h-succes">
            Bienvenue <strong>{utilisateur.username}</strong> ! Ton compte est créé et tu es
            connecté.
          </p>
          {utilisateur.role === "vendeur" ? (
            <>
              <p className="h-mut" style={{ marginBottom: 0 }}>
                Prochaine étape : crée ta boutique.
              </p>
              <Link className="h-btn" href="/vendeur">
                Créer ma boutique
              </Link>
            </>
          ) : (
            <Link className="h-btn" href="/">
              Aller au catalogue
            </Link>
          )}
        </div>
      ) : (
        <form className="h-form" onSubmit={soumettre}>
          {erreur ? <p className="h-erreur">{erreur}</p> : null}
          <label className="h-label">
            Nom d&apos;utilisateur *
            <input
              className="h-input"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
            />
          </label>
          <label className="h-label">
            Email (facultatif)
            <input
              className="h-input"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>
          <label className="h-label">
            Téléphone (facultatif, ex. +221770000001)
            <input
              className="h-input"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
            />
          </label>
          <label className="h-label">
            Rôle *
            <select
              className="h-select"
              value={role}
              onChange={(e) => setRole(e.target.value)}
            >
              <option value="acheteur">Acheteur</option>
              <option value="vendeur">Vendeur</option>
            </select>
          </label>
          <label className="h-label">
            Mot de passe * (8 caractères minimum, majuscule + chiffre conseillés)
            <input
              className="h-input"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={8}
            />
          </label>
          <button className="h-btn" type="submit" disabled={occupe}>
            {occupe ? "Création..." : "Créer mon compte"}
          </button>
          <p className="h-mut" style={{ marginBottom: 0 }}>
            Déjà inscrit ? <Link href="/connexion">Se connecter</Link>
          </p>
        </form>
      )}
    </main>
  );
}
