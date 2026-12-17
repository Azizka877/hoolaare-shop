"use client";

// Lot 12 — widget de chat acheteur ↔ vendeur (inspiré du chat Wuro Am,
// réécrit pour Hoolaare : pas de framer-motion ni de libellé d'icône
// externe — SVG inline et transitions CSS uniquement, tokens marine).
// Règles servis par le backend (C-1..C-6) : le destinataire est dérivé
// serveur (le front n'envoie JAMAIS de receiver), les vocaux sont
// validés au binaire près, seuls les participants lisent la discussion.
// Invité : le bouton mène à /connexion (pas de modal dans ce projet).

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/hooks/useAuth";
import {
  useEnvoyerMessage,
  useEnvoyerVocal,
  useMessages,
  useModifierMessage,
  useSupprimerMessage,
} from "@/hooks/useChat";
import { ErreurApi } from "@/lib/api";
import type { MessageChat } from "@/types";
import BulleVocal from "./BulleVocal";

interface ChatWidgetProps {
  produitId: number;
  titreProduit: string;
  nomBoutique: string;
  /** Côté vendeur (page /messages) : l'acheteur avec qui discuter. */
  avecId?: number;
  avecNom?: string;
  defaultOpen?: boolean;
}

const DUREE_MAX_S = 120; // le serveur accepte jusqu'à 300 s ; le front coupe à 2 min

function Icone({
  d,
  className = "h-5 w-5",
}: {
  d: string;
  className?: string;
}) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <path d={d} />
    </svg>
  );
}

const D_MESSAGE =
  "M2.25 12.76c0 1.6 1.123 2.994 2.707 3.227 1.087.16 2.185.283 3.293.369V21l4.076-4.076a1.526 1.526 0 011.037-.443 48.282 48.282 0 005.68-.494c1.584-.233 2.707-1.626 2.707-3.228V6.741c0-1.602-1.123-2.995-2.707-3.228A48.394 48.394 0 0012 3c-2.392 0-4.744.175-7.043.513C3.373 3.746 2.25 5.14 2.25 6.741v6.018z";
const D_ENVOYER =
  "M6 12L3.269 3.126A59.768 59.768 0 0121.485 12 59.77 59.77 0 013.27 20.876L5.999 12zm0 0h7.5";
const D_MIC =
  "M12 18.75a6 6 0 006-6v-1.5m-6 7.5a6 6 0 01-6-6v-1.5m6 7.5v3.75m-3.75 0h7.5M12 15.75a3 3 0 01-3-3V4.5a3 3 0 116 0v8.25a3 3 0 01-3 3z";
const D_CRAYON =
  "M16.862 4.487l1.687-1.688a1.875 1.875 0 112.652 2.652L10.582 16.07a4.5 4.5 0 01-1.897 1.13L6 18l.8-2.685a4.5 4.5 0 011.13-1.897l8.932-8.931zm0 0L19.5 7.125M18 14v4.75A2.25 2.25 0 0115.75 21H5.25A2.25 2.25 0 013 18.75V8.25A2.25 2.25 0 015.25 6H10";
const D_POUBELLE =
  "M14.74 9l-.346 9m-4.788 0L9.26 9m9.968-3.21c.342.052.682.107 1.022.166m-1.022-.165L18.16 19.673a2.25 2.25 0 01-2.244 2.077H8.084a2.25 2.25 0 01-2.244-2.077L4.772 5.79m14.456 0a48.108 48.108 0 00-3.478-.397m-12 .562c.34-.059.68-.114 1.022-.165m0 0a48.11 48.11 0 013.478-.397m7.5 0v-.916c0-1.18-.91-2.164-2.09-2.201a51.964 51.964 0 00-3.32 0c-1.18.037-2.09 1.022-2.09 2.201v.916m7.5 0a48.667 48.667 0 00-7.5 0";
const D_COCHE = "M4.5 12.75l6 6 9-13.5";
const D_CROIX = "M6 18L18 6M6 6l12 12";

function Spinner({ className = "h-4 w-4" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      className={"animate-spin " + className}
      aria-hidden="true"
    >
      <circle
        cx="12"
        cy="12"
        r="9"
        stroke="currentColor"
        strokeWidth="3"
        strokeDasharray="42 15"
        strokeLinecap="round"
      />
    </svg>
  );
}

const formatTemps = (s: number) =>
  Math.floor(s / 60) + ":" + String(Math.floor(s % 60)).padStart(2, "0");

const formatHeure = (iso: string) => {
  try {
    return new Date(iso).toLocaleTimeString("fr-FR", {
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return "";
  }
};

export default function ChatWidget({
  produitId,
  titreProduit,
  nomBoutique,
  avecId,
  avecNom,
  defaultOpen = false,
}: ChatWidgetProps) {
  const router = useRouter();
  const { utilisateur, statut } = useAuth();

  const [isOpen, setIsOpen] = useState(defaultOpen);
  const [monte, setMonte] = useState(false); // entrée douce sans framer-motion
  const [input, setInput] = useState("");
  const [editantId, setEditantId] = useState<number | null>(null);
  const [enSuppressionId, setEnSuppressionId] = useState<number | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  const [enregistrement, setEnregistrement] = useState(false);
  const [secondes, setSecondes] = useState(0);
  const [erreurMicro, setErreurMicro] = useState("");
  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);
  const secondesRef = useRef(0);

  const messagesQ = useMessages(produitId, avecId);
  const envoyerTexte = useEnvoyerMessage(produitId, avecId);
  const envoyerVocalM = useEnvoyerVocal(produitId, avecId);
  const modifier = useModifierMessage(produitId, avecId);
  const supprimer = useSupprimerMessage(produitId, avecId);

  const messagesList: MessageChat[] = Array.isArray(messagesQ.data)
    ? messagesQ.data
    : [];
  // Nom de l'interlocuteur : prop si fournie (vendeur), sinon déduit des
  // messages (acheteuse qui répond), sinon la boutique.
  const nomInterlocuteur =
    avecNom ||
    messagesList.find((m) => m.sender !== utilisateur?.id)?.sender_nom ||
    nomBoutique;

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messagesList.length, isOpen]);

  useEffect(() => {
    const el = inputRef.current;
    if (!el) return;
    el.style.height = "auto";
    const hauteur = el.scrollHeight + (el.offsetHeight - el.clientHeight);
    el.style.height = Math.min(hauteur, 120) + "px";
    el.style.overflowY = hauteur > 120 ? "auto" : "hidden";
  }, [input]);

  useEffect(() => {
    return () => {
      recorderRef.current?.stop();
      if (timerRef.current) clearInterval(timerRef.current);
      streamRef.current?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  // Ouverture ET fermeture via requestAnimationFrame : une seule
  // branche, aucun setState synchrone dans l'effet (eslint v6).
  useEffect(() => {
    const id = requestAnimationFrame(() => setMonte(isOpen));
    return () => cancelAnimationFrame(id);
  }, [isOpen]);

  const annulerEdition = () => {
    setEditantId(null);
    setInput("");
  };

  const toutFermer = () => {
    annulerEdition();
    setEnSuppressionId(null);
    setIsOpen(false);
  };

  const commencerEdition = (msg: MessageChat) => {
    setEditantId(msg.id);
    setInput(msg.content);
    inputRef.current?.focus();
  };

  const envoyer = () => {
    const texte = input.trim();
    if (!texte || envoyerTexte.isPending || modifier.isPending) return;
    if (editantId != null) {
      modifier.mutate(
        { id: editantId, content: texte },
        { onSuccess: () => annulerEdition() },
      );
    } else {
      envoyerTexte.mutate({ content: texte });
      setInput("");
    }
  };

  // --- Vocal (MediaRecorder) — same flow as Wuro Am, no dependencies ------

  const nettoyerMicro = () => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    recorderRef.current = null;
    setEnregistrement(false);
    setSecondes(0);
    secondesRef.current = 0;
  };

  const arreterEnregistrement = () => {
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop(); // onstop fera l'envoi ET le nettoyage
    } else {
      nettoyerMicro();
    }
  };

  const annulerEnregistrement = () => {
    if (recorderRef.current) recorderRef.current.onstop = null;
    recorderRef.current?.stop();
    nettoyerMicro();
  };

  const envoyerVocalFichier = (blob: Blob, duree: number) => {
    const extension = blob.type.includes("mp4")
      ? "m4a"
      : blob.type.includes("ogg")
        ? "ogg"
        : "webm";
    const fichier = new File([blob], "vocal-" + Date.now() + "." + extension, {
      type: blob.type,
    });
    envoyerVocalM.mutate({ fichier: fichier, duree: duree });
  };

  const demarrerEnregistrement = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
        ? "audio/webm;codecs=opus"
        : MediaRecorder.isTypeSupported("audio/mp4")
          ? "audio/mp4"
          : MediaRecorder.isTypeSupported("audio/ogg;codecs=opus")
            ? "audio/ogg;codecs=opus"
            : "";
      const rec = new MediaRecorder(
        stream,
        mimeType ? { mimeType } : undefined,
      );
      chunksRef.current = [];
      rec.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      rec.onstop = () => {
        const blob = new Blob(chunksRef.current, {
          type: rec.mimeType || "audio/webm",
        });
        const duree = secondesRef.current; // capturée avant tout nettoyage
        nettoyerMicro();
        if (blob.size === 0 || duree < 1) {
          setErreurMicro("Vocal trop court, réessaie.");
          setTimeout(() => setErreurMicro(""), 3000);
          return;
        }
        envoyerVocalFichier(blob, duree);
      };
      rec.start();
      recorderRef.current = rec;
      setEnregistrement(true);
      setErreurMicro("");
      timerRef.current = window.setInterval(() => {
        secondesRef.current += 1;
        setSecondes(secondesRef.current);
        if (secondesRef.current >= DUREE_MAX_S) arreterEnregistrement();
      }, 1000);
    } catch {
      setErreurMicro(
        "Micro inaccessible. Autorise le microphone dans ton navigateur.",
      );
      setTimeout(() => setErreurMicro(""), 4000);
    }
  };

  // --- Rendus ---------------------------------------------------------------

  if (statut === "chargement") return null;

  if (statut !== "connecte" || !utilisateur) {
    return (
      <button
        type="button"
        onClick={() => router.push("/connexion")}
        aria-label="Se connecter pour discuter du produit"
        className="fixed bottom-6 right-6 z-50 flex h-14 w-14 items-center justify-center rounded-full bg-marine-700 text-white shadow-lg shadow-marine-900/30 transition hover:scale-105 hover:bg-marine-800"
      >
        <Icone d={D_MESSAGE} className="h-6 w-6" />
      </button>
    );
  }

  const erreurVendeur =
    messagesQ.error instanceof ErreurApi &&
    messagesQ.error.statut === 400 &&
    messagesQ.error.message.includes("Indiquez l'acheteur");

  return (
    <>
      {/* Bouton flottant */}
      <button
        type="button"
        onClick={() => setIsOpen((o) => !o)}
        aria-label={isOpen ? "Fermer la discussion" : "Discuter du produit"}
        className="fixed bottom-6 right-6 z-50 flex h-14 w-14 items-center justify-center rounded-full bg-marine-700 text-white shadow-lg shadow-marine-900/30 transition hover:scale-105 hover:bg-marine-800"
      >
        <Icone d={isOpen ? D_CROIX : D_MESSAGE} className="h-6 w-6" />
      </button>

      {/* Fenêtre de chat */}
      {isOpen ? (
        <div
          role="dialog"
          aria-label={"Discussion à propos de " + titreProduit}
          className={
            "fixed bottom-24 right-6 z-50 flex max-h-[min(560px,calc(100vh-120px))] w-[380px] max-w-[calc(100vw-48px)] flex-col overflow-hidden rounded-2xl border border-bordure bg-white shadow-2xl transition-all duration-150 " +
            (monte ? "translate-y-0 opacity-100" : "translate-y-3 opacity-0")
          }
          style={{ height: "500px" }}
        >
          {/* En-tête */}
          <div className="flex items-center gap-3 bg-marine-700 px-5 py-4 text-white">
            <div className="flex h-10 w-10 items-center justify-center rounded-full bg-white/20">
              <Icone d={D_MESSAGE} className="h-5 w-5" />
            </div>
            <div className="min-w-0">
              <div className="truncate text-sm font-bold">
                {avecNom ? "Conversation" : "Discuter du produit"}
              </div>
              <div className="truncate text-xs text-white/70">
                {nomInterlocuteur}
              </div>
              <div className="truncate text-[11px] text-sarcelle-300">
                {titreProduit}
              </div>
            </div>
          </div>

          {/* Messages */}
          <div ref={scrollRef} className="flex-1 space-y-3 overflow-y-auto p-4">
            {messagesQ.isPending ? (
              <div className="flex justify-center py-8 text-marine-500">
                <Spinner />
              </div>
            ) : erreurVendeur ? (
              <div className="py-6 text-center text-sm text-texte">
                <p className="font-semibold text-marine-900">
                  Vous êtes le vendeur de ce produit.
                </p>
                <p className="mt-1 text-xs text-texte-doux">
                  Retrouvez tous vos échanges avec vos acheteurs dans votre fil
                  de messages.
                </p>
                <Link
                  href="/messages"
                  className="mt-3 inline-block rounded-xl bg-sarcelle-600 px-4 py-2 text-xs font-bold text-white shadow-md shadow-sarcelle-600/25 transition hover:bg-sarcelle-700"
                >
                  Ouvrir mes messages
                </Link>
              </div>
            ) : messagesQ.isError ? (
              <p className="py-6 text-center text-sm text-red-600">
                Impossible de charger la conversation. Reviens dans un instant.
              </p>
            ) : messagesList.length === 0 ? (
              <div className="py-8 text-center text-sm text-texte-doux">
                Pose ta question à propos de{" "}
                <span className="font-semibold text-marine-900">
                  {titreProduit}
                </span>{" "}
                — le vendeur répond ici.
              </div>
            ) : (
              messagesList.map((msg) => {
                const estMien = msg.sender === utilisateur.id;
                const enEdition = editantId === msg.id;
                const enSuppression = enSuppressionId === msg.id;

                return (
                  <div
                    key={msg.id}
                    className={
                      "flex " + (estMien ? "justify-end" : "justify-start")
                    }
                  >
                    <div
                      className={
                        "group relative max-w-[80%] rounded-2xl px-4 py-2.5 text-sm transition-colors " +
                        (enSuppression
                          ? "bg-red-50 text-red-700 ring-1 ring-red-200"
                          : estMien
                            ? "rounded-br-md bg-marine-700 text-white"
                            : "rounded-bl-md border border-bordure bg-white text-texte") +
                        (enEdition
                          ? " opacity-60 ring-1 ring-sarcelle-500/40"
                          : "")
                      }
                    >
                      {enSuppression ? (
                        /* Confirmation inline, dans la bulle */
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-xs font-medium">
                            Supprimer ce message ?
                          </span>
                          <div className="flex items-center gap-1">
                            <button
                              type="button"
                              disabled={supprimer.isPending}
                              onClick={() =>
                                supprimer.mutate(
                                  { id: msg.id },
                                  { onSettled: () => setEnSuppressionId(null) },
                                )
                              }
                              className="flex items-center gap-1 rounded-full bg-red-600 px-2.5 py-1 text-[11px] font-semibold text-white transition hover:bg-red-700 disabled:opacity-50"
                            >
                              {supprimer.isPending ? (
                                <Spinner className="h-3 w-3" />
                              ) : (
                                <Icone d={D_POUBELLE} className="h-3 w-3" />
                              )}
                              Supprimer
                            </button>
                            <button
                              type="button"
                              onClick={() => setEnSuppressionId(null)}
                              className="rounded-full px-2.5 py-1 text-[11px] font-semibold text-marine-600 transition hover:bg-marine-50"
                            >
                              Annuler
                            </button>
                          </div>
                        </div>
                      ) : (
                        <>
                          {msg.audio ? (
                            <BulleVocal
                              url={msg.audio}
                              duree={msg.duree}
                              mien={estMien}
                            />
                          ) : (
                            <p className="whitespace-pre-wrap break-words">
                              {msg.content}
                            </p>
                          )}
                          <div
                            className={
                              "mt-1 text-[10px] " +
                              (estMien ? "text-white/60" : "text-marine-400")
                            }
                          >
                            {formatHeure(msg.created_at)}
                            {!estMien && msg.is_read ? " · lu" : ""}
                            {estMien && msg.est_modifie ? " · modifié" : ""}
                          </div>

                          {/* Actions au survol : mes messages, hors édition */}
                          {estMien && !enEdition ? (
                            <div className="absolute -left-2 -top-2 flex gap-1 opacity-0 transition group-hover:opacity-100">
                              {!msg.audio ? (
                                <button
                                  type="button"
                                  aria-label="Modifier"
                                  onClick={() => commencerEdition(msg)}
                                  className="rounded-full bg-white p-1.5 shadow-md ring-1 ring-bordure hover:bg-marine-50"
                                >
                                  <Icone
                                    d={D_CRAYON}
                                    className="h-3 w-3 text-marine-700"
                                  />
                                </button>
                              ) : null}
                              <button
                                type="button"
                                aria-label="Supprimer"
                                onClick={() => setEnSuppressionId(msg.id)}
                                className="rounded-full bg-white p-1.5 shadow-md ring-1 ring-bordure hover:bg-red-50"
                              >
                                <Icone
                                  d={D_POUBELLE}
                                  className="h-3 w-3 text-red-500"
                                />
                              </button>
                            </div>
                          ) : null}
                        </>
                      )}
                    </div>
                  </div>
                );
              })
            )}
          </div>

          {/* Saisie */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              envoyer();
            }}
            className="border-t border-bordure bg-white p-3"
          >
            {editantId != null ? (
              <div className="mb-2 flex items-center justify-between rounded-lg bg-amber-50 px-3 py-1.5 text-xs text-amber-700">
                <span>Modification du message…</span>
                <button
                  type="button"
                  onClick={annulerEdition}
                  className="font-semibold hover:text-amber-900"
                >
                  Annuler
                </button>
              </div>
            ) : null}
            {erreurMicro ? (
              <p className="px-3 pb-1 text-xs text-red-500">{erreurMicro}</p>
            ) : null}
            {envoyerVocalM.isError ? (
              <p className="px-3 pb-1 text-xs text-red-500">
                L&apos;envoi du vocal a échoué, réessaie.
              </p>
            ) : null}

            {enregistrement ? (
              <div className="flex w-full items-center gap-3 rounded-2xl bg-red-50 px-4 py-3">
                <span className="relative flex h-3 w-3 shrink-0">
                  <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-red-400 opacity-75" />
                  <span className="relative inline-flex h-3 w-3 rounded-full bg-red-500" />
                </span>
                <span className="text-sm font-semibold tabular-nums text-red-600">
                  {formatTemps(secondes)}
                </span>
                <span className="flex-1 text-sm text-red-500">
                  Enregistrement en cours…
                </span>
                <button
                  type="button"
                  onClick={annulerEnregistrement}
                  title="Annuler"
                  className="rounded-full p-2 text-red-500 transition hover:bg-red-100"
                >
                  <Icone d={D_POUBELLE} className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  onClick={arreterEnregistrement}
                  title="Envoyer le vocal"
                  className="rounded-full bg-red-500 p-2 text-white transition hover:bg-red-600"
                >
                  <Icone d={D_ENVOYER} className="h-4 w-4" />
                </button>
              </div>
            ) : (
              <div className="flex items-end gap-2">
                {editantId == null ? (
                  <button
                    type="button"
                    onClick={demarrerEnregistrement}
                    title="Message vocal"
                    className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-marine-50 text-marine-600 transition hover:bg-marine-100"
                  >
                    <Icone d={D_MIC} className="h-5 w-5" />
                  </button>
                ) : null}

                <textarea
                  ref={inputRef}
                  rows={1}
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Escape") {
                      toutFermer();
                      return;
                    }
                    if (
                      e.key === "Enter" &&
                      !e.shiftKey &&
                      !e.nativeEvent.isComposing
                    ) {
                      e.preventDefault();
                      envoyer();
                    }
                  }}
                  placeholder={
                    editantId != null
                      ? "Modifiez votre message…"
                      : "Écrivez un message au vendeur…"
                  }
                  className="max-h-[120px] flex-1 resize-none rounded-2xl border border-bordure bg-marine-50/60 px-4 py-2.5 text-sm leading-6 text-texte focus:border-sarcelle-600 focus:outline-none"
                />

                <button
                  type="submit"
                  disabled={
                    !input.trim() ||
                    envoyerTexte.isPending ||
                    modifier.isPending
                  }
                  className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-marine-700 text-white transition hover:bg-marine-800 disabled:opacity-50"
                  aria-label="Envoyer"
                >
                  {envoyerTexte.isPending || modifier.isPending ? (
                    <Spinner className="h-4 w-4" />
                  ) : editantId != null ? (
                    <Icone d={D_COCHE} className="h-4 w-4" />
                  ) : (
                    <Icone d={D_ENVOYER} className="h-4 w-4" />
                  )}
                </button>
              </div>
            )}
          </form>
        </div>
      ) : null}
    </>
  );
}
