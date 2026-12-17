"use client";

// Lot 4b — fournisseurs globaux côté client.
// TanStack Query gère tout l'état serveur (profil, catalogue) : cache,
// invalidation, relances. Le QueryClient est créé dans un useState pour
// garantir UNE instance par navigateur et jamais de partage entre
// requêtes du serveur Next.js (recommandation officielle Next.js).

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState } from "react";

export default function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            // Une donnée reste "fraîche" 1 minute : les allers-retours
            // entre pages ne déclenchent pas de requête inutile.
            staleTime: 60_000,
            // Une seule relance réseau automatique, puis l'erreur est
            // affichée — pas de spinner infini quand le backend est éteint.
            retry: 1,
            // Le retour d'onglet ne revalide pas tout : le rafraîchissement
            // passe par l'invalidation explicite après mutation.
            refetchOnWindowFocus: false,
          },
        },
      }),
  );

  return (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
}
