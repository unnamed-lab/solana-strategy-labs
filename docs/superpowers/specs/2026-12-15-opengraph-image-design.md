# Open Graph image with Pip — design

Date: 2026-12-15. Status: approved by owner (approach 1, no URL on the image).

## Intent

Links to https://strategy-labs.vercel.app currently carry no share image:
`marketingMetadata` sets `summary_large_image` with no `images`
(`web/lib/marketing/metadata.ts`), and the root layout sets no Open Graph
(`web/app/layout.tsx`). Shares on X, LinkedIn and chat apps render blank.

## Approach chosen

Static purpose-built 1200x630 PNG via the Next file conventions
`app/opengraph-image.png` and `app/twitter-image.png`, plus `.alt.txt` files.
Rejected: generated `next/og` images (Satori font and SVG fidelity risk for
Pip's rotated lobes) and reuse of the 1600x640 README banner as-is (wrong
1.91:1 ratio, edges crop).

## Card composition

Incumbent banner world (`docs/submission/graphics-source/banner.html`),
rebuilt at 1200x630: `#04120d` ground, subtle radial glow and gridlines,
Pip waving on the left at large size and never over text, then mark and
wordmark, the headline "Test your strategy before you risk capital." with
"risk capital." in lime, one support line, and the pills "Simulation only ·
No live orders" and "Market data by CoinGecko".

Decisions taken by the builder, open to correction:

- Wordmark reads "Strategy Labs" (the marketing identity, and the suffix in
  every marketing OG title), not the banner's "Strategy Lab".
- No URL, domain or repository text anywhere on the image (owner instruction).
- One shared image for every route, including the Lab app routes, because the
  root segment file is inherited and no page sets `openGraph.images`.
- No Pip figcaption at this size; it would be unreadable in a feed thumbnail.

## Constraints

- Pip from the canonical three lobes only: `#a7f04b` body, `#12c98b` sprout,
  `#1ff07c` arm; no gradient body, gloss or drop shadow.
- Absolute og:image URLs need `SITE_URL=https://strategy-labs.vercel.app` in
  the Vercel dashboard; the code already omits `metadataBase` when unset.
- Editable source stays in `docs/submission/graphics-source/opengraph.html`
  with `export-opengraph.mjs`, following the existing graphics workflow.
