"use client";


import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useCallback, useEffect, useState } from "react";
import { listerCategories, listerLocalisations, listerProduits } from "@/lib/api";
import { PRODUITS_PAR_PAGE } from "@/config";
import type { TriProduits } from "@/types";

export interface FiltresCatalogue {
  recherche: string;
  categorie: string;
  etat: "" | "neuf" | "occasion";
  tri: TriProduits;
  // Lot 20 — filtres avancés (CDC §6). Prix en chaînes (saisie libre,
  // tolérance backend), booléens : n'envoyés au backend QUE si vrais.
  prixMin: string;
  prixMax: string;
  localisation: string;
  disponible: boolean;
  verifies: boolean;
}

const FILTRES_INITIAUX: FiltresCatalogue = {
  recherche: "",
  categorie: "",
  etat: "",
  tri: "",
  prixMin: "",
  prixMax: "",
  localisation: "",
  disponible: false,
  verifies: false,
};

const DELAI_FRAPPE_MS = 350;

export function useCatalogue() {
  const [filtres, setFiltres] = useState<FiltresCatalogue>(FILTRES_INITIAUX);
  const [page, setPage] = useState(1);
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

  // Catégories : quasi statiques, en cache très longtemps.
  const categoriesQuery = useQuery({
    queryKey: ["categories"],
    queryFn: listerCategories,
    staleTime: 10 * 60_000,
  });

  // Lot 20 — villes du filtre « localisation » : liste du backend,
  // quasi statique elle aussi (elle ne change que si des boutiques
  // publient dans une nouvelle ville).
  const localisationsQuery = useQuery({
    queryKey: ["localisations"],
    queryFn: listerLocalisations,
    staleTime: 10 * 60_000,
  });

  // Produits : une entrée de cache par combinaison (filtres, page) ;
  // revenir en arrière est instantané, les anciennes valeurs servent
  // de placeholder pendant la requête suivante.
  const produitsQuery = useQuery({
    queryKey: ["produits", filtres, page],
    queryFn: () =>
      listerProduits({
        recherche: filtres.recherche,
        categorie: filtres.categorie,
        etat: filtres.etat,
        tri: filtres.tri,
        prixMin: filtres.prixMin,
        prixMax: filtres.prixMax,
        localisation: filtres.localisation,
        disponible: filtres.disponible,
        verifies: filtres.verifies,
        page,
      }),
    placeholderData: keepPreviousData,
  });

  const total = produitsQuery.data?.count ?? 0;
  const pagesTotales = Math.max(1, Math.ceil(total / PRODUITS_PAR_PAGE));

  const erreur =
    categoriesQuery.isError || produitsQuery.isError
      ? "Impossible de charger le catalogue (backend allumé ?)."
      : "";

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

  // Lot 20 — un seul point d'entrée pour le panneau de filtres avancés :
  // le composant envoie les champs qu'il modifie, le reste est conservé.
  const definirAvances = useCallback(
    (partiel: Partial<FiltresCatalogue>) => {
      setPage(1);
      setFiltres((f) => ({ ...f, ...partiel }));
    },
    []
  );

  // Badge du bouton « Filtres avancés » : combien de critères avancés
  // sont actifs (0 → le bouton reste neutre).
  const nbFiltresAvances =
    (filtres.prixMin ? 1 : 0) +
    (filtres.prixMax ? 1 : 0) +
    (filtres.localisation ? 1 : 0) +
    (filtres.disponible ? 1 : 0) +
    (filtres.verifies ? 1 : 0);

  const reinitialiser = useCallback(() => {
    setPage(1);
    setRecherche("");
    setFiltres(FILTRES_INITIAUX);
  }, []);

  return {
    categories: categoriesQuery.data ?? [],
    localisations: localisationsQuery.data ?? [],
    produits: produitsQuery.data?.results ?? [],
    total,
    page,
    pagesTotales,
    chargement: produitsQuery.isPending,
    erreur,
    filtres,
    recherche,
    setRecherche,
    changerPage,
    definirCategorie,
    definirEtat,
    definirTri,
    definirAvances,
    nbFiltresAvances,
    reinitialiser,
  };
}
