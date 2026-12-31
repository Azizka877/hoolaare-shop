// Layout SERVEUR de la fiche produit (feuille de route Niveau 2 — SEO).
// La page reste un composant client (panier, chat) ; ce layout lui
// ajoute ce que Google attend DANS le HTML initial :
//   - title / description / canonical / Open Graph (partage WhatsApp) ;
//   - JSON-LD schema.org/Product (prix, stock, note) pour Google
//     Shopping — lu directement par les crawlers, sans exécuter le JS.
//
// cacheComponents : toute la donnée (fetch + calcul du prix promo,
// qui dépend de l'heure) vit dans UNE fonction « use cache » — le
// résultat est figé dans le shell statique et se rafraîchit avec lui.
// Dégradation propre : backend injoignable → null → métadonnées
// minimales, la page reste identique.

import type { Metadata } from "next";
import { Suspense, type ReactNode } from "react";
import { API_BASE, ORIGINE, URL_SITE } from "@/config";
import type { MediaProduit } from "@/types";

interface ProduitSeo {
  id: number;
  title: string;
  description?: string;
  price: string;
  prix_promo?: string | null;
  fin_promo?: string | null;
  stock: number;
  is_available: boolean;
  boutique: string;
  created_at: string;
  note_moyenne?: number | null;
  nb_avis?: number;
  medias?: MediaProduit[];
}

interface ChargeSeo {
  produit: ProduitSeo;
  /** Prix affiché : promo si active au moment du remplissage du cache. */
  prix: string;
  jsonLd: string;
  image: string | null;
}

interface Parametres {
  params: Promise<{ id: string }>;
}

function urlImage(chemin: string | null): string | null {
  if (!chemin) return null;
  if (chemin.startsWith("http")) return chemin;
  return ORIGINE + "/" + chemin.replace(/^\//, "");
}

/** Charge la fiche et prépare tout le SEO — caché au niveau fonction
 * (cacheComponents) : le fetch ET les calculs temporels sont figés
 * ensemble dans le shell, jamais de donnée non cachée au prérendu. */
async function chargerSeo(id: string): Promise<ChargeSeo | null> {
  "use cache";
  try {
    const reponse = await fetch(`${API_BASE}/catalog/products/${id}/`);
    if (!reponse.ok) return null;
    const produit = (await reponse.json()) as ProduitSeo;

    const promoActive =
      produit.prix_promo &&
      (!produit.fin_promo || new Date(produit.fin_promo) > new Date());
    const prix = promoActive ? produit.prix_promo! : produit.price;
    const image = urlImage(produit.medias?.[0]?.file ?? null);
    const disponible = produit.is_available && produit.stock > 0;

    const jsonLd: Record<string, unknown> = {
      "@context": "https://schema.org",
      "@type": "Product",
      name: produit.title,
      description: (produit.description || produit.title).slice(0, 300),
      image: image ? [image] : undefined,
      offers: {
        "@type": "Offer",
        url: `${URL_SITE}/produit/${produit.id}`,
        priceCurrency: "XOF",
        price: String(Number(prix)),
        availability: disponible
          ? "https://schema.org/InStock"
          : "https://schema.org/OutOfStock",
        itemCondition: "https://schema.org/NewCondition",
      },
    };
    if (produit.note_moyenne && (produit.nb_avis ?? 0) > 0) {
      jsonLd.aggregateRating = {
        "@type": "AggregateRating",
        ratingValue: String(produit.note_moyenne),
        reviewCount: String(produit.nb_avis),
      };
    }
    // Sécurité : « < » est ré-échappé en \u003c — une description qui
    // contiendrait « </script> » (données antérieures à la sanitisation
    // SEC-002) ne peut pas fermer la balise et injecter du HTML.
    return {
      produit,
      prix,
      jsonLd: JSON.stringify(jsonLd).replace(/</g, "\\u003c"),
      image,
    };
  } catch {
    return null;
  }
}

export async function generateMetadata({
  params,
}: Parametres): Promise<Metadata> {
  const { id } = await params;
  const charge = await chargerSeo(id);
  if (charge === null) return {};
  const { produit, prix, image } = charge;
  const description = (produit.description || "").slice(0, 155);
  return {
    title: produit.title,
    description:
      description ||
      `${produit.title} — ${prix} FCFA chez ${produit.boutique}, paiement protégé.`,
    alternates: { canonical: `${URL_SITE}/produit/${produit.id}` },
    openGraph: {
      type: "website",
      siteName: "Hoolaare Shop",
      title: `${produit.title} — ${prix} FCFA`,
      description:
        description ||
        `Vendu par ${produit.boutique} — paiement protégé, livraison suivie.`,
      url: `${URL_SITE}/produit/${produit.id}`,
      images: image ? [{ url: image }] : undefined,
    },
    twitter: {
      card: "summary_large_image",
      title: produit.title,
      description: description || undefined,
      images: image ? [image] : undefined,
    },
  };
}

/** Le JSON-LD, en streaming : le shell statique part immédiatement, la
 * balise schema.org suit dès que la fiche est chargée — les crawlers
 * la voient dans le HTML final servi. */
async function JsonLdProduit({ params }: Parametres) {
  const { id } = await params;
  const charge = await chargerSeo(id);
  if (charge === null) return null;
  return (
    <script
      type="application/ld+json"
      // JSON-LD construit serveur par JSON.stringify sur des clés
      // contrôlées — aucune donnée brute n'est injectée.
      dangerouslySetInnerHTML={{ __html: charge.jsonLd }}
    />
  );
}

export default function LayoutProduit({
  children,
  params,
}: {
  children: ReactNode;
} & Parametres) {
  return (
    <>
      <Suspense fallback={null}>
        <JsonLdProduit params={params} />
      </Suspense>
      {children}
    </>
  );
}
