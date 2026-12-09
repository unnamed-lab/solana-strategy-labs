# Animated Backtest Replay

## Goal
Audit the current system and report the Milestone 1 implementation plan before
architectural changes, then implement replay as a presentation layer over the
existing deterministic engine in small verified milestones.

## Phases
- [x] M1: architecture, persistence, chart and provenance audit; exact plan and interfaces.
- [x] M2: replay event contract and minimal authoritative engine instrumentation.
- [x] M3: deterministic controller, playback, stepping and seeking.
- [x] M4: progressive candles, cursor-bounded indicators and trade overlays.
- [x] M5: account snapshots, evidence panel, timeline and metrics.
- [x] M6: Runs, Reports and Lab entry points.
- [ ] M7: complete remaining performance/accessibility/private-session checks and full repository gate. **In progress**

The earlier New Run and strategy interaction work is paused, not discarded.
Its unfinished files remain in the working tree; it is not part of M1 delivery.

## Constraints
- Work on main in place. Other working-tree changes are not ours to discard or stage.
- Real native dialog primitives and existing tokens/icons. No new component library.
- No live CoinGecko requests. Use cached data or labelled synthetic fixtures.
- Fixture selection must never be reported as execution.
- No architectural or engine changes before the M1 report.
- No second engine, inferred fill ordering or fabricated missing replay evidence.
- Stored run results are immutable. Cache-only reads must verify the original dataset.

## Errors encountered
- New Run submission failed client validation: summary leverage and stored account leverage differ in the synthetic fixtures. Read the manifest account settings, not a result summary.
- Playwright MCP is not exposed in this session. Use installed Playwright with Chrome; do not claim an MCP pass.
- The dev server was cancelled by a harness restart. Restart before browser checks.

## Historical replay UX overhaul, 8 Dec

- [x] Audit: route, engine-to-sidecar flow, contracts, lightweight-charts 5.3, shared shell and tokens.
- [ ] Layout and synchronised chart/context selection. **In progress**
- [ ] Chart modes, density, recorded indicators and selected-trade annotations.
- [ ] Consolidated transport, lifecycle, readable rule evidence and event filters.
- [ ] Integrity, bounded loading, engine parity and regression tests.
- [ ] Browser, responsive, accessibility and full build checks; record actual outcomes.

Direction: Operate. Preserve Instrument Sans, forest/lime tokens, six-page shell,
rounded 16px surfaces and simulation-only status. Chart-first workspace with a
compact metric strip, one transport and an independently scrollable context rail.
No new chart library, engine, dependencies or network market-data requests.

Two independent reviewers found parity/admission and loader integrity gaps. They
own bounded backend and loader fixes. Main owns layout and context integration;
chart work is delegated with separate file ownership. Partial exits and venue
submission acknowledgements are not engine capabilities and will not be fabricated.

## Locked reference pass, 8 Dec

Authoritative comp: `docs/ui-design/Neon Solana Historical Replay Dashboard.webp`
(1672 by 941), supplied directly by the owner. Match its workspace geometry,
eight cards, toolbar, compact transport, independent right-hand panels and lower
equity/timeline row. Preserve recorded data rather than copying example numbers.

- [x] Reference layout, context panels and chart chrome implemented; exact visual sign-off remains open.
- [x] Browser interaction and screenshot comparison against the supplied comp (not a pixel-exact acceptance).
- [x] Session revalidation and independent chunk content verification implemented and unit tested.
- [ ] Complete full quality gate and fix actual regressions.
- [ ] Separate replay commits superseded by parallel integration commit `50d71d5`; do not rewrite history.
- [ ] Record exact evidence, outstanding limits and local commit hashes. No push.

## Resume checklist, 9 Dec

- [x] Fix and regression-test rapid-seek chart feedback.
- [x] Finish compact transport and event timeline (delegated, bounded file ownership).
- [x] Run replay suites and browser acceptance, including rapid seeks and responsive states.
- [ ] Run full checks and independent milestone reviews; record any unrelated blockers. **In progress**
- [ ] Update evidence and state documents, then commit verified replay slices locally. No push.

Current evidence: 399 web replay tests; 253 backend replay tests; production build
and full web ESLint pass; local Chrome acceptance at seven widths passes. Default
full web gate has Lab first-paint timeouts (33 tests pass with a 15-second budget).
Root backend recorded 1,086 passes and one history-provider expectation failure;
the corrected expectation passes separately. No clean root gate is claimed.
See `docs/implementation/ANIMATED_BACKTEST_REPLAY.md` for remaining R7 limits.
