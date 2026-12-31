"use client";


import { FormEvent, useRef, useState } from "react";
import { useCategories, useCreerProduit } from "@/hooks/useVendeur";
import { BanniereErreur, BanniereSucces } from "@/components/auth/Champ";
import type { MetadataVideo } from "@/lib/api";


const CLASSE_CHAMP =
  "w-full rounded-xl border border-bordure bg-white px-4 py-2.5 text-sm text-marine-900 transition placeholder:text-texte-doux/60 focus:border-sarcelle-600 focus:outline-none focus:ring-4 focus:ring-sarcelle-600/15";

function formaterDuree(secondes: number): string {
  const s = Math.round(secondes);
  if (s >= 60) {
    return Math.floor(s / 60) + " min " + (s % 60 > 0 ? String(s % 60) + " s" : "").trim();
  }
  return s + " s";
}

/** Feuille de route 2.7 : capte durée + résolution de la vidéo choisie
 * via l'URL objet du navigateur (aucun envoi réseau, gratuit et local).
 * Le backend n'a pas ffprobe : ces métadonnées d'aperçu viennent du
 * client et sont filtrées par sa liste blanche. Échec silencieux =
 * pas de métadonnées — l'upload reste parfaitement valide. */
async function lireMetadonneesVideo(fichier: File): Promise<MetadataVideo> {
  return new Promise((resolve) => {
    const url = URL.createObjectURL(fichier);
    const video = document.createElement("video");
    const terminer = (meta: MetadataVideo) => {
      clearTimeout(minuteur);
      URL.revokeObjectURL(url);
      resolve(meta);
    };
    // Un fichier corrompu peut ne jamais déclencher loadedmetadata :
    // on rend la main après 3 s plutôt que de bloquer le vendeur.
    const minuteur = setTimeout(() => terminer({}), 3_000);
    video.preload = "metadata";
    video.muted = true;
    video.onloadedmetadata = () => {
      terminer({
        duree_s: Number.isFinite(video.duration)
          ? Math.round(video.duration * 10) / 10
          : undefined,
        largeur: video.videoWidth || undefined,
        hauteur: video.videoHeight || undefined,
      });
    };
    video.onerror = () => terminer({});
    video.src = url;
  });
}

export default function FormulaireProduit() {
  const categoriesQ = useCategories();
  const creerM = useCreerProduit();
  const champFichiers = useRef<HTMLInputElement>(null);
  const champVideo = useRef<HTMLInputElement>(null);

  const [categorieId, setCategorieId] = useState("");
  const [titre, setTitre] = useState("");
  const [prix, setPrix] = useState("");
  const [etat, setEtat] = useState<"neuf" | "occasion">("neuf");
  const [stock, setStock] = useState("1");
  const [statut, setStatut] = useState<"brouillon" | "publie">("publie");
  const [description, setDescription] = useState("");
  const [motsCles, setMotsCles] = useState("");
  const [photos, setPhotos] = useState<File[]>([]);
  const [video, setVideo] = useState<File | null>(null);
  const [metaVideo, setMetaVideo] = useState<MetadataVideo | null>(null);
  // Ventes flash (feuille de route Niveau 2).
  const [promoOuverte, setPromoOuverte] = useState(false);
  const [prixPromo, setPrixPromo] = useState("");
  const [dureePromo, setDureePromo] = useState<"24" | "48" | "72" | "sans">("24");

  const occupe = creerM.isPending;
  const erreur = creerM.error?.message ?? "";
  const succes = creerM.isSuccess
    ? "Produit ajouté ! Il apparaît dans la liste ci-contre."
    : "";

  const categories = categoriesQ.data ?? [];

  function soumettre(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    // Ventes flash : le prix barré n'est envoyé que rempli ET inférieur
    // au prix normal (le backend revalide RG-01 de toute façon).
    const promo =
      promoOuverte && prixPromo && Number(prixPromo) < Number(prix)
        ? prixPromo
        : null;
    const finPromo =
      promo && dureePromo !== "sans"
        ? new Date(Date.now() + Number(dureePromo) * 3_600_000).toISOString()
        : null;
    creerM.mutate(
      {
        donnees: {
          category: Number(categorieId),
          title: titre,
          price: prix,
          description,
          mots_cles: motsCles,
          etat,
          stock: Number(stock || "0"),
          statut,
          prix_promo: promo,
          fin_promo: finPromo,
        },
        photos,
        video,
        videoMetadata: metaVideo,
      },
      {
        onSuccess: () => {
          setCategorieId("");
          setTitre("");
          setPrix("");
          setDescription("");
          setMotsCles("");
          setStock("1");
          setStatut("publie");
          setPhotos([]);
          setVideo(null);
          setMetaVideo(null);
          setPromoOuverte(false);
          setPrixPromo("");
          setDureePromo("24");
          if (champFichiers.current) champFichiers.current.value = "";
          if (champVideo.current) champVideo.current.value = "";
        },
      },
    );
  }

  return (
    <form className="mt-6 space-y-4" onSubmit={soumettre}>
      {erreur ? <BanniereErreur message={erreur} /> : null}
      {succes ? <BanniereSucces message={succes} /> : null}

      <label className="block">
        <span className="mb-1.5 block text-sm font-bold text-marine-900">
          Catégorie *
        </span>
        <select
          className={CLASSE_CHAMP}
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
        {categories.length === 0 && !categoriesQ.isError ? (
          <span className="mt-1 block text-xs text-texte-doux">
            Chargement des catégories…
          </span>
        ) : null}
      </label>

      <label className="block">
        <span className="mb-1.5 block text-sm font-bold text-marine-900">
          Titre *
        </span>
        <input
          className={CLASSE_CHAMP}
          value={titre}
          onChange={(e) => setTitre(e.target.value)}
          placeholder="Ex. Boubou brodé main, taille M"
          required
          maxLength={150}
        />
      </label>

      <div className="grid grid-cols-2 gap-4">
        <label className="block">
          <span className="mb-1.5 block text-sm font-bold text-marine-900">
            Prix FCFA *
          </span>
          <input
            className={CLASSE_CHAMP}
            type="number"
            min="1"
            step="0.01"
            value={prix}
            onChange={(e) => setPrix(e.target.value)}
            placeholder="15000"
            required
          />
        </label>
        <label className="block">
          <span className="mb-1.5 block text-sm font-bold text-marine-900">
            Stock
          </span>
          <input
            className={CLASSE_CHAMP}
            type="number"
            min="0"
            value={stock}
            onChange={(e) => setStock(e.target.value)}
          />
        </label>
      </div>

      {/* Ventes flash (feuille de route Niveau 2) : prix barré visible
          sur la fiche avec badge de remise et fin automatique. */}
      <div className="rounded-xl border border-bordure bg-marine-50/60 p-3">
        <button
          type="button"
          onClick={() => setPromoOuverte(!promoOuverte)}
          className="flex w-full items-center justify-between text-left"
          aria-expanded={promoOuverte}
        >
          <span className="text-sm font-bold text-marine-900">
            ⚡ Vente flash (prix barré)
          </span>
          <span className="text-xs font-bold text-sarcelle-700">
            {promoOuverte ? "−" : "+"}
          </span>
        </button>
        {promoOuverte ? (
          <div className="mt-3 grid grid-cols-2 gap-4">
            <label className="block">
              <span className="mb-1.5 block text-xs font-bold text-marine-900">
                Prix promo FCFA
              </span>
              <input
                className={CLASSE_CHAMP}
                type="number"
                min="1"
                step="0.01"
                value={prixPromo}
                onChange={(e) => setPrixPromo(e.target.value)}
                placeholder={prix ? String(Math.round(Number(prix) * 0.8)) : "12000"}
              />
              {prixPromo && prix && Number(prixPromo) >= Number(prix) ? (
                <span className="mt-1 block text-xs font-semibold text-red-600">
                  Doit être inférieur au prix normal.
                </span>
              ) : null}
            </label>
            <label className="block">
              <span className="mb-1.5 block text-xs font-bold text-marine-900">
                Durée de l&apos;offre
              </span>
              <select
                className={CLASSE_CHAMP}
                value={dureePromo}
                onChange={(e) =>
                  setDureePromo(
                    e.target.value as "24" | "48" | "72" | "sans",
                  )
                }
              >
                <option value="24">24 heures</option>
                <option value="48">2 jours</option>
                <option value="72">3 jours</option>
                <option value="sans">Jusqu&apos;à retrait</option>
              </select>
            </label>
          </div>
        ) : null}
      </div>

      <div className="grid grid-cols-2 gap-4">
        <label className="block">
          <span className="mb-1.5 block text-sm font-bold text-marine-900">
            État
          </span>
          <select
            className={CLASSE_CHAMP}
            value={etat}
            onChange={(e) => setEtat(e.target.value as "neuf" | "occasion")}
          >
            <option value="neuf">Neuf</option>
            <option value="occasion">Occasion</option>
          </select>
        </label>
        <label className="block">
          <span className="mb-1.5 block text-sm font-bold text-marine-900">
            Publication
          </span>
          <select
            className={CLASSE_CHAMP}
            value={statut}
            onChange={(e) =>
              setStatut(e.target.value as "brouillon" | "publie")
            }
          >
            <option value="publie">Publier tout de suite</option>
            <option value="brouillon">Garder en brouillon</option>
          </select>
        </label>
      </div>

      <label className="block">
        <span className="mb-1.5 block text-sm font-bold text-marine-900">
          Description
        </span>
        <textarea
          className={CLASSE_CHAMP}
          rows={3}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Matière, dimensions, entretien…"
        />
      </label>
       <label className="block">
      <span className="mb-1.5 block text-sm font-bold text-marine-900">
        Mots-clés 
      </span>
      <input
        className={CLASSE_CHAMP}
        value={motsCles}
        onChange={(e) => setMotsCles(e.target.value)}
        placeholder="Ex. troupeau, troupeaux, animal, ladoum, tabaski"
        maxLength={300}
      />
      <span className="mt-1 block text-xs text-texte-doux">
        Synonymes que les acheteurs peuvent taper : ton produit sort même si le
        mot n&apos;est pas dans le titre. Mets le singulier ET le pluriel.
      </span>
    </label>
      <label className="block">
        <span className="mb-1.5 block text-sm font-bold text-marine-900">
          Photos
        </span>
        <input
          ref={champFichiers}
          className={
            CLASSE_CHAMP +
            " file:mr-3 file:rounded-lg file:border-0 file:bg-marine-50 file:px-3 file:py-1.5 file:text-xs file:font-bold file:text-marine-700"
          }
          type="file"
          accept="image/*"
          multiple
          onChange={(e) => setPhotos(Array.from(e.target.files ?? []))}
        />
        {photos.length > 0 ? (
          <span className="mt-1 block text-xs font-bold text-sarcelle-700">
            {photos.length} photo{photos.length > 1 ? "s" : ""} sélectionnée
            {photos.length > 1 ? "s" : ""} — la première sera la vignette.
          </span>
        ) : null}
      </label>

      <label className="block">
        <span className="mb-1.5 block text-sm font-bold text-marine-900">
          Vidéo (optionnelle)
        </span>
        <input
          ref={champVideo}
          className={
            CLASSE_CHAMP +
            " file:mr-3 file:rounded-lg file:border-0 file:bg-marine-50 file:px-3 file:py-1.5 file:text-xs file:font-bold file:text-marine-700"
          }
          type="file"
          accept="video/mp4,video/webm"
          onChange={(e) => {
            const fichier = e.target.files?.[0] ?? null;
            if (fichier && fichier.size > 50 * 1024 * 1024) {
              setVideo(null);
              setMetaVideo(null);
              e.target.value = "";
              alert("Vidéo trop lourde : maximum 50 Mo (30–60 s recommandé).");
              return;
            }
            setVideo(fichier);
            setMetaVideo(null);
            if (fichier) {
              void lireMetadonneesVideo(fichier).then(setMetaVideo);
            }
          }}
        />
        <span className="mt-1 block text-xs text-texte-doux">
          MP4 ou WebM, 50 Mo max. Une vidéo courte de la marchandise rassure
          l&apos;acheteur avant le paiement protégé.
        </span>
        {video ? (
          <span className="mt-1 block text-xs font-bold text-sarcelle-700">
            Vidéo sélectionnée : {video.name}
            {metaVideo?.duree_s
              ? " — " + formaterDuree(metaVideo.duree_s) +
                (metaVideo.largeur && metaVideo.hauteur
                  ? " · " + metaVideo.largeur + "×" + metaVideo.hauteur
                  : "")
              : ""}
          </span>
        ) : null}
        {/* Vidéos courtes de présentation (feuille de route 2.7) : au-delà
            de 90 s on avertit sans bloquer — le vendeur reste libre. */}
        {metaVideo?.duree_s && metaVideo.duree_s > 90 ? (
          <span className="mt-1 block text-xs font-semibold text-amber-600">
            Vidéo longue : 30–60 s convertissent mieux les visiteurs.
          </span>
        ) : null}
      </label>

      <button
        className="inline-flex w-full items-center justify-center rounded-xl bg-sarcelle-600 px-4 py-3 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700 disabled:cursor-not-allowed disabled:opacity-50"
        type="submit"
        disabled={occupe}
      >
        {occupe ? "Enregistrement…" : "Ajouter le produit"}
      </button>
    </form>
  );
}
