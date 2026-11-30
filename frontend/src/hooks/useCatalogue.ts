"use client";

// Lot 4 — hook du catalogue public : catégories, produits, filtres,
// recherche temporisée (debounce) et pagination.
// La page ne garde plus aucun état réseau : elle appelle ce hook.

import { useCallback, useEffect, useState } from "react";
import { listerCategories, listerProduits } from "@/lib/api";
import { PRODUITS_PAR_PAGE } from "@/config";
import type { Categorie, Produit, TriProduits } from "@/types";

export interface FiltresCatalogue {
  recherche: string;
  categorie: string;
  etat: "" | "neuf" | "occasion";
  tri: TriProduits;
}

const FILTRES_INITIAUX: FiltresCatalogue = {
  recherche: "",
  categorie: "",
  etat: "",
  tri: "",
};

const DELAI_FRAPPE_MS = 350;

export function useCatalogue() {
  const [categories, setCategories] = useState<Categorie[]>([]);
  const [produits, setProduits] = useState<Produit[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pagesTotales, setPagesTotales] = useState(1);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState("");
  const [filtres, setFiltres] = useState<FiltresCatalogue>(FILTRES_INITIAUX);
  const [recherche, setRecherche] = useState("");

  // Recherche temporisée : la saisie temps réel devient un filtre
  // après 350 ms de pause — évite une requête par frappe de touche.
  useEffect(() => {
    const minuteur = setTimeout(() => {
      const valeur = recherche.trim();
      setFiltres((f) =>
        f.recherche === valeur ? f : { ...f, recherche: valeur }
      );
    }, DELAI_FRAPPE_MS);
    return () => clearTimeout(minuteur);
  }, [recherche]);

  // Catégories : une seule requête au montage.
  useEffect(() => {
    listerCategories()
      .then(setCategories)
      .catch(() => setErreur("Impossible de charger les catégories."));
  }, []);

  // Produits : à chaque changement de filtres ou de page.
  useEffect(() => {
    let ignore = false;
    setChargement(true);
    listerProduits({
      recherche: filtres.recherche,
      categorie: filtres.categorie,
      etat: filtres.etat,
      tri: filtres.tri,
      page,
    })
      .then((resultat) => {
        if (ignore) return;
        setProduits(resultat.results);
        setTotal(resultat.count);
        setPagesTotales(
          Math.max(1, Math.ceil(resultat.count / PRODUITS_PAR_PAGE))
        );
        setErreur("");
      })
      .catch(() => {
        if (!ignore) {
          setErreur("Impossible de charger le catalogue (backend allumé ?).");
        }
      })
      .finally(() => {
        if (!ignore) setChargement(false);
      });
    return () => {
      ignore = true;
    };
  }, [filtres, page]);

  const changerPage = useCallback((nouvelle: number) => {
    setPage(nouvelle);
    if (typeof window !== "undefined") {
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  }, []);

  // Tout changement de filtre ramène à la page 1.
  const definirCategorie = useCallback((categorie: string) => {
    setPage(1);
    setFiltres((f) => ({ ...f, categorie }));
  }, []);

  const definirEtat = useCallback((etat: FiltresCatalogue["etat"]) => {
    setPage(1);
    setFiltres((f) => ({ ...f, etat }));
  }, []);

  const definirTri = useCallback((tri: TriProduits) => {
    setPage(1);
    setFiltres((f) => ({ ...f, tri }));
  }, []);

  const reinitialiser = useCallback(() => {
    setPage(1);
    setRecherche("");
    setFiltres(FILTRES_INITIAUX);
  }, []);

  return {
    categories,
    produits,
    total,
    page,
    pagesTotales,
    chargement,
    erreur,
    filtres,
    recherche,
    setRecherche,
    changerPage,
    definirCategorie,
    definirEtat,
    definirTri,
    reinitialiser,
  };
}
