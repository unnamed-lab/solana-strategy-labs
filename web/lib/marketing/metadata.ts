import type { Metadata } from "next";
import { z } from "zod";

import { MARKETING_ROUTES } from "./routes";

const OriginSchema = z.url().refine((value) => {
  const url = new URL(value);
  return ["https:", "http:"].includes(url.protocol) && url.username === "" && url.password === "" &&
    url.pathname === "/" && url.search === "" && url.hash === "";
}, "SITE_URL must be the public site origin, without a path or credentials.");

export function siteOrigin(): URL | null {
  const value = process.env.SITE_URL?.trim();
  if (!value) return null;
  return new URL(OriginSchema.parse(value));
}

export const CARD_ALT =
  "Strategy Labs. Pip, the lime pod mascot, waves beside the words: Test your strategy before you risk capital. Simulation only, no live orders. Market data by CoinGecko.";

export function marketingMetadata(title: string, description: string, pathname: string): Metadata {
  const origin = siteOrigin();
  // Explicit static asset URL: the hosted deployment 404s both the plain and
  // hashed opengraph-image file routes (owner verified by direct open), while
  // the same build serves them locally. A public file is served by the
  // filesystem layer before the vercel.json service rewrite.
  const cardImage = { url: "/og-card.png", width: 1200, height: 630, alt: CARD_ALT };
  return {
    title: { absolute: `${title} | Strategy Labs` },
    description,
    ...(origin ? { metadataBase: origin, alternates: { canonical: new URL(pathname, origin).href } } : {}),
    openGraph: { title: `${title} | Strategy Labs`, description, type: "website", siteName: "Strategy Labs", locale: "en_GB", images: [cardImage],
      ...(origin ? { url: new URL(pathname, origin).href } : {}) },
    twitter: { card: "summary_large_image", title: `${title} | Strategy Labs`, description, images: [cardImage] },
    robots: { index: true, follow: true },
    other: { "page-type": "software", "site-kind": "software" },
  };
}

export function publicSitemapUrls(origin: URL | null): string[] {
  return origin === null ? [] : MARKETING_ROUTES.map((route) => new URL(route, origin).href);
}
