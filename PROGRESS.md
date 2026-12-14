# Progress

Historical notes. Resume from [current state](docs/implementation/PROJECT_STATE.md), [task ledger](docs/implementation/TASK_LEDGER.md) and [session log](docs/implementation/SESSION_LOG.md). These supersede older next actions, gate results and commit instructions below.

## State

### Synthetic formation replay and captures, 13 December 2026

- The isolated Synthetic Market Lab generated seed 42 at native 15m: 17,568
  candles, `candle-formations/1.1.0`, 195 structurally confirmed events. The
  browser report identifies the synthetic candle hash and exact frame/event IDs.
- Headless Chromium at 1600×900 captured candle 2257 forming, 2258 confirmed,
  2262 invalidated, plus ascending triangle candle 2390 and descending channel
  candle 16855. At the confirmed wedge close the inspector time matches
  `known_at_ts`, both boundaries are solid and frozen, and the formation label
  agrees. Rewind clears selected and reached overlays. Captures are ignored under
  `.cache/playwright/confirmed/`; they use generated data and no provider.
- Web Vitest, the focused formation/API suites, Ruff and strict mypy pass. The
  full current-checkout `pnpm check` stopped before tests at unrelated SIM117 in
  `backend/integration_tests/test_paper_forward_migration.py:105`; run it against
  the isolated feature snapshot before committing. Real-market accuracy is not
  measured. Full app accessibility and independent review are not complete.
- Next: verify the feature-only patch, review the staged diff, then commit only
  the formation research feature. Do not include ongoing API, paper, editor,
  chart-drawing or indicator-colour work.

### Public evaluation, 13 December 2026

Local PostgreSQL 17.9 migration, recovery, SIWS login, signed browser backtest, judge API run, owner isolation, replay and two-client checks passed. Public cutover is on hold. See [results and changed paths](docs/deployment/PUBLIC_EVALUATION_RESULTS.md). Next: (1) isolate the 12 remaining SQLite browser failures, (2) repeat full checks on a stable source snapshot, (3) verify an approved private Supabase staging project, TLS and grants, (4) rehearse hosted restore and ingress limits, (5) verify the judge checklist before requesting release approval. No live provider calls or production changes for this work.

### Paper continuity: first correction, 13 December 2026

- Reproduced the synthetic `poolEnded` mutation on `970116c` (engine 0.8.0).
  The existing working 0.9.0 marks unsold inventory. The paper store now checks
  and appends history, rather than deleting even identical closed trades.
  Creation and refresh use the same close plus 15s cutoff. The existing SQLite
  worker rechecks state before staging, publishing and recording an error.
- 148 focused offline tests passed. Five fresh worker processes matched the
  uninterrupted reference exactly. Two FastAPI test processes preserved paused
  state, ID, equity and candle time. Backend lint, typing and boundaries passed.
- `pnpm check`: 1,846 backend tests passed and scans clean. Blocked at web
  typecheck by TS2353 in `web/tests/lab/synthetic-replay.test.ts:182`
  (`SyntheticVisibility.confirmed`). No web build or browser acceptance. No commit.
- [Audit](docs/implementation/PAPER_TRADING_CURRENT_STATE.md), [design](docs/architecture/PAPER_TRADING_DESIGN.md),
  [roadmap and checks](docs/implementation/PAPER_TRADING_ROADMAP.md), [offline reproduction](docs/implementation/PAPER_TRADING_TEST_PLAN.md).
  No provider spend or migration. Keep current public copy and router restrictions.
- Next: (1) version the forward snapshot and saved revision, (2) add stable
  execution event IDs and a durable processing cursor, (3) enforce warm-up and
  paused/stale entry eligibility in the shared engine, (4) prove a budgeted
  fresh-data path on the target host, (5) enforce owner-scoped API admission
  before wiring Lab and Runs. Hosting, browser and public acceptance are open.

### Active handoff: self-service web history and execution integrity, 13 December 2026

- **User priority:** Select a market or paste a Solana pool address in Lab, choose interval and period, load missing CoinGecko history without a CLI, then validate and run. Reuse cached candles and enforce request limits. Provider coverage determines how far back each pool can be tested. See `task_plan.md` before resuming.
- **Acceptance:** $1,000 initial equity, six calendar months of native 15m SOL/USDC, EMA 20/50 spot starter. Address `58oQChx4yWmvKdwLLZzBi4ChoCc2fqCUWBkwMihLYQo2`. Verified `[1781336700,1797147900)` has 17,568 consecutive bars, zero flags and gaps; fingerprint `6e7873a19ae92720a5cc7245f965da1b628194aedcdb90c48c23b07321be0558`. The history import timed out during row-by-row autocommit; the original 18 responses were recovered against ledger evidence and the final three days loaded in one additional call. Do not refetch this range.
- **Next:** 1. Atomic ingestion and bounded guest POST. 2. Lab selection/address, period and interval form. 3. Run the requested experiment through the web in an isolated cache copy; reconcile export and evidence. 4. Verify backend, frontend and browser gates. 5. Write `docs/research/first-user-validation.md`. The 720-hour starter check is separate from the requested six-month experiment.
- Keep working-tree edits intact. The user explicitly prohibits commits/pushes. API credentials stay in server configuration only.

### Synthetic continuous boundaries and geometric evidence, 12 December 2026

- Root cause: shared SVG dashed every boundary and dotted every interpolated bar;
  default playback kept superseded lines and all swing labels. Fixed with solid
  clipped strokes, no sampling dots, bounded relevance, independent controls and
  synchronised reached snapshot inspection. Stable dataset frame identity and
  opt-in tail following preserve zoom/pan. Other dirty work remains untouched.
- Separate experimental candle-only geometry recognises triangles, wedges,
  channels, levels, directional trendlines and four reversal morphologies. Strict
  production pivots, ATR/bar tolerances and append-only lifecycle snapshots.
  Original resistance detector/benchmark and synthetic labels remain unchanged.
  Rules: docs/implementation/formation-rules.md and reversal-rules.md.
- In progress: final root gate/browser regression. Earlier full web: 943 passed,
  eight skips; typecheck, targeted lint and production build passed. Focused
  backend integration completed; later formation/reversal suite 112 passed.
  Independent frontend findings fixed; backend reviews found no confirmed defect.
- MCP browser: real six-month generated data, selected rising wedge, solid lines,
  zero boundary dots, labels/swings/forming controls and rewind exercised; zero
  document overflow at 1440/1024/820/768/390/320. No console error. Full AA or
  real-market pattern accuracy not claimed. No push or commit yet.
- Next: complete root gate; close browser regressions; record final evidence;
  add benchmarked flag/pennant pole rules later; curate independent multi-family
  truth before making recognition-accuracy claims. Plan: synthetic-overlay-plan.md.

### Stable chart series styling, 12 December 2026

- Fixed separate list-index Lab and sorted-slot Replay colour paths with a
  shared semantic registry. Distinct EMA/BB/RSI/stochastic outputs, exact legend
  colours/patterns, custom-style preservation and tested light-surface variants.
  Optional low-opacity Lab band fill is off by default. No engine/data changes.
- Final full web suite with one worker: 924 passed, eight skipped. All 16 new
  colour tests pass. A prior two-worker run hit an unchanged candle-route cold
  import timeout; its 17 tests passed alone, then the entire suite passed without
   changing deadlines. Typecheck, targeted lint and final production build passed;
   root gate subsequently passed: 1,550 backend tests, 937 web tests, eight web
   skips, lint/typechecks, secret/boundary scans and production build.
   Independent code/security/test-gap
  reviews identified legend and theme annotation mismatches, now addressed.
- Playwright MCP drove the actual Lab/Replay components in an explicitly
  synthetic fixture harness; exact canvas colours, theme switches, add/remove,
  reorder, rewind, modes, oscillator toggles and keyboard inspection exercised.
  Automated browser regression passed at six widths including 390 and 320px,
  with no console/page/request errors. QA route is temporary and removed.
  Existing fixture-mode Universe chart rendered too. Real saved-run research
  flow and full WCAG/screen-reader audit remain unverified. No provider calls.
- Details and repeatable commands: `docs/implementation/chart-series-styling.md`.
  No push. Existing unrelated working-tree changes are preserved. No isolated
  chart commit: the shared price-chart file includes pre-existing drawing and
  research changes that this task must not stage as its own.

### Public history recovery and final gate, 12 December 2026

- Latest production rerun: history recovery fully passed again. Backtest journey
  passed creation, execution, result reload and 87-row trade ledger, then reached
  report and exceeded the total 180-second deadline before export verification.
  No successful report-export or complete-browser-gate claim. Stop repeated broad
  retries under shared load; isolate/freeze the candidate and agree a measured
  long-journey budget before another attempt. Root gate still active; no commit.
  Evidence: `.cache/continuation-backtest-report.log` and its diagnostics stages.

- Engine correction now versioned 0.8.1. Reproduction refuses older execution
  versions without mutating their rows; original replay oracle unchanged.
  Independent execution/versioning review closed. Targeted replay/reproduce/
  loop/margin tests passed (130 progress dots). Production backtest completed
  after fill fix and reloaded; audit then hit an outdated ledger selector.
  Updated journey uses actual current table and report link. Rerun and fresh
  `pnpm check` underway. No complete gate or commit claimed. Focused web rerun
  exceeded a 300-second deadline; preserve its failed status, not a pass.

- Continuation: production recovery/save/reopen/backtest now passes, alongside
  delayed availability, legacy mismatch refusal and 3% imported sizing in Lab.
  Lab separates run metadata from visual caps and shows canonical rules rather
  than a misleading flat summary. Independent follow-up review found no remaining
  actionable defect in that bounded slice. New desktop/mobile captures inspected.
- Latest web checkpoint: 944 passed, eight skipped; lint/typecheck and production
  build passed. Fresh backend suite exit 0 predates final provenance/fill fixes.
  Former full root gate failed one ambient-Git allocation identity assertion:
  1,549 passed. Failed status now means unknown/dirty, allocation tests use fixed
  code state. Manifest/allocation suite: 23 passed. Full gate not yet green.
- Production backtest found overfilled notional after impact repricing, not a UI
  schema bug. Regression failed before a quantity cap to fillable/fill. Targeted
  engine/replay and backtest browser reruns in progress. No schema relaxation or
  recorded-ratio clamping. Synthetic UI is concurrently changing; preserve it.
- Bounded axe-core 4.10.3 checks on Lab configuration and editor market region
  have zero violations, with ARIA/contrast incomplete findings. Keyboard passes;
  full screen-reader conformance is not claimed. No staging/commit/push.

- Replaced the visitor-facing Python import instruction with available-history
  inspection, explicit exact UTC selection, retry/empty states and saved date
  metadata. Review shows the actual selected dates. No ingestion or provider
  request was added. Missing trailing cache coverage is named explicitly.
- MCP browser proved 4,400 verified SOL/USDC hourly candles, exact selection,
  validation, save and completed default-strategy run: 86 trades, final equity
  $9,543.02 in an isolated cache-only sandbox. Not a Hybrid v2 result or production
  database write. Six widths including 320px have no document overflow; keyboard
  disclosure works and controls are labelled. Full AA conformance is not claimed.
- Independent review is complete after inherited-model routing became available;
  the earlier free reviewer was quota-blocked. Three findings fixed and statically
  re-reviewed: unsupported history intervals, coarser/lag warm-up estimate and
  competing synthetic predictions. Authoritative backend compilation still gates
  execution. Benchmark version 1.0.1; no production detector change.
- Gate in progress, no staging/commit/push. Full web suite: 920 passed, eight
  skipped; Python scorer 23 passed and dataset suite 21 passed. Production build,
  typecheck, lint and mypy passed separately. Baseline root gate passed 1,548
  backend tests but lint encountered generated Next output and a real results
  try/JSX issue; narrow fixes applied. Latest full gate and isolated production
  browser audit are running. Canonical ledger: docs/ai-strategy/VERIFICATION.md.
- Concurrent chart-colour work is changing the shared tree/browser. Do not stage
  it or claim an immutable candidate. Automatic general history refresh remains
  unimplemented; deployment needs administrator-populated persistent coverage.

### Strategy editor JSON synchronisation, 12 December 2026

- Root cause reproduced in MCP browser: validation only staged a proposal while
  form and textarea displayed different names. JSON application now explicitly
  updates the entire supported builder in one reducer transition. Clean JSON
  follows visual edits, pending text is preserved and blocks save/run. Undo/redo
  includes ordinary edits; stable row IDs and functional nested edits prevent
  stale list updates. Native form labels now have explicit ID associations.
- Import/conversion and saved load compare engine meaning before accepting form
  settings. Unknown fields and valid but unrepresentable features are refused,
  never dropped. Pool/history/description/capital/costs remain separate metadata.
  All validation and export paths share the page's registry. Plan and controls
  contract: `docs/implementation/strategy-editor-sync.md`.
- Verification in progress. Root `pnpm check` stopped on 19 unrelated synthetic
  Python lint findings. Web suite with two workers: 848 passed, eight skipped;
  default-worker run had one unrelated cold-import timeout. Web production build
  and typecheck passed. Expanded E2E, independent review follow-ups and final
  accessibility checks are still running. No commit or push claimed.

### Price action specification library, 11 December 2026

- Product is Strategy Labs, not Argus. The owner authorised runtime continuation,
  with the six-item library acceptance checklist and commit first. Plan:
  `docs/implementation/price-action-plan.md`.
- Library under `docs/knowledge-base/price-action/`: universal lifecycle/data/time
  rules, algorithm/ML/annotation/strategy/testing contracts, parameter profile,
  source provenance, 154 required identities and generated family references.
  Entries are specification-only, not callable engine strategies or trained ML.
- Pydantic definition/observation schemas and deterministic assembler exist.
  Source scenarios are explicitly not executed detector tests. Independent Sol
  review found six specification contradictions; corrected with regression
  oracles. Separate experimental resistance detector: 52 focused tests passed.
- Free workers stopped on quota. The owner explicitly authorised GPT-6.1 Sol;
  model ID was resolved before resumed delegation. No silent provider escalation.
- All 154 required IDs are present once: market structure26, geometric44,
  candlestick44, support/resistance18 and advanced22. All remain specification-only.
  The 18 template areas map explicitly to schema fields in authoring-contract.md.
- Latest focused gate: 126 passed, including an isolated staged-index snapshot;
  ruff and strict mypy passed; assembler --check
  passed for all14 generated artefacts. Staged paths passed the secret scan and
  git whitespace check. Independent review findings are closed, including terminal
  lifecycle ordering and pivot-free range features. Root `pnpm check` is still
  running; no root pass or commit is claimed yet. No UI changed in this slice.
- Next five: close independent review; complete root gate; commit only library,
  foundation and matching state sections; add tested runtime families through the
  canonical engine; implement recorded drawing/playback then evaluate ML on
  held-out real data. No profitability evidence exists and no push is authorised.
- StockCharts' fetched page contained generic agent-directed query instructions;
  treated as untrusted page content and not followed. No private context sent.

### Requested demo recording, 11 Dec

- Recorded the real UI in an isolated cache-only SQLite sandbox at ports
  3135/8135. Strategy creation, save/reopen, market search and validation of
  2,187 verified hourly SOL/USDC candles were reached. No provider calls or
  developer database writes were made.
- Delivered local MP4: `.cache/playwright/2026-12-11T15-55-05-070Z-demo-54c8dca6/strategy-lab-demo.mp4`.
  ffprobe confirms H.264, 800 by 500, 25 fps, 101.24 seconds, 1,237,268 bytes.
  A sampled contact sheet was inspected. The recording ends with a backtest
  failure, not results. It is a partial walkthrough, not a submission-ready demo.
- Narrow recorder fixes use role-based comparison/strategy selectors and a
  bounded 180-second run-response wait. The extended attempt exceeded its shell
  deadline; no clean end-to-end pass is claimed. Production logs show a response
  status RangeError. Product remediation and a successful results/report take
  remain follow-ups. No commit or push from this recording task.

### AI strategy workflow slice, 11 Dec

- User explicitly authorised a local checkpoint exception despite the red gate.
  Two staged-only replay/access assertions failed and later database setups hit
  disk-full errors. The repaired working-tree production build completed, with a
  disk-full cache warning; root rerun hit unrelated price-action lint findings.
  Commit only the staged Copilot/builder slice. No milestone acceptance or push.
- Engine-derived AI specification with drift test, bounded JSON import/export,
  registry validation, flat ALL/ANY builder rules, proposal diffs, explicit
  apply/reject and session proposal undo/redo are implemented.
- `/strategies/new` Copilot uses seven direct browser provider families. No AI
  proxy, auto-save or auto-run. Optional AES-GCM IndexedDB credentials, explicit
  destination approval, memory-only messages and inspectable opt-in context.
- Focused tests: 114 passed; backend spec/persistence: 26 passed. Targeted lint/typecheck
  passed. MCP browser proved import reject/apply/undo, mocked external requests
  with no application writes, encrypted storage reload/delete, no console errors
  and no overflow at six widths. Live provider testing with a privately supplied
  replacement key was attempted: generation and connection probe returned no
  readable response. Unauthenticated Xingchi preflight returned 403 without CORS
  allow headers. Key/model validity and live generation are not established.
  Explicit retry identified the underlying policy: Chat Completions is retired
  (400, Responses required), and Responses refuses scripts/SDK/third-party chat
  clients (403). No bypass attempted. This host is incompatible with the current
  browser-direct Copilot unless the provider changes or grants permission.
- Independent reviews found header error leakage, stale cached vault keys and
  stale import proposals; fixed with regression coverage. A browser probe proved
  synthetic credentials no longer appear in HTML value attributes.
- Isolated AI E2E passed (Edge, copied cache, 3128/8128), including explicit save
  and no AI content in backend payloads. Initial shared-server checks were blocked;
  production-server E2E also passed privacy and cancellation/double-send. The
  backtest leg correctly refused cached hourly history missing 11:00 to 14:00 UTC.
  No coverage override, invented candle or provider fetch. Final root check failed
  one clock-sensitive paper-feed test (1,277 passed); isolated rerun passed
   unchanged. The next root check passed 1,278 backend and 791 web tests (eight
   skips), typechecks, lint and scans, then failed at Turbopack package resolution.
   A preview package-manager check had redirected 23 shared dependency junctions
   outside the web root. Those local links are repaired without changing package
   versions or build checks. The post-repair root rerun stopped on unrelated new
   price_action lint findings (I001 in __init__.py:3, E501 in detector.py:154).
   Those files were not changed/staged. Separate build verification is pending;
   no commit or push yet. Final prompt-bound regression
  is fixed/tested and independently reviewed; production rebuild passed. Full
  web suite: 791 passed, eight skipped. Final browser audit: two passed, one
  blocked, zero failed; safe history refusal is not a completed backtest/report.
- Remaining: persistent version journal/fork/restore, completed-run context UIs,
  experiment notes/branching, streaming/constrained JSON, storage/send race E2E and AA
  audit. Existing revisions/session undo are not a historical version journal.
- Next five: provide complete cached coverage for save/run/report; close the
  clock-sensitive root gate without weakening feed rules; finish storage-race E2E;
  finish accessibility/live provider checks with a privately entered rotated key;
  commit only verified owned work. See `docs/ai-strategy/VERIFICATION.md`.

### Research and replay continuation, 11 Dec

- Research-first Lab, verified cache-only pool eligibility and frozen completed
  charts are implemented; see `docs/implementation/research-workspace-plan.md`.
- Replay blockers fixed: bound browser timer cleanup, bounded/rearmed 30-day
  expiry, and the engine's null signal for recorded maximum-hold exits. No
  result, trace, owner or source checksum was rewritten.
- Browser: actual new run `run_53f6b21f99f61610` (2,187 candles, 45 trades) loads
  private replay. Play/pause, keyboard seek and the max-hold boundary work.
  Research invalidation, empty/error/retry, opt-in chart and six widths pass.
- Focused evidence: 410 replay tests, 33 research web tests, 32 research/dataset
  backend tests; web typecheck and mypy pass. Integrated `pnpm check` passed:
  1,278 backend tests, 784 web tests, eight skips, lint/typechecks, scans and build.
  Other overlapping executions hit cold-import timeouts under machine load;
  they were not represented as passing or used to relax the test deadlines.
  Impeccable has no findings. Screen-reader/axe checks remain unrun.
- Original run `run_2489d851d64335c5` is unchanged. Its guest cookie was lost
  when concurrent work reset the shared browser, so final browser proof uses the
  new run, not an access bypass. Existing private ownership stays intact.
- Concurrent builder, AI-strategy and end-to-end work is not owned by this slice.
  Independent replay admission paths are staged for a local commit. Broader
  research/builder changes remain uncommitted because they depend on shared
  uncommitted prerequisites. No push. Next: integrate owned builder/data/auth
  lanes, rerun the gate at that checkpoint, commit research, finish axe and
  screen-reader checks, re-open the original run in its owning guest session.

### Historical builder and searchable pools, 11 Dec

- Form builder, registry-backed indicator library, saved `builder/v1` settings,
  explicit history validation and frozen run datasets are implemented. Pool
  search is cache-only by pair, symbol, token/pool address and DEX; opt-in ranking
  prioritises non-stablecoin base symbols, then observed volume/liquidity maxima.
- Browser proof: 1,464 verified SOL/USDC hourly candles; saved/reopened strategy;
  `run_15493200c5bdb3f1` has 30 simulated trades and $9,647.15 ending equity.
  Frozen chart/ledger and Reports load. One-year daily history is correctly
  blocked at 225 available candles. Off-page linked pools, empty/error search,
  save locking, keyboard focus and six responsive widths were exercised.
- Root backend: 1,249 passed. Latest focused backend: 160 passed. Builder tests:
  11 passed. Web typecheck, lint and production build pass. Root web suite has
  670 passes, 8 skips and 3 failures caused by the unrelated existing removal of
  `<MarketBrowser />` in `web/app/lab/page.tsx`. This work did not restore it.
- No green root gate, commit or push. Reports' replay probe still returns 404;
  full screen-reader/automated accessibility verification remains open. Details:
  `docs/audit/REMEDIATION_SUMMARY.md` and `HISTORICAL_WORK_PLAN.md`.
- Next five: resolve the Lab page/test conflict with the owner; re-run root check;
  close replay availability probe; finish accessibility and component race tests;
  commit only the verified owned changes after green. Popular-token discovery
  stays separate and must verify Solana mints, never symbols alone.

### Prior Markets ingestion evidence

- Keyless top-100 crypto catalogue imports and configured-key daily Bitcoin
  imports have populated the local real-data cache (100 assets, 180 candles).
  Public Markets routes remain cache-only; no synthetic fallback was added.
- Fixed subagent review findings: operator CLI preserves sanitised provider
  advice, and paid quota remaining excludes keyless/cache activity. Regression
  coverage includes successful auto access, fallback authentication and ledger
  provenance, explicit-keyless refusal, CLI error codes, and budget output.
- Root `pnpm check` passed: 1,100 backend tests, lint, format, mypy, secret
  and boundary scans, web typecheck/lint, 661 web tests and production build.
  A later concurrent web run timed out on cold imports. The cache-selection
  tests now mock decorative icon catalogues only; 33 tests pass at the original
  timeout. Latest full web suite with two workers: 662 passed, eight skipped.
  A separate build retry was refused by the existing build lock; no lock removed.
- Fresh Playwright MCP: BTC daily candles, mobile instrument selection, missing
  hourly history and disclosure interaction verified. Closed Markets has no
  horizontal overflow at 1440, 1024, 820, 768, 390 or 320px. Evidence:
  `.playwright-mcp/markets-{desktop,mobile}-verified.png` (ignored, local only).
- Open gaps: only BTC daily history is seeded, not the other 99 crypto assets or
  hourly history. TwelveData is unverified. Opening the existing Solana workspace
  at 390px expands document width to 958px; the closed Markets view is unaffected.
  Legacy replay probe still returns 404. No full accessibility conformance claim.
- Next five: plan bounded imports for remaining crypto; add hourly coverage;
  verify TwelveData access/terms; fix expanded-workspace mobile overflow in its
  own slice; finish accessibility review. No push is authorised. Unrelated audit
  and UI work is preserved.

`pnpm check` is green: ruff check, ruff format check, mypy strict over `backend/src` and `backend/tests`, 615 tests, secret scan, boundary check. The `web/` half of the check is red in the other lane's uncommitted work, not in this one. Nothing is pushed.

The HTTP surface now exists for everything except paper sessions, wallet sign-in and anchoring. `POST /api/runs`, the runs list and detail, trades, equity, intents, risk events, both exports, reproduce, and the reference reads (health, the indicator registry, risk presets, universes, pools, candles) all serve the shapes the web contract validates. A run created over HTTP on the demo's 23 real pools produced the same result hash as the CLI run (`714c03a61abf`), which is the proof that the two entry points cannot drift: both call `engine/runner`. Two contract mismatches remain on the read routes and are written up in `web/BACKEND-REPLIES.md`: the required `fixture` marker on documents about real data, and the portfolio `allocation` document carrying `declaration` and `symbols`. The risk engine now enforces the daily and weekly loss limits, halts at the configured drawdown and logs every decision to `risk_events`, so the risk screen has real rows instead of an empty list.

The M2 and M3 lanes landed together in one slice: the rule compiler, the risk config and sizing module, the single-pool bar loop with the rulebook's intra-bar order, and their tests. The indicator registry then replaced the hardcoded indicator tables, so the DSL, the compiler and the generated reference all read one source. Universe discovery followed: pools are found by creation time through the megafilter, filtered locally so dead pools survive, frozen with a hash and stored in SQLite. The data layer (M1) is complete against fixtures, and it is now proven against the live API. The Analyst key works: discovery froze a 59-pool September universe in 3 calls, seeding put 5,950 real 15m bars across four long-tail pools into the cache (two of them nearly dead, one with 9 bars in total), a margin portfolio backtest ran on those bars with its splits and 1x/2x cost table, and `reproduce` matched its hash exactly from cache. The second seed spent 0 calls and wrote 0 rows. Total spend so far is 54 calls of 500,000.

The run registry landed next: a self-contained manifest, a store that writes a run, its trades and its equity curve in one transaction, `pnpm cli backtest` and `pnpm cli reproduce`. `reproduce` checks the candle hash before it spends any compute and names the first differing trade or equity point when the engine disagrees. The allocator that orders a multi-pool bar is called by `engine.loop.run_portfolio`, which folds several pools on one merged timeline over one cash account and one marked curve. `engine/runner.portfolio_run` now wires that loop into the manifest, the store and the CLI, so a repeated `--pool` shares one cash account end to end and `reproduce` replays it.

Every stored run now carries two derived tables beside its result: the 60/20/20 time segments and a cost sensitivity table at 1x and 2x. Both are deterministic functions of the bars and the config, both are written into the payload and the manifest's `validation` document, and `reproduce` recomputes and compares them, so a replay that reproduces the hash but not the table is still reported as drift.

The second account model landed after that. `MarketMode.MARGIN` is a synthetic margin account marked against the same real pool candles: long or short, quote or base borrowed at a modelled daily rate, cross-margin liquidation on maintenance at each position's adverse extreme, checked before stops. At 1x long-only it reproduces the spot run exactly, and the tests pin that. It is not a real venue and no screen may imply one.

## Before you touch the engine

1. `unit_risk` prices the stop fill through the cost model and never adds slippage twice, because it is already inside the fill prices. Rulebook 4.1.
2. Sizing is two passes, because costs depend on notional and notional depends on size. The residual is recorded on the decision. Rulebook 4.2.
3. Ladder bands are half-open: exactly 5.000% drawdown is half risk, not full risk. Test `test_the_ladder_scales_the_budget_at_a_five_percent_drawdown`.
4. Exits are never refused by the participation cap; only entries are. `engine/costs.py` splits `entry_slippage_bps` from `exit_slippage_bps` for this reason. Do not re-merge them.
5. The engine does no sizing arithmetic. It calls `risk/sizing.py`, and `scripts/check_boundaries.py` fails the build if any other module names a sizing type or `quantity_increment`.
6. A signal is decided on a closed bar and filled at the next bar's open. `_entry` uses `signal_index = index - 1` for ATR reads; using `index` would be lookahead.
7. Do not tune a limit to improve a historical result. The order in `docs/risk-rulebook.md` section 14 is equity and sizing, then stops and gaps, then heat and the six states, then halt behaviour in the paper loop, then stress and reporting.

## Before you touch discovery

1. Never send `reserve_in_usd_min` or a volume filter to the API. It filters on today, which removes exactly the pools that died. Decision 73.
2. A pool without a creation time is excluded when a window is set, and counted. Do not quietly keep it. Decision 74.
3. `reserve_usd` and `volume_h24_usd` in the pool row are running maxima, not the latest snapshot. Lowering them on a later discovery pass would erase the fact that the pool was once liquid.
4. `universe --offline` reads the cached catalogue. It does not replay pages, because page numbers are not a cursor over a window. Decision 71.

## Before you touch the data client

1. A closed creation window goes to the API as an age band, never as a deep page walk. Solana creates about 43,000 pools a day, so paging from the newest pool back to September is roughly 195,000 calls. Round the band inward to whole hours: an outward-rounded band hands back the partial hour beyond the window's newest edge, about 1,800 pools, and a capped universe then spends its page budget there and selects nothing. Decisions 140 and 144.
2. Only settled bars are requested and stored: a bar is closed once `ts + timeframe + 15s <= now`. A forming bar cached once stays forever under `ON CONFLICT DO NOTHING`, so never remove the clamp to "get the newest bar". Decision 141.
3. Coverage ends at the last settled bar, not at wall-clock now. Ending it at now is what let a dropped partial bar become both cached and unfetchable. Decision 142.
4. A range is capped at six months and refused before a call is spent. `_fetch_interval` pages inside the gap, so a backfill never needs a manual split.

## Before you touch the run registry

1. The manifest stores the strategy document, not only its hash. A hash proves a run was the same as another run; it cannot re-run anything, and `reproduce` needs the document.
2. `manifest_hash()` excludes `started_at`, `finished_at` and `api_calls`, so the same inputs produce the same provenance hash on a second run. It keeps `code_dirty`, because a result from an uncommitted tree is different provenance even when the numbers match.
3. `result_hash()` covers the trades, the equity points, the entry decisions and the fill ledger. Sizing refusals change what a run means, so a hash that skipped them would call two different runs equal.
4. `reproduce` refuses before recomputing when the candle hash no longer matches, and refuses when the stored result disagrees with its own manifest. A mismatch it cannot explain is worse than a refusal.
5. `engine/runner.py` is the only place that builds a manifest from candles. The CLI and the API must both call it, or two entry points will drift into two provenance formats.
6. Run ids include a nonce. The same strategy on the same bars in the same second is a legitimate second run, not a primary key collision.

## Before you touch the fill ledger

1. Every intent gets a proposal, a decision and an outcome, in that order. The ledger raises rather than accepting a fill before a decision, a second decision, or a fill of a refused intent, so the invariant lives in the code.
2. Exits are decided as approved, never refused. The rulebook says a position always leaves; a refusal on an exit row would be a bug, not a risk control.
3. A pending exit with no next bar is approved and then marked `unfilledNoBar`, not dropped. The proposal exists, so it needs an outcome.
4. Intent ids are `pool:kind:barIndex:sequence`. The sequence keeps a pending exit and a forced close on the same bar apart, and two runs over the same bars must produce byte-identical ledgers.
5. The rows go to the `intents` table in the same transaction as the run. The framework's claim that the audit questions are answerable from the database alone only holds if the rows are stored.
6. The engine clamps an entry; risk does not. `size_entry` approves the plan, `CostModel.entry_fill_notional` decides what the bar could take, and the fraction lands on the fill row and the trade. Do not put a participation cap back in sizing: two clamps give two answers to "how big was the order".

## Before you touch the allocator

1. The allocator orders and stops. `risk/portfolio.permit_entry` answers every limit. `engine/allocate.py` does no arithmetic beyond sorting and copying what risk said, which is how the framework's "the allocator cannot compute a limit" stays true by construction.
2. Rank order is `(policy key, pool_id)`, never insertion order. A walk that depends on the order the caller happened to pass is not reproducible in any useful sense.
3. A refusal names its constraint. `binds_remaining` is true only for the portfolio-wide limits (slots, heat, gross exposure, cash), so a per-token refusal skips one candidate and the walk continues.
4. Portfolio limits refuse; they do not resize. Rulebook 5.3 chose rejection for heat because a resize hides which rule bound, and one rule is easier to defend than four.
5. `liquidityFirst` keeps zero-volume bars in the trailing median. Dropping them would rank a pool that is dead half the time as if it were liquid.
6. The single-pool loop records the policy as inert under `mode: single-pool`. Do not drop the document from the manifest because the policy did not bind: provenance says the policy existed, and the mode says it had nothing to order.

## Before you touch the splits or the sensitivity table

1. A split partitions one run; it never restarts the engine at a boundary. A position opened in training carries into validation, and a restarted segment would hide that. Decision 121.
2. A trade is counted in the segment its exit falls in, and its fees, slippage and financing go with it. Do not split a trade's costs across the segments it touched: the PnL landed in one bar.
3. `holdout_evaluations` is the entry count inside the holdout of this run, not the framework's `oos_evaluations` peek counter. Do not rename it back; a single run cannot know how often its strategy was changed after a holdout was seen. Decision 125.
4. Split cuts are clamped so three non-empty segments always exist. A run under three bars is refused; an empty segment is not a valid split.
5. `CostModel.scaled` multiplies per-unit costs only. The participation cap, a liquidity snapshot and the dead-pool haircut select orders, so scaling them changes the experiment rather than its price. Decision 126.
6. The 1x sensitivity row is a determinism check: its hash must equal the run's own `result_hash()`. If that test fails, the engine is nondeterministic and the table is not the problem.

## Before you touch the margin account

1. Spot and margin are one engine with one bar order. Anything that changes a spot result changes a margin result too, and the 1x parity tests will catch it. Never branch the fill logic on the mode when the fill is the same.
2. Borrow is fixed at entry and attributed only to what that entry needed: `max(0, executed + fee - max(0, cash_before))`. A negative balance is an earlier position's loan, and charging it again doubles the interest.
3. Liquidation runs before stops and at each active position's adverse extreme, not at the close. Testing it at the close would let a position survive a bar that gapped through maintenance.
4. A pool with no bar at a liquidation timestamp is liquidated on its own next bar. Inventing a price for it is worse than a late exit, and forward-filling is forbidden everywhere else.
5. `cover_price` exists because an exit never pays the entry participation ceiling. Do not route a cover through `buy_price`.
6. `result_hash()` includes `risk_hash`, so margin at 1x and spot never hash equal even when every fill is identical. Compare components when you need to prove parity.
7. Shorts invert the stop geometry: stop above the fill, target below, trailing tightens downward only. A shared helper that assumes long is a bug.
8. Margin is synthetic. The borrow rate, maintenance and liquidation fee are assumptions of a simulated account, listed beside the result, never presented as venue data.

## Before you touch the risk monitor

1. A halt blocks entries and nothing else. Stops, targets, trailing and the forced pool-ended exit still run, and no position is force-closed: `flatten_on_halt` is off. Decision 161.
2. A signal that fires while halted must appear in the ledger as `skippedHalted`. A halt that leaves no trace is indistinguishable from a strategy that never signalled, which is the whole reason the log exists.
3. `DRAWDOWN_HALTED` never clears in a backtest, and the day and week halts clear on the UTC clock, never because a new bar arrived. A bar between 23:45 and 00:00 must not clear a day halt early.
4. The check runs before the close-phase entry decision and uses the equity this bar produced, not the previous close. Moving it after `_close_phase` would let one extra entry through after every breach.
5. Risk events are not in `result_payload` and not in `result_hash`; the events are a function of data the hash already covers, and the dashboard's payload contract is strict. `reproduce` compares them separately. Decision 163.
6. `STALE_FEED` and `KILLED` are not implemented in the backtester on purpose. Do not fake them to make the state list look complete; they belong to the paper loop.

## Before you touch the API

1. Every run goes through `engine/runner`. The API chooses pools, merges the risk and cost documents and then calls `single_pool_run` or `portfolio_run`. Do not build a manifest in a route: two entry points with two provenance formats is exactly what decision 47 forbids.
2. The request's `leverage` and `direction` win over the same fields in a supplied `risk` document. One number, one source, and the manifest records the effective account. Do not "respect" a document's `max_leverage` when the request asked for a different one; refuse instead if the two cannot be combined.
3. Portfolio limits refuse; the API must not pre-filter a pool out of a universe to make a run fit. A route that quietly dropped the sixth pool would hide which limit bound.
4. A document that describes real candles must not carry the synthetic `fixture` marker. Send `provenance` and let the web schema widen; a fabricated marker on a financial screen is worse than a rejected response.
5. Nothing is anchored until M7. `anchored: false` and `anchor_signature: null` are the honest answers, and `risk-events` is empty because the engine writes no events yet.
6. The connection is one per request with `check_same_thread=False`, because FastAPI resolves dependencies and endpoints on different worker threads. Do not replace it with a module-level connection: the calls would then overlap, which is the one case SQLite does not allow.

## Done

- Read every doc in `docs/` and reconciled the stack conflict: Python backend plus Next.js, per `docs/solana-strategy-lab-build-doc.md`. Recorded in `DECISIONS.md`.
- Monorepo skeleton: root `package.json` with cross-platform task runner (`scripts/run.mjs`), `.env.example`, `.gitignore`, `.editorconfig`.
- Python package `backend/src/strategy_lab` with `config.py` (masked key), `store.py` (SQLite schema for pools, candles, fetch log, ledger, universes, runs, trades, equity, risk events), `cli.py`, `api/app.py` (health only).
- Data layer, M1 complete: token-bucket limiter with jittered backoff and Retry-After, SQLite candle cache, interval coverage arithmetic, flagging validation (gaps, OHLC consistency, range and reversal spikes, zero volume), ledger with budget guard, CoinGecko client with paging, single-flight dedupe, raw response store, offline replay and call accounting.
- `strategy/indicators.py`: sma, ema, rsi (Wilder), true range, atr (Wilder), macd, bollinger (population deviation), stochastic, donchian, volume sma, returns. Every series returns `float | None` with `None` during warm-up and no zero padding.
- `strategy/schema.py`: the rule DSL as pydantic models, camelCase on the wire, frozen with `extra="forbid"`, a stable `strategy_hash()`, `format_errors()` that strips pydantic union tags, and cross-field rules (a `riskPct` or an `rMultiple` target needs a stop loss).
- `strategy/compile.py`: one compile per run, indicator series computed once, coarse-timeframe values read through `ResampledSeries.index_closed_at`, so an in-progress coarser bar is never visible. Three-valued logic (`None` until every operand is valid), crosses compare the last two valid values, `lag`, `between`, `all`, `any`, `not`.
- `resample.py` (moved out of `engine/` to break an import cycle): epoch-aligned buckets, a bucket that is missing base bars is refused rather than reported as a partial aggregate.
- `risk/config.py`: `RiskConfig`, drawdown ladder with half-open bands, the six risk states, `config_hash()`. `risk/sizing.py`: the rulebook's sizing order, two-pass unit risk, caps applied in the documented sequence, `affordable_quantity` for the engine's post-fill cash trim.
- `engine/loop.py`: `run_backtest` / `run_compiled`, the rulebook 6.5 intra-bar order, pending signal exits at the next open, pending entries filled at the next open, gap-first then intrabar stops, target, trailing ratchet, time exit, marked equity every bar, ambiguous-bar counting, forced `POOL_ENDED` exit that rewrites the final equity point, `result_hash()`.
- `engine/metrics.py`: total return, max drawdown and duration, profit factor (null with a note when there are no losses), expected payoff, win rate, average and largest win and loss, holding time, time in market, fees and slippage paid, R multiples, stop slippage against the planned stop, gap-attributable loss, risk-budget breach rate, turnover, cost contribution, expected shortfall, losing streak, ambiguous bars, forced exits.
- `strategy/registry/`: `IndicatorSpec` metadata, `ParamSpec` bounds and defaults, a registration gate (no duplicate, no INCREMENTAL spec without an update callable, no core spec without a passed audit), and `resolve_params` so the DSL and the compiler share one parameter contract. `registry/core.py` carries 15 specs; five are new: `ema_cross`, `ema_slope`, `adx` with DI plus and minus, `bollinger_pos`, `volume_spike`.
- `strategy/registry/probe.py`: the causality probe. It recomputes every spec on prefixes of a deterministic series and fails if any published value moves, so "no lookahead" is a test rather than a claim. `test_registry.py` runs it over every registered name and proves it catches an indicator that reads the next bar.
- `strategy/registry/render.py` and `__main__.py`: `python -m strategy_lab.strategy.registry docs` writes `docs/indicators.md` from the registry. `test_registry_docs.py` fails when the committed copy drifts, so the reference cannot describe an indicator the engine does not have.
- `strategy/indicators.py`: `adx` (Wilder smoothing for true range, plus and minus DM, DI at `period`, ADX seed at `2 * period - 1`), pinned by hand-computed tests including a DI pair that meets in the middle.
- `scripts/secret_scan.py` and `scripts/check_boundaries.py` (one door to CoinGecko, no trading SDKs, sizing only in `risk/`), both wired into `pnpm check`.
- Tests, 456 total: interval maths, validation flags, cache idempotency and coverage, ledger and budget levels, limiter pacing and backoff, client paging, dedupe, retries, budget refusal, offline replay, key never in the URL, settings masking, hand-computed indicators, DSL hashing and errors, timeframe alignment, three-valued logic, the rulebook sizing cases, every cap, the golden 20-bar round trip, lookahead truncation, gap stops, ambiguous bars, forced exit, metrics, registry metadata and parameter resolution, the causality probe for every spec, the generated reference, ADX known answers, megafilter parsing, local selection and its counters, discovery paging stop conditions, the `universe` command dry run, offline freeze and activity split, manifest round trip and hash stability, the manifest ignoring timings but not results or candle bytes, run store ordering and duplicate refusal, exact replay, refusal on changed candles, refusal on an altered stored result, divergence naming, the CLI exit codes for backtest and reproduce, a discovery id finding the candles keyed by its address, the fill ledger's pairing, refusal, unfilled and determinism rules, capacity measured against bar volume and against pool liquidity, a thin bar clamping the fill and recording the fraction, a clamp below the minimum notional rejecting the entry, every portfolio limit refusing at its own threshold, `binds_remaining` set only for the portfolio-wide ones, the allocator's walk unchanged under a seeded shuffle, a binding constraint ending the walk and naming itself, a per-token refusal letting the walk continue, policy ranking and the `pool_id` tiebreak, trailing median volume keeping zero-volume bars and refusing a bad window, the allocation policy changing the manifest hash, the portfolio loop's shared cash and marked curve, its determinism under a reversed pool list, margin at 1x matching spot for one pool and for a portfolio, a leveraged long holding negative cash, a short profiting as price falls, carry charged per bar, a maintenance breach liquidating at the adverse extreme with the fee, a short strategy refused in spot and on a short-disabled profile, the leverage ceiling, a conflicting long and short signal taking no position, a cover paying impact upward, the split percentages and their sum, the segmented cuts covering every bar once, a trade counted where it exited, the holdout entry count, a later segment starting from the previous close, a skewed split still filling three segments, cost scaling doubling per-unit costs and leaving structural limits alone, the 1x sensitivity row matching the run hash, higher costs never improving a run with trades, the sensitivity document order, a two-pool CLI run sharing one cash account, a one-pool portfolio replaying through the allocator, and a tampered derived table failing reproduction even when the result hash matches.
- `docs/strategy-catalogue.md`: the full strategy, pattern and indicator catalogue, annotated with a scope tag and a reason code per entry, plus a priority-ordered indicator backlog and the checklist for adding a strategy.
- `docs/risk-rulebook.md`: the risk engine implementation contract (sizing order, bar order, ladder, states, metrics, reason codes).
- `docs/research-framework.md`: the implementation contract for everything around the risk engine (manifest and `reproduce`, fill ledger, allocator, walk-forward, PBO, bootstrap, attribution, replay parity) with a twelve-step build order.
- The five open CoinGecko questions are answered in `DECISIONS.md` entries 25 to 29, with six follow-on facts in 30 to 35. One gap remains open: the Demo plan has no WebSocket.
- Plan-aware client: `COINGECKO_PLAN` (`pro` or `demo`) picks the host and the key header together, so a Pro key cannot be sent to the Demo host or the reverse. An empty `COINGECKO_BASE_URL` means derive from the plan; a set value still wins for a test or a proxy. Refusals read the documented error body and turn 10002, 10010 and 10011 into one plain sentence naming the mismatch and the fix, never the key or the URL. Discovery refuses a demo plan before spending a call, because the megafilter is Analyst and above. Tests no longer read the developer's `.env` at all.
- Universe discovery: `ingest/pools.py` parses the megafilter page with pydantic at the boundary, reports bad rows instead of repairing them, and selects locally with counters for every exclusion. `CoinGeckoClient.discover_pools` pages newest first and stops on a short page, on the window edge, or at the cap. The pool catalogue keeps name, symbols, reserve and 24h volume in `meta_json`, with reserve and volume as running maxima. `CandleCache` gained `iter_pools`, `last_bar_ts`, `save_universe` and `get_universe`. `pnpm universe` prints the call plan, freezes the universe, writes an optional JSON document, and reports alive, dead and unknown from cached bars. Decision 34 was corrected: `include_inactive_source` is not on the endpoints we use and no pool object carries `last_trade_timestamp`.

- Run registry (M4 slice 1): `engine/manifest.py` (frozen strict manifest with the strategy document, risk and cost documents, allocation, universe and candle hashes, window, git state; `manifest_hash()` over everything except timings and call counts), `engine/runstore.py` (single transaction writing `runs`, `trades`, `equity_points`), `engine/report.py` (result payload, trade CSV, one-line summary), `engine/reproduce.py` (refuses on a changed candle hash or an altered stored result, then names the first differing trade or equity point), `engine/runner.py` (the one place that turns candles into a stored run), and `pnpm cli backtest` / `pnpm cli reproduce` with exit codes that separate a bad argument from a failed replay.

- One pool identity. `pool_id` is the onchain address everywhere: candles, pools, universes and runs. The API's `solana_<address>` id is stored as `api_pool_id` metadata, and the CLI strips a leading `solana_` from any pool a user pastes, so discovery, seeding and a backtest all agree on which pool they mean.

- Fill ledger (M4 slice 2): `engine/decisions.py` records a proposal, a decision and an outcome for every intent, refuses a fill before a decision, a second decision on one proposal and a fill of a refused intent. `loop.py` proposes an entry when the signal fires and decides it after sizing, approves every exit by construction, records a pending exit that never saw a next bar as `unfilledNoBar`, and closes a pool-ended forced exit through the same rows. Intent ids are `pool:kind:barIndex:sequence`. `BacktestResult.intents` is hashed and written to a new `intents` table in the same transaction as the run, so the audit trail is in the database and not only in memory. `ENGINE_VERSION` is 0.4.0.

- Entry clamp (M4 slice 3): capacity is now one function, `CostModel.entry_capacity_usd`, measured against the same depth the slippage model uses, so `cpmmLiquidity` cannot cap by bar volume and then price by liquidity. The participation cap left `size_entry`: risk approves the plan, the engine clamps the fill with `CostModel.entry_fill_notional`, and `Trade.filled_fraction` plus `Metrics.plan_vs_fill_fraction` report the haircut. A clamp that leaves less than the minimum notional is rejected as `rejectedNotional`, and one entry attempt produces one decision row. `docs/risk-rulebook.md` 4.3 carries the reason.

- Portfolio allocator (M4 slice 4): `engine/allocate.py` ranks a bar's candidates by `(policy key, pool_id)` and walks them once. `liquidityFirst` uses a trailing median of quote volume with zero-volume bars kept, `equalWeight` the declared order and `riskFirst` the planned loss at the stop. Every limit is answered by `risk/portfolio.py`, which refuses rather than resizes so the row names the constraint that bound, and `binds_remaining` stops the walk only for portfolio-wide limits. The policy is hashed into the manifest beside the risk config; the single-pool loop records it as inert under `mode: single-pool`. `ENGINE_VERSION` is 0.5.0.

- Portfolio loop (M4 slice 5): `run_portfolio` folds several pools on one merged timeline over one cash account and one marked curve, calling `allocate` once per fill open and sharing the per-pool bar functions with `run_compiled`. Pool ids are sorted and every row is ordered by `(ts, pool_id)`, so reversing the caller's list cannot change the hash under `liquidityFirst` while `equalWeight` still reads the declared order. `ENGINE_VERSION` is 0.6.0. Eleven tests pin the invariants, including a duplicate pool, a pool with no bars and a reversal.

- Margin account (M4 slice 6): `MarketMode` adds a second, synthetic account model beside spot. `PositionSide` carries direction without making quantity signed; cash may go negative; carry is charged per bar on the borrowing that entry caused; liquidation is cross-margin at each active position's adverse extreme and runs before stops. `shortEntry` is optional in the DSL, a short covers at `CostModel.cover_price`, and a conflicting pair of signals is refused. The per-token ceiling is now a share of buying power, unchanged in spot. At 1x long-only every fill and equity point matches spot for one pool and for a portfolio. Trades carry `side` and `financing_usd` in the payload, the CSV and the metrics. `ENGINE_VERSION` is 0.7.0.

- Splits, cost sensitivity and portfolio runs (M4 slice 7): `engine/splits.py` partitions one continuous run 60/20/20 by bar count, attributes a trade to the segment its exit falls in, labels a thin segment low confidence and reports the holdout entry count. `engine/sensitivity.py` replays the run through `CostModel.scaled` at 1x and 2x and stores the rows; the 1x row is a determinism check against the run's own hash. `engine/runner.py` gained `portfolio_run` and one `_record` path for both shapes, with the split config and multipliers in the manifest's `validation` document, and `reproduce` recomputes both tables and dispatches on the stored mode so a one-pool portfolio replays through the allocator. The CLI takes repeated `--pool`, `--policy`, split shares, `--sensitivity`, the market model and leverage flags, and writes trades and the marked curve as separate CSVs.

- Live data (M1 signed off, 5 Dec): discovery now sends a creation window as a pool-age band, so a 59-pool September universe cost 3 calls where a page walk would have cost about 195,000. Four long-tail pools seeded 5,950 real 15m bars for 18 calls; a margin portfolio run on them replayed exactly from cache, splits and sensitivity included; a repeat seed cost 0 calls and wrote nothing. The client refuses to request or store a bar that is still forming, and coverage stops at the last settled bar, which also removed a partial bar that the first live seed had cached. 54 calls spent in total, all recorded in `api_ledger`. Three decisions record why: 140 for the age band, 141 for settled bars, 142 for settled coverage.

- Demo dataset and a second strategy (7 Dec): a 23-pool portfolio now sits in the cache, 19 pools from the September cohort plus 4 from the newest-pool cohort, 12,008 bars in all, several of them dead within a day of launch. A closed creation window is now reachable at all: the age band is rounded inward (decision 144), after a live 10 to 20 day window returned zero pools for 3 calls because every fetched pool sat in the partial hour beyond the newest edge. A second fixture, `fixtures/strategies/ema-crossover.json`, trades 54 times on that cache where the RSI-pullback fixture traded 3, with fees 18.75 USD, slippage 8.01 USD, drawdown 2.18% and 47 / 5 / 2 trades across train, validation and out of sample. It replays exactly: at engine 0.8.0 the run is `run_6b3af3662526a887` (CLI) and `run_b3c25abe06342d5a` (API), hash `714c03a61abf`, with the same 54 trades and the same return as the 0.7.0 run before it. The finding worth keeping: on these pools the 5% participation cap binds at a few dollars of notional, so the account never borrows and leverage cannot be exercised on real launch-cohort data. Capacity is the constraint, and the Lab shows it rather than hiding it. Total spend is 189 calls, 122 on 5 Dec and 67 on 7 Dec.

- HTTP API (7 Dec): `api/` is now more than health. `deps.py` opens one connection per request with `check_same_thread=False` (decision 157) and hands out the cache and the run store; `errors.py` answers every failure in the contract's envelope, including a rewritten `RequestValidationError`; `schemas.py` mirrors `CreateRunRequest` field for field with `risk` and `costs` as mappings so the dataclasses stay the only validators; `build.py` merges those documents over the shipped defaults, derives the market model from `leverage` and `direction` and refuses short-only, isolated margin and a label (decisions 146 to 148); `runs.py` creates through `engine/runner`, lists runs through a `json_extract` read model, and serves detail, status, trades, equity, intents, risk events, both exports and reproduce over POST and GET; `reference.py` serves health, the indicator registry, three validated risk presets, universes with real alive and dead counts, pools and candles. `store.connect` gained `check_same_thread`, `RunStore` gained `RunRow` and `list_rows`, `CandleCache` gained `list_universes`, `latest_universe` and `universe_id_by_pool_set`, and `report` gained payload-based CSV builders so an export cannot disagree with its run. 32 new tests drive the routes over a temporary database with synthetic bars. Proven against real data: a run over HTTP on the demo's 23 pools at 3x produced result hash `714c03a61abf`, the same hash the CLI produced, and replayed exactly.

- Risk halts (7 Dec): `risk/events.py` carries the state machine and the log. Four controls are evaluated at each completed bar's close: the daily loss limit against the first bar at or after 00:00 UTC, the weekly limit against the first bar of a UTC week, the ladder's steps down from the high-water mark, and the liquidation check. A halt blocks new entries and records each refused signal as a `skippedHalted` intent; stops and exits keep running and nothing is force-closed (decisions 159 to 162). Events are stored in the `risk_events` table in the same transaction as the run, served by `GET /api/runs/{id}/risk-events` with the state the run ended in, and compared by `reproduce`, which reports a changed log rather than passing on the hash alone (163). `ENGINE_VERSION` is 0.8.0. The demo portfolio re-ran under it with identical numbers and no halt, which is the capacity finding rather than a gap (166). 15 new tests pin each threshold, both resets, the never-clearing drawdown halt, the refused entries, the store round trip and the replay check.

## Task list, 7 to 9 Dec

The plan is `docs/phase-m6-m8-plan.md`. One line per slice, ticked in the same
commit as the code, so this file stays the resume point.

- [x] M6a kill switch: `kill_at_ts` flattens at the next open, `KILLED` event, tests
- [x] M6b paper tables and session store
- [x] M6c bar sync and the fold
- [x] M6d paper routes and `pnpm worker`
- [x] M6e restart, duplicate and replay-parity tests
- [x] M7a SIWS nonce, verify and session cookie
- [ ] M7b saved strategies per address (cut first if the clock runs out)
- [x] M7c anchor prepare, confirm and verify
- [ ] M7d one devnet and one mainnet anchor recorded (needs a wallet; handed to the web lane)
- [x] M8a rate limits and security headers
- [ ] M8b Dockerfile, runbook, deploy (image written and built in CI; hosting needs a target)
- [x] M8c review passes and fixes (accessibility pass belongs to the web lane)

- Kill switch (7 Dec, M6a): `BacktestConfig.kill_at_ts` is the paper session's emergency stop and lives in the engine, not around it. At the first bar at or after the timestamp every open position closes at that bar's open through the normal exit cost, the trade carries `riskHalt`, the monitor records one `killSwitch` event and the state is `KILLED` for the rest of the fold. A pool with no bar at the kill bar leaves on its own next bar, so a kill never invents a price, and an entry staged at the previous close is dropped rather than filled. Default `None` and not part of `result_hash`, so a stored run replayed without it keeps its hash. Seven tests pin the open price, the terminal state, the blocked entries, the portfolio case and the late-kill no-op.

- Paper store and fold (7 Dec, M6b and half of M6c): `paper/models.py` holds the session's inputs as one document and hashes them, `paper/store.py` owns six tables and the one-transaction tick, `paper/fold.py` is the single place that turns a session's bars into trades, equity and a risk log, and `paper/tick.py` folds, decides whether the feed is stale from the newest stored bar, and writes in one transaction. A session's bars are a snapshot in `paper_bars` keyed by `(session, pool, ts)`, so a duplicate is a no-op and re-seeding the shared cache cannot rewrite history. Twelve store tests and thirteen fold and tick tests pin the round trip, the dedupe, the wholesale rewrite, the rollback, the idempotent second tick, the state transitions and the stale band.

- Paper trading (7 Dec, M6c to M6e): `paper/sync.py` asks only for the interval a session is missing and filters anything not yet settled, so a session's snapshot cannot contain a forming bar. `paper/service.py` owns create, pause, resume, kill and verify; `api/paper.py` serves the six routes the Paper screen calls; `strategy_lab/worker.py` ticks every session that can move, ten seconds apart, and `pnpm worker` runs it (or `--once`). Creation copies the cached bars and folds once, with no network call, so a public endpoint cannot spend the Analyst key. The three acceptance tests pass: a three-pool session survives a restart with no duplicate bar, a repeated tick changes nothing, and `verify` recomputes the fold and reports the first changed trade. Proven on real data: a session over 3 real pools folded 1,080 bars and 2 trades, reported `STALE_FEED` because the demo cache is two days old, and verified exactly. `pnpm worker --once` then spent 3 calls to add 14 settled bars to that session and kept the replay exact; a new bar clears the verification badge, so it can never describe data it did not see. Total spend is 192 calls.

- Sign In With Solana (7 Dec, M7a): `auth/siws.py` builds the message a wallet displays, decodes base58 addresses and verifies an ed25519 signature over exactly the bytes the server issued. `auth/store.py` keeps single-use nonces and session tokens whose sha256 is stored, and burns the nonce in the same transaction that creates the session. `api/auth.py` serves nonce, verify, session and sign-out, sets an httpOnly SameSite=Lax cookie, and answers `{address: null}` rather than 401 when nobody is signed in. Thirteen tests cover the happy path and the five refusals: a message the server never issued, another domain, an expired nonce, a redeemed one, a tampered signature, and a serialised transaction refused before any signature is checked. `cryptography` joins the dependencies for ed25519; nothing in the package can sign.

- Anchoring (7 Dec, M7c): `anchor/memo.py` builds `sslab:v1:<run prefix>:<hash prefix>` and parses only memos it would have written; the program id is SPL Memo v2, confirmed against the Solana cookbook on 7 Dec. `ingest/rpc.py` makes one JSON-RPC `getTransaction` call, extracts the memo from a jsonParsed instruction and refuses a failed transaction, a transaction with no memo and a memo from another app. `POST /api/anchor/prepare` returns the memo to a signed-in wallet, `confirm` reads the transaction back from the node and stores the signature only when the memo matches the run, and `GET /api/anchor/verify/{signature}` is public, recomputes the run with `reproduce` and reports match or mismatch with an explorer link. A cluster the deployment is not configured for is refused rather than pointed at a public endpoint. Fourteen tests run the whole flow against a mocked node. This pass also closed a real gap: `reproduce` now compares the whole stored document, not only the hash, because a stored result could be edited in a field the hash does not cover.

- Hardening and shipping (7 Dec, M8a and M8b): `api/security.py` holds the only two middleware. The rate limiter is a per-process sliding window keyed by client address and path, with the expensive routes tightest (six a minute for a run or a paper session, ten for an anchor or a verify) and everything else generous; `TRUST_PROXY` opts into `X-Forwarded-For` and is off by default, because a header nobody validates must not be able to forge an identity. Every response carries CSP `default-src 'none'`, nosniff, frame denial, a referrer policy and `no-store`, plus HSTS only when the site is https. Fourteen tests pin the window arithmetic, the table, the 429 envelope and the absence of paths in an error body. The image is a multi-stage Dockerfile with an unprivileged user, a health check and one uvicorn worker, `docker-compose.yml` runs the API and the worker over one volume, and `RUNBOOK.md` covers deploy, seeding, key rotation, backup and restore, session control, a stale feed, a proxy and the anchor. CI now builds the image and probes it without a key, since this machine has no Docker daemon.

- Independent security review (7 Dec, M8c): a separate agent read every request boundary and returned nine findings, all now fixed with tests. The two high ones were real: an anchor could be attributed to the wrong wallet because `confirm` never checked who paid for the transaction, and a run could be re-anchored by anyone, rewriting the attribution and the timestamp; and the paper session's kill switch was public, so any visitor could end the demo session with one request. Anchors are now attributed to the fee payer the node reports and are written once per run and cluster; a session belongs to the wallet that started it, a second live session for the same wallet is a 409, and pause, resume and kill answer 403 to anyone else. The medium findings were also fixed: the rate limiter keys on the matched template rather than the concrete path, so rotating ids cannot buy extra recomputes; a session snapshots a thirty day window rather than the whole cache; bodies are capped at 256 KB and a rule tree at 8 levels and 64 members; non-finite numbers are refused at the request, in both configs and at the store, because one stored `Infinity` breaks SQLite's JSON functions and would make the runs list unreadable for everyone. `connect(read_only=True)` is now genuinely read-only and the health probe uses it, with the schema applied once in a lifespan at boot so a fresh volume still comes up healthy.

- Unified indicator system (7 Dec, Milestone 2 of the roadmap): `vwap` is the sixteenth registered indicator, a rolling window over the typical price weighted by volume that publishes `None` when the window holds no volume, and the Lab chart draws it from the same registry the engine validates against. Three registry-wide regression tests were added beside the per-indicator hand calculations: every output first appears within its declared warm-up (never at bar zero and never later than the warm-up), no indicator publishes a non-finite number on a flat zero-volume pool (the pool that died and never traded), and every output does publish a value once the series is twice its warm-up. No incremental state machine was added, on purpose: the paper worker refolds the full stored series each tick, so a second implementation would be dead weight and the one place a chart and a result could disagree (DECISIONS 206). The web parity fixture already carries walk, flat and short series and now `vwap` in all three; `pnpm --dir web test` is 152 passing, and `docs/indicators.md` is regenerated and pinned by `test_registry_docs.py`.

## In progress
- The live-mode wiring pass with the web lane: the contracts are widened and the routes line up, so what is left is running both processes together and walking health, Lab, Runs, Universe, Paper, sign-in, anchor and verify against the real API.

## Next actions

1. Finish the live-mode wiring pass: health, a backtest from the Lab, Runs, Universe, the paper session with pause, kill and verify, then devnet sign-in, the anchor and the verify page, all against the running API rather than fixtures.
2. M7d through the web lane: one devnet anchor and one real mainnet anchor for the demo run, with the signature recorded, then the network switches back to devnet.
3. M10 submission package: README with the CoinGecko and Solana sections, a three-minute demo video of the real app, and the X thread tagging @coingecko_api and @superteam.
4. Optional demo strengthening: a labelled synthetic high-capacity scenario that exercises borrowing and liquidation, since real launch-cohort pools cannot absorb enough notional to borrow. It must be labelled synthetic wherever it appears.

## Blocked

- Nothing blocked. The Analyst key is in `.env` and works. Discovery needs Analyst or above, which is what we have; a Demo key cannot discover.

## Boundaries that must not be crossed

- Simulation only. No live order, no broker or exchange key, no swap SDK import.
- Never commit `.env`, cached CoinGecko data or a key.
- Never fabricate a result, a screenshot or a log line.

## Web lane log

- 5 Dec: Phase 0 of the frontend lane landed against the real engine, not against
  mock numbers. `web/lib/contract/` holds strict zod schemas for the strategy DSL,
  the run payload, the manifest, the universe, the risk log, paper sessions and
  the API envelopes; `web/lib/api/client.ts` is the one server-only data door and
  reads validated fixtures by default. `web/BACKEND-REQUESTS.md` lists every route
  the backend still owes, ordered by the screen it blocks.
- The fixtures are generated by `web/scripts/generate_fixtures.py`, which writes
  synthetic candles into a throwaway SQLite cache and runs the real
  `single_pool_run` four times: a long run that survives (+1.58%, 0.78x
  effective), a dead pool that ends mid-position (+9.64%, a real `poolEnded`),
  a 15x run that is liquidated (-63.8%, one real liquidation, final equity
  3,615.96) and a short run (+6.75%). Rows the engine does not produce yet are
  marked `_proposed: "placeholder, not engine output"`.
- The contract now follows the engine's real `splits` and `cost_sensitivity`
  documents, which landed in the same window, and pins the two honest edge cases:
  effective leverage below 1x on a thin pool, and a null liquidation price at or
  below 1x.
- `pnpm check` in `web/` is green: tsc, eslint, 36 tests and a production build.
  The root `pnpm check` now runs it through `scripts/run.mjs web`.
- Next: Phase 1, the shell and design system (Instrument Sans, the Phase-3
  palette, the SIMULATION badge), then the Lab ticket and results, then Runs,
  Universe, Paper and Wallet.
- 7 Dec: all six screens are built against the supplied references and read
  real fixture data: `lab`, `runs`, `strategies`, `universe`, `reports` and
  `settings`, plus the shared shell, a typed view layer (`web/lib/view/`) and a
  browser preference store (`web/lib/prefs.ts`). The design system, measured
  geometry and the honesty rules are written up in `docs/ui-design/`:
  `REFERENCE_MANIFEST.md`, `DESIGN_SPEC.md`, `VISUAL_QA.md` and
  `IMPLEMENTATION.md`. `web/scripts/qa-pages.mjs` captures every route at
  1672x941, 1440, 1024 and 390 and fails on a console error, a failed request,
  overflow or a missing simulation badge; the latest run is clean on all six.
  Two layout bugs it caught are fixed: arbitrary `min-[1440px]:` variants lose
  to named `sm:` breakpoints (the project now uses `2xl` at 90rem), and the
  Universe rail chart no longer overflows its panel.
- 7 Dec: readability and safety pass on the Lab chart. The candle readout now
  gives full names (Open, High, Low, Close, Volume), a change and percentage
  against the previous close, and a compact or expanded density kept in
  preferences. The crosshair panel is bounded by the chart host and keyboard
  inspection works on the chart (arrows, Home, End, Escape, live region). The
  ticket sends one pool per run, cross margin, and no unsupported label, and it
  shows the selected pool. Short direction is disabled until the backend
  supports a short-only run. Dense tables keep their actions reachable, and the
  wide-desktop rail starts at 1672 (`3xl`) so a 1440 viewport gets full-width
  tables and four-up KPI rows instead of clipped columns. `qa:readability`
  covers the legend, tooltip bounds and keyboard path.

## Animated Backtest Replay, 7 Dec

### Current replay handoff, 9 Dec

- R1 to R6 implementation is included in local integration commit `50d71d5`
  (`feat(charts): unify chart workspaces with recorded replay`), created by the
  parallel chart lane. It combines replay and shared Markets/history/strategy
  dependencies rather than the originally requested separate replay slices.
  No history was rewritten by this lane and no push was made by this lane.
- Latest focused verification: 399 web replay tests pass, 253 backend replay
  tests pass, full web ESLint and the production Next.js build pass. Browser
  acceptance passed at 1672/1440/1024/820/768/390/320, including keyboard stepping,
  expansion focus return, reduced motion, filters and four synthetic scenarios.
  Evidence is in `web/screenshots/qa-replay/`; the exact status and limitations
  are in `docs/implementation/ANIMATED_BACKTEST_REPLAY.md`.
- Independent reviews found the live unavailable-descriptor mismatch and the
  keyboard action session-gate bypass. Both are fixed in the integrated code.
  Ready evidence remains strict. Browser private-session revocation still needs
  an authenticated scenario; no MCP, axe or screen-reader pass is claimed.
- R7 is not complete. Root `pnpm check` recorded 1,086 backend passes and one
  history-provider assertion failure. That test now correctly expects `unknown`
  for unverified synthetic cache rows and passes in isolation. Full web default
  tests still time out importing the expanded Lab first-paint surface. The
  isolated 33-test file passes with a 15-second test budget; the default gate
  was not weakened. No clean root-check result is claimed.
- Next: finish the default full-suite gate, authenticated replay lifecycle
  browser checks, accessibility tooling/manual review and long-trace measurement.
  Keep other lanes' changes intact. Do not present the reference as pixel-exact
  or mark R7 complete based on fixture screenshots alone.

The following entries preserve the original R1 audit baseline, not current state.

- R1 audit and implementation plan complete in
  `docs/implementation/ANIMATED_BACKTEST_REPLAY.md`, with the exact file/interface
  map, seven-step roadmap, recorded-versus-reconstructed trace policy and tests.
  Approved Lab/Runs/Reports references and the existing design system were read.
- Existing engine and lightweight-charts stay. Proposed `/runs/[id]/replay`
  inherits the shell. Minimal optional observation records actual rules, fills,
  stops/targets/trailing, account marks and risk evidence in a separately hashed,
  immutable sidecar. No second execution engine or generic latest-candle replay.
- Critical gaps: existing ledgers reuse proposal timestamps, no historical
  target/trailing/rule trace exists, RunView is truncated, and the chart's current
  marker/indicator helpers are not cursor-safe. Exact candles must be run-bound
  and checksum-verified; missing legacy evidence stays unavailable.
- Independent engine/code, provenance, chart, security, test-gap and accessibility
  planning reviews are incorporated. Static findings about gapped pending entries,
  missing-bar liquidation and split indices are documented, not silently fixed.
- Baseline: backend 669 tests pass; web 183 pass and 8 live-only tests skip; both
  typechecks, backend lint, production web build, secret/boundary scans pass.
  Web lint fails at `web/lib/use-media-query.ts:16` with `set-state-in-effect`.
  Root `pnpm check` fails at that same lint error; separate web tests/build pass.
  No replay architecture or source changes,
  runtime database reads or CoinGecko requests were made. No browser replay or
  screen-reader pass is claimed. Earlier New Run/interaction WIP remains intact.
  R1 documentation is uncommitted because the project forbids committing on a
  red gate. Nothing was staged or pushed for replay.

Next five actions for replay:
1. Report the R1 plan to the user before architectural changes.
2. Resolve the known lint blocker in its own verified interaction fix, without
   mixing unrelated working-tree changes into replay.
3. Pin pristine synthetic pre-instrumentation engine outputs and final metrics.
4. R2: implement strict replay contracts, optional recorder and atomic sidecar
   storage, with traced/untraced and frozen-baseline parity.
5. Add bounded, authorised, cache-only reads and dedicated replay fixtures, then
    proceed to the pure controller after R2 gates pass.

## Product audit baseline, 9 Dec evidence / 11 Dec documentation

- Stage 1 audit saved in `docs/audit/`: seven requested reports, requirement
  matrix, 68 screenshots, five comparisons, check logs and synthetic probes.
  No application remediation performed; original references unchanged.
- Baseline: design 70, functionality 58, data correctness/reliability 52;
  weighted alignment 61.0/100. Internal testing only, target not met.
- P0 findings: portfolio split trade/cost attribution, pending-entry halt bypass,
  missing-bar liquidation not latched, CPMM sensitivity impact not doubled.
- Sandbox browser/API proved run creation/export/reproduce; also anonymous
  result disclosure and creator replay 404. Guest saved strategy persistence
  and isolation and recorded synthetic replay QA passed.
- Recorded root/backend/web gates remain red. Audit work uncommitted, no push;
  concurrent user changes preserved. See reports for exact executed results.
- Next five: timestamp split regression/fix; fill-time halt gate; deferred
  liquidation fix; CPMM scaling regression/fix; consistent private guest run
  ownership. Preserve old runs and version corrected results.
- No wallet/chain write, deliberate paid refresh, physical-device, screen-reader,
  axe or deployed pass. First ordinary tests may have fetched a keyless catalogue;
  later Python runs denied external sockets. Later MCP navigation found stopped
  audit servers, so no fresh runtime/MCP pass of the changed tree is claimed.

## Shared candlestick reference, 9 Dec

- Applied the owner's chart-anatomy reference to Lab, Universe previews, Markets
  and replay, keeping existing tokens, source attribution and simulation scope.
  Shared OHLCV and hover/keyboard tooltip, volume beneath price, visible selected
  oscillators with labelled panes, distinct indicator output colours, and reset
  view. Markets offers visual-only EMA/SMA/RSI/MACD studies. Missing volume remains
  unavailable; replay timing and engine numbers are unchanged.
- Detailed ownership, review resolution, checklist and evidence are in
  `docs/implementation/CHART_REFERENCE_WORK.md`. Market chart ownership was
  explicitly transferred by the owner after concurrent edits were detected.
- Passed: web typecheck, full ESLint, production build, 473 targeted tests,
  Impeccable detector, and local Playwright chart flows at six widths (1440 down
  to 320), including Universe inspection and replay rewind. Browser responses
  for Markets are explicitly staged synthetic QA; no live-data pass is claimed.
- Blocked: the full web suite times out in eight Lab first-paint tests; root
  `pnpm check` is not green. Whole-page Lab result overflow remains outside the
  chart slice. No Playwright MCP, axe or native screen-reader pass was available.
  Work remains uncommitted in accordance with the red-gate policy. No push.
- Root check subsequently completed: backend lint, format and typecheck passed;
  1,086 backend tests passed, one failed. The failure is
  `backend/tests/test_market_history.py:341`: derived candle metadata returns
  provider `unknown`, while the test expects `coingecko`. No backend files were
  changed by the chart-reference task. Root stopped before its remaining gates.
- Commit follow-up: the owner explicitly authorised a local commit of all
  related chart, replay, Markets and history dependencies despite the disclosed
  red gates. Include the saved-strategy support imported by shared Lab/API
  modules; keep unrelated tweaks, scratch work, images and local data out. No
  push is authorised. This supersedes the earlier decision to leave this slice
  uncommitted, not the recorded verification failures.

- Market discovery slice (DATA-003): the owner's TSLA and SpaceX strings are
  token mints, not pools. Tesla now resolves through the Raydium CLMM
  `13bqzHGwkap8E4R9J7XCiZCM3zi5jhHBzRp6jM3aef8J` pool and SpaceX through the Orca
  `CN32jwmQBFHM4NYrgkxefihRK8boR8M9n4RUBvgLe816` SPCXx/SOL pool. Cache search
  reports a hidden cache hit separately from per-rule exclusions, CoinGecko
  discovery sits behind its own authenticated bounded route, and selecting a pool
  binds both mints to the history request.
- Verified in a real browser against an isolated cache: default list, `TSLA`
  exclusion counts, relaxed thresholds, mint binding, refusal of the verified
  range shortcut on 188 gaps, a three-month range that reported 1,652 missing
  intervals without shortening the dates, and a SOL/USDC control that reached
  review with 720 verified candles. No overflow at 1024, 820, 768, 390 or 320 and
  no console errors. Screenshots are temp evidence only.
- Not proven: a live discovery answer and any executed backtest. The SpaceX
  xStock Orca pool `CN32jwmQBFHM4NYrgkxefihRK8boR8M9n4RUBvgLe816` does hold the
  exact requested window, 2,184 verified hourly candles from 2026-09-13 17:00 to
  2026-12-13 17:00 exclusive with no gaps or flags, and reached review in the
  browser. The Tesla pool covers one month only, with 188 gaps and 108 flags at
  $148 peak liquidity, so the three-month window predates it. No provider call was
  spent, no run was submitted, and no commit or push was made.
