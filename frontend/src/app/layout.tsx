import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import EnTete from "@/components/layout/EnTete";
import PiedDePage from "@/components/layout/PiedDePage";
import Providers from "@/components/Providers";
import "./globals.css";
import "./hoolaare.css";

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
          <EnTete />
          <div className="flex-1">{children}</div>
          <PiedDePage />
        </Providers>
      </body>
    </html>
  );
}
