import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";

import { SiteShell } from "@/components/shell/site-shell";
import { CARD_ALT, siteOrigin } from "@/lib/marketing/metadata";

import "./globals.css";
import "./marketing.css";

const onest = localFont({
  src: "./fonts/onest-latin-variable.woff2",
  weight: "100 900",
  style: "normal",
  display: "swap",
  variable: "--font-onest",
});

const geist = localFont({
  src: "./fonts/geist-latin-variable.woff2",
  weight: "100 900",
  style: "normal",
  display: "swap",
  variable: "--font-geist",
  // Canvas labels need face-level tabular figures. Turbopack 16.5 serialises
  // double quotes inside this descriptor incorrectly.
  declarations: [{ prop: "font-feature-settings", value: "'tnum' 1" }],
});

const geistMono = localFont({
  src: "./fonts/geist-mono-latin-variable.woff2",
  weight: "100 900",
  style: "normal",
  display: "swap",
  variable: "--font-geist-mono",
  adjustFontFallback: false,
  preload: false,
});

const origin = siteOrigin();
const cardImage = { url: "/og-card.png", width: 1200, height: 630, alt: CARD_ALT };

export const metadata: Metadata = {
  ...(origin ? { metadataBase: origin } : {}),
  title: {
    default: "Strategy Lab",
    template: "%s | Strategy Lab",
  },
  description:
    "A simulation-only lab for testing leveraged setups on Solana DEX pools, including the ones that died. Not a venue.",
  openGraph: { images: [cardImage] },
  twitter: { card: "summary_large_image", images: [cardImage] },
};

export const viewport: Viewport = {
  themeColor: "#04120d",
  colorScheme: "dark",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-GB" className={`${onest.variable} ${geist.variable} ${geistMono.variable}`}>
      <body>
        <a
          href="#content"
          className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-3 focus:z-50 focus:rounded-full focus:bg-accent focus:px-4 focus:py-2 focus:text-accent-ink"
        >
          Skip to content
        </a>
        <SiteShell>{children}</SiteShell>
      </body>
    </html>
  );
}
