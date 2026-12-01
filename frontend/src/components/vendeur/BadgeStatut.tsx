"use client";

// Lot 6 — badge de statut partagé (boutique et produits).
// Couleurs sémantiques : sarcelle = en ligne / vérifié, ambre = à
// traiter, neutre marine = retiré, rouge = bloqué par l'administration.

const STYLES: Record<string, string> = {
  verifiee: "bg-sarcelle-50 text-sarcelle-700 border-sarcelle-200",
  publie: "bg-sarcelle-50 text-sarcelle-700 border-sarcelle-200",
  en_attente: "bg-amber-50 text-amber-700 border-amber-200",
  brouillon: "bg-amber-50 text-amber-700 border-amber-200",
  archive: "bg-marine-100 text-marine-700 border-marine-200",
  rejetee: "bg-red-50 text-red-700 border-red-200",
  suspendue: "bg-red-50 text-red-700 border-red-200",
};

const LIBELLES: Record<string, string> = {
  en_attente: "En attente",
  verifiee: "Vérifiée",
  rejetee: "Rejetée",
  suspendue: "Suspendue",
  brouillon: "Brouillon",
  publie: "Publié",
  archive: "Archivé",
};

export default function BadgeStatut({ statut }: { statut: string }) {
  const style =
    STYLES[statut] ?? "bg-marine-100 text-marine-700 border-marine-200";
  return (
    <span
      className={
        "inline-flex items-center whitespace-nowrap rounded-full border px-2.5 py-0.5 text-xs font-bold " +
        style
      }
    >
      {LIBELLES[statut] ?? statut}
    </span>
  );
}
