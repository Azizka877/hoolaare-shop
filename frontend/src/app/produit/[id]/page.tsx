"use client";


import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { BanniereErreur, BanniereSucces } from "@/components/auth/Champ";
import ChatWidget from "@/components/chat/ChatWidget";
import BoutonFavori from "@/components/produits/BoutonFavori";
import BoutonWhatsApp from "@/components/produits/BoutonWhatsApp";
import BoutonCoeur from "@/components/produits/BoutonCoeur";
import ProduitsSimilaires from "@/components/produits/ProduitsSimilaires";
import ModaleOffre from "@/components/barga/ModaleOffre";
import BoutonSignaler from "@/components/signalements/BoutonSignaler";
import SectionAvis from "@/components/produits/SectionAvis";
import { apiJson, ErreurApi, urlMedia } from "@/lib/api";
import { formatFCFA } from "@/lib/format";
import { messageErreur, useAjouterAuPanier } from "@/hooks/usePanier";
import { ajouterInvite } from "@/lib/panierInvite";
import { obtenirAccess } from "@/lib/api";
import type { Produit } from "@/types";
import Image from "next/image";

async function chargerProduit(id: string): Promise<Produit | null> {
  try {
    return await apiJson<Produit>("/catalog/products/" + id + "/");
  } catch (erreur) {
    if (erreur instanceof ErreurApi && erreur.statut === 404) return null;
    throw erreur;
  }
}


export default function PageFicheProduit() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto w-full max-w-5xl px-4 py-10" aria-hidden="true">
          <div className="h-96 animate-pulse rounded-3xl bg-marine-50" />
        </div>
      }
    >
      <ContenuFiche />
    </Suspense>
  );
}

function ContenuFiche() {
  const parametres = useParams<{ id: string }>();
  const paramsRecherche = useSearchParams();
  const router = useRouter();
  const id = parametres?.id ?? "";
  const [quantite, setQuantite] = useState(1);
  const [achatDirect, setAchatDirect] = useState(false);
  // Barga (Niveau 3.1) : négocier le prix avec le vendeur.
  const [offreOuverte, setOffreOuverte] = useState(false);

  
  const ouvrirChat = paramsRecherche.get("chat") === "1";
  const avecIdBrut = Number(paramsRecherche.get("avec"));
  const avecId =
    Number.isFinite(avecIdBrut) && avecIdBrut > 0 ? avecIdBrut : undefined;

  const produitQ = useQuery({
    queryKey: ["produit", id],
    queryFn: () => chargerProduit(id),
    enabled: id !== "",
  });
  const produit = produitQ.data ?? null;

  const ajoutQ = useAjouterAuPanier();
  const ajoute = ajoutQ.isSuccess && ajoutQ.data?.detail !== undefined;

  // Variantes (Niveau 2) : dès que la fiche en a, on en CHOISIT une —
  // le stock qui fait foi et le panier suivent la déclinaison (R-1).
  const variantes = produit?.variantes ?? [];
  const aVariantes = variantes.length > 0;
  const [varianteChoisie, setVarianteChoisie] = useState<number | null>(null);
  const varianteActive = variantes.find((v) => v.id === varianteChoisie) ?? null;
  const epuise = produit
    ? aVariantes
      ? !produit.is_available || variantes.every((v) => v.stock === 0)
      : !produit.is_available || produit.stock === 0
    : false;
  const epuiseVariante = aVariantes
    ? varianteChoisie === null
      ? false // pas encore choisie : le bouton demande de choisir
      : (varianteActive?.stock ?? 0) === 0
    : false;

  function ajouter(acheterMaintenant = false) {
    if (!produit) return;
    if (aVariantes && varianteChoisie === null) return;
    setAchatDirect(acheterMaintenant);
    // Feuille de route 3.3 : le visiteur commande sans compte — son
    // panier vit dans localStorage et la validation passe par /commande-invite.
    if (!obtenirAccess()) {
      ajouterInvite({
        produit_id: produit.id,
        variante_id: varianteChoisie ?? undefined,
        quantite: quantite,
        titre: produit.title,
        prix: Number(produit.prix_promo ?? produit.price),
        image: produit.medias?.find((m) => m.media_type === "image")?.file ?? null,
        boutique: produit.boutique,
      });
      setAjouteInvite(true);
      if (acheterMaintenant) router.push("/commande-invite");
      return;
    }
    ajoutQ.mutate(
      { produitId: produit.id, quantite: quantite, varianteId: varianteChoisie ?? undefined },
      {
        onSuccess: () => {
          if (acheterMaintenant) router.push("/panier");
        },
      },
    );
  }

  const [ajouteInvite, setAjouteInvite] = useState(false);

  const medias = produit?.medias ?? [];
 
  const [indexMediaActif, setIndexMediaActif] = useState(0);
  const mediaActif = medias[indexMediaActif] ?? medias[0] ?? null;
  const urlMediaActif = mediaActif ? urlMedia(mediaActif.file) : null;
  const mediaActifEstVideo = mediaActif?.media_type === "video";

  // Ventes flash : prix barré actif + compte à rebours (tick 30 s —
  // une seconde de précision ne change pas un achat, et ça respecte
  // les batteries mobiles).
  const promo =
    produit && produit.prix_promo && produit.price
      ? Number(produit.prix_promo) < Number(produit.price) &&
        (!produit.fin_promo || new Date(produit.fin_promo) > new Date())
        ? {
            prix: produit.prix_promo,
            pourcent: Math.round(
              (1 - Number(produit.prix_promo) / Number(produit.price)) * 100,
            ),
          }
        : null
      : null;
  const finPromo = useMemo(
    () =>
      produit?.fin_promo && new Date(produit.fin_promo) > new Date()
        ? new Date(produit.fin_promo)
        : null,
    [produit],
  );
  const [maintenant, setMaintenant] = useState(() => Date.now());
  useEffect(() => {
    if (!finPromo) return;
    const minuteur = setInterval(() => setMaintenant(Date.now()), 30_000);
    return () => clearInterval(minuteur);
  }, [finPromo]);
  const compteARebours = finPromo
    ? (() => {
        const reste = Math.max(0, finPromo.getTime() - maintenant);
        const heures = Math.floor(reste / 3_600_000);
        const minutes = Math.floor((reste % 3_600_000) / 60_000);
        if (heures >= 24) {
          const jours = Math.floor(heures / 24);
          return jours + " jour" + (jours > 1 ? "s" : "");
        }
        return heures + " h " + String(minutes).padStart(2, "0") + " min";
      })()
    : "";

  if (produitQ.isPending) {
    return (
      <div className="mx-auto w-full max-w-5xl px-4 py-10" aria-hidden="true">
        <div className="h-96 animate-pulse rounded-3xl bg-marine-50" />
      </div>
    );
  }

  if (produitQ.isError) {
    return (
      <div className="mx-auto w-full max-w-5xl px-4 py-10">
        <BanniereErreur message={messageErreur(produitQ.error)} />
        <Link
          href="/"
          className="mt-4 inline-block text-sm font-bold text-sarcelle-700 underline"
        >
          Retour au catalogue
        </Link>
      </div>
    );
  }

  if (!produit) {
    return (
      <div className="mx-auto w-full max-w-5xl px-4 py-16 text-center">
        <h1 className="text-2xl font-extrabold text-marine-900">
          Produit introuvable
        </h1>
        <p className="mt-2 text-sm text-texte-doux">
          Cette annonce a peut-être été retirée ou archivée par son vendeur.
        </p>
        <Link
          href="/"
          className="mt-6 inline-block rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
        >
          Retour au catalogue
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto w-full max-w-5xl px-4 py-8 sm:px-6">
      {/* Fil d'Ariane */}
      <nav
        className="mb-5 flex items-center gap-2 text-xs font-semibold text-texte-doux"
        aria-label="Fil d'Ariane"
      >
        <Link href="/" className="transition hover:text-sarcelle-700">
          Catalogue
        </Link>
        <span aria-hidden="true">/</span>
        <span className="text-marine-700">{produit.categorie}</span>
        <span aria-hidden="true">/</span>
        <span className="truncate text-marine-900">{produit.title}</span>
      </nav>

      <div className="grid grid-cols-1 gap-8 lg:grid-cols-[6fr_5fr]">
        {/* Média principal (photo ou vidéo) + vignettes cliquables */}
        <div className="space-y-3">
          <div className="overflow-hidden rounded-3xl border border-bordure bg-marine-50 shadow-sm">
            {mediaActifEstVideo && urlMediaActif ? (
              <video
                key={urlMediaActif}
                controls
                playsInline
                preload="metadata"
                src={urlMediaActif}
                className="aspect-[4/3] w-full bg-black object-contain"
              >
                Votre navigateur ne peut pas lire cette vidéo.
              </video>
            ) : urlMediaActif ? (
              <Image
                src={urlMediaActif}
                alt={produit.title}
                className="aspect-[4/3] w-full object-cover"
                width={1200}
                height={900}
              />
            ) : (
              <div className="flex aspect-[4/3] w-full items-center justify-center bg-gradient-to-br from-marine-100 via-marine-50 to-sarcelle-50">
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={1.5}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="h-16 w-16 text-marine-300"
                  aria-hidden="true"
                >
                  <path d="M2.25 15.75l5.159-5.159a2.25 2.25 0 013.182 0l5.159 5.159m-1.5-1.5l1.409-1.409a2.25 2.25 0 013.182 0l2.909 2.909M3.75 21h16.5A1.5 1.5 0 0021.75 19.5V4.5A1.5 1.5 0 0020.25 3H3.75A1.5 1.5 0 002.25 4.5v15A1.5 1.5 0 003.75 21z" />
                </svg>
              </div>
            )}
          </div>
          {medias.length > 1 ? (
            <div className="flex gap-3 overflow-x-auto pb-1">
              {medias.map((m, index) =>
                m.media_type === "video" ? (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => setIndexMediaActif(index)}
                    aria-label={"Lire la vidéo de " + produit.title}
                    className={
                      "flex h-20 w-20 shrink-0 flex-col items-center justify-center gap-1 rounded-xl text-white transition " +
                      (index === indexMediaActif
                        ? "ring-2 ring-sarcelle-600"
                        : "hover:opacity-90")
                    }
                  >
                    <span className="flex h-full w-full flex-col items-center justify-center gap-1 rounded-xl bg-marine-900">
                      <svg
                        viewBox="0 0 24 24"
                        fill="currentColor"
                        className="h-6 w-6"
                        aria-hidden="true"
                      >
                        <path d="M8 5.14v13.72L19 12 8 5.14z" />
                      </svg>
                      <span className="text-[10px] font-bold">Vidéo</span>
                    </span>
                  </button>
                ) : (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => setIndexMediaActif(index)}
                    aria-label={"Afficher la photo " + (index + 1)}
                    className={
                      "shrink-0 rounded-xl transition " +
                      (index === indexMediaActif
                        ? "ring-2 ring-sarcelle-600"
                        : "hover:opacity-90")
                    }
                  >
                    <Image
                      src={urlMedia(m.file) ?? ""}
                      alt={"Photo de " + produit.title}
                      className="h-20 w-20 rounded-xl border border-bordure object-cover"
                      width={80}
                      height={80}
                    />
                  </button>
                ),
              )}
            </div>
          ) : null}
        </div>

        {/* Colonne achat */}
        <div className="flex flex-col gap-5">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-marine-50 px-2.5 py-1 text-xs font-bold text-marine-700">
                {produit.etat === "neuf" ? "Neuf" : "Occasion"}
              </span>
              {epuise ? (
                <span className="rounded-full bg-marine-900/85 px-2.5 py-1 text-xs font-bold text-white">
                  Épuisé
                </span>
              ) : null}
            </div>
            <div className="mt-2.5 flex items-start justify-between gap-3">
              <h1 className="text-2xl font-extrabold tracking-tight text-marine-900 sm:text-3xl">
                {produit.title}
              </h1>
              <BoutonCoeur produitId={produit.id} />
            </div>
            <div className="mt-1.5 flex flex-wrap items-center justify-between gap-2">
              <p className="flex items-center gap-1.5 text-sm text-texte-doux">
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={1.8}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="h-4 w-4 shrink-0 text-sarcelle-600"
                  aria-hidden="true"
                >
                  <path d="M13.5 21v-7.5a.75.75 0 01.75-.75h3a.75.75 0 01.75.75V21m-4.5 0H2.36m11.14 0H18m0 0h3.64m-1.39 0V9.349m-16.5 11.65V9.35m0 0a3.001 3.001 0 003.75-.615A3.001 3.001 0 009.75 9.75c.896 0 1.7-.393 2.25-1.016a3.001 3.001 0 002.25 1.016c.896 0 1.7-.393 2.25-1.016a3.001 3.001 0 003.75.614m-16.5 0a3.004 3.004 0 01-.621-4.72L4.318 3.44A1.5 1.5 0 015.378 3h13.243a1.5 1.5 0 011.06.44l1.19 1.189a3 3 0 01-.621 4.72" />
                </svg>
                Vendu par la boutique{" "}
                <span className="font-bold text-marine-800">
                  {produit.boutique}
                </span>
              </p>
              <BoutonSignaler
                cible="produit"
                cibleId={produit.id}
                libelle={produit.title}
                compact
              />
            </div>
            {promo ? (
              <div className="mt-4">
                <p className="flex flex-wrap items-baseline gap-2">
                  <span className="text-3xl font-extrabold text-sarcelle-700">
                    {formatFCFA(promo.prix)}
                  </span>
                  <span className="text-lg font-semibold text-texte-doux line-through">
                    {formatFCFA(produit.price)}
                  </span>
                  <span className="rounded-full bg-red-50 px-2.5 py-1 text-xs font-extrabold text-red-600">
                    −{promo.pourcent} %
                  </span>
                </p>
                {finPromo ? (
                  <p
                    className="mt-1.5 inline-flex items-center gap-1.5 rounded-xl bg-red-50 px-3 py-1.5 text-xs font-bold text-red-600"
                    aria-live="polite"
                  >
                    <svg
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth={1.8}
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      className="h-3.5 w-3.5"
                      aria-hidden="true"
                    >
                      <circle cx="12" cy="12" r="9" />
                      <path d="M12 7v5l3 2" />
                    </svg>
                    Fin de l&apos;offre dans {compteARebours}
                  </p>
                ) : null}
              </div>
            ) : (
              <p className="mt-4 text-3xl font-extrabold text-marine-700">
                {formatFCFA(produit.price)}
              </p>
            )}
            {aVariantes ? (
              <div className="mt-3" aria-label="Choisir une déclinaison">
                <p className="mb-1.5 text-xs font-bold uppercase tracking-wide text-texte-doux">
                  Déclinaison{" "}
                  <span className="text-red-600">*</span>
                </p>
                <div className="flex flex-wrap gap-2">
                  {variantes.map((v) => {
                    const stockNul = v.stock === 0;
                    const choisie = varianteChoisie === v.id;
                    return (
                      <button
                        key={v.id}
                        type="button"
                        onClick={() => setVarianteChoisie(v.id)}
                        disabled={stockNul}
                        aria-pressed={choisie}
                        className={
                          "rounded-xl border px-3.5 py-2 text-sm font-bold transition " +
                          (choisie
                            ? "border-sarcelle-600 bg-sarcelle-50 text-sarcelle-800 ring-2 ring-sarcelle-600/20"
                            : "border-bordure bg-white text-marine-800 hover:border-sarcelle-300") +
                          (stockNul ? " cursor-not-allowed opacity-45 line-through" : "")
                        }
                      >
                        {v.nom}
                        {v.prix ? (
                          <span className="ml-1.5 text-xs font-semibold text-texte-doux">
                            {formatFCFA(v.prix)}
                          </span>
                        ) : null}
                        <span
                          className={
                            "ml-1.5 text-[11px] font-semibold " +
                            (stockNul ? "text-red-500" : "text-texte-doux")
                          }
                        >
                          {stockNul ? "épuisé" : v.stock + " restant(s)"}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>
            ) : null}

            <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs font-semibold text-texte-doux">
              <span>
                {aVariantes
                  ? epuiseVariante
                    ? "Cette déclinaison est épuisée"
                    : varianteActive
                      ? varianteActive.stock + " disponible(s) — réservé dès la commande"
                      : "Choisis une déclinaison pour commander"
                  : !epuise
                    ? produit.stock + " disponible(s) — réservé dès la commande"
                    : "Momentanément indisponible"}
              </span>
              {(produit.nb_vues ?? 0) > 0 ? (
                <span className="inline-flex items-center gap-1">
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth={1.8}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    className="h-3.5 w-3.5 text-sarcelle-600"
                    aria-hidden="true"
                  >
                    <path d="M2.036 12.322a1.012 1.012 0 010-.639C3.423 7.51 7.36 4.5 12 4.5c4.638 0 8.573 3.007 9.963 7.178.07.207.07.431 0 .639C20.577 16.49 16.64 19.5 12 19.5c-4.638 0-8.573-3.007-9.964-7.178z" />
                    <path d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                  </svg>
                  {produit.nb_vues} vue{(produit.nb_vues ?? 0) > 1 ? "s" : ""}
                </span>
              ) : null}
            </p>
          </div>

          {produit.description ? (
            <div className="rounded-2xl border border-bordure bg-white p-5 shadow-sm">
              <h2 className="text-sm font-extrabold uppercase tracking-wide text-marine-900">
                Description
              </h2>
              <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-texte">
                {produit.description}
              </p>
            </div>
          ) : null}

          {/* Lot 8 — caractéristiques détaillées (CDC §6) */}
          <div className="rounded-2xl border border-bordure bg-white p-5 shadow-sm">
            <h2 className="text-sm font-extrabold uppercase tracking-wide text-marine-900">
              Caractéristiques
            </h2>
            <dl className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              <div className="flex justify-between gap-3 rounded-xl bg-marine-50 px-4 py-2.5">
                <dt className="text-xs font-semibold text-texte-doux">État</dt>
                <dd className="text-xs font-extrabold text-marine-900">
                  {produit.etat === "neuf" ? "Neuf" : "Occasion"}
                </dd>
              </div>
              <div className="flex justify-between gap-3 rounded-xl bg-marine-50 px-4 py-2.5">
                <dt className="text-xs font-semibold text-texte-doux">
                  Catégorie
                </dt>
                <dd className="text-xs font-extrabold text-marine-900">
                  {produit.categorie}
                </dd>
              </div>
              <div className="flex justify-between gap-3 rounded-xl bg-marine-50 px-4 py-2.5">
                <dt className="text-xs font-semibold text-texte-doux">
                  Boutique
                </dt>
                <dd className="truncate text-xs font-extrabold text-marine-900">
                  {produit.boutique}
                </dd>
              </div>
              <div className="flex justify-between gap-3 rounded-xl bg-marine-50 px-4 py-2.5">
                <dt className="text-xs font-semibold text-texte-doux">
                  Disponibles
                </dt>
                <dd className="text-xs font-extrabold text-marine-900">
                  {produit.stock} en stock
                </dd>
              </div>
            </dl>
          </div>

          {/* Lot 8 — protection et livraison (CDC §5.1, §6) */}
          <div className="rounded-2xl border border-sarcelle-200 bg-sarcelle-50 p-5">
            <h2 className="text-sm font-extrabold text-marine-900">
              Achat protégé Hoolaare Shop
            </h2>
            <ul className="mt-2.5 space-y-1.5 text-xs leading-relaxed text-texte">
              <li className="flex gap-2">
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={2}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sarcelle-700"
                  aria-hidden="true"
                >
                  <path d="M16.5 10.5V6.75a4.5 4.5 0 10-9 0v3.75M3.75 21h16.5A1.5 1.5 0 0021.75 19.5v-9A1.5 1.5 0 0020.25 9H3.75A1.5 1.5 0 002.25 10.5v9A1.5 1.5 0 003.75 21z" />
                </svg>
                Tu paies via Wave ou Orange Money sur la page sécurisée du
                prestataire ; tes identifiants ne passent jamais par ce site.
              </li>
              <li className="flex gap-2">
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={2}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sarcelle-700"
                  aria-hidden="true"
                >
                  <path d="M12 6v6h4.5m4.5 0a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
                Fonds bloqués jusqu&apos;à la livraison ; tu vérifies le colis
                pendant une fenêtre d&apos;inspection avant le versement au
                vendeur.
              </li>
              <li className="flex gap-2">
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={2}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sarcelle-700"
                  aria-hidden="true"
                >
                  <path d="M2.25 12.76c0 1.6 1.123 2.994 2.707 3.227 1.087.16 2.185.283 3.293.369V21l4.076-4.076a1.526 1.526 0 011.037-.443 48.282 48.282 0 005.68-.494c1.584-.233 2.707-1.626 2.707-3.228V6.741c0-1.602-1.123-2.995-2.707-3.228A48.394 48.394 0 0012 3c-2.392 0-4.744.175-7.043.513C3.373 3.746 2.25 5.14 2.25 6.741v6.018z" />
                </svg>
                Désaccord ? Tu ouvres un litige avec photos — les fonds restent
                indisponibles au vendeur pendant l&apos;examen.
              </li>
            </ul>
          </div>

          {/* Sélecteur de quantité + ajout au panier */}
          <div className="rounded-2xl border border-bordure bg-white p-5 shadow-lg shadow-marine-900/5">
            {!epuise ? (
              <>
                <div className="flex items-center gap-4">
                  <span className="text-sm font-bold text-marine-900">
                    Quantité
                  </span>
                  <div className="flex items-center rounded-xl border border-bordure">
                    <button
                      type="button"
                      onClick={() => setQuantite((q) => Math.max(1, q - 1))}
                      disabled={quantite <= 1}
                      className="h-10 w-10 rounded-l-xl text-lg font-bold text-marine-700 transition hover:bg-marine-50 disabled:opacity-40"
                      aria-label="Diminuer la quantité"
                    >
                      −
                    </button>
                    <span
                      className="w-10 text-center text-sm font-extrabold text-marine-900"
                      aria-live="polite"
                    >
                      {quantite}
                    </span>
                    <button
                      type="button"
                      onClick={() =>
                        setQuantite((q) =>
                          Math.min(
                            aVariantes
                              ? varianteActive?.stock ?? 1
                              : produit.stock,
                            q + 1,
                          ),
                        )
                      }
                      disabled={
                        quantite >=
                        (aVariantes ? varianteActive?.stock ?? 0 : produit.stock)
                      }
                      className="h-10 w-10 rounded-r-xl text-lg font-bold text-marine-700 transition hover:bg-marine-50 disabled:opacity-40"
                      aria-label="Augmenter la quantité"
                    >
                      +
                    </button>
                  </div>
                  <span className="ml-auto text-sm font-bold text-marine-700">
                    Total :{" "}
                    {formatFCFA(
                      Number(
                        varianteActive?.prix ??
                          (promo ? promo.prix : produit.price),
                      ) * quantite,
                    )}
                  </span>
                </div>

                <div className="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                  <button
                    type="button"
                    onClick={() => ajouter(false)}
                    disabled={ajoutQ.isPending}
                    className="flex w-full items-center justify-center gap-2 rounded-xl border border-sarcelle-600 bg-white px-5 py-3 text-sm font-extrabold text-sarcelle-700 transition hover:bg-sarcelle-50 disabled:opacity-60"
                  >
                    <svg
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth={1.8}
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      className="h-5 w-5"
                      aria-hidden="true"
                    >
                      <path d="M2.25 3h1.386c.51 0 .955.343 1.087.835l.383 1.437M7.5 14.25a3 3 0 00-3 3h15.75m-12.75-3h11.218c1.121-2.3 2.1-4.684 2.924-7.138a60.114 60.114 0 00-16.536-1.84M7.5 14.25L5.106 5.272M6 20.25a.75.75 0 11-1.5 0 .75.75 0 011.5 0zm12.75 0a.75.75 0 11-1.5 0 .75.75 0 011.5 0z" />
                    </svg>
                    {aVariantes && varianteChoisie === null
                      ? "Choisis une déclinaison"
                      : ajoutQ.isPending && !achatDirect
                        ? "Ajout en cours…"
                        : "Ajouter au panier"}
                  </button>
                  <button
                    type="button"
                    onClick={() => ajouter(true)}
                    disabled={ajoutQ.isPending}
                    className="flex w-full items-center justify-center gap-2 rounded-xl bg-marine-700 px-5 py-3 text-sm font-extrabold text-white shadow-lg shadow-marine-900/20 transition hover:bg-marine-800 disabled:opacity-60"
                  >
                    <svg
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth={1.8}
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      className="h-5 w-5"
                      aria-hidden="true"
                    >
                      <path d="M2.25 8.25h19.5M2.25 8.25l1.5 10.5h16.5l1.5-10.5M9 11.25l.75 4.5m4.5-4.5l-.75 4.5" />
                    </svg>
                    {ajoutQ.isPending && achatDirect
                      ? "Vers mon panier…"
                      : "Acheter maintenant"}
                  </button>
                  <div className="sm:col-span-2">
                    <BoutonFavori produitId={produit.id} variante="fiche" />
                  </div>
                  {/* WhatsApp (Niveau 3.2) : commander comme on discute —
                      invisible tant que le numéro business n'est pas
                      configuré (NEXT_PUBLIC_WHATSAPP_NUMERO). */}
                  <div className="sm:col-span-2">
                    <BoutonWhatsApp
                      produitTitre={produit.title}
                      prix={
                        promo?.prix ??
                        (varianteActive?.prix || produit.price)
                      }
                    />
                  </div>
                  {/* Barga (Niveau 3.1) : négocier comme au marché. */}
                  <div className="sm:col-span-2">
                    <button
                      type="button"
                      onClick={() => {
                        if (!obtenirAccess()) {
                          router.push("/connexion");
                          return;
                        }
                        setOffreOuverte(true);
                      }}
                      className="w-full rounded-xl border border-sarcelle-300 bg-sarcelle-50 px-5 py-2.5 text-sm font-extrabold text-sarcelle-800 transition hover:bg-sarcelle-100"
                    >
                      🤝 Faire une offre
                    </button>
                    <p className="mt-1 text-center text-[11px] leading-snug text-texte-doux">
                      Le vendeur répond sous 48 h — un accord verrouille le
                      prix 24 h pour toi.
                    </p>
                  </div>
                </div>
                {ajoute && !achatDirect ? (
                  <div className="mt-3">
                    <BanniereSucces message="Ajouté au panier — le badge de l'en-tête l'affiche." />
                    <Link
                      href="/panier"
                      className="mt-2 inline-block text-sm font-bold text-sarcelle-700 underline"
                    >
                      Voir mon panier
                    </Link>
                  </div>
                ) : null}
                {ajouteInvite && !achatDirect ? (
                  <div className="mt-3">
                    <BanniereSucces message="Ajouté — commande sans compte, ton numéro suffit." />
                    <Link
                      href="/commande-invite"
                      className="mt-2 inline-block text-sm font-bold text-sarcelle-700 underline"
                    >
                      Commander sans compte
                    </Link>
                  </div>
                ) : null}
                {ajoutQ.isError ? (
                  <div className="mt-3">
                    <BanniereErreur message={messageErreur(ajoutQ.error)} />
                  </div>
                ) : null}
              </>
            ) : (
              <p className="text-sm font-semibold text-texte-doux">
                Ce produit est épuisé ou indisponible. Reviens bientôt — ou
                explore le reste du catalogue.
              </p>
            )}
          </div>
        </div>
      </div>

      
      <SectionAvis
        produitId={produit.id}
        moyenne={produit.note_moyenne ?? null}
        nbAvis={produit.nb_avis ?? 0}
      />

      {/* Fonctionnalité n°6 — produits similaires (levier panier). */}
      <ProduitsSimilaires produitId={produit.id} />

      {/* Barga : la modale de négociation (prix + déclinaison visés). */}
      {offreOuverte ? (
        <ModaleOffre
          ouverte
          onFermer={() => setOffreOuverte(false)}
          produitId={produit.id}
          produitTitre={produit.title}
          prix={promo ? promo.prix : varianteActive?.prix ?? produit.price}
          varianteId={varianteActive?.id}
          varianteNom={varianteActive?.nom}
        />
      ) : null}

      <ChatWidget
        produitId={produit.id}
        titreProduit={produit.title}
        nomBoutique={produit.boutique}
        avecId={avecId}
        defaultOpen={ouvrirChat}
      />
    </div>
  );
}
