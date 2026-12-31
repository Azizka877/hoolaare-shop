"use client";

// Variantes (feuille de route Niveau 2, item 2) — la gestion par le
// vendeur : liste TOUTES les déclinaisons (même inactives), création,
// ajustement du stock/prix, désactivation. R-4 : jamais de
// suppression dure — les commandes passées gardent leur trace.
// Le backend revalide tout (RG-01) : ce panneau ne porte rien de critique.

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BanniereErreur } from "@/components/auth/Champ";
import Modale from "@/components/ui/Modale";
import {
  creerVariante,
  desactiverVariante,
  listerVariantes,
  modifierVariante,
} from "@/lib/api";
import type { Produit, VarianteProduitGestion } from "@/types";

const CLASSE_CHAMP =
  "w-full rounded-xl border border-bordure bg-white px-3.5 py-2.5 text-sm text-marine-900 transition placeholder:text-texte-doux/60 focus:border-sarcelle-600 focus:outline-none focus:ring-4 focus:ring-sarcelle-600/15";

export default function PanneauVariantes({
  produit,
  onFermer,
}: {
  produit: Produit;
  onFermer: () => void;
}) {
  const client = useQueryClient();
  const variantesQ = useQuery({
    queryKey: ["variantes", produit.id],
    queryFn: () => listerVariantes(produit.id),
    retry: false,
  });

  const [nom, setNom] = useState("");
  const [stock, setStock] = useState("1");
  const [prix, setPrix] = useState("");
  const [erreur, setErreur] = useState("");

  const rafraichir = () => {
    void client.invalidateQueries({ queryKey: ["variantes", produit.id] });
    void client.invalidateQueries({ queryKey: ["mes-produits"] });
  };
  const creerM = useMutation({
    mutationFn: () =>
      creerVariante(produit.id, {
        nom,
        stock: Number(stock || "0"),
        prix: prix || null,
      }),
    onSuccess: () => {
      setNom("");
      setStock("1");
      setPrix("");
      setErreur("");
      rafraichir();
    },
    onError: (e) => setErreur(e instanceof Error ? e.message : "Erreur."),
  });
  const stockM = useMutation({
    mutationFn: (v: VarianteProduitGestion) =>
      modifierVariante(v.id, { stock: v.stock }),
    onSuccess: rafraichir,
    onError: (e) => setErreur(e instanceof Error ? e.message : "Erreur."),
  });
  const stopM = useMutation({
    mutationFn: (id: number) => desactiverVariante(id),
    onSuccess: rafraichir,
    onError: (e) => setErreur(e instanceof Error ? e.message : "Erreur."),
  });

  const variantes = variantesQ.data ?? [];
  const actives = variantes.filter((v) => v.is_active);

  function soumettre(e: React.FormEvent) {
    e.preventDefault();
    if (nom.trim().length < 1) {
      setErreur("Donne un nom à la déclinaison (ex : Taille M — Bleu).");
      return;
    }
    creerM.mutate();
  }

  return (
    <Modale
      ouverte
      onFermer={onFermer}
      titre="Déclinaisons"
      sousTitre={produit.title}
    >
      {erreur ? (
        <div className="mb-4">
          <BanniereErreur message={erreur} />
        </div>
      ) : null}

      <p className="text-xs leading-relaxed text-texte-doux">
        Dès qu&apos;une déclinaison existe, c&apos;est <strong>son</strong>{" "}
        stock qui est réservé à la commande (le stock de la fiche ne compte
        plus). Sans prix spécifique, la déclinaison suit le prix de la fiche
        (promo comprise).
      </p>

      {/* Liste */}
      {variantesQ.isPending ? (
        <div className="mt-4 h-20 animate-pulse rounded-xl bg-marine-50" aria-hidden="true" />
      ) : (
        <ul className="mt-4 space-y-2">
          {variantes.length === 0 ? (
            <li className="rounded-xl bg-marine-50 px-4 py-3 text-sm text-texte-doux">
              Aucune déclinaison — ce produit se vend tel quel.
            </li>
          ) : null}
          {variantes.map((v) => (
            <li
              key={v.id}
              className={
                "flex flex-wrap items-center gap-x-3 gap-y-1.5 rounded-xl border px-4 py-3 " +
                (v.is_active
                  ? "border-bordure bg-white"
                  : "border-bordure bg-marine-50/40 opacity-70")
              }
            >
              <span className="min-w-0 flex-1">
                <span className="block text-sm font-bold text-marine-900">
                  {v.nom}
                  {!v.is_active ? (
                    <span className="ml-2 rounded-full bg-marine-100 px-2 py-0.5 text-[11px] font-bold text-marine-500">
                      inactive
                    </span>
                  ) : null}
                </span>
                <span className="block text-xs text-texte-doux">
                  {v.prix ? "prix spécifique " + v.prix + " FCFA" : "prix de la fiche"}
                  {" · "}
                  {v.stock} en stock
                </span>
              </span>
              {v.is_active ? (
                <>
                  <button
                    type="button"
                    onClick={() => stockM.mutate({ ...v, stock: Math.max(0, v.stock - 1) })}
                    disabled={stockM.isPending || v.stock === 0}
                    className="h-8 w-8 rounded-lg border border-bordure text-sm font-extrabold text-marine-700 transition hover:bg-marine-50 disabled:opacity-40"
                    aria-label={"Retirer un exemplaire de " + v.nom}
                  >
                    −
                  </button>
                  <button
                    type="button"
                    onClick={() => stockM.mutate({ ...v, stock: v.stock + 1 })}
                    disabled={stockM.isPending}
                    className="h-8 w-8 rounded-lg border border-bordure text-sm font-extrabold text-marine-700 transition hover:bg-marine-50 disabled:opacity-40"
                    aria-label={"Ajouter un exemplaire de " + v.nom}
                  >
                    +
                  </button>
                  <button
                    type="button"
                    onClick={() => stopM.mutate(v.id)}
                    disabled={stopM.isPending}
                    className="rounded-lg border border-red-200 bg-white px-3 py-1.5 text-[11px] font-bold text-red-700 transition hover:bg-red-50 disabled:opacity-50"
                  >
                    Désactiver
                  </button>
                </>
              ) : null}
            </li>
          ))}
        </ul>
      )}

      {actives.length > 0 ? (
        <p className="mt-2 text-[11px] font-semibold text-sarcelle-700">
          {actives.length} déclinaison(s) active(s) — le sélecteur apparaît
          sur la fiche produit.
        </p>
      ) : null}

      {/* Création */}
      <form className="mt-5 space-y-3 border-t border-bordure pt-4" onSubmit={soumettre}>
        <p className="text-xs font-extrabold uppercase tracking-wide text-marine-900">
          Nouvelle déclinaison
        </p>
        <div className="grid grid-cols-3 gap-3">
          <label className="col-span-3 block sm:col-span-1">
            <span className="mb-1 block text-xs font-bold text-marine-900">Nom *</span>
            <input
              className={CLASSE_CHAMP}
              value={nom}
              onChange={(e) => setNom(e.target.value)}
              placeholder="Taille M — Bleu"
              maxLength={100}
              required
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-bold text-marine-900">Stock</span>
            <input
              className={CLASSE_CHAMP}
              type="number"
              min="0"
              value={stock}
              onChange={(e) => setStock(e.target.value)}
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-bold text-marine-900">
              Prix FCFA
            </span>
            <input
              className={CLASSE_CHAMP}
              type="number"
              min="1"
              step="0.01"
              value={prix}
              onChange={(e) => setPrix(e.target.value)}
              placeholder="fiche"
            />
          </label>
        </div>
        <button
          type="submit"
          disabled={creerM.isPending}
          className="w-full rounded-xl bg-sarcelle-600 px-4 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {creerM.isPending ? "Création…" : "Ajouter la déclinaison"}
        </button>
      </form>
    </Modale>
  );
}
