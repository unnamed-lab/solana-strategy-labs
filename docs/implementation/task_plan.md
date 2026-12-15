# Argus replay and market structure | 13 Dec 2026

- [x] Trace simulator, replay, detection and chart; reproduce in sandbox and record diagnosis before fixes.
- [x] Establish contracts and tests for causal history. First three regressions green. Review found unbounded samples in the projection at 63; fourth regression red then green, 84 tests with chart-data.
- [ ] **In progress** Extend shared candle analysis and diagnostics, verify elapsed history and truth isolation.
- [x] Render reached trade history, controls and inspection in replay. Verify rendered result in browser lane below.
- [ ] Connect automatic structures, filters, event navigation and diagnostics on both surfaces.
- [ ] Run reviews, backend/web and browser checks; inspect evidence and report limitations.

Constraints: work against the current files, no commit, no provider spend. See notes.md.
Restart interrupted first browser verification; underlying ports remained active. Full replay suite hit 180s on default workers, rerun with two.
Cold Next compilation exceeded the first navigation timeouts. Waited for mounted chart and verified the response. The 21st component retrieval quota is exhausted; retain the existing controls. Temporary Next type includes for 3173/4/5 need removal.

# Paper trading: forward sessions, 13 Dec 2026

- [x] M1: SQLite v4 upgrade, repeat open and future schema refusal: 2 passed. The roadmap had only a table row for Task 2; added its heading for the task runner.
- [x] M1: Saved snapshot, initial cash, owner isolation, events and lifecycle. 175 focused tests passed before the review additions.
- [x] M1: PostgreSQL 17 v4 import, rollback and reinstallation in the isolated cluster. Old layouts missing nullable columns failed, then passed after the COPY fix.
- [x] M1: Review follow-ups done 14 Dec: controls/ownership/corruption cases, populated PostgreSQL restore, session-scoped fills and keyed corrections. 184 focused + 77 rerun + 2 PG drills passed; independent review ready-to-commit. Committed and pushed on owner's instruction.
- [ ] **Next:** Fresh full `pnpm check` on the committed tree, then M2 only behind its admission and feed gates.
- [ ] M2: Drive the shared engine with warm-up and entry eligibility. Publish new evidence and the cursor together; test accounting and replay parity.
- [ ] M3–7: Gate provider access, foreground progress, owner API and browser surfaces on the preceding checks. Record staging prerequisites and limits.

Use the existing edited checkout. No commits or pushes, developer database writes or provider spend. PowerShell rejected a brace-expanded path in the initial status query; explicit paths worked.

# Paper trading: continuity first, 13 Dec 2026

- [x] M0 evidence: traced the execution, worker, storage, authorisation and browser paths. Compared the synthetic append on archived 970116c and the 0.9.0 working tree.
- [x] Record the evidence, narrow design, roadmap and verification matrix in the four paper documents. Independent design check clarified the multi-pool start boundary, pending verification and gap policy.
- [x] Capture the failing regression, apply the smallest safe correction, and verify persisted history, restart, control and duplicate/correction behaviour. First integrated run: 143 passed. Two independent reviewers identified five additional failing cases, fixed and included in the final verification.
- [x] Reviewed the diff and recorded verification and release limits in the paper roadmap. 148 focused and 1,846 total backend tests passed. Separate worker/API process restarts passed. The first manual process harness missed a parent `json` import, corrected before verification. `pnpm check` stopped at web TS2353 in the unrelated `synthetic-replay.test.ts:182`. No commit.

Constraints: keep this working tree's unpublished engine and database changes intact. Isolated offline tests, no provider spend, commit or push. See notes.md for findings.

Checks: combined baseline timed out after 120s. Split offline runs: 115 tick/store/execution and 20 paper API tests passed (Starlette/httpx warning). Expected red probes: legacy `poolEnded` mutation; current `DELETE FROM paper_trades` on the next tick.

Interim checks: 180s timeout on the first store/tick rerun, then 33 passed. Fixed the verification heartbeat comparison, separated settlement-grace events from corrections in the test, and corrected mixed line endings and the optional difference annotation. A concurrent public access test edit stopped early repository checks at formatting/typecheck; later rerun reached the paper checks. No unrelated files changed to clear a gate.

# Public evaluation, 13 Dec 2026

- [x] M0: two read-only reviews of browser identity and SQL; traced nine API connection sites and independent schemas, baseline 67 passed. Reviewed five deployment/security docs and plan.
- [x] M1 local: 29 imported tables, evidence verified, duplicate schema refused, 26 focused tests + PostgreSQL snapshot/queries passed. Both reviews addressed read-only batch/cleanup and documented import modes. Hosted restore still open.
- [x] M2: 40 access/auth/security checks, then 25 access/dataset checks and PostgreSQL smoke passed. Reviewed two reports: moved warm-up into the timed process and wrapped 429 in CORS. Mypy 200 sources, Ruff clean. Full lifecycle test scheduled M5.
- [x] M3 code: four Vitest cases, one grant/revoke/logout pytest, web ESLint and TypeScript passed. Reviewed login relay, cookie contract, missing-wallet and outage status. Browser verification remains M7.
- [x] M4: 86 offline client, ledger and web history tests passed after updating the mock transport and dispatch guard. Reviewed streaming, empty-cache handling and TTLs.
- [x] M5: two PostgreSQL integration tests passed. Second 720-bar run 11.724s; all 720 checkpoint equities matched. Runtime-role startup/read test passed. Reviewed grant and identity boundaries.
- [x] M6: two reviews. Fixed PostgreSQL row unpacking and verified a history read during a run. Runtime-role test passed: 6 baseline reads, 16 paired (median 40 ms, max 436 ms), concurrent history 55 ms, 200/409 in 13.178 s, daily cap 429 with Retry-After. Parent CPU 1.2s. Two clients maximum.
- [ ] **M7 in progress:** runbook, complete checks, independent review, release decision and changed files. `pnpm check` passed (1,831 Python, 1,037 web, 8 web skipped; production build passed). Missing headless shell prevented default Playwright launch; rerun with installed full Chromium.
  - [x] Cold PostgreSQL backup: 1,767 matching files. Restored to a distinct directory/port. Fresh Python process verified original payloads and access, approved sample export and all replay checkpoints.
  - [x] Signed production-build Chromium journey passed: run_51e5fc0a1b9e275d, 1/3 allowance and sign-out. SQLite audit 31/47 passed, failed cases rerun after isolating schema writes and updating stale selectors.
  - [x] Documented configuration, cutover, quotas, grant/revoke, cost and test outcomes in `docs/deployment/PUBLIC_EVALUATION_RESULTS.md` and linked guides. Reviewed files; batched writes passed 10 tests and a 14.100 s restricted-role judge run. Separate operator provisioned and revoked the grant.
  - [ ] **Browser regressions in progress:** resolve 12 remaining SQLite browser cases with the verified cache, including Universe selection/interval fidelity, narrow viewports and builder validation.
  - [ ] Repeat combined lint/check on stable tree, verify hosted database, restore and ingress with approval. Decision: hold.

Errors: Docker daemon unavailable; no PostgreSQL on PATH. Use an isolated local binary. Preserve the current branch and all edits, no commit or push. No hosted credentials or hosted target supplied.

Review: v4 private copy now retains accounts/grants/job history/usage (empty target import test passed). Child has its own monotonic watchdog (test passed). Next normalises 127.0.0.1; use SITE_URL for both browser checks and forwarding. Nine focused Vitest checks passed. SQLite read blocked behind an active writer on every-request schema upsert; moved init to lifespan and observed green writer-held read test.

# Historical execution integrity, 13 Dec 2026

- [x] 0: Reproduce with golden bars, verify legacy behaviour and capture baselines.
- [x] 1: Red/green costs, causal capacity and exit failure ledger (128 focused passes).
- [x] 2: Mark terminal inventory, reconcile costs, replay and paper prefixes. Full gate pending.
- [x] 3: Version and preserve stored runs, update methodology and feature matrix.
- [x] 4: Opened a cache-validated SOL/USDC example, 720 bars, and ran it in the browser.
- [ ] 5 (in progress): Offline suites, review, checks, build, local browser and evidence.
  - [ ] User acceptance target: play 50,000 frames and 200,000 events in a single timeline with streaming verification, rate-limit handling and no manual section selection.
  - [ ] Replay `run_69232d96c3999895` at localhost:18360: browser rejects 17,568 frames, 71,323 events, 112 chunks, 107,395,580 bytes. User requests a single timeline. Verify progressive playback across chunk boundaries and final equity.
  - [x] Profile SOL/USDC, 15m native, six calendar months. Verify 17,568 timestamps.
  - [x] Close review gaps: short sizing, protective stops and deferred liquidation (200 tests passed).
  - [ ] **Self-service pool history (user request):** Web users select a market or paste a Solana pool address, choose the execution interval and period, then load missing history without an operator CLI or Python script. Reuse the server cache, enforce request and quota limits, and state exactly how much history CoinGecko provides.
    - [x] Add a bounded, session-protected missing-history request using existing CoinGecko ingestion. Batch SQLite candles, provenance and coverage atomically. Never force-refresh existing data.
    - [x] Provide the browser controls, loading and recovery states, precise dates, gap/quality blockers and validated fingerprint before running. Keep provider keys server-only.
    - [ ] Verify cold load, cache reuse, unsupported timeframe, insufficient coverage, provider failure and quota refusal. Update setup, product claims and runbook.
  - [x] Browser run `run_69232d96c3999895`, $1,000 to $907.55, export hash and 348 unique fills reconciled. Exact replay from cache passed.
- [ ] 6: Prepare the five-trader research protocol and follow-up log.

# Product evolution audit and contest milestone, 11 Dec 2026

## Final verification continuation, 12 December 2026

- [x] Rerun production browser acceptance and isolate the
  unfinished root-gate failure, without provider requests or source-cache writes.
- [x] Repair confirmed regressions and run focused regression checks; remaining
  integrated acceptance is blocked by timeout, concurrent changes and live evidence.
- [ ] **In progress:** refresh `docs/ai-strategy/VERIFICATION.md` with terminal results, then commit
  only if every mandatory gate passes. No push; preserve concurrent chart work.

Previous continuation completed the production build after the Lab metadata and
synthetic viewport fixes. Full acceptance is not yet established. Latest runs:
`.cache/continuation-browser-all.log`, `.cache/continuation-backend.log`.

Current user request supersedes the older replay-only scope below. Preserve all
pre-existing dirty files. No push, purchase, credential display or live trading.

- [x] Phase 0: trace architecture, inspect references and browser, verify provider documentation (limitations recorded).
- [x] Record baseline audit and evidence-based prioritised roadmap, reusing existing reports.
- [ ] Implement the highest-priority bounded CoinGecko pool research gap. **In progress**
- [ ] Execute focused and root gates, browser journey and independent reviews.
- [ ] Update progress and decisions, commit only owned verified changes if gates pass.

Evidence notes: `docs/audit/PRODUCT_EVOLUTION_NOTES.md`. Existing audit artefacts
are uncommitted prior work and must not be relabelled as new verification.

---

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
