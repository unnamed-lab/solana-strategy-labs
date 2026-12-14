# Strategy Labs marketing website

Kind: software. Mode: Persuade. Existing forest/lime brand and Instrument Sans.

## Work queue

### Approved polish continuation, 12 December 2026

- [x] Reproduce hero/roadmap spacing defects and apply the
  smallest correction, with a browser regression for any changed behaviour.
- [ ] **In progress:** apply the owner's expanded typography brief: self-hosted
  Onest Variable for prose, Geist Variable for financial data, and Geist Mono
  only for code/identifiers. Shared tokens, no palette/logo replacement.
- [ ] Check `/` and `/roadmap` at 1440, 1024, 820, 768, 390 and 320px;
  exercise real CTAs, replay choices, navigation, keyboard and reduced motion.
- [ ] Run focused tests, typecheck, lint, production build, root `pnpm check`,
  design detector, accessibility and fresh web-guidelines reviews.
- [ ] Close independent reviews and update evidence/status notes. Commit owned
  marketing work only if all required gates pass. Never push.

Scope approved by the owner in this session: bounded polish and verification,
then expanded explicitly to editorial marketing typography and shared app font
roles. Preserve Strategy Labs marketing / Strategy Lab workspace naming
and all current availability labels. Continue in place on the existing feature
branch to retain the supplied uncommitted implementation; do not move, reset or
stage other work. Session evidence lives in `.cache/marketing-polish/`.

Checks share the existing `Homepage`, `MarketingPageHeader`, `/roadmap` and
`marketing.css` interfaces. No new dependency, live provider request, backend
change or public workflow is authorised. Existing implementation/status tasks
below are updated only when freshly verified, not from the handoff alone.

Typography implementation: extend `web/app/layout.tsx`'s existing local loader;
add licensed variable assets and provenance in `web/app/fonts/`; define shared
prose/data/code roles in `web/app/globals.css` and marketing scale tokens in
`web/app/marketing.css`. Bind existing numeric utilities and chart containers to
the data role without changing chart geometry. Keep app sizes/density unchanged.
Desktop hero uses 76–96px Onest at weight 500, line height 1.02 and -0.055em
tracking, with the second phrase in existing muted ink; smaller viewports wrap
naturally. This explicit brief supersedes the earlier <=900px preview assertion
if the larger headline requires more depth; retain honest full preview content.
Verify actual rendered glyph fonts, variable weights, font requests, all seven
app areas, replay interactions and six responsive widths. No warm light chapter
is required: retain the coherent existing forest surfaces for this pass.

- [x] A. Audit routes, capabilities, evidence, assets; baseline root gate launched.
- [x] B. Positioning, page-specific content and claims matrix.
- [ ] **In progress: C. Scoped marketing system** and homepage composition.
- [ ] D. Complete responsive homepage and deterministic replay demonstration.
- [ ] E. Supporting product, feature, workflow, replay, methodology, FAQ and trust pages.
- [ ] F. Browser, accessibility, SEO, responsiveness and production verification.
- [ ] G. Independent reviews, final refinements and delivery evidence.
- [ ] Current continuation: `strategy-labs-positioning-plan.md` adds the approved
  brand correction, three-status roadmap, six-step workflow and honest future
  capabilities. Current route remains `/`; current workspace remains `/lab`.

## Boundaries

- Preserve all pre-existing working-tree changes. Lead is the only writer.
- No engine, trading, ingestion, wallet or result changes. No provider calls.
- Marketing routes live outside the operational workspace shell.
- Existing product tokens, fonts, charting library and icon set remain authoritative.
- Public demonstrations use labelled deterministic synthetic fixtures, never cached market data.
- No pricing, customer counts, testimonials, regulatory claims or third-party tracking.
- No push. Commit only owned paths after the full project gate passes.

## Tooling

Available local tools: read, glob, grep, patch, shell, question, skill, subagent,
webfetch, websearch and execute. Read-only Explore and Free-review, bounded General
workers are available. At most two children; no child delegation.

Connected MCP servers: 21st (component references and checks), Hugeicons (existing
icons), Playwright (real-browser verification), CoinGecko Docs (documentation,
not live data), OpenCode (session/worktree tools), Web3Auth (not needed).
No live CoinGecko market-data MCP or generic library-docs MCP is exposed.

Existing skill catalogue supplies design-taste-frontend (lead), impeccable
(context/design review), frontend-design-guidelines (craft), animation-systems,
accessibility-testing, web-design-guidelines, no-ai-design-slop, next-best-practices,
SEO, CRO and screenshot workflows. Use existing skills, not installs. Existing
brand.md means no new palette wizard. No project skill or plugin installation.

Verification: root pnpm check, web tests/typecheck/lint/build, Playwright MCP at
1440/1024/820/768/390 plus 320 overflow, marketing link crawl, keyboard, reduced
motion, demo transport, metadata, console/network, accessibility and screenshots.

## Initial risk register

- Large inherited dirty tree. Record baseline failures and never stage others' work.
- Existing root layout wraps every route in AppShell. Audit found direct imports
  of app page modules in tests. Keep their paths; use an explicit marketing-path
  shell boundary that defaults to the unchanged operational shell.
- UI reference mockups are visual references, not proof of product behaviour.
- A working backend capability does not automatically mean a public UI flow exists.
- Canonical production origin and commercial/legal entity are not defined yet.
