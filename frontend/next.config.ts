import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  /* config options here */
  cacheComponents: true,
  partialPrefetching: true,
  // [lot20b] Les médias sont servis par le backend (ORIGINE dans
  // frontend/src/config, ex. http://localhost:8000/media/...).
  // L'optimizer next/image ne sert que les hôtes déclarés dans
  // images.remotePatterns : non configuré, chaque <Image> pointant
  // vers le backend cassait au rendu (400 « url parameter is not
  // allowed », image invisible — ni build ni lint ne le détectent).
  // On désactive l'optimisation : <Image> devient un <img> direct qui
  // charge depuis le backend dans tout environnement (local, LAN,
  // hébergé), sans configuration par déploiement ; lazy-loading OK.
  images: {
    unoptimized: true,
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
