"use client";

// Lot 7 — panier et passage de commande (CDC §6 : récapitulatif du prix
// et total ; §5.1 : adresse de livraison choisie à la commande).
// Toutes les opérations renvoient le panier à jour par le backend :
// le cache ['panier'] est remplacé, jamais recalculé côté client.

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { BanniereErreur, Champ } from "@/components/auth/Champ";
import { useProfil } from "@/hooks/useAuth";
import {
  messageErreur,
  useChangerQuantitePanier,
  usePanier,
  usePasserCommande,
  useRetirerArticlePanier,
} from "@/hooks/usePanier";
import {
  ArticleInvite,
  changerQuantiteInvite,
  supprimerInvite,
  totalIndicatifInvite,
  usePanierInvite,
} from "@/lib/panierInvite";
import { listerZones, urlMedia, verifierCoupon } from "@/lib/api";
import { useQuery } from "@tanstack/react-query";
import type { ApercuCoupon } from "@/types";
import { formatFCFA } from "@/lib/format";
import Image from "next/image";

export default function PagePanier() {
  const router = useRouter();
  const profilQ = useProfil();
  const panierQ = usePanier();
  // Feuille de route 3.3 : le visiteur voit SON panier local (achat
  // sans compte) — connecté, le panier serveur reprend la main.
  const panierInvite = usePanierInvite();
  const quantiteQ = useChangerQuantitePanier();
  const retraitQ = useRetirerArticlePanier();
  const commandeQ = usePasserCommande();

  const [adresse, setAdresse] = useState("");
  const [telephone, setTelephone] = useState("");
  const [note, setNote] = useState("");
  const [erreurForm, setErreurForm] = useState("");
  // Transporteurs (3.5) : zone tarifaire + relais — le backend
  // revalide et calcule les frais au moment T (RG-01).
  const zonesQ = useQuery({
    queryKey: ["zones-livraison"],
    queryFn: listerZones,
    staleTime: 5 * 60_000,
    retry: false,
  });
  const zones = zonesQ.data ?? [];
  const [zoneId, setZoneId] = useState<number | null>(null);
  const [pointRetraitId, setPointRetraitId] = useState<number | null>(null);
  const zoneChoisie = zones.find((z) => z.id === zoneId) ?? null;
  const pointChoisi =
    zoneChoisie?.points_retrait.find((p) => p.id === pointRetraitId) ?? null;
  const fraisLivraison = zoneChoisie ? Number(zoneChoisie.cout) : 0;

  // Coupons : aperçu de remise vérifié côté backend (RG-01 — la
  // commande revalide tout au moment T).
  const [codePromo, setCodePromo] = useState("");
  const [apercu, setApercu] = useState<ApercuCoupon | null>(null);
  const [erreurCoupon, setErreurCoupon] = useState("");
  const [verifEnCours, setVerifEnCours] = useState(false);

  const panier = panierQ.data ?? null;
  const articles = panier?.articles ?? [];
  const connecte = profilQ.data !== null;
  const occupe =
    quantiteQ.isPending || retraitQ.isPending || commandeQ.isPending;

  function valider(): string {
    if (articles.length === 0) return "Ton panier est vide.";
    if (adresse.trim().length < 5)
      return "Indique une adresse de livraison complète.";
    if (telephone.trim().length < 6)
      return "Indique un téléphone de contact valide.";
    return "";
  }

  async function appliquerCoupon() {
    if (!codePromo.trim()) return;
    setErreurCoupon("");
    setVerifEnCours(true);
    try {
      const resultat = await verifierCoupon(codePromo.trim());
      setApercu(resultat);
    } catch (erreur) {
      setApercu(null);
      setErreurCoupon(
        erreur instanceof Error ? erreur.message : "Code invalide.",
      );
    } finally {
      setVerifEnCours(false);
    }
  }

  function commander(e: React.FormEvent) {
    e.preventDefault();
    const erreur = valider();
    setErreurForm(erreur);
    if (erreur) return;
    commandeQ.mutate(
      {
        adresse: adresse.trim(),
        telephone: telephone.trim(),
        note: note.trim(),
        code_coupon: apercu?.code ?? "",
        zone_id: zoneId ?? undefined,
        point_retrait_id: pointRetraitId ?? undefined,
      },
      {
        onSuccess: (commande) => {
          // Lot 8 : étape 2 du parcours — la commande créée attend son
          // paiement protégé (RG-08 : commande ≠ paiement).
          router.push("/paiement/" + encodeURIComponent(commande.reference));
        },
        onError: () => {
          // Le code a peut-être expiré entre l'aperçu et la commande :
          // on repart d'un état propre.
          setApercu(null);
        },
      },
    );
  }

  if (panierQ.isPending || profilQ.isPending) {
    return (
      <div className="mx-auto w-full max-w-5xl px-4 py-10" aria-hidden="true">
        <div className="h-64 animate-pulse rounded-3xl bg-marine-50" />
      </div>
    );
  }

  return (
    <div className="mx-auto w-full max-w-5xl px-4 py-8 sm:px-6">
      <p className="text-xs font-extrabold uppercase tracking-widest text-sarcelle-600">
        Espace acheteur
      </p>
      <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-marine-900 sm:text-3xl">
        Mon panier
      </h1>
      {panier && panier.nb_articles > 0 ? (
        <p className="mt-1 text-sm text-texte-doux">
          {panier.nb_articles} article{panier.nb_articles > 1 ? "s" : ""} —{" "}
          {formatFCFA(panier.total)}
        </p>
      ) : null}

      {panierQ.isError ? (
        <div className="mt-6">
          <BanniereErreur message="Impossible de charger ton panier (backend allumé ?)." />
        </div>
      ) : null}

      {/* Visiteur : panier d'invité (feuille de route 3.3) — commander
          sans compte avec son numéro + OTP, ou se connecter. */}
      {!connecte ? (
        <BlocPanierInvite articlesInvites={panierInvite} />
      ) : articles.length === 0 ? (
        /* Panier vide */
        <div className="mt-8 rounded-3xl border border-bordure bg-white p-10 text-center shadow-xl shadow-marine-900/5">
          <span className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl bg-marine-50">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={1.6}
              strokeLinecap="round"
              strokeLinejoin="round"
              className="h-8 w-8 text-marine-400"
              aria-hidden="true"
            >
              <path d="M2.25 3h1.386c.51 0 .955.343 1.087.835l.383 1.437M7.5 14.25a3 3 0 00-3 3h15.75m-12.75-3h11.218c1.121-2.3 2.1-4.684 2.924-7.138a60.114 60.114 0 00-16.536-1.84M7.5 14.25L5.106 5.272M6 20.25a.75.75 0 11-1.5 0 .75.75 0 011.5 0zm12.75 0a.75.75 0 11-1.5 0 .75.75 0 011.5 0z" />
            </svg>
          </span>
          <h2 className="mt-4 text-lg font-extrabold text-marine-900">
            Ton panier est vide
          </h2>
          <p className="mt-2 text-sm text-texte-doux">
            Parcours le catalogue et ajoute ce qui te plaît — le paiement est
            protégé jusqu&apos;à la livraison.
          </p>
          <Link
            href="/"
            className="mt-6 inline-block rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
          >
            Découvrir le catalogue
          </Link>
        </div>
      ) : (
        <div className="mt-8 grid grid-cols-1 gap-8 lg:grid-cols-[7fr_5fr]">
          {/* Articles */}
          <ul className="space-y-4">
            {quantiteQ.isError ? (
              <li>
                <BanniereErreur message={messageErreur(quantiteQ.error)} />
              </li>
            ) : null}
            {retraitQ.isError ? (
              <li>
                <BanniereErreur message={messageErreur(retraitQ.error)} />
              </li>
            ) : null}
            {articles.map((article) => (
              <li
                key={article.id}
                className="flex gap-4 rounded-2xl border border-bordure bg-white p-4 shadow-sm"
              >
                <div className="h-24 w-24 shrink-0 overflow-hidden rounded-xl bg-marine-50">
                  {article.image ? (
                    <Image
                      src={urlMedia(article.image) ?? ""}
                      alt={article.titre}
                      className="h-full w-full object-cover"
                      width={96}
                      height={96}
                    />
                  ) : (
                    <div className="flex h-full w-full items-center justify-center">
                      <svg
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth={1.5}
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        className="h-7 w-7 text-marine-300"
                        aria-hidden="true"
                      >
                        <path d="M2.25 15.75l5.159-5.159a2.25 2.25 0 013.182 0l5.159 5.159m-1.5-1.5l1.409-1.409a2.25 2.25 0 013.182 0l2.909 2.909M3.75 21h16.5A1.5 1.5 0 0021.75 19.5V4.5A1.5 1.5 0 0020.25 3H3.75A1.5 1.5 0 002.25 4.5v15A1.5 1.5 0 003.75 21z" />
                      </svg>
                    </div>
                  )}
                </div>
                <div className="flex min-w-0 flex-1 flex-col">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <Link
                        href={"/produit/" + article.produit_id}
                        className="line-clamp-2 text-sm font-bold text-marine-900 hover:text-sarcelle-700"
                      >
                        {article.titre}
                        {article.variante_nom ? (
                          <span className="ml-1.5 rounded-full bg-marine-100 px-2 py-0.5 text-[11px] font-bold text-marine-700">
                            {article.variante_nom}
                          </span>
                        ) : null}
                      </Link>
                      <p className="mt-0.5 text-xs text-texte-doux">
                        {article.boutique} · {formatFCFA(article.prix_unitaire)}{" "}
                        l&apos;unité
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => retraitQ.mutate(article.id)}
                      disabled={occupe}
                      className="shrink-0 rounded-lg px-2 py-1 text-xs font-bold text-red-700 transition hover:bg-red-50 disabled:opacity-50"
                      aria-label={"Retirer " + article.titre + " du panier"}
                    >
                      Retirer
                    </button>
                  </div>
                  <div className="mt-auto flex items-center justify-between pt-2">
                    <div className="flex items-center rounded-lg border border-bordure">
                      <button
                        type="button"
                        onClick={() =>
                          quantiteQ.mutate({
                            articleId: article.id,
                            quantite: article.quantite - 1,
                          })
                        }
                        disabled={occupe || article.quantite <= 1}
                        className="h-8 w-8 rounded-l-lg font-bold text-marine-700 transition hover:bg-marine-50 disabled:opacity-40"
                        aria-label="Diminuer la quantité"
                      >
                        −
                      </button>
                      <span className="w-8 text-center text-sm font-extrabold text-marine-900">
                        {article.quantite}
                      </span>
                      <button
                        type="button"
                        onClick={() =>
                          quantiteQ.mutate({
                            articleId: article.id,
                            quantite: article.quantite + 1,
                          })
                        }
                        disabled={
                          occupe || article.quantite >= article.stock_disponible
                        }
                        className="h-8 w-8 rounded-r-lg font-bold text-marine-700 transition hover:bg-marine-50 disabled:opacity-40"
                        aria-label="Augmenter la quantité"
                      >
                        +
                      </button>
                    </div>
                    <span className="text-sm font-extrabold text-marine-800">
                      {formatFCFA(article.sous_total)}
                    </span>
                  </div>
                </div>
              </li>
            ))}
          </ul>

          {/* Récapitulatif + commande */}
          <form
            onSubmit={commander}
            className="h-fit space-y-4 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5"
          >
            <p className="text-xs font-extrabold uppercase tracking-widest text-sarcelle-600">
              Étape 1 sur 2 — commande
            </p>
            <h2 className="text-lg font-extrabold text-marine-900">
              Passer la commande
            </h2>
            <div className="space-y-1.5 rounded-xl bg-marine-50 px-4 py-3 text-sm">
              <div className="flex justify-between">
                <span className="text-texte-doux">Articles</span>
                <span className="font-bold text-marine-900">
                  {panier?.nb_articles ?? 0}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-texte-doux">Total</span>
                <span className="font-extrabold text-marine-900">
                  {formatFCFA(
                    apercu ? Number(apercu.sous_total) : panier?.total ?? 0,
                  )}
                </span>
              </div>
              {apercu ? (
                <>
                  <div className="flex justify-between text-sarcelle-700">
                    <span className="font-bold">
                      Code {apercu.code} (−{apercu.remise_percent} %)
                      {apercu.boutique ? ` · ${apercu.boutique}` : ""}
                    </span>
                    <span className="font-extrabold">
                      −{formatFCFA(apercu.remise)}
                    </span>
                  </div>
                  {fraisLivraison > 0 ? (
                    <div className="flex justify-between text-texte-doux">
                      <span className="font-bold">
                        Livraison ({zoneChoisie?.nom})
                      </span>
                      <span className="font-bold">
                        +{formatFCFA(String(fraisLivraison))}
                      </span>
                    </div>
                  ) : null}
                  <div className="flex justify-between border-t border-bordure pt-1.5">
                    <span className="font-bold text-marine-900">
                      Total à payer
                    </span>
                    <span className="font-extrabold text-sarcelle-700">
                      {formatFCFA(
                        Number(apercu.total_apres) + fraisLivraison,
                      )}
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setApercu(null);
                      setCodePromo("");
                    }}
                    className="text-[11px] font-bold text-texte-doux underline hover:text-marine-700"
                  >
                    Retirer le code promo
                  </button>
                </>
              ) : (
                <div className="pt-1">
                  <div className="flex gap-2">
                    <input
                      value={codePromo}
                      onChange={(e) => setCodePromo(e.target.value.toUpperCase())}
                      placeholder="Code promo (ex : PROMO10)"
                      aria-label="Code promo"
                      className="min-w-0 flex-1 rounded-xl border border-bordure bg-white px-3 py-2 text-xs font-bold uppercase tracking-wide text-marine-900 placeholder:font-medium placeholder:normal-case placeholder:tracking-normal placeholder:text-texte-doux/60 focus:border-sarcelle-600 focus:outline-none focus:ring-4 focus:ring-sarcelle-600/15"
                    />
                    <button
                      type="button"
                      onClick={() => void appliquerCoupon()}
                      disabled={verifEnCours || !codePromo.trim()}
                      className="shrink-0 rounded-xl border border-sarcelle-600 bg-white px-3 py-2 text-xs font-extrabold text-sarcelle-700 transition hover:bg-sarcelle-50 disabled:opacity-50"
                    >
                      {verifEnCours ? "…" : "Appliquer"}
                    </button>
                  </div>
                  {erreurCoupon ? (
                    <p
                      role="alert"
                      className="mt-1.5 text-[11px] font-semibold leading-snug text-red-600"
                    >
                      {erreurCoupon}
                    </p>
                  ) : null}
                </div>
              )}
              {apercu === null && fraisLivraison > 0 ? (
                <div className="flex justify-between border-t border-bordure pt-1.5">
                  <span className="font-bold text-marine-900">
                    Total à payer ({zoneChoisie?.nom} incluse)
                  </span>
                  <span className="font-extrabold text-sarcelle-700">
                    {formatFCFA(((panier?.total ?? 0) + fraisLivraison))}
                  </span>
                </div>
              ) : null}
              <p className="pt-1 text-[11px] leading-snug text-texte-doux">
                Paiement protégé : les fonds restent bloqués jusqu&apos;à la
                livraison confirmée (étape 2).
              </p>
            </div>

            {/* Transporteurs (3.5) : zone tarifaire + relais de
                quartier — facultatif : sans choix, livraison à convenir
                avec le vendeur comme aujourd&apos;hui. */}
            {zones.length > 0 ? (
              <div className="space-y-3 rounded-xl border border-bordure bg-marine-50/60 p-3.5">
                <label className="block">
                  <span className="mb-1.5 block text-sm font-bold text-marine-900">
                    Zone de livraison{" "}
                    <span className="font-medium text-texte-doux">
                      (facultatif)
                    </span>
                  </span>
                  <select
                    value={zoneId ?? ""}
                    onChange={(e) => {
                      setZoneId(e.target.value ? Number(e.target.value) : null);
                      setPointRetraitId(null);
                    }}
                    className="w-full rounded-xl border border-bordure bg-white px-4 py-2.5 text-sm text-marine-900"
                  >
                    <option value="">
                      À convenir avec le vendeur (sans frais)
                    </option>
                    {zones.map((z) => (
                      <option key={z.id} value={z.id}>
                        {z.nom} — {formatFCFA(z.cout)}
                        {z.delai_indicatif ? ` (${z.delai_indicatif})` : ""}
                      </option>
                    ))}
                  </select>
                </label>
                {zoneChoisie && zoneChoisie.points_retrait.length > 0 ? (
                  <label className="block">
                    <span className="mb-1.5 block text-sm font-bold text-marine-900">
                      Point de retrait{" "}
                      <span className="font-medium text-texte-doux">
                        (facultatif)
                      </span>
                    </span>
                    <select
                      value={pointRetraitId ?? ""}
                      onChange={(e) =>
                        setPointRetraitId(
                          e.target.value ? Number(e.target.value) : null,
                        )
                      }
                      className="w-full rounded-xl border border-bordure bg-white px-4 py-2.5 text-sm text-marine-900"
                    >
                      <option value="">Livraison à l&apos;adresse</option>
                      {zoneChoisie.points_retrait.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.nom} — {p.adresse}
                        </option>
                      ))}
                    </select>
                    {pointChoisi ? (
                      <span className="mt-1 block text-[11px] font-semibold text-sarcelle-700">
                        Ton colis sera livré au relais « {pointChoisi.nom} » —
                        tu le récupères sur place.
                      </span>
                    ) : null}
                  </label>
                ) : null}
              </div>
            ) : null}
            <Champ
              label="Adresse de livraison"
              placeholder={
                pointChoisi
                  ? pointChoisi.adresse + " (remplie par le relais choisi)"
                  : "Quartier, rue, repère — ex : Sacré-Cœur 3, Dakar"
              }
              value={adresse}
              onChange={(e) => setAdresse(e.target.value)}
              autoComplete="street-address"
            />
            <Champ
              label="Téléphone de contact"
              placeholder="+221 77 000 00 00"
              value={telephone}
              onChange={(e) => setTelephone(e.target.value)}
              autoComplete="tel"
              type="tel"
            />
            <label className="block">
              <span className="mb-1.5 block text-sm font-bold text-marine-900">
                Note pour le vendeur{" "}
                <span className="font-medium text-texte-doux">
                  (facultatif)
                </span>
              </span>
              <textarea
                value={note}
                onChange={(e) => setNote(e.target.value)}
                rows={2}
                placeholder="Livrer après 18h, appeler avant…"
                className="w-full rounded-xl border border-bordure bg-white px-4 py-2.5 text-sm text-marine-900 transition placeholder:text-texte-doux/60 focus:border-sarcelle-600 focus:outline-none focus:ring-4 focus:ring-sarcelle-600/15"
              />
            </label>

            {erreurForm ? <BanniereErreur message={erreurForm} /> : null}
            {commandeQ.isError ? (
              <BanniereErreur message={messageErreur(commandeQ.error)} />
            ) : null}

            <button
              type="submit"
              disabled={commandeQ.isPending}
              className="w-full rounded-xl bg-marine-700 px-5 py-3.5 text-sm font-extrabold text-white shadow-lg shadow-marine-900/20 transition hover:bg-marine-800 disabled:opacity-60"
            >
              {commandeQ.isPending
                ? "Création de la commande…"
                : "Confirmer la commande et payer"}
            </button>
            <p className="text-center text-[11px] leading-snug text-texte-doux">
              Le stock est réservé dès la confirmation ; l&apos;étape suivante
              t&apos;ouvre la page de paiement protégé (Wave, Orange Money…).
            </p>
          </form>
        </div>
      )}
    </div>
  );
}


/** Feuille de route 3.3 — le panier d'invité du visiteur : ses articles
 * en local, total INDICATIF (le serveur revalide RG-01), et deux portes
 * de sortie : commander sans compte (numéro + OTP) ou se connecter. */
function BlocPanierInvite({ articlesInvites }: { articlesInvites: ArticleInvite[] }) {
  const [occupe, setOccupe] = useState(false);
  const total = totalIndicatifInvite(articlesInvites);
  const nbArticles = articlesInvites.reduce((n, a) => n + a.quantite, 0);

  function bouger(article: ArticleInvite, nouvelle: number) {
    setOccupe(true);
    changerQuantiteInvite(article.produit_id, article.variante_id, nouvelle);
    setOccupe(false);
  }

  if (articlesInvites.length === 0) {
    return (
      <div className="mt-8 rounded-3xl border border-bordure bg-white p-10 text-center shadow-xl shadow-marine-900/5">
        <h2 className="text-lg font-extrabold text-marine-900">
          Ton panier est vide
        </h2>
        <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-texte-doux">
          Ici, tu commandes sans créer de compte : ton numéro suffit, un
          code par SMS valide ta commande. Connecte-toi si tu préfères un
          compte complet.
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <Link
            href="/"
            className="rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
          >
            Découvrir le catalogue
          </Link>
          <Link
            href="/connexion"
            className="rounded-xl border border-bordure bg-white px-5 py-2.5 text-sm font-bold text-marine-700 transition hover:bg-marine-50"
          >
            Se connecter
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="mt-8 grid grid-cols-1 gap-8 lg:grid-cols-[7fr_5fr]">
      <ul className="space-y-4">
        {articlesInvites.map((article) => (
          <li
            key={article.produit_id + ":" + (article.variante_id ?? 0)}
            className="flex gap-4 rounded-2xl border border-bordure bg-white p-4 shadow-sm"
          >
            <div className="flex h-24 w-24 shrink-0 items-center justify-center overflow-hidden rounded-xl bg-marine-50">
              {article.image ? (
                <Image
                  src={urlMedia(article.image) ?? ""}
                  alt={article.titre}
                  className="h-full w-full object-cover"
                  width={96}
                  height={96}
                />
              ) : (
                <svg
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={1.5}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="h-7 w-7 text-marine-300"
                  aria-hidden="true"
                >
                  <path d="M2.25 15.75l5.159-5.159a2.25 2.25 0 013.182 0l5.159 5.159m-1.5-1.5l1.409-1.409a2.25 2.25 0 013.182 0l2.909 2.909M3.75 21h16.5A1.5 1.5 0 0021.75 19.5V4.5A1.5 1.5 0 0020.25 3H3.75A1.5 1.5 0 002.25 4.5v15A1.5 1.5 0 003.75 21z" />
                </svg>
              )}
            </div>
            <div className="flex min-w-0 flex-1 flex-col">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <Link
                    href={"/produit/" + article.produit_id}
                    className="line-clamp-2 text-sm font-bold text-marine-900 hover:text-sarcelle-700"
                  >
                    {article.titre}
                  </Link>
                  <p className="mt-0.5 text-xs text-texte-doux">
                    {article.boutique ? article.boutique + " · " : ""}
                    {formatFCFA(article.prix)} l&apos;unité
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() =>
                    supprimerInvite(article.produit_id, article.variante_id)
                  }
                  disabled={occupe}
                  className="shrink-0 rounded-lg px-2 py-1 text-xs font-bold text-red-700 transition hover:bg-red-50 disabled:opacity-50"
                  aria-label={"Retirer " + article.titre + " du panier"}
                >
                  Retirer
                </button>
              </div>
              <div className="mt-auto flex items-center justify-between pt-2">
                <div className="flex items-center rounded-lg border border-bordure">
                  <button
                    type="button"
                    onClick={() => bouger(article, article.quantite - 1)}
                    disabled={occupe || article.quantite <= 1}
                    className="h-8 w-8 rounded-l-lg font-bold text-marine-700 transition hover:bg-marine-50 disabled:opacity-40"
                    aria-label="Diminuer la quantité"
                  >
                    −
                  </button>
                  <span className="w-8 text-center text-sm font-extrabold text-marine-900">
                    {article.quantite}
                  </span>
                  <button
                    type="button"
                    onClick={() => bouger(article, article.quantite + 1)}
                    disabled={occupe || article.quantite >= 99}
                    className="h-8 w-8 rounded-r-lg font-bold text-marine-700 transition hover:bg-marine-50 disabled:opacity-40"
                    aria-label="Augmenter la quantité"
                  >
                    +
                  </button>
                </div>
                <span className="text-sm font-extrabold text-marine-800">
                  {formatFCFA(article.prix * article.quantite)}
                </span>
              </div>
            </div>
          </li>
        ))}
      </ul>

      <div className="h-fit space-y-4 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5">
        <p className="text-xs font-extrabold uppercase tracking-widest text-sarcelle-600">
          Achat sans compte
        </p>
        <h2 className="text-lg font-extrabold text-marine-900">
          Commander avec ton numéro
        </h2>
        <div className="space-y-1.5 rounded-xl bg-marine-50 px-4 py-3 text-sm">
          <div className="flex justify-between">
            <span className="text-texte-doux">Articles</span>
            <span className="font-bold text-marine-900">{nbArticles}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-texte-doux">Total indicatif</span>
            <span className="font-extrabold text-marine-900">
              {formatFCFA(total)}
            </span>
          </div>
          <p className="pt-1 text-[11px] leading-snug text-texte-doux">
            Prix, stock et frais de livraison sont recalculés par le
            serveur à la validation.
          </p>
        </div>
        <Link
          href="/commande-invite"
          className="block w-full rounded-xl bg-marine-700 px-5 py-3 text-center text-sm font-extrabold text-white shadow-lg shadow-marine-900/20 transition hover:bg-marine-800"
        >
          Commander sans compte (code SMS)
        </Link>
        <Link
          href="/connexion"
          className="block w-full text-center text-xs font-bold text-texte-doux underline hover:text-marine-700"
        >
          Se connecter à mon compte
        </Link>
      </div>
    </div>
  );
}
