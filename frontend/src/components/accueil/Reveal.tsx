// Lot 14 — apparition douce au défilement, d'après les maquettes.
// Même rendu que le prototype (translation + fondu à l'entrée dans le
// viewport), mais sans framer-motion : un simple IntersectionObserver et des
// transitions CSS — zéro dépendance ajoutée, comme le reste du repo.

"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";

interface RevealProps {
  children: ReactNode;
  delay?: number;
  className?: string;
  y?: number;
}

export function Reveal({
  children,
  delay = 0,
  className,
  y = 18,
}: RevealProps) {
  const ref = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const afficher = () => setVisible(true);
    // Accessibilité : mouvements réduits → contenu affiché directement.
    if (
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    ) {
      const minuterie = window.setTimeout(afficher, 0);
      return () => window.clearTimeout(minuterie);
    }
    if (typeof IntersectionObserver === "undefined") {
      const minuterie = window.setTimeout(afficher, 0);
      return () => window.clearTimeout(minuterie);
    }
    const observateur = new IntersectionObserver(
      (entrees) => {
        for (const entree of entrees) {
          if (entree.isIntersecting) {
            afficher();
            observateur.disconnect();
          }
        }
      },
      { rootMargin: "-60px 0px" },
    );
    observateur.observe(el);
    return () => observateur.disconnect();
  }, []);

  return (
    <div
      ref={ref}
      className={className}
      style={{
        opacity: visible ? 1 : 0,
        transform: visible ? "none" : `translateY(${y}px)`,
        transition: `opacity 0.55s cubic-bezier(0.22,1,0.36,1) ${delay}s, transform 0.55s cubic-bezier(0.22,1,0.36,1) ${delay}s`,
      }}
    >
      {children}
    </div>
  );
}

export default Reveal;
