// Service worker Hoolaare Shop (Niveau 2, item 5 — PWA installable).
//
// Stratégies volontairement prudentes pour un marché avec panier et
// séquestre : on ne met JAMAIS l'API en cache, seules les pages et les
// assets immuables sont servis hors ligne.
//   - navigations (documents) : réseau d'abord (garde-temps 4,5 s),
//     repli sur la copie en cache, sinon page /hors-ligne ;
//   - /_next/static/, /icons/, /images/ : cache d'abord (contenu
//     immuable ou décoratif) ;
//   - /api/ et tout le reste : réseau seul, transparent — panier,
//     JWT et données vivantes ne peuvent jamais être périmés.
//
// La version du cache : incrémenter CACHE (hoolaare-v2, …) à chaque
// changement de stratégie ; l'ancien cache est purgé à l'activation.

const CACHE = "hoolaare-v1";
const HORS_LIGNE = "/hors-ligne";
const PRECACHE = [HORS_LIGNE, "/icons/icon-192.png", "/icons/icon-512.png"];

self.addEventListener("install", (evenement) => {
  evenement.waitUntil(
    caches.open(CACHE).then((cache) => cache.addAll(PRECACHE)),
  );
  self.skipWaiting();
});

self.addEventListener("activate", (evenement) => {
  evenement.waitUntil(
    caches
      .keys()
      .then((cles) =>
        Promise.all(
          cles.filter((cle) => cle !== CACHE).map((cle) => caches.delete(cle)),
        ),
      )
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (evenement) => {
  const requete = evenement.request;
  if (requete.method !== "GET") return;

  const url = new URL(requete.url);
  // Les médias B2 et l'API ne sont pas same-origin : on ne les touche pas.
  if (url.origin !== self.location.origin) return;
  // API : réseau seul — aucune donnée métier en cache.
  if (url.pathname.startsWith("/api/")) return;

  // Navigations : réseau d'abord, repli cache puis page hors-ligne.
  if (requete.mode === "navigate") {
    evenement.respondWith(
      fetch(requete, { signal: AbortSignal.timeout(4500) })
        .then((reponse) => {
          if (reponse.ok) {
            const copie = reponse.clone();
            caches.open(CACHE).then((cache) => cache.put(requete, copie));
          }
          return reponse;
        })
        .catch(async () => {
          const cache = await caches.open(CACHE);
          return (
            (await cache.match(requete)) ||
            (await cache.match(HORS_LIGNE)) ||
            Response.error()
          );
        }),
    );
    return;
  }

  // Assets immuables et décoratifs : cache d'abord.
  const immuable =
    url.pathname.startsWith("/_next/static/") ||
    url.pathname.startsWith("/icons/") ||
    url.pathname.startsWith("/images/");
  if (immuable) {
    evenement.respondWith(
      caches.match(requete).then((enCache) => {
        if (enCache) return enCache;
        return fetch(requete).then((reponse) => {
          if (reponse.ok) {
            const copie = reponse.clone();
            caches.open(CACHE).then((cache) => cache.put(requete, copie));
          }
          return reponse;
        });
      }),
    );
  }
});
