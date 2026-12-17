"use client";

// Lot 12 — chat acheteur ↔ vendeur avec TanStack Query (CDC §12 :
// « échanges internes »). ['messages', produit, avec] est de l'ÉTAT
// SERVEUR : polling 10 s — une conversation vivante où les deux côtés
// voient les mêmes messages. Le marquage « lu » (C-6) et la dérivation
// du destinataire (C-2) sont faits par le backend ; le front ne fait
// que présenter et invalider.

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  envoyerMessage,
  envoyerVocal,
  listerMessages,
  mesConversations,
  modifierMessage,
  supprimerMessage,
} from "@/lib/api";

/** Clés de cache du chat — exportées pour le widget et la page /messages. */
export const CLE_MESSAGES = (produitId: number, avecId?: number) =>
  ["messages", produitId, avecId ?? null] as const;
export const CLE_CONVERSATIONS = ["conversations"] as const;

/** Les messages d'une conversation, rafraîchis toutes les 10 s tant que
 * le widget est ouvert ; `avecId` n'est fourni que côté vendeur. */
export function useMessages(produitId: number, avecId?: number) {
  return useQuery({
    queryKey: CLE_MESSAGES(produitId, avecId),
    queryFn: () => listerMessages(produitId, avecId),
    enabled: Number.isFinite(produitId) && produitId > 0,
    refetchInterval: 10_000,
    retry: false,
  });
}

/** Le fil des conversations (page /messages) — rafraîchi toutes les 15 s
 * pour que les nouveaux messages et les badges restent vivants.
 * Lot 18 : `enabled` optionnel — l'en-tête ne sonde que pour un compte
 * connecté (badge de l'enveloppe) ; les visiteurs ne déclenchent rien. */
export function useConversations(options?: { enabled?: boolean }) {
  return useQuery({
    queryKey: CLE_CONVERSATIONS,
    queryFn: mesConversations,
    refetchInterval: 15_000,
    retry: false,
    enabled: options?.enabled ?? true,
  });
}

function invalidations(
  client: ReturnType<typeof useQueryClient>,
  produitId: number,
  avecId?: number,
) {
  void client.invalidateQueries({ queryKey: CLE_MESSAGES(produitId, avecId) });
  // Le polling utilise la même clé avec avecId=null côté acheteur et
  // avecId=X côté vendeur : on invalide les deux variantes par préfixe.
  void client.invalidateQueries({ queryKey: ["messages", produitId] });
  void client.invalidateQueries({ queryKey: CLE_CONVERSATIONS });
}

/** Envoie un message texte puis rafraîchit la conversation et le fil. */
export function useEnvoyerMessage(produitId: number, avecId?: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ content }: { content: string }) =>
      envoyerMessage(produitId, content),
    onSettled: () => invalidations(client, produitId, avecId),
  });
}

/** Envoie un message vocal (multipart) — validation profondeur côté backend. */
export function useEnvoyerVocal(produitId: number, avecId?: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ fichier, duree }: { fichier: File; duree: number }) =>
      envoyerVocal(produitId, fichier, duree),
    onSettled: () => invalidations(client, produitId, avecId),
  });
}

/** Corrige son propre message texte (C-5). */
export function useModifierMessage(produitId: number, avecId?: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, content }: { id: number; content: string }) =>
      modifierMessage(id, content),
    onSettled: () => invalidations(client, produitId, avecId),
  });
}

/** Supprime son propre message (texte ou vocal, C-5). */
export function useSupprimerMessage(produitId: number, avecId?: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id }: { id: number }) => supprimerMessage(id),
    onSettled: () => invalidations(client, produitId, avecId),
  });
}
