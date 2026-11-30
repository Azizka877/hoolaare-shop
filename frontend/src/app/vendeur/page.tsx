"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import {
  apiJson,
  Boutique,
  Categorie,
  Produit,
  profil,
  Utilisateur,
} from "../../lib/api";
import "../hoolaare.css";

function prixFCFA(valeur: string): string {
  return Number(valeur).toLocaleString("fr-FR") + " FCFA";
}

function libelleStatut(statut: string): string {
  const libelles: Record<string, string> = {
    en_attente: "En attente",
    verifiee: "Vérifiée",
    rejetee: "Rejetée",
    suspendue: "Suspendue",
    brouillon: "Brouillon",
    publie: "Publié",
    archive: "Archivé",
  };
  return libelles[statut] || statut;
}

export default function PageVendeur() {
  const [charge, setCharge] = useState(true);
  const [utilisateur, setUtilisateur] = useState<Utilisateur | null>(null);
  const [boutique, setBoutique] = useState<Boutique | null>(null);
  const [boutiqueChargee, setBoutiqueChargee] = useState(false);
  const [categories, setCategories] = useState<Categorie[]>([]);
  const [produits, setProduits] = useState<Produit[]>([]);

  const [nom, setNom] = useState("");
  const [description, setDescription] = useState("");
  const [tel, setTel] = useState("");
  const [lieu, setLieu] = useState("");

  const [titre, setTitre] = useState("");
  const [prix, setPrix] = useState("");
  const [categorieId, setCategorieId] = useState("");
  const [etat, setEtat] = useState("neuf");
  const [stock, setStock] = useState("1");
  const [statutProduit, setStatutProduit] = useState("publie");
  const [descriptif, setDescriptif] = useState("");

  const [erreur, setErreur] = useState("");
  const [message, setMessage] = useState("");
  const [occupe, setOccupe] = useState(false);

  async function rechargerProduits() {
    try {
      const liste = await apiJson<Produit[]>("/catalog/products/mine/");
      setProduits(liste);
    } catch {
      setProduits([]);
    }
  }

  useEffect(() => {
    profil()
      .then(async (u) => {
        setUtilisateur(u);
        setCharge(false);
        if (u.role !== "vendeur") return;
        try {
          const b = await apiJson<Boutique>("/stores/mine/");
          setBoutique(b);
        } catch {
          setBoutique(null);
        } finally {
          setBoutiqueChargee(true);
        }
        try {
          const cats = await apiJson<Categorie[]>("/catalog/categories/");
          setCategories(cats);
        } catch {
          setCategories([]);
        }
        await rechargerProduits();
      })
      .catch(() => {
        setUtilisateur(null);
        setCharge(false);
      });
  }, []);

  async function creerBoutique(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setOccupe(true);
    setErreur("");
    setMessage("");
    try {
      const b = await apiJson<Boutique>("/stores/", {
        method: "POST",
        body: JSON.stringify({
          name: nom,
          description: description,
          phone: tel,
          location: lieu,
        }),
      });
      setBoutique(b);
      setMessage("Boutique créée ! Elle est en attente de vérification par l'administrateur.");
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Échec de la création.");
    } finally {
      setOccupe(false);
    }
  }

  async function creerProduit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setOccupe(true);
    setErreur("");
    setMessage("");
    try {
      await apiJson<Produit>("/catalog/products/", {
        method: "POST",
        body: JSON.stringify({
          category: Number(categorieId),
          title: titre,
          price: prix,
          description: descriptif,
          etat: etat,
          stock: Number(stock),
          statut: statutProduit,
        }),
      });
      setMessage("Produit créé !");
      setTitre("");
      setPrix("");
      setDescriptif("");
      await rechargerProduits();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Échec de la création.");
    } finally {
      setOccupe(false);
    }
  }

  async function changerStatut(p: Produit, nouveau: string) {
    setErreur("");
    setMessage("");
    try {
      await apiJson<Produit>("/catalog/products/" + p.id + "/", {
        method: "PATCH",
        body: JSON.stringify({ statut: nouveau }),
      });
      setMessage(
        nouveau === "publie"
          ? "« " + p.title + " » est maintenant publié au catalogue."
          : "« " + p.title + " » est maintenant " + nouveau + "."
      );
      await rechargerProduits();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Échec de la modification.");
    }
  }

  if (charge) {
    return (
      <main className="h-page">
        <p className="h-mut">Chargement...</p>
      </main>
    );
  }

  if (!utilisateur) {
    return (
      <main className="h-page">
        <h1 className="h-title">Espace vendeur</h1>
        <p className="h-erreur">Connecte-toi d&apos;abord avec un compte vendeur.</p>
        <Link className="h-btn" href="/connexion">
          Se connecter
        </Link>
      </main>
    );
  }

  if (utilisateur.role !== "vendeur") {
    return (
      <main className="h-page">
        <h1 className="h-title">Espace vendeur</h1>
        <p className="h-erreur">
          Ton compte est un compte {utilisateur.role}. Seuls les vendeurs peuvent ouvrir une
          boutique — crée un compte vendeur sur la page Inscription.
        </p>
        <Link className="h-btn" href="/inscription">
          Créer un compte vendeur
        </Link>
      </main>
    );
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
          <Link href="/vendeur">Espace vendeur</Link>
        </div>
      </nav>

      <h1 className="h-title">Espace vendeur</h1>
      <p className="h-mut">Connecté en tant que {utilisateur.username}.</p>

      {erreur ? <p className="h-erreur">{erreur}</p> : null}
      {message ? <p className="h-succes">{message}</p> : null}

      {!boutiqueChargee ? <p className="h-mut">Chargement de ta boutique...</p> : null}

      {boutiqueChargee && !boutique ? (
        <>
          <h2 className="h-title">Créer ma boutique</h2>
          <p className="h-mut">Un vendeur possède une seule boutique (une seule fois).</p>
          <form className="h-form" onSubmit={creerBoutique}>
            <label className="h-label">
              Nom de la boutique *
              <input
                className="h-input"
                value={nom}
                onChange={(e) => setNom(e.target.value)}
                required
              />
            </label>
            <label className="h-label">
              Description
              <textarea
                className="h-textarea"
                rows={3}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </label>
            <label className="h-label">
              Téléphone
              <input
                className="h-input"
                value={tel}
                onChange={(e) => setTel(e.target.value)}
              />
            </label>
            <label className="h-label">
              Localisation (ex. Dakar, Médina)
              <input
                className="h-input"
                value={lieu}
                onChange={(e) => setLieu(e.target.value)}
              />
            </label>
            <button className="h-btn" type="submit" disabled={occupe}>
              {occupe ? "Création..." : "Créer ma boutique"}
            </button>
          </form>
        </>
      ) : null}

      {boutique ? (
        <>
          <div className="h-ligne" style={{ marginBottom: 20 }}>
            <div>
              <strong>{boutique.name}</strong>{" "}
              <span className={"h-badge h-badge-" + boutique.statut}>
                {libelleStatut(boutique.statut)}
              </span>
              <p className="h-mut" style={{ margin: "4px 0 0" }}>
                /{boutique.slug} — {boutique.location}
              </p>
            </div>
            <Link className="h-btn h-btn-sec" href="/">
              Voir le catalogue public
            </Link>
          </div>

          <h2 className="h-title">Ajouter un produit</h2>
          <form className="h-form" onSubmit={creerProduit}>
            <label className="h-label">
              Catégorie *
              <select
                className="h-select"
                value={categorieId}
                onChange={(e) => setCategorieId(e.target.value)}
                required
              >
                <option value="">— Choisir —</option>
                {categories.map((c) => (
                  <option key={c.id} value={String(c.id)}>
                    {c.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="h-label">
              Titre *
              <input
                className="h-input"
                value={titre}
                onChange={(e) => setTitre(e.target.value)}
                required
              />
            </label>
            <label className="h-label">
              Prix en FCFA * (supérieur à 0)
              <input
                className="h-input"
                type="number"
                min="1"
                step="0.01"
                value={prix}
                onChange={(e) => setPrix(e.target.value)}
                required
              />
            </label>
            <label className="h-label">
              État
              <select className="h-select" value={etat} onChange={(e) => setEtat(e.target.value)}>
                <option value="neuf">Neuf</option>
                <option value="occasion">Occasion</option>
              </select>
            </label>
            <label className="h-label">
              Stock
              <input
                className="h-input"
                type="number"
                min="0"
                value={stock}
                onChange={(e) => setStock(e.target.value)}
              />
            </label>
            <label className="h-label">
              Publication
              <select
                className="h-select"
                value={statutProduit}
                onChange={(e) => setStatutProduit(e.target.value)}
              >
                <option value="publie">Publier tout de suite</option>
                <option value="brouillon">Garder en brouillon</option>
              </select>
            </label>
            <label className="h-label">
              Description
              <textarea
                className="h-textarea"
                rows={3}
                value={descriptif}
                onChange={(e) => setDescriptif(e.target.value)}
              />
            </label>
            <button className="h-btn" type="submit" disabled={occupe}>
              {occupe ? "Enregistrement..." : "Ajouter le produit"}
            </button>
          </form>

          <h2 className="h-title">Mes produits ({produits.length})</h2>
          {produits.length === 0 ? (
            <p className="h-mut">Aucun produit — ajoute ton premier article ci-dessus.</p>
          ) : (
            <div className="h-liste">
              {produits.map((p) => (
                <div className="h-ligne" key={p.id}>
                  <div>
                    <strong>{p.title}</strong>{" "}
                    <span className={"h-badge h-badge-" + p.statut}>
                      {libelleStatut(p.statut)}
                    </span>
                    <p className="h-mut" style={{ margin: "4px 0 0" }}>
                      {prixFCFA(p.price)} — stock {p.stock} — {p.categorie}
                    </p>
                  </div>
                  <div className="h-row" style={{ gap: 8 }}>
                    {p.statut === "brouillon" ? (
                      <button
                        type="button"
                        className="h-btn"
                        onClick={() => changerStatut(p, "publie")}
                      >
                        Publier
                      </button>
                    ) : null}
                    {p.statut !== "archive" ? (
                      <button
                        type="button"
                        className="h-btn h-btn-sec"
                        onClick={() => changerStatut(p, "archive")}
                      >
                        Archiver
                      </button>
                    ) : null}
                  </div>
                </div>
              ))}
            </div>
          )}
        </>
      ) : null}
    </main>
  );
}
