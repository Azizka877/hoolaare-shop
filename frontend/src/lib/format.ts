// Formatage des valeurs affichées.
// RG-01 (CDC) : le prix affiché provient uniquement du backend et passe
// TOUJOURS par formatFCFA() — une seule source de vérité.

export function formatFCFA(valeur: string | number): string {
  const nombre = typeof valeur === "string" ? Number(valeur) : valeur;
  if (!Number.isFinite(nombre)) return "— FCFA";
  return nombre.toLocaleString("fr-FR", { maximumFractionDigits: 0 }) + " FCFA";
}

export function formatDateFR(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString("fr-FR", {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  } catch {
    return iso;
  }
}
