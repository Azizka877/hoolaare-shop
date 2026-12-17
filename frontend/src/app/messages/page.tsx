"use client";

// Lot 12 — fil des conversations (CDC §12 : « échanges internes »).
// Le vendeur y voit les acheteurs qui ont écrit sur ses produits ;
// l'acheteur y voit les vendeurs qu'il a contactés. Un clic ouvre la
// fiche produit avec le chat déplié (?chat=1&avec=<id>) : une seule
// interface de conversation, partout — le widget de la fiche produit.
// Le compteur de non-lus vient du backend (C-6 : le marquage se fait au
// chargement de la conversation, jamais côté front).

import Link from "next/link";
import { useAuth } from "@/hooks/useAuth";
import { useConversations } from "@/hooks/useChat";
import type { Conversation } from "@/types";

const formatDateHeure = (iso: string) => {
  try {
    const d = new Date(iso);
    return (
      d.toLocaleDateString("fr-FR", { day: "numeric", month: "short" }) +
      " à " +
      d.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })
    );
  } catch {
    return "";
  }
};

function CarteConversation({ conversation }: { conversation: Conversation }) {
  const c = conversation;
  const extrait = c.dernier_vocal ? "Message vocal" : c.dernier_extrait || "—";

  return (
    <Link
      href={"/produit/" + c.produit_id + "?chat=1&avec=" + c.interlocuteur_id}
      className="group flex items-center gap-4 rounded-2xl border border-bordure bg-white p-4 shadow-sm transition hover:border-sarcelle-300 hover:shadow-md"
    >
      <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-marine-100 text-base font-extrabold text-marine-700">
        {c.interlocuteur_nom.charAt(0).toUpperCase()}
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <p className="truncate text-sm font-extrabold text-marine-900">
            {c.interlocuteur_nom}
          </p>
          {c.non_lus > 0 ? (
            <span className="flex h-5 min-w-5 items-center justify-center rounded-full bg-sarcelle-600 px-1.5 text-[10px] font-extrabold text-white">
              {c.non_lus > 99 ? "99+" : c.non_lus}
            </span>
          ) : null}
        </div>
        <p className="truncate text-xs font-semibold text-texte-doux">
          {c.produit_titre} · {c.boutique}
        </p>
        <p className="mt-0.5 truncate text-sm text-texte">
          {c.dernier_mien ? (
            <span className="font-semibold">Vous : </span>
          ) : null}
          {c.dernier_vocal ? (
            <span className="italic text-marine-500">{extrait}</span>
          ) : (
            extrait
          )}
        </p>
      </div>
      <div className="shrink-0 text-right">
        <p className="text-[11px] font-semibold text-texte-doux">
          {formatDateHeure(c.dernier_le)}
        </p>
        <span className="mt-1 inline-block text-[11px] font-bold text-sarcelle-700 opacity-0 transition group-hover:opacity-100">
          Ouvrir la discussion
        </span>
      </div>
    </Link>
  );
}

export default function PageMessages() {
  const { utilisateur, statut } = useAuth();
  const conversationsQ = useConversations();
  const conversations: Conversation[] = Array.isArray(conversationsQ.data)
    ? conversationsQ.data
    : [];

  return (
    <div className="mx-auto w-full max-w-3xl px-4 py-8 sm:px-6">
      <h1 className="text-2xl font-extrabold tracking-tight text-marine-900">
        Mes messages
      </h1>
      <p className="mt-1 text-sm text-texte-doux">
        Vos échanges avec les vendeurs — toujours autour d&apos;un produit,
        jamais de numéro de téléphone exposé.
      </p>

      {statut === "chargement" ? (
        <div className="mt-6 space-y-3" aria-hidden="true">
          <div className="h-20 animate-pulse rounded-2xl bg-marine-50" />
          <div className="h-20 animate-pulse rounded-2xl bg-marine-50" />
        </div>
      ) : statut !== "connecte" || !utilisateur ? (
        <div className="mt-8 rounded-2xl border border-bordure bg-white p-8 text-center shadow-sm">
          <h2 className="text-lg font-extrabold text-marine-900">
            Connectez-vous pour voir vos messages
          </h2>
          <p className="mt-1 text-sm text-texte-doux">
            Les discussions acheteur-vendeur sont réservées aux comptes.
          </p>
          <Link
            href="/connexion"
            className="mt-5 inline-block rounded-xl bg-sarcelle-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
          >
            Se connecter
          </Link>
        </div>
      ) : conversationsQ.isError ? (
        <p className="mt-8 rounded-2xl border border-red-200 bg-red-50 p-5 text-sm text-red-700">
          Impossible de charger vos conversations. Reviens dans un instant.
        </p>
      ) : conversations.length === 0 ? (
        <div className="mt-8 rounded-2xl border border-bordure bg-white p-8 text-center shadow-sm">
          <h2 className="text-lg font-extrabold text-marine-900">
            Aucune conversation pour le moment
          </h2>
          <p className="mt-1 text-sm text-texte-doux">
            Pose ta question depuis une fiche produit : le bouton de chat en bas
            à droite ouvre la discussion avec le vendeur.
          </p>
          <Link
            href="/"
            className="mt-5 inline-block rounded-xl bg-marine-700 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-marine-900/20 transition hover:bg-marine-800"
          >
            Parcourir le catalogue
          </Link>
        </div>
      ) : (
        <div className="mt-6 space-y-3">
          {conversations.map((c) => (
            <CarteConversation
              key={c.produit_id + "-" + c.interlocuteur_id}
              conversation={c}
            />
          ))}
        </div>
      )}
    </div>
  );
}
