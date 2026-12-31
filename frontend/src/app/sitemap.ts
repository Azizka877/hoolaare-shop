// sitemap.xml (feuille de route Niveau 2 — SEO).
// Les fiches PUBLÉES et les boutiques vérifiées deviennent indexables ;
// le sitemap se régénère toutes les heures (ISR) — Google Shopping lit
// le JSON-LD des fiches pour la partie prix/stock/note.

import type { MetadataRoute } from "next";
import { API_BASE, URL_SITE } from "@/config";


const PAGES_STATIQUES: MetadataRoute.Sitemap = [
  { url: URL_SITE, changeFrequency: "daily", priority: 1 },
  {
    url: URL_SITE + "/boutiques",
    changeFrequency: "weekly",
    priority: 0.7,
  },
  {
    url: URL_SITE + "/comment-ca-marche",
    changeFrequency: "monthly",
    priority: 0.5,
  },
];

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const entrees = [...PAGES_STATIQUES];
  try {
    const [catalogue, annuaire] = await Promise.all([
      fetch(`${API_BASE}/catalog/products/?page_size=100`, {
        next: { revalidate: 3600 },
      }),
      fetch(`${API_BASE}/stores/annuaire/`, {
        next: { revalidate: 3600 },
      }),
    ]);
    if (catalogue.ok) {
      const data = await catalogue.json();
      for (const p of data.results ?? []) {
        entrees.push({
          url: `${URL_SITE}/produit/${p.id}`,
          lastModified: new Date(p.created_at),
          changeFrequency: "daily",
          priority: 0.8,
        });
      }
    }
    if (annuaire.ok) {
      const data = await annuaire.json();
      const boutiques = Array.isArray(data) ? data : data.results ?? [];
      for (const b of boutiques) {
        if (!b.slug) continue;
        entrees.push({
          url: `${URL_SITE}/boutiques/${b.slug}`,
          changeFrequency: "weekly",
          priority: 0.6,
        });
      }
    }
  } catch {
    // Backend éteint au build : le sitemap statique part quand même.
  }
  return entrees;
}
