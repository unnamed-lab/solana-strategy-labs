# Open Graph Image Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every route on strategy-labs.vercel.app serves a 1200x630 Pip share image for Open Graph and Twitter cards, with no URL on the image.

**Architecture:** Static PNGs placed at the root segment (`web/app/opengraph-image.png`, `web/app/twitter-image.png`) are picked up by the Next 16 file conventions and inherited by all routes, since no page sets `openGraph.images` or `twitter.images`. The PNGs are exported once from an editable HTML source that reuses the incumbent banner composition and canonical Pip defs.

**Tech Stack:** Next.js 16.5 file conventions, Playwright (web/node_modules) for deterministic export, Onest/Geist fonts already in `docs/submission/graphics-source/assets/fonts/`.

**Spec:** `docs/superpowers/specs/2026-12-15-opengraph-image-design.md`

## Global Constraints

- Image is exactly 1200x630 PNG, under 8 MB (OG) and 5 MB (Twitter).
- No URL, domain or repository text on the image.
- Pip lobes only in `#a7f04b`, `#12c98b`, `#1ff07c`; no gradients on Pip, no gloss, no shadow; Pip never covers text.
- Copy is UK English, no fabricated claims: headline "Test your strategy before you risk capital.", support line from the README banner, pills "Simulation only · No live orders" and "Market data by CoinGecko".
- `SITE_URL=https://strategy-labs.vercel.app` must be set in the Vercel dashboard for absolute og:image URLs; code behaviour when unset is unchanged.

## Review Focus

- A page that sets its own `openGraph` without `images` can lose the inherited file image (Next merging rule): verify rendered tags on `/`, `/features` and `/lab`, not just the file route.
- Feed thumbnail legibility: headline must read at ~600px wide and Pip must survive centre-crop checks by eye.
- Twitter falling back to the OG image is not reliable enough: ship an explicit `twitter-image` file and verify `twitter:image`.
- Alt text missing makes the card inaccessible: ship both `.alt.txt` files and verify `og:image:alt` / `twitter:image:alt` render.

---

### Task 1: Build and export the card

**Files:**
- Create: `docs/submission/graphics-source/opengraph.html`
- Create: `docs/submission/graphics-source/export-opengraph.mjs`
- Create: `web/app/opengraph-image.png`
- Create: `web/app/twitter-image.png`
- Create: `web/app/opengraph-image.alt.txt`
- Create: `web/app/twitter-image.alt.txt`

**Interfaces:**
- Consumes: `#pip-wave` and `#mark` defs from `docs/submission/graphics-source/banner.html` lines 53-71, fonts from `docs/submission/graphics-source/assets/fonts/`.
- Produces: pixel-identical `opengraph-image.png` and `twitter-image.png` at 1200x630 for Task 2 verification.

- [ ] **Step 1: Write the failing check**

Run: `Test-Path web/app/opengraph-image.png, web/app/twitter-image.png`
Expected: both `False`.

- [ ] **Step 2: Author `opengraph.html` at 1200x630**

Reuse the banner CSS values, resized: padding 52px 60px, gap 48px, Pip SVG 400x400 with no figcaption, brand mark 40px with wordmark "Strategy Labs" 26px and sub "Solana research", `h1` Onest 56px/1.08 with `.acc` on "risk capital.", lede Geist 21px, pills 16px. No URL text anywhere.

- [ ] **Step 3: Export with Playwright**

`export-opengraph.mjs` follows `export-infographics.mjs`: viewport 1200x630, screenshot the `.card` element, write the same PNG bytes to `web/app/opengraph-image.png` and `web/app/twitter-image.png`, assert PNG header dimensions 1200x630 in the script.

- [ ] **Step 4: View the exported PNG**

Read the PNG back and confirm: Pip whole and waving, no cropped element at any edge, headline wraps cleanly, both pills fully visible, no URL text, contrast holds.

- [ ] **Step 5: Add alt text files**

Both `.alt.txt` files contain: "Strategy Labs. Pip, the lime pod mascot, waves beside the words: Test your strategy before you risk capital. Simulation only, no live orders. Market data by CoinGecko."

### Task 2: Verify rendered metadata

**Files:**
- Test: `web/tests/marketing/opengraph-image.test.ts` (new, if a metadata test home exists; otherwise browser-only verification)

**Interfaces:**
- Consumes: Task 1 PNGs and alt files.
- Produces: evidence in the session log; no code change expected unless tags are missing.

- [ ] **Step 1: Build and run locally with `SITE_URL=http://localhost:3000`**

Run the web app, then drive `/`, `/features` and `/lab` in the browser and read the rendered `og:image`, `og:image:width`, `og:image:height`, `og:image:alt` and `twitter:image` tags from the DOM.

- [ ] **Step 2: Fetch the image routes**

Confirm `/opengraph-image` and `/twitter-image` return 200 `image/png` at 1200x630, and check the browser console for errors introduced by the change.

- [ ] **Step 3: Record and commit**

One line in `docs/implementation/DECISIONS.md`, a session log entry, then commit only the owned paths: spec, plan, source HTML, export script, four app files, decisions and log.
