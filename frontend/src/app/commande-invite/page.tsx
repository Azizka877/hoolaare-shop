"use client";

// Feuille de route 3.3 — achat sans compte avec OTP SMS (CDC).
// Parcours en deux étapes : (1) numéro + détail de livraison → code
// envoyé par SMS ; (2) code saisi → commande créée + session JWT.
// Le panier d'invité vit dans localStorage (lib/panierInvite) : le
// backend revalide prix, stock et zone au moment T (RG-01) — le total
// affiché ici n'est qu'INDICATIF. Après la commande, l'utilisateur
// arrive connecté sur la page de paiement : escrow, livraison OTP,
// gamification — tout le socle fonctionne pour lui.

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BanniereErreur, Champ } from "@/components/auth/Champ";
import { CLE_PROFIL, useProfil } from "@/hooks/useAuth";
import { CLE_COMMANDES } from "@/hooks/usePanier";
import { listerZones, stockerTokens, urlMedia, demanderCodeAchat, finaliserAchatInvite } from "@/lib/api";
import {
  ArticleInvite,
  changerQuantiteInvite,
  supprimerInvite,
  totalIndicatifInvite,
  usePanierInvite,
  viderPanierInvite,
} from "@/lib/panierInvite";
import { formatFCFA } from "@/lib/format";
import { messageErreur } from "@/hooks/usePanier";

export default function PageCommandeInvite() {
  const router = useRouter();
  const clientQ = useQueryClient();
  const profilQ = useProfil();
  const articles = usePanierInvite();

  const [etape, setEtape] = useState<"saisie" | "code">("saisie");
  const [telephone, setTelephone] = useState("");
  const [code, setCode] = useState("");
  const [adresse, setAdresse] = useState("");
  const [note, setNote] = useState("");
  const [zoneId, setZoneId] = useState<number | null>(null);
  const [pointRetraitId, setPointRetraitId] = useState<number | null>(null);
  const [erreur, setErreur] = useState("");
  const [codeDev, setCodeDev] = useState<string | null>(null);
  const [telephoneVerifie, setTelephoneVerifie] = useState("");

  // Un visiteur déjà connecté n'a pas besoin de ce flux : son panier
  // serveur existe déjà (et le panier d'invité ne se transfère pas
  // automatiquement — il reste en local tant qu'il n'a pas commandé).
  useEffect(() => {
    if (profilQ.data !== null) router.replace("/panier");
  }, [profilQ.data, router]);

  const zonesQ = useQuery({
    queryKey: ["zones-livraison"],
    queryFn: listerZones,
    staleTime: 5 * 60_000,
    retry: false,
  });
  const zones = zonesQ.data ?? [];
  const zoneChoisie = zones.find((z) => z.id === zoneId) ?? null;
  const pointChoisi =
    zoneChoisie?.points_retrait.find((p) => p.id === pointRetraitId) ?? null;
  const fraisIndicatifs = pointChoisi
    ? Number(zoneChoisie?.cout ?? 0)
    : zoneChoisie
      ? Number(zoneChoisie.cout)
      : 0;

  const codeQ = useMutation({
    mutationFn: demanderCodeAchat,
    onSuccess: (reponse) => {
      setCodeDev(reponse.code_dev ?? null);
      setTelephoneVerifie(reponse.telephone);
      setErreur("");
      setEtape("code");
    },
    onError: (err) => setErreur(messageErreur(err)),
  });

  const finalisationQ = useMutation({
    mutationFn: finaliserAchatInvite,
    onSuccess: (reponse) => {
      // Session JWT : le front la range comme une connexion normale.
      stockerTokens(reponse.access, reponse.refresh);
      clientQ.setQueryData(CLE_PROFIL, reponse.utilisateur);
      viderPanierInvite();
      void clientQ.invalidateQueries({ queryKey: CLE_COMMANDES });
      router.push("/paiement/" + encodeURIComponent(reponse.commande.reference));
    },
    onError: (err) => setErreur(messageErreur(err)),
  });

  const nbArticles = articles.reduce((n, a) => n + a.quantite, 0);
  const totalIndicatif = totalIndicatifInvite(articles);

  function articlesCommande() {
    return articles.map((a) => ({
      produit_id: a.produit_id,
      variante_id: a.variante_id ?? null,
      quantite: a.quantite,
    }));
  }

  function demanderCode(e: React.FormEvent) {
    e.preventDefault();
    if (nbArticles === 0) {
      setErreur("Ta commande est vide — ajoute au moins un article.");
      return;
    }
    if (telephone.trim().length < 6) {
      setErreur("Indique un numéro de téléphone valide.");
      return;
    }
    if (!pointChoisi && adresse.trim().length < 5) {
      setErreur("Indique une adresse de livraison complète.");
      return;
    }
    setErreur("");
    codeQ.mutate({
      telephone: telephone.trim(),
      articles: articlesCommande(),
    });
  }

  function finaliser(e: React.FormEvent) {
    e.preventDefault();
    if (code.trim().length !== 6) {
      setErreur("Le code comporte 6 chiffres.");
      return;
    }
    setErreur("");
    finalisationQ.mutate({
      telephone: telephoneVerifie,
      code: code.trim(),
      articles: articlesCommande(),
      adresse: pointChoisi ? pointChoisi.adresse : adresse.trim(),
      telephone_contact: telephoneVerifie,
      note: note.trim(),
      zone_id: zoneId,
      point_retrait_id: pointRetraitId,
    });
  }

  if (profilQ.isPending) {
    return (
      <div className="mx-auto w-full max-w-5xl px-4 py-10" aria-hidden="true">
        <div className="h-64 animate-pulse rounded-3xl bg-marine-50" />
      </div>
    );
  }

  return (
    <div className="mx-auto w-full max-w-5xl px-4 py-8 sm:px-6">
      <p className="text-xs font-extrabold uppercase tracking-widest text-sarcelle-600">
        Achat sans compte
      </p>
      <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-marine-900 sm:text-3xl">
        Commande en 2 étapes — ton numéro suffit
      </h1>
      <p className="mt-2 max-w-2xl text-sm leading-relaxed text-texte-doux">
        Pas besoin de mot de passe : tu donnes ton numéro, tu reçois un
        code par SMS et ta commande est créée. Un compte est créé
        automatiquement pour suivre ton colis — tu pourras y définir un
        mot de passe après l&apos;achat.
      </p>

      {erreur ? (
        <div className="mt-6">
          <BanniereErreur message={erreur} />
        </div>
      ) : null}

      {articles.length === 0 ? (
        <div className="mt-8 rounded-3xl border border-bordure bg-white p-10 text-center shadow-xl shadow-marine-900/5">
          <h2 className="text-lg font-extrabold text-marine-900">
            Ta commande est vide
          </h2>
          <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-texte-doux">
            Parcours le catalogue et ajoute ce qui te plaît — ici, tu
            commandes avec un simple numéro de téléphone, sans créer de
            compte.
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
          {/* Articles du panier d'invité */}
          <ul className="space-y-4">
            {articles.map((article) => (
              <ArticleInviteLigne key={article.produit_id + ":" + (article.variante_id ?? 0)} article={article} />
            ))}
            <li className="rounded-2xl border border-dashed border-bordure bg-marine-50/60 px-4 py-3 text-xs leading-relaxed text-texte-doux">
              Total indicatif :{" "}
              <span className="font-extrabold text-marine-900">
                {formatFCFA(totalIndicatif + fraisIndicatifs)}
              </span>{" "}
              — le prix exact est recalculé par le serveur au moment de la
              validation (promotions et stock vérifiés).
            </li>
          </ul>

          {etape === "saisie" ? (
            <form
              onSubmit={demanderCode}
              className="h-fit space-y-4 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5"
            >
              <p className="text-xs font-extrabold uppercase tracking-widest text-sarcelle-600">
                Étape 1 sur 2 — ton numéro
              </p>
              <h2 className="text-lg font-extrabold text-marine-900">
                Où te livrer ?
              </h2>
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
                      <option value="">À convenir avec le vendeur</option>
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
                    : "Quartier, rue, repère — ex : Médina, rue 25 x 10, Dakar"
                }
                value={adresse}
                onChange={(e) => setAdresse(e.target.value)}
                autoComplete="street-address"
              />
              <Champ
                label="Ton numéro de téléphone"
                placeholder="+221 77 123 45 67"
                value={telephone}
                onChange={(e) => setTelephone(e.target.value)}
                autoComplete="tel"
                type="tel"
              />
              <Champ
                label="Une note pour le vendeur (facultatif)"
                placeholder="Couleur, taille, repère…"
                value={note}
                onChange={(e) => setNote(e.target.value)}
              />
              <button
                type="submit"
                disabled={codeQ.isPending}
                className="w-full rounded-xl bg-marine-700 px-5 py-3 text-sm font-extrabold text-white shadow-lg shadow-marine-900/20 transition hover:bg-marine-800 disabled:opacity-60"
              >
                {codeQ.isPending
                  ? "Envoi du code…"
                  : "Recevoir mon code par SMS"}
              </button>
              <p className="text-[11px] leading-snug text-texte-doux">
                Un compte est créé automatiquement avec ce numéro — ton
                téléphone est vérifié par le code SMS, jamais de mot de
                passe à retenir pour commander.
              </p>
            </form>
          ) : (
            <form
              onSubmit={finaliser}
              className="h-fit space-y-4 rounded-3xl border border-bordure bg-white p-6 shadow-xl shadow-marine-900/5"
            >
              <p className="text-xs font-extrabold uppercase tracking-widest text-sarcelle-600">
                Étape 2 sur 2 — le code
              </p>
              <h2 className="text-lg font-extrabold text-marine-900">
                Code reçu par SMS
              </h2>
              <p className="text-sm leading-relaxed text-texte-doux">
                Un code à 6 chiffres a été envoyé au{" "}
                <span className="font-extrabold text-marine-900">
                  {telephoneVerifie}
                </span>{" "}
                — il est valable 10 minutes.
              </p>
              {codeDev ? (
                <p className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs font-bold text-amber-800">
                  Mode développement — code : {codeDev}
                </p>
              ) : null}
              <Champ
                label="Code de vérification"
                placeholder="000000"
                value={code}
                onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                autoComplete="one-time-code"
                inputMode="numeric"
              />
              <button
                type="submit"
                disabled={finalisationQ.isPending}
                className="w-full rounded-xl bg-sarcelle-600 px-5 py-3 text-sm font-extrabold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700 disabled:opacity-60"
              >
                {finalisationQ.isPending
                  ? "Création de ta commande…"
                  : "Vérifier et finaliser ma commande"}
              </button>
              <button
                type="button"
                onClick={() => {
                  setEtape("saisie");
                  setCode("");
                }}
                className="w-full text-center text-xs font-bold text-texte-doux underline hover:text-marine-700"
              >
                J&apos;ai changé d&apos;avis — modifier mon numéro
              </button>
              <p className="text-[11px] leading-snug text-texte-doux">
                Paiement protégé : les fonds restent bloqués jusqu&apos;à la
                livraison confirmée par code OTP.
              </p>
            </form>
          )}
        </div>
      )}
    </div>
  );
}

/** Une ligne du panier d'invité (quantité modifiable, suppression). */
function ArticleInviteLigne({ article }: { article: ArticleInvite }) {
  const [occupe, setOccupe] = useState(false);
  function bouger(nouvelle: number) {
    setOccupe(true);
    changerQuantiteInvite(article.produit_id, article.variante_id, nouvelle);
    setOccupe(false);
  }
  return (
    <li className="flex gap-4 rounded-2xl border border-bordure bg-white p-4 shadow-sm">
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
            </Link>
            <p className="mt-0.5 text-xs text-texte-doux">
              {article.boutique ? article.boutique + " · " : ""}
              {formatFCFA(article.prix)} l&apos;unité
            </p>
          </div>
          <button
            type="button"
            onClick={() => supprimerInvite(article.produit_id, article.variante_id)}
            disabled={occupe}
            className="shrink-0 rounded-lg px-2 py-1 text-xs font-bold text-red-700 transition hover:bg-red-50 disabled:opacity-50"
            aria-label={"Retirer " + article.titre + " de la commande"}
          >
            Retirer
          </button>
        </div>
        <div className="mt-auto flex items-center justify-between pt-2">
          <div className="flex items-center rounded-lg border border-bordure">
            <button
              type="button"
              onClick={() => bouger(article.quantite - 1)}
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
              onClick={() => bouger(article.quantite + 1)}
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
  );
}
