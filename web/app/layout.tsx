import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";

import { AppShell } from "@/components/shell/app-shell";

import "./globals.css";

/*
 * Instrument Sans is self-hosted, so a build never needs the network and the
 * word shape of the product does not depend on a font CDN.
 */
const instrument = localFont({
  src: "./fonts/instrument-sans-latin.woff2",
  weight: "400 700",
  style: "normal",
  display: "swap",
  variable: "--font-instrument",
});

export const metadata: Metadata = {
  title: {
    default: "Strategy Lab",
    template: "%s | Strategy Lab",
  },
  description:
    "A simulation-only lab for testing leveraged setups on Solana DEX pools, including the ones that died. Not a venue.",
};

export const viewport: Viewport = {
  themeColor: "#04120d",
  colorScheme: "dark",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-GB" className={instrument.variable}>
      <body>
        <a
          href="#content"
          className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-3 focus:z-50 focus:rounded-full focus:bg-accent focus:px-4 focus:py-2 focus:text-accent-ink"
        >
          Skip to content
        </a>
        <AppShell>
          <main id="content">{children}</main>
        </AppShell>
      </body>
    </html>
  );
}
