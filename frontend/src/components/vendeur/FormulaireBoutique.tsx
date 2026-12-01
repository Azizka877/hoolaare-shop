"use client";

// Lot 6 — formulaire boutique : création et édition en un seul composant.
// Mode création : POST /stores/ → le cache ['boutique'] bascule la page
// vers le tableau de bord sans rechargement.
// Mode édition : PATCH /stores/mine/ prérempli ; logo et bannière ne
// sont envoyés que si un nouveau fichier a été choisi.

import { FormEvent, useState } from "react";
import { useCreerBoutique, useModifierBoutique } from "@/hooks/useVendeur";
import { BanniereErreur, BanniereSucces } from "@/components/auth/Champ";
import type { Boutique } from "@/types";

// Même style de saisie que partout ailleurs (Champ des pages auth).
const CLASSE_CHAMP =
  "w-full rounded-xl border border-bordure bg-white px-4 py-2.5 text-sm text-marine-900 transition placeholder:text-texte-doux/60 focus:border-sarcelle-600 focus:outline-none focus:ring-4 focus:ring-sarcelle-600/15";
const CLASSE_FICHIER =
  CLASSE_CHAMP +
  " file:mr-3 file:rounded-lg file:border-0 file:bg-marine-50 file:px-3 file:py-1.5 file:text-xs file:font-bold file:text-marine-700";

interface ProprietesFormulaireBoutique {
  boutique: Boutique | null;
  annuler?: () => void;
}

export default function FormulaireBoutique({
  boutique,
  annuler,
}: ProprietesFormulaireBoutique) {
  const edition = boutique !== null;
  const creationM = useCreerBoutique();
  const modificationM = useModifierBoutique();
  const mutation = edition ? modificationM : creationM;

  const [name, setName] = useState(boutique?.name ?? "");
  const [description, setDescription] = useState(boutique?.description ?? "");
  const [phone, setPhone] = useState(boutique?.phone ?? "");
  const [location, setLocation] = useState(boutique?.location ?? "");
  const [logo, setLogo] = useState<File | null>(null);
  const [banner, setBanner] = useState<File | null>(null);

  const occupe = mutation.isPending;
  const erreur = mutation.error?.message ?? "";
  const succes = mutation.isSuccess
    ? edition
      ? "Boutique mise à jour."
      : "Boutique créée ! Elle est en attente de vérification par l'équipe."
    : "";

  function soumettre(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    mutation.mutate({ name, description, phone, location, logo, banner });
  }

  return (
    <form className="mt-6 space-y-5" onSubmit={soumettre}>
      {erreur ? <BanniereErreur message={erreur} /> : null}
      {succes ? <BanniereSucces message={succes} /> : null}

      <label className="block">
        <span className="mb-1.5 block text-sm font-bold text-marine-900">
          Nom de la boutique *
        </span>
        <input
          className={CLASSE_CHAMP}
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Ex. Sëriñ Dakar, Chez Awa Cosmétiques…"
          required
          maxLength={120}
        />
        <span className="mt-1 block text-xs text-texte-doux">
          Il devient l&apos;adresse publique de ta vitrine (slug).
        </span>
      </label>

      <label className="block">
        <span className="mb-1.5 block text-sm font-bold text-marine-900">
          Description
        </span>
        <textarea
          className={CLASSE_CHAMP}
          rows={3}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Que vends-tu ? Spécialités, délais de préparation, zones livrées…"
          maxLength={800}
        />
      </label>

      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
        <label className="block">
          <span className="mb-1.5 block text-sm font-bold text-marine-900">
            Téléphone
          </span>
          <input
            className={CLASSE_CHAMP}
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder="+221770123456"
            autoComplete="tel"
            maxLength={20}
          />
        </label>
        <label className="block">
          <span className="mb-1.5 block text-sm font-bold text-marine-900">
            Localisation
          </span>
          <input
            className={CLASSE_CHAMP}
            value={location}
            onChange={(e) => setLocation(e.target.value)}
            placeholder="Médina, Dakar"
            maxLength={120}
          />
        </label>
      </div>

      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
        <label className="block">
          <span className="mb-1.5 block text-sm font-bold text-marine-900">
            Logo
          </span>
          <input
            className={CLASSE_FICHIER}
            type="file"
            accept="image/*"
            onChange={(e) => setLogo(e.target.files?.[0] ?? null)}
          />
          {logo ? (
            <span className="mt-1 block text-xs font-bold text-sarcelle-700">
              {logo.name} sélectionné
            </span>
          ) : null}
        </label>
        <label className="block">
          <span className="mb-1.5 block text-sm font-bold text-marine-900">
            Bannière
          </span>
          <input
            className={CLASSE_FICHIER}
            type="file"
            accept="image/*"
            onChange={(e) => setBanner(e.target.files?.[0] ?? null)}
          />
          {banner ? (
            <span className="mt-1 block text-xs font-bold text-sarcelle-700">
              {banner.name} sélectionné
            </span>
          ) : null}
        </label>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <button
          className="inline-flex items-center justify-center rounded-xl bg-sarcelle-600 px-5 py-3 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700 disabled:cursor-not-allowed disabled:opacity-50"
          type="submit"
          disabled={occupe}
        >
          {occupe
            ? edition
              ? "Enregistrement…"
              : "Création…"
            : edition
              ? "Enregistrer les modifications"
              : "Créer ma boutique"}
        </button>
        {edition && annuler ? (
          <button
            className="inline-flex items-center justify-center rounded-xl border border-bordure bg-white px-5 py-3 text-sm font-bold text-marine-700 transition hover:bg-marine-50"
            type="button"
            onClick={annuler}
          >
            Fermer
          </button>
        ) : null}
      </div>
    </form>
  );
}
