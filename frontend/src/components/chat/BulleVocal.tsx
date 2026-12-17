"use client";

// Lot 12 — bulle de lecture d'un message vocal (inspirée du chat Wuro Am,
// adaptée à Hoolaare : aucun lecteur externe, SVG inline, tokens marine).
// Les barres sont décoratives (formes fixes) : le fichier serveur ne
// fournit pas de waveform, la progression vient de l'élément <audio>.

import { useRef, useState } from "react";
import { urlMedia } from "@/lib/api";

const BARRES = [
  7, 11, 15, 9, 17, 12, 8, 16, 10, 14, 7, 18, 11, 9, 15, 8, 13, 17, 10, 12, 8,
  16, 11, 9,
];

export const formaterDuree = (s: number) =>
  Math.floor(s / 60) + ":" + String(Math.floor(s % 60)).padStart(2, "0");

type BulleVocalProps = {
  /** Chemin du vocal servi par le backend (/media/chat/vocaux/…). */
  url: string;
  /** Durée en secondes (peut être absente — lue des métadonnées alors). */
  duree?: number | null;
  /** true = bulle envoyée par l'utilisateur courant (fond marine). */
  mien: boolean;
  /** classes supplémentaires pour le conteneur */
  className?: string;
};

export default function BulleVocal({
  url,
  duree,
  mien,
  className = "",
}: BulleVocalProps) {
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [enLecture, setEnLecture] = useState(false);
  const [progression, setProgression] = useState(0);
  const [dureeReelle, setDureeReelle] = useState<number | null>(null);

  const basculer = () => {
    const el = audioRef.current;
    if (!el) return;
    document.querySelectorAll("audio").forEach((a) => {
      if (a !== el) a.pause();
    });
    if (el.paused) {
      el.play();
      setEnLecture(true);
    } else {
      el.pause();
      setEnLecture(false);
    }
  };

  const total = dureeReelle ?? duree ?? 0;
  const srcMedia = urlMedia(url) ?? url;

  return (
    <div className={"flex min-w-[190px] items-center gap-3 " + className}>
      <button
        type="button"
        onClick={basculer}
        aria-label={enLecture ? "Pause" : "Écouter"}
        className={
          "flex h-8 w-8 shrink-0 items-center justify-center rounded-full transition " +
          (mien
            ? "bg-white/25 text-white hover:bg-white/40"
            : "bg-marine-700 text-white hover:bg-marine-800")
        }
      >
        {enLecture ? (
          <svg
            viewBox="0 0 24 24"
            fill="currentColor"
            className="h-4 w-4"
            aria-hidden="true"
          >
            <path d="M6 5h4v14H6zM14 5h4v14h-4z" />
          </svg>
        ) : (
          <svg
            viewBox="0 0 24 24"
            fill="currentColor"
            className="ml-0.5 h-4 w-4"
            aria-hidden="true"
          >
            <path d="M8 5.14v13.72a1 1 0 001.5.86l11-6.86a1 1 0 000-1.72l-11-6.86a1 1 0 00-1.5.86z" />
          </svg>
        )}
      </button>

      <div
        className="flex h-5 flex-1 items-center gap-[2px]"
        aria-hidden="true"
      >
        {BARRES.map((h, i) => {
          const rempli = total > 0 && (i / BARRES.length) * 100 <= progression;
          return (
            <span
              key={i}
              style={{ height: h + "px" }}
              className={
                "w-[3px] rounded-full transition-opacity " +
                (mien ? "bg-white " : "bg-marine-700 ") +
                (rempli ? "opacity-100" : "opacity-35")
              }
            />
          );
        })}
      </div>

      <span
        className={
          "shrink-0 text-xs font-semibold tabular-nums " +
          (mien ? "text-white/80" : "text-marine-600")
        }
      >
        {formaterDuree(total)}
      </span>

      <audio
        ref={audioRef}
        src={srcMedia}
        preload="metadata"
        onLoadedMetadata={() => {
          const d = audioRef.current?.duration;
          if (d && isFinite(d)) setDureeReelle(Math.round(d));
        }}
        onTimeUpdate={() => {
          const el = audioRef.current;
          if (el?.duration)
            setProgression((el.currentTime / el.duration) * 100);
        }}
        onEnded={() => {
          setEnLecture(false);
          setProgression(0);
          if (audioRef.current) audioRef.current.currentTime = 0;
        }}
        hidden
      />
    </div>
  );
}
