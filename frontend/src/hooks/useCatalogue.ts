"use client";

// Lot 4b — catalogue public avec TanStack Query.
// Filtres et page = état d'interface (useState) ; données = état serveur
// en cache (['categories'], ['produits', filtres, page]).
// keepPreviousData garde la liste précédente affichée pendant le
// chargement de la page ou du filtre suivant — plus de flash vide.
// La forme de retour est identique au lot 4 : la page catalogue ne
// connaît ni TanStack ni le réseau.

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useCallback, useEffect, useState } from "react";
import { listerCategories, listerProduits } from "@/lib/api";
import { PRODUITS_PAR_PAGE } from "@/config";
import type { TriProduits } from "@/types";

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

  const reinitialiser = useCallback(() => {
    setPage(1);
    setRecherche("");
    setFiltres(FILTRES_INITIAUX);
  }, []);

  return {
    categories: categoriesQuery.data ?? [],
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
    reinitialiser,
  };
}
