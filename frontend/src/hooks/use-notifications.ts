"use client";

// Lot 13 — notifications du compte (cloche de l'en-tête, CDC §12 :
// « Notification / Message »). ['notifications'] est de l'ÉTAT SERVEUR :
// polling 60 s — le badge reste vivant sans marteler l'API. Le
// marquage « lu » et « tout marquer lu » invalident la même clé.
// Adapté de Wuro Am (mêmes hooks, client HTTP Hoolaare).

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  listerNotifications,
  marquerNotificationLue,
  toutMarquerLu,
} from "@/lib/api";

/** Clé de cache unique des notifications — cloche et mutations. */
export const CLE_NOTIFICATIONS = ["notifications"] as const;

/** Les 50 dernières notifications du compte, rafraîchies chaque minute. */
export function useNotifications(options?: { enabled?: boolean }) {
  return useQuery({
    queryKey: CLE_NOTIFICATIONS,
    queryFn: listerNotifications,
    refetchInterval: 60_000,
    retry: false,
    ...options,
  });
}

/** Marque une notification lue (au clic dans la cloche). */
export function useMarquerLue() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => marquerNotificationLue(id),
    onSuccess: () =>
      void client.invalidateQueries({ queryKey: CLE_NOTIFICATIONS }),
  });
}

/** « Tout marquer lu » — bouton du haut de la cloche. */
export function useToutMarquerLu() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => toutMarquerLu(),
    onSuccess: () =>
      void client.invalidateQueries({ queryKey: CLE_NOTIFICATIONS }),
  });
}
