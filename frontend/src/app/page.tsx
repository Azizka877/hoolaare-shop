"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Categorie, Produit, ResultatProduits, urlMedia } from "../lib/api";
import "./hoolaare.css";

const API_BASE = "http://localhost:8000/api/v1";

function prixFCFA(valeur: string): string {
  return Number(valeur).toLocaleString("fr-FR") + " FCFA";
}

export default function PageCatalogue() {
  const [categories, setCategories] = useState<Categorie[]>([]);
  const [produits, setProduits] = useState<Produit[]>([]);
  const [recherche, setRecherche] = useState("");
  const [categorieSlug, setCategorieSlug] = useState("");
  const [etat, setEtat] = useState("");
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState("");

  useEffect(() => {
    fetch(API_BASE + "/catalog/categories/")
      .then((r) => r.json())
      .then((donnees: Categorie[]) => setCategories(donnees))
      .catch(() => setErreur("Impossible de charger les catégories."));
  }, []);

  useEffect(() => {
    const params = new URLSearchParams();
    if (recherche.trim()) params.set("search", recherche.trim());
    if (categorieSlug) params.set("category", categorieSlug);
    if (etat) params.set("etat", etat);
    const suffixe = params.toString() ? "?" + params.toString() : "";
    setChargement(true);
    fetch(API_BASE + "/catalog/products/" + suffixe)
      .then((r) => {
        if (!r.ok) throw new Error("api");
        return r.json();
      })
      .then((donnees: ResultatProduits) => {
        setProduits(donnees.results);
        setErreur("");
      })
      .catch(() => setErreur("Impossible de charger le catalogue (backend allumé ?)."))
      .finally(() => setChargement(false));
  }, [recherche, categorieSlug, etat]);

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

      <h1 className="h-title">Catalogue</h1>
      <p className="h-mut">Les produits publiés par les boutiques de la plateforme.</p>

      <div className="h-filtres">
        <input
          className="h-input"
          placeholder="Rechercher un produit..."
          value={recherche}
          onChange={(e) => setRecherche(e.target.value)}
        />
        <select
          className="h-select"
          value={categorieSlug}
          onChange={(e) => setCategorieSlug(e.target.value)}
        >
          <option value="">Toutes les catégories</option>
          {categories.map((c) => (
            <option key={c.id} value={c.slug}>
              {c.name}
            </option>
          ))}
        </select>
        <select className="h-select" value={etat} onChange={(e) => setEtat(e.target.value)}>
          <option value="">Neuf et occasion</option>
          <option value="neuf">Neuf</option>
          <option value="occasion">Occasion</option>
        </select>
      </div>

      {erreur ? <p className="h-erreur">{erreur}</p> : null}
      {chargement ? <p className="h-mut">Chargement...</p> : null}

      {!chargement && produits.length === 0 && !erreur ? (
        <p className="h-mut">Aucun produit pour le moment — les vendeurs n&apos;ont pas encore publié.</p>
      ) : null}

      <div className="h-grid">
        {produits.map((p) => {
          const image = p.medias && p.medias.length > 0 ? urlMedia(p.medias[0].file) : null;
          return (
            <article className="h-card" key={p.id}>
              {image ? <img src={image} alt={p.title} /> : null}
              <div className="h-row">
                <span className="h-prix">{prixFCFA(p.price)}</span>
                <span className={"h-badge h-badge-" + p.etat}>
                  {p.etat === "neuf" ? "Neuf" : "Occasion"}
                </span>
              </div>
              <strong>{p.title}</strong>
              <span className="h-mut">
                {p.boutique} · {p.categorie}
              </span>
            </article>
          );
        })}
      </div>
    </main>
  );
}
