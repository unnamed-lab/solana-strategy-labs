# Superteam Submission Graphics Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Executed inline (native) per the master task instruction to complete in session.

**Goal:** Produce a judge-ready Superteam Earn submission package: 6 landscape graphics (1600x900), a 6-post X thread (each <=280 chars for an unverified account), three verified submission answers, a readiness audit, and an asset guide.

**Architecture:** Single editable HTML source reusing incumbent tokens (web/app/globals.css), website fonts (Onest/Geist/Geist Mono), canonical Pip poses from video/production/design/pip-concept.html, the official mark SVG, real product screenshots (1920x1080), and the official CoinGecko mark fetched from the Superteam listing asset. Exported deterministically via Playwright (web/node_modules), same workflow as docs/submission/visual-thread/source/export.mjs. Prior portrait campaign in docs/submission/visual-thread/ is preserved untouched.

**Tech Stack:** HTML/CSS inline SVG, Playwright Chromium screenshot export, Node check script for thread counts.

**Spec:** Master task in session (Superteam Earn Long Tail submission graphics, thread and readiness audit), 14 Dec 2026.

## Global Constraints

- Simulation only on every graphic; never imply live orders, on-chain execution, profitability or endorsement.
- No fabricated metrics, screenshots or capabilities; wallet/anchor = in development (backend only), paper = experimental.
- Only verified links: public GitHub repo (gh-verified PUBLIC). No live app URL exists in repo; none printed.
- Pip built only from the three stadium lobes (#a7f04b body, #12c98b sprout, #1ff07c arm); wave pose on closing graphic.
- CoinGecko official mark only from the listing asset; text attribution "Data by CoinGecko" on data graphics.
- UK English, no em dashes in public copy.
- Preserve all unrelated working-tree changes; stage only owned paths; never push.

## Review Focus

- Screenshot uncropped: every shot frame matches 16:9 source aspect.
- Footer/page numbers visible; nothing below 15px; essential content inside safe padding.
- Any number on a graphic must match its source screenshot row below it.
- Wave arm attached to Pip body at export size.
- Post character counts include line breaks; third-party URL shortening still fits.

---

### Task 1: Investigation and evidence

**Files:** Read-only. README.md, PRODUCT.md, brand.md, web/app/globals.css, backend/src/strategy_lab/ingest/{client,pools,datasets}.py, api/{auth,anchor}.py, video/production/design/pip-concept.html, docs/marketing/capabilities.md, docs/deployment/{JUDGE_ACCESS_PLAN,ENVIRONMENT_VARIABLES}.md.

- [x] **Step 1:** Audit git status/branch/remote, brand tokens, fonts, Pip spec, CoinGecko endpoints, Solana auth/anchor scope.
- [x] **Step 2:** Verify listing requirements (webfetch Superteam listing), repo visibility (gh repo view PUBLIC), demo duration (ffprobe 110.8s), secret scan (scripts/secret_scan.py clean), no live URL in repo (grep).

### Task 2: Landscape graphics source and export

**Files:**
- Create: `docs/submission/graphics-source/index.html`
- Create: `docs/submission/graphics-source/export.mjs`
- Create: `docs/submission/graphics-source/assets/fonts/*.woff2` (copied from web/app/fonts)
- Create: `docs/submission/graphics-source/assets/screens/*.png` (copied from video/production/project/assets/screens)
- Create: `docs/submission/graphics-source/assets/coingecko-mark.svg` (from Superteam listing asset)
- Produce: `docs/submission/graphics/01-problem.png` ... `06-pipp-goodbye.png`, `contact-sheet.png`

**Interfaces:**
- Consumes: Pip defs and mark coords from `docs/submission/visual-thread/source/index.html` (already verified against pip-concept.html).
- Produces: six 1600x900 PNGs in thread order; filenames match x-thread.md post order.

- [x] **Step 1:** Write index.html with six `.card` sections (1600x900), data-name 01-problem, 02-strategy-lab, 03-coingecko-data, 04-strategy-testing, 05-data-quality, 06-pipp-goodbye.
- [x] **Step 2:** Copy fonts, screens (lab, report, entry, validated) and coingecko-mark.svg into graphics-source/assets.
- [x] **Step 3:** Write export.mjs (Playwright, viewport 1600x900) and run it from repo root.
- [x] **Step 4:** Visually inspect every PNG full-size; fix overflow/cropping; re-export until clean.
- [x] **Step 5:** Verify dimensions of all PNGs from IHDR (1600x900).

### Task 3: Thread, answers, audit, asset guide

**Files:**
- Create: `docs/submission/x-thread.md`
- Create: `docs/submission/graphics-source/check-thread.mjs`
- Create: `docs/submission/superteam-answers.md`
- Create: `docs/submission/readiness-audit.md`
- Create: `docs/submission/asset-guide.md`

- [x] **Step 1:** Write 6 posts + alt text; run check-thread.mjs; adjust until all <=280 chars.
- [x] **Step 2:** Write three submission answers verified against code (endpoints, timeframes, caching, Solana scope).
- [x] **Step 3:** Write readiness audit with VERIFIED / NEEDS ATTENTION / UNVERIFIED / BLOCKED per checklist item, with evidence and manual steps.
- [x] **Step 4:** Write asset guide (purpose, post, source asset, real vs illustration, path per graphic).

### Task 4: QA and commit

- [x] **Step 1:** Re-inspect contact sheet; spell/fact pass numbers vs screenshots; confirm no secrets in assets.
- [x] **Step 2:** `git add` only owned paths listed above; review staged diff names; commit `docs: prepare Strategy Lab Superteam submission assets`. No push.
