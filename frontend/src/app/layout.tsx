import type { Metadata, Viewport } from "next";
import { Suspense } from "react";
import { Geist, Geist_Mono } from "next/font/google";
import EnTete from "@/components/layout/EnTete";
import PiedDePage from "@/components/layout/PiedDePage";
import Providers from "@/components/Providers";
import EnregistreurSw from "@/components/pwa/EnregistreurSw";
import BoutonInstaller from "@/components/pwa/BoutonInstaller";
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
  // Niveau 2, item 5 — PWA installable : le <link rel="manifest"> est
  // injecté tout seul par la convention app/manifest.ts ; on déclare
  // ici le mode web-app iOS et l'icône apple (convention app/apple-icon.png).
  appleWebApp: {
    capable: true,
    statusBarStyle: "black-translucent",
    title: "Hoolaare Shop",
  },
};

// Niveau 2, item 5 — PWA : la barre du navigateur mobile prend la
// couleur de marque (sarcelle-600) sur Android et iOS 15+.
export const viewport: Viewport = {
  themeColor: "#0e7c7b",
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
          {/* Niveau 2, item 5 — PWA : enregistrement du service worker
              (production seulement) + bandeau d'installation mobile. */}
          <EnregistreurSw />
          <BoutonInstaller />
        </Providers>
      </body>
    </html>
  );
}
