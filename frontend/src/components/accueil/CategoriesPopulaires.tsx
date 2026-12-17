// Lot 14 — « Catégories populaires », d'après les maquettes (Categories).
// Contrairement à la maquette (données fictives), les tuiles sont construites
// depuis les VRAIES catégories du backend : un clic applique le filtre
// catégorie du catalogue et fait défiler jusqu'à la grille de produits.

import { Icone, type IconeNom } from "./icones";
import Reveal from "./Reveal";
import type { Categorie } from "@/types";

/** Associe une catégorie backend à un pictogramme selon son nom
 * (comparaison sans accents, insensible à la casse). */
function iconesPour(nom: string): IconeNom {
  const sansAccents = nom
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
  if (/(telephon|smartphone|mobile|tablette)/.test(sansAccents))
    return "smartphone";
  if (/(informat|ordinateur|laptop|pc\b|bureau)/.test(sansAccents))
    return "laptop";
  if (/(electron|son\b|audio|tv\b|hifi|electro)/.test(sansAccents))
    return "headphones";
  if (/(mode|vetement|pret|fashion|chaussure)/.test(sansAccents))
    return "shirt";
  if (/(beaut|cosmet|soin|parfum)/.test(sansAccents)) return "sparkles";
  if (/(maison|cuisine|electromenager|decoration)/.test(sansAccents))
    return "cooking-pot";
  if (/(auto|moto|vehicule|voiture)/.test(sansAccents)) return "car";
  if (/(sport|loisir|fitness|jeux)/.test(sansAccents)) return "dumbbell";
  return "package";
}

/** Couleurs de tuile alternées (fond de l'icône, teinte de l'icône),
 * même variété visuelle que les maquettes. */
const TUILES = [
  { fond: "bg-sarcelle-50", texte: "text-sarcelle-600" },
  { fond: "bg-marine-100", texte: "text-marine-700" },
  { fond: "bg-amber-50", texte: "text-amber-700" },
] as const;

interface CategoriesPopulairesProps {
  categories: Categorie[];
  onChoisir: (slug: string) => void;
}

export default function CategoriesPopulaires({
  categories,
  onChoisir,
}: CategoriesPopulairesProps) {
  // Tuiles de premier niveau uniquement (les sous-catégories restent dans le
  // filtre du catalogue) — plafonné à 8 comme les maquettes.
  const populaires = categories.filter((c) => c.parent === null).slice(0, 8);
  if (populaires.length === 0) return null;

  return (
    <section id="decouvrir" className="scroll-mt-24 bg-white">
      <div className="mx-auto w-full max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
        <Reveal className="flex items-end justify-between gap-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-widest text-sarcelle-600">
              Explorer
            </p>
            <h2 className="mt-2 text-2xl font-bold tracking-tight text-marine-900 sm:text-3xl">
              Catégories populaires
            </h2>
          </div>
          <button
            type="button"
            onClick={() => onChoisir("")}
            className="hidden items-center gap-1.5 text-sm font-semibold text-sarcelle-600 transition-colors hover:text-sarcelle-700 sm:inline-flex"
          >
            Toutes les catégories
            <Icone nom="arrow-right" className="h-4 w-4" />
          </button>
        </Reveal>

        <div className="mt-8 grid grid-cols-2 gap-3 sm:grid-cols-4 sm:gap-4 lg:grid-cols-8">
          {populaires.map((categorie, index) => {
            const tuile = TUILES[index % TUILES.length];
            return (
              <Reveal key={categorie.id} delay={index * 0.05}>
                <button
                  type="button"
                  onClick={() => onChoisir(categorie.slug)}
                  className="group flex h-full w-full flex-col items-center gap-2.5 rounded-2xl border border-bordure bg-white p-4 text-center transition-all hover:-translate-y-1 hover:border-sarcelle-400/50 hover:shadow-lg hover:shadow-marine-900/5"
                  title={"Voir les produits « " + categorie.name + " »"}
                >
                  <span
                    className={`flex h-12 w-12 items-center justify-center rounded-xl transition-transform group-hover:scale-110 ${tuile.fond} ${tuile.texte}`}
                  >
                    <Icone
                      nom={iconesPour(categorie.name)}
                      className="h-6 w-6"
                    />
                  </span>
                  <div>
                    <p className="text-xs font-semibold leading-tight text-marine-900">
                      {categorie.name}
                    </p>
                    <p className="mt-1 text-[11px] text-texte-doux">
                      Annonces vérifiées
                    </p>
                  </div>
                </button>
              </Reveal>
            );
          })}
        </div>
      </div>
    </section>
  );
}
