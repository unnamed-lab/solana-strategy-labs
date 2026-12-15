# Strategy Labs typography refinement implementation plan

> Execute in this session using `executing-plans`, with the lead as the only
> writer and bounded independent read-only reviews. Preserve inherited changes.

**Goal:** Apply the owner's Onest/Geist brief without changing product behaviour,
palette, logo, financial values or the compact trading workspace geometry.

**Architecture:** Retain Next.js 16.5, React 19 and Tailwind v4. Extend existing
`next/font/local` infrastructure with three licensed variable fonts. Use shared
prose, data and code tokens; existing financial utilities and chart boundaries
consume the data role. Marketing alone gets an editorial display scale.

**Spec:** Owner's “Strategy Labs: Premium Typography and Brand Refinement” brief
in this session, following `strategy-labs-positioning-plan.md`.

## Constraints and approaches

- Chosen: self-host official Google Fonts Latin variable WOFF2 assets, preserve
  OFL notices and record source URLs/checksums. No package or build-time network.
- Rejected: remote browser font CSS (privacy/build reliability) and a font npm
  package (unnecessary dependency). Do not reuse Oren assets, copy or CSS.
- Onest prose, Geist financial data with tabular numerals, Geist Mono only for
  code/identifiers. All use `100 900`, normal style, local adjusted fallback.
- Preserve forest/lime, dark terminal, existing font sizes in app screens,
  simulation-only claims, planned status and synthetic evidence labelling.
- Desktop display: clamp within approximately 76–96px, 500 weight, 1.02 leading,
  -0.055em tracking. This explicit brief overrides the craft floor's -0.04em limit.
- Keep approved copy. A muted second hero phrase is typography, not a new claim.
- No provider request, data mutation, dependency install, push or remote action.

## Review focus

- Prose leaking into canvas chart labels despite CSS tokens.
- Numeric utilities accidentally overriding a deliberate code/identifier role.
- Missing currency/sign/arrow glyphs silently using fallback fonts.
- Font-ready timing changing canvas metrics after the first chart draw.
- Large headlines or longer body metrics overflowing navigation, tables or 320px.

## Tasks

- [ ] **In progress: shared font roles.** Add browser assertions for actual loaded
  Onest/Geist faces, observe failure, add licensed assets and local loaders, then
  shared CSS role tokens. Verify variable 450/500/550 weights and actual rendered
  font names, equal digit widths and no third-party font requests.
- [ ] **Marketing hierarchy.** Refine header, homepage phrase blocks, supporting
  copy and preview spacing with shared role scale. Preserve all content/actions.
  Existing 900px preview containment test is superseded by explicit larger hero;
  replace with editorial typography and non-overlap assertions, not hidden data.
- [ ] **Financial charts/application.** Bind chart canvas/SVG/readouts to shared
  data role. Keep interactions, scaling and sizes. Test relevant existing chart
  suites and actual Lab, Runs, Strategies, Universe, Reports, Settings, Replay.
- [ ] **Verification and documentation.** Six widths, keyboard/menu/CTAs/replay,
  reduced motion, cache empty/loading/error/long content, axe AA, fresh guidelines,
  detector and taste gate. Run focused/full tests, lint/typecheck/build/root gate.
  Independent code/security/test-gap/accessibility reviews, then update DESIGN,
  brand, decisions and progress. Commit only owned work after required green gates.

## Evidence

Baseline typography: Instrument Sans only, no Onest/Geist package or assets.
Oren inspected in a separate browser context: Onest 500, -0.06em, compact leading,
muted second phrase. Reference is restraint/typographic relationships only.
21st comparison: Privy hero versus Novo and Increase. Only phrase-level tone and
copy/action grouping inform this pass; no reference code/assets copied.
https://21st.dev/community/sites?site=www.privy.io&section=02-section

Session logs/captures: `.cache/marketing-polish/` and `.playwright-mcp/` (ignored).
