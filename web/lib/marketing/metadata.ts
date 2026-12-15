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

export function marketingMetadata(title: string, description: string, pathname: string): Metadata {
  const origin = siteOrigin();
  // No explicit image URLs: Next generates the hashed opengraph-image and
  // twitter-image file-route URLs at build time, and the hosted deployment
  // 404s the plain paths a hardcoded URL would point at.
  return {
    title: { absolute: `${title} | Strategy Labs` },
    description,
    ...(origin ? { metadataBase: origin, alternates: { canonical: new URL(pathname, origin).href } } : {}),
    openGraph: { title: `${title} | Strategy Labs`, description, type: "website", siteName: "Strategy Labs", locale: "en_GB",
      ...(origin ? { url: new URL(pathname, origin).href } : {}) },
    twitter: { card: "summary_large_image", title: `${title} | Strategy Labs`, description },
    robots: { index: true, follow: true },
    other: { "page-type": "software", "site-kind": "software" },
  };
}

export function publicSitemapUrls(origin: URL | null): string[] {
  return origin === null ? [] : MARKETING_ROUTES.map((route) => new URL(route, origin).href);
}
