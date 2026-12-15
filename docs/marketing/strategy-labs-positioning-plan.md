# Strategy Labs positioning and roadmap implementation plan

> **For agentic workers:** Implement in this session using the existing Next.js and React code. Work task by task and keep the surrounding working tree unchanged.

**Goal:** Position the public marketing site as Strategy Labs, a risk-aware research platform, while distinguishing verified simulation features from current development and future live-trading concepts.

**Architecture:** Keep the current marketing routes, forest/lime tokens, self-hosted font, real Strategy Lab preview, and cache-only market-context path. Add a typed roadmap content source, a public `/roadmap` page, and a six-step workflow that names feature availability. Do not alter the operational workspace's name or add live-execution code.

**Tech Stack:** Next.js 16 App Router, React 19, TypeScript, current CSS tokens, GSAP already pinned at 3.13.0, Vitest and Playwright MCP.

**Spec:** User's 12 December 2026 product-positioning, future-roadmap and marketing brief, with the brand corrected to Strategy Labs; current implementation facts in `docs/marketing/capabilities.md`; product safety boundary in `AGENTS.md` sections 1 and 4.

## Global Constraints

- Use UK English, sentence case and no em dashes.
- Simulation only. The public app must not imply live orders, live market feeds, venue connectivity or capital protection.
- No CoinGecko provider calls. Keep real SOL/USDC context sourced only from the existing local cache API; the last cache-only lookup returned zero eligible pools.
- Keep the actual embedded product preview labelled Strategy Lab; Strategy Labs is the marketing identity.
- Available claims must match `docs/marketing/capabilities.md`; unsupported or ambiguous status claims are omitted or explicitly qualified.
- Paper-session code is experimental and has no public workflow. Wallet sign-in and hash anchoring are backend-only/in development. Live execution, multi-account coordination and automatic stop management are planned, not available.
- Do not add a waitlist, account-connection, order, deposit or payment control. CTAs must target real routes.
- Preserve the current global design system, all unrelated dirty work, and existing public URLs.

## Review Focus

- A roadmap item must not appear in Available unless the current public workflow supports it.
- “In development” must be limited to source-audited items with that documented status; paper-session backend work remains explicitly experimental.
- The simulated stop-loss / take-profit replay must remain identifiable as synthetic evidence and not be reframed as live performance.
- Missing SOL/USDC cache data must stay unavailable; never substitute a generated curve or synthetic prices.
- New navigation, roadmap status columns and the six-step workflow must remain readable and keyboard accessible at 320px through desktop widths.

## Direction contract

**THESIS:** Strategy Labs makes current research evidence legible and labels future execution honestly. It refuses the generic crypto dashboard and any suggestion that the research workspace places orders.

**OWN-WORLD:** Keep the existing forest/lime surfaces, Instrument Sans, real chart components, hairline rules, tabular figures and native links. No new palette, font, decorative glow, fake activity or status-coloured progress animation.

**STORY:** A trader sees the current workflow, inspects its real limitations and can open the research workspace or recorded replay. A separate roadmap shows what exists, what is in development and what is only planned.

**FIRST VIEWPORT:** Existing marketing header; the supplied headline “Test your strategy before you risk capital.”; one plain sentence naming cached Solana DEX history; the two valid CTAs; a visible simulation-only notice; then the existing labelled synthetic Strategy Lab preview.

**FORM:** Code-led extension of the existing homepage plus one `/roadmap` route. The structure is pinned by the supplied content/status requirements; `seed: none (pinned)`. No remote photos or generated financial imagery.

**FINISH:** unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

---

### Task 1: Canonical marketing claim and roadmap content (complete)

**Files:**
- Modify: `web/lib/marketing/content.ts`
- Modify: `docs/marketing/capabilities.md`
- Test: `web/tests/marketing/roadmap-content.test.ts`

**Interfaces:**
- Produce typed roadmap groups for `available`, `inDevelopment`, and `planned`.
- Keep item copy, destinations and evidence status together so page copy cannot assign status independently.

- [x] Write tests proving the only public status groups are Available, In development and Planned; live execution and multi-account entries are planned; current spot research and replay are available; paper workflow is not described as currently usable.
- [x] Run the focused test and confirm the expected missing-export failure.
- [x] Add the typed content and update the evidence matrix with explicit public wording.
- [x] Re-run the focused test. Result: 4 passed.

### Task 2: Roadmap route and information architecture (in progress)

**Files:**
- Create: `web/app/(marketing)/roadmap/page.tsx`
- Modify: `web/lib/marketing/routes.ts`
- Modify: `web/components/marketing/marketing-header.tsx`
- Modify: `web/components/marketing/marketing-footer.tsx`
- Modify: `web/app/marketing.css`
- Test: `web/tests/e2e/audit/strategy-labs-marketing.spec.ts`

**Interfaces:**
- Add the static `/roadmap` route using the current App Router page convention.
- Expose it from the top-level marketing navigation and footer. Keep the header within seven primary items and preserve existing URLs.

- [x] Add a failing browser assertion that `/roadmap` is reachable from navigation and presents all three statuses with the planned live/multi-account concepts.
- [ ] Run the assertion. The isolated Playwright profile is blocked because its expected Chromium binary is missing; use the connected Playwright MCP for browser verification and do not install an unreviewed browser package.
- [ ] Implement a semantic, responsive status ledger using existing tokens and actual route links; do not use disabled pseudo-controls.
- [ ] Re-run the browser test.

### Task 3: Strategy Labs positioning, workflow and objections

**Files:**
- Modify: `web/app/page.tsx`
- Modify: `web/components/marketing/homepage.tsx`
- Modify: `web/components/marketing/workflow-section.tsx`
- Modify: `web/lib/marketing/content.ts`
- Modify: `web/components/marketing/faq-accordion.tsx`
- Modify: `web/app/(marketing)/how-it-works/page.tsx`
- Modify: `web/components/marketing/marketing-header.tsx`
- Modify: `web/components/marketing/marketing-footer.tsx`
- Modify: `web/lib/marketing/metadata.ts`
- Test: `web/tests/e2e/audit/strategy-labs-marketing.spec.ts`

- [ ] Add failing acceptance assertions for the provided headline direction, Simulation-only notice, six workflow stages, paper/live availability caveat, future multi-account caveat and valid `/lab`, `/historical-replay` and `/roadmap` CTAs.
- [ ] Run the test and confirm the current shorter headline/workflow and missing roadmap fail it.
- [ ] Update public marketing identity and copy. Keep the authentic in-product preview label Strategy Lab. Replace outdated statements that say paper sessions are simply “in development” with the verified experimental-backend/no-public-workflow wording.
- [ ] Re-run acceptance checks and verify metadata and links.

### Task 4: Visual, motion and responsive verification

**Files:**
- Modify only the relevant selectors in `web/app/marketing.css` and the already-existing `web/components/marketing/marketing-motion.tsx` if a demonstrated issue requires a fix.
- Test: `web/tests/e2e/audit/strategy-labs-marketing.spec.ts`

- [ ] Capture the current state and the completed state at the same 1440×900 and 390×844 browser viewports.
- [ ] Exercise roadmap navigation, mobile menu, playback, and reduced motion; verify content remains visible with motion disabled.
- [ ] Check 1440, 1024, 820, 768, 390 and 320 widths for overflow, clipped copy, status-column collapse and usable tap targets.
- [ ] Fix only demonstrated defects and re-run the affected assertions.

### Task 5: Quality gates and handoff

**Files:**
- Modify: `docs/marketing/task-plan.md`
- Modify: `docs/marketing/capabilities.md`
- Modify: `PROGRESS.md`
- Modify: `DECISIONS.md` only for verified, durable direction changes.

- [ ] Run web typecheck, lint, relevant Vitest and Playwright tests, production build, the fresh Web Interface Guidelines review, WCAG 2.1 AA checks and the Impeccable detector.
- [ ] Run the design-taste gate and review each produced screenshot before sharing it.
- [ ] Run root `pnpm check`; distinguish inherited/unrelated failures from failures in the changed marketing paths.
- [ ] Update verified claims and mark unchecked gates honestly. Do not stage or commit unrelated paths.

## Current site map

```text
Home (/)
├── Product (/product)
├── Features (/features)
├── How it works (/how-it-works)
├── Roadmap (/roadmap)
└── Learn (/learn)

Footer: replay, methodology, FAQ, access, privacy, terms and risk disclosure.
Primary CTA: /lab. Secondary CTA: /historical-replay.
```
