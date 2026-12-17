import type { Metadata } from "next";
import { Suspense } from "react";
import { Geist, Geist_Mono } from "next/font/google";
import EnTete from "@/components/layout/EnTete";
import PiedDePage from "@/components/layout/PiedDePage";
import Providers from "@/components/Providers";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: {
    default: "Hoolaare Shop — le marché qui rapproche acheteurs et vendeurs",
    template: "%s · Hoolaare Shop",
  },
  description:
    "Achetez et vendez en toute confiance : catalogue des boutiques vérifiées, paiement sous séquestre, livraison suivie.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="fr"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col bg-fond text-texte">
        <Providers>
          {/* Next 16 (cacheComponents) : les hooks client de l'en-tête
              (['profil'] et ['panier']) sont dynamiques pendant le
              prerender des routes à segment dynamique — Suspense les
              laisse s'hydrater après le shell statique (lot 7). */}
          <Suspense
            fallback={
              <div
                className="h-16 border-b border-marine-950/40 bg-marine-700"
                aria-hidden="true"
              />
            }
          >
            <EnTete />
          </Suspense>
          <main className="flex-1">{children}</main>
          <PiedDePage />
        </Providers>
      </body>
    </html>
  );
}
