# Animated Backtest Replay: audit and implementation plan

Initial audit: 7 Dec 2026. Implementation and verification update: 9 Dec 2026.
Milestones below are prefixed **R** to distinguish them from the existing project
and architecture milestones. The original audit is preserved below; current
implementation evidence and remaining acceptance gaps are recorded here.

## Implementation status, 9 Dec

R1 to R6 are implemented and included in local integration commit `50d71d5`.
R7 remains open for the complete repository gate and remaining accessibility and
private-session browser checks. This is not an exact visual-match sign-off.

- Existing Python execution paths emit optional observations into an immutable,
  independently hashed sidecar. Stored outcome hashes and engine version are not
  changed by playback. Cache-only delivery checks owner or explicit demo access.
- `/runs/[id]/replay` starts paused. One lightweight-charts instance receives
  reached candles, indicators and events. Transport, equity, positions, timeline,
  rule evidence and account figures use recorded frames, not a second evaluator.
- Supplied comp geometry drives the eight-card strip, chart, 300px context rail
  and lower equity/timeline row. Example comp figures are never substituted for
  engine evidence. Phone controls stack rather than copying desktop coordinates.
- Private sessions use a server-derived non-credential binding, same-origin HEAD
  revalidation, expiry/poll/focus handling and a shared gate for keyboard and
  pointer playback actions. Canonical chunk bytes are checked by SHA-256 and size.
- Unavailable live descriptors preserve null trace metadata and explicit reasons.
  Ready descriptors still refuse missing evidence. No extra dependency was added.

Verification actually run:

| Check | Result |
| --- | --- |
| Backend replay suites | 253 tests passed |
| Web replay suites, including TSX presentation | 399 tests passed |
| Production Next.js build and TypeScript | Passed |
| Full web ESLint | Passed |
| Local Playwright/Chrome `qa:replay` | Passed at 1672, 1440, 1024, 820, 768, 390 and 320px; no recorded console/network errors |
| Rapid seek regression | 48 seeks plus chart inspection passed before the later session-gate integration |
| Impeccable changed-file detector | No findings at the recorded pass |
| Full backend run | 1,086 passed; one history-provider assertion failed, then its corrected test passed separately |
| Full web run | Lab first-paint timeout remains under the default five-second budget; isolated file passes all 33 tests with a 15-second budget |

Browser evidence: `web/screenshots/qa-replay/`, including `results.json`, start,
trade, completed and responsive captures. These are local QA artefacts, not
fabricated examples or a deployed-browser pass. Playwright MCP, axe and a native
screen reader were not available. Full WCAG AA conformance is not claimed.
Private-session keyboard revocation is unit/code reviewed but still needs a
live authenticated browser scenario. Loading/network-error/stale-session variants
have unit coverage, not a complete visual-state matrix. No live provider calls
were made for this replay verification.

Limits remain explicit: the browser retains full snapshots and refuses traces
above 10,000 frames, 100,000 events, 32 MiB, 120 chunks or one MiB per chunk.
This is a bounded refusal, not a checkpoint/LRU implementation or truncation.
The recorded 384-frame browser seek is not proof of a 10,000-frame latency budget.

## Short implementation plan

1. **R1, complete:** audit engine, exact data, chart APIs, references and tests.
2. **R2:** pin existing outputs, then add optional engine observation and an
   immutable replay sidecar with strict Python/Zod contracts.
3. **R3:** build a pure playback controller and indexed checkpoint-based seeking.
4. **R4:** add a persistent cursor-bounded chart adapter using lightweight-charts.
5. **R5:** compose controls, timeline, positions, actual evidence and replay metrics.
6. **R6:** link eligible runs from Runs, Reports and completed Lab results.
7. **R7:** prove final parity, no future leakage, long-run performance and accessible
   operation. No live trading or data fetching enters playback.

The original proposed files/interfaces are in section 4; historical audit gaps
and baseline failures are in sections 2 and 7. See the status above for current
evidence rather than treating the original future-tense plan as current state.

## 1. Direction and scope

For a trader inspecting why a completed strategy run entered, refused, exited or
lost money. Operate mode: the historical chart leads, with transport controls,
account state and inspectable evidence beside it. Preserve Instrument Sans, forest
surfaces, lime actions, semantic red/green/amber and the existing six-page shell.

Reviewed the approved Lab, Runs and Reports images in `docs/ui-design/`, plus
`REFERENCE_MANIFEST.md`, `DESIGN_SPEC.md`, `IMPLEMENTATION.md`, the existing
architecture audit and roadmap, `docs/research-framework.md` and the risk rulebook.
The reference's perpetual funding and sample numbers are not engine evidence.

The implementation will use the existing Python execution engine and
`lightweight-charts` 5.3.0. No second execution engine, chart library, live feed,
trading SDK, new theme or large UI library is required.

## 2. Audit: authoritative behaviour

### Execution and accounting

The source of truth is `backend/src/strategy_lab/engine/loop.py`, not a new
TypeScript simulation. `run_compiled` and `run_portfolio` share execution helpers.
The portfolio folds the sorted union of timestamps over one account; trade and
signal indices are still local to each pool.

Actual order, from `loop.py:1290-1415` and `loop.py:1514-1657`:

1. Pending exits at the current pool's open.
2. Kill handling, when requested.
3. Entries armed by an earlier pool-local close, sizing, portfolio allocation,
   participation/cash adjustment and actual fill.
4. Liquidation then stop/target checks, or the reverse if the stored risk policy
   requests it. Stop/target collision uses the stored ambiguity policy.
5. Tighten-only trailing update from the completed candle, effective for the next
   check, not retroactively against the candle that produced it.
6. Borrow accrual for positions still open.
7. Account risk observation using this candle's marked equity.
8. Close-phase strategy decisions or holding-limit exit arming, then the forced
   `poolEnded` close on each pool's last supplied candle.
9. Final account mark and one full equity point for this timeline step.

Pending exits precede liquidation. Both `stopFirst` and `targetFirst` exist in
code, although parts of the older rulebook describe only the default. Replay
must display the manifest's policy, not silently apply a new one.

There is no intrabar tick path. OHLC cannot establish the actual order of high
and low. Model phases are shown as model phases on a completed candle, never as
invented sub-second market timestamps or animated price ticks.

### Data retrieval and exact history

`CandleCache.read_candles` reads ascending `[start, end)` rows without a count cap.
Ingestion pages backwards in batches of 1,000, rejects forming bars using the
timeframe plus 15-second grace, and flags gaps without forward filling. Coarser
operands are epoch-aligned local aggregates; incomplete buckets are not available
to the strategy. Use the original base candles and completed-bucket mappings, not
a separately seeded higher timeframe.

Current HTTP/chart reads are not a replay dataset:

| Surface | Limit/loss | Consequence |
| --- | --- | --- |
| Backend generic pool candles | Latest 5,000 by default and at most 5,000; no run binding | Can include newly cached candles outside a run and omit earlier inputs |
| Web `/api/candles` | Defaults to 600, at most 5,000, exclusive `before` paging | Browsing history, not proof of the original input membership |
| Run trades route | Defaults to 500 with offset paging and truncation metadata | Must fetch every page or use the full run envelope |
| Run equity route | Defaults to 2,000, maximum request 20,000, may downsample | Cannot drive exact candle-level account state when downsampled |
| `RunView` | At most 180 equity points and first 120 trades | Deliberately unsuitable for replay |
| Full stored run envelope | Full result, but no source candles or complete trace | Useful outcome binding only |

Evidence: `api/reference.py:253-289`, `api/runs.py:174-245`,
`web/app/api/candles/route.ts:19-87`, `web/lib/view/runs.ts:486-490`.

Append-only cache rows do not freeze membership: a later candle inserted into a
former internal gap changes the series hash. Select original per-pool bounds
from manifest quality metadata where available and verify the original hash;
global bounds alone can include later additions to a shorter pool. The window
is the **effective input extent**, not necessarily the originally requested empty
leading/trailing intervals.

The canonical checksum uses Python `repr` of OHLCV and includes flags
(`ingest/client.py:621-628`), not JSON hashing. Validate on the backend using that
unchanged function; do not reinterpret it with JavaScript `JSON.stringify`.
Do not revalidate/repair flags while reading: some flags depend on batch context
or a following candle and are part of the original input bytes, not an additional
trading signal to expose at a historical cursor.

### Current stored evidence

| Evidence | Existing source | Sufficient for full replay? |
| --- | --- | --- |
| Canonical strategy, risk, costs, allocation, hashes, engine/code identity and window | `engine/manifest.py`, `engine/runner.py` | Yes for inputs, subject to exact cached candle verification |
| Actual trade fills, side, quantity, fees, slippage, financing, exit reason, local indices | `engine/types.py`, `engine/report.py` | Yes for closed trades, not the full position lifecycle |
| Full account cash, signed position value and equity at every timeline step | `result_json` from `result_payload`; `EquityPoint` | Yes for close-of-frame account marks; the separate equity table omits cash/position decomposition |
| Sizing approval/refusal, cap flags, estimated entry/stop, planned size | `EntryDecision`, `SizingDecision` | Partial: no rule operand evidence or complete successful risk-check history |
| Proposed/decided/filled-or-unfilled intents | `engine/decisions.py` | Partial: timestamps can refer to the proposal, not the actual fill |
| Risk changes with observed value, limit, action and state | `risk/events.py`, `risk_events` table | Yes for emitted interventions, not evidence that every unlogged check passed |
| Initial target, separate static/trailing/effective stops, running extrema and borrowing | `_State`, `Position`, `OpenPosition` in memory | No historical snapshots or stop-change log |
| Rule leaves/groups, operands, previous cross values and null/short-circuit status | `strategy/compile.py` evaluator | Not recorded |
| Allocation outcome/order | `BacktestResult.allocation` | Hashed, but omitted by `result_payload` and therefore not persisted as execution evidence |

Do not reuse `_proposed` fixture position/funding/liquidation additions as recorded
engine evidence. Margin here is synthetic borrowing on pool candles, not perpetual
funding. Spot must not acquire invented borrow or liquidation events.

### Existing discrepancies to preserve, not fix inside instrumentation

These are static findings requiring focused reproducers before any separate
execution-policy fix. No outcome was changed in R1.

- `FillLedger.fill` copies proposal `ts/index` (`decisions.py:159-191`). A pending
  exit's fill row can carry the prior signal candle even though the Trade has the
  correct actual fill coordinates. Existing arrays are not a global event clock.
- A pool can stage an entry, miss intervening timestamps and fill later after
  another pool caused an account halt; the fill-stage guard does not recheck
  `monitor.can_enter()` (`loop.py:1533-1553`). Replay must not claim that the halt
  blocked every pending entry.
- Deferred liquidation of missing-bar pools is documented but not latched;
  inactive pools are skipped and retested later (`loop.py:1142-1172`). Equality
  with maintenance also survives in the current implementation.
- `split_report` compares local trade/decision indices with global equity segment
  indices (`splits.py:162-174`), a risk for irregular portfolio timelines. Replay
  must not silently replace the stored segment figures with new ones.
- Several account sums use caller/runtime iteration order. Instrumentation must
  not reorder floating-point accumulation while adding a stable event sequence.

Seeking must never refold successively truncated data: the engine force-closes
positions at the last supplied candle, so each prefix can create a different exit,
fee and equity result (`loop.py:1010-1049`).

## 3. Proposed architecture

```text
Existing complete engine fold
  + optional non-mutating recorder at actual execution/evaluation points
    -> versioned, immutable replay sidecar
       + exact run input provenance + separately hashed trace
       + source candles + ordered facts + account frames/checkpoints
         -> bounded cache-only replay API
           -> Zod-validated browser data
             -> pure cursor/controller and indexed seek
               -> existing lightweight-charts + replay panels
```

### A. Additive engine observation, not execution changes

Add an optional recorder to `run_backtest`, `run_compiled` and `run_portfolio`.
The default stays unobserved. Recording captures copies after authoritative
calculations and cannot approve orders, compute sizes or change engine state.

Instrument the existing evaluator calls, not a new rule evaluator. Record the
actual leaf/group outcomes and operands, including previous values for crosses,
lag, completed coarser source bucket, undefined/warm-up, and not-evaluated branches.
Do not run short-circuited branches just to populate an explanation.

Record entry sizing/permission/clamp/fill separately. Record stops/targets before
state is cleared, each trailing before/candidate/after value, financing deltas,
maintenance inputs, actual risk observations, pending signals and final marks.
Pass a recorder to the primary run only: `_record` also invokes cost sensitivity,
and those passes must never pollute the trace.

### B. Versioned sidecar contract

Proposed types, to be finalised and tested in R2:

| Type | Required fields/meaning |
| --- | --- |
| `ReplayDescriptor` | `schema: replay/v1`, run id, source result/manifest hashes, full-payload/risk-log sidecar digests, engine/build and recorder versions, trace origin, source candle hashes, data origin, availability/reason, frame counts, checkpoint/chunk bounds and sidecar hash |
| `ReplayFrame` | Global `frame_index`, candle-open timestamp, presentation close timestamp, active pool/local candle index map, final marked cash/position/equity, risk state and event range |
| `ReplayEvent` | Stable id from source/build/recorder identity plus append `seq` (not the artifact hash that contains this event); frame index, execution phase, pool/local index, kind, actual facts, separate signal/fill coordinates, intent/position links when known |
| `ReplayRuleEvidence` | DSL path, operator, actual operands, previous cross values, lag/source bucket, `true`/`false`/`undefined`/`notEvaluated`, and reason |
| `ReplayPosition` | Side, quantity, entry fill and identity, current mark plus mark timestamp, static stop, target, trailing/effective stop and source, borrowing, accrued costs and pending exit |
| `ReplayCheckpoint` | Exact account and open-position state plus cumulative counters at a global frame; immutable state from which bounded event deltas restore a later frame |
| `ReplayIndicatorSample` | Canonical operand/request identity, timeframe, parameters and component, source bucket and known-at coordinate, nullable value plus availability status from the compiled engine arrays |

Append sequence is assigned at the execution site. Sorting trades/intents by
timestamp, kind or pool is not a substitute. Preserve allocation order separately
from pool-sorted stop/close passes. Undefined identities remain explicitly absent,
not guessed by equal price or time.

In a portfolio, a frame advances the shared timeline, not every market by one
local candle. Gaps remain gaps. A non-active pool has a timestamped last-known mark,
not a synthetic tradable candle. Switching the displayed market does not reset
the account or reinterpret its equity as that market's separate account.

### C. Persistence and eligibility

Store the replay artifact outside the existing manifest/result payload. Use
additive SQLite replay metadata and indexed frame/event chunks with sparse seek
checkpoints. Reuse standard JSON/hash utilities, SQLite and standard-library
compression if measurement justifies it; no dependency is planned.

Capture exact source candles and their flags once in the run-bound artifact so
cache changes after preparation cannot silently alter a replay. Before preparing
an old artifact, read only the manifest window/pool set and verify every canonical
candle checksum. No network fetch, reseed or generic latest-price endpoint is
allowed during preparation or playback.

New observed runs save the sidecar atomically with the run. Existing rows and
hashes remain untouched. Do not add trace fields to hashed Trade, IntentRecord,
SizingDecision, allocation rows, the legacy result payload or the manifest. Give
instrumentation its own version; changing `ENGINE_VERSION` changes the result hash.

Old runs without traces report `notRecorded`. An explicit cache-only preparation
operation may generate a **separately labelled reconstructed** artifact only if a
compatible engine is available and hashes, full payload/metrics, risk events and
derived validation tables all match. A matching final equity alone is insufficient.
Unavailable historical engines, changed candles or missing data fail closed.

Proposed reasons: `notRecorded`, `missingCandles`, `candleMismatch`,
`engineUnsupported`, `resultMismatch`, `traceMismatch`, `tooLarge` and `emptyRun`.
An existing run with no trades is still replayable if its candles and trace exist.

Read routes return existing artifacts only. For the initial release old-run
preparation is **operator-CLI-only**, with no HTTP preparation route. It is never
an expensive side effect of `GET` or opening a run list.

Replay reads require the owning signed-in wallet or an explicit server-side
public/demo allowlist entry. An unowned legacy row is not implicitly public.
Apply that check before loading source data on the page, descriptor and every
chunk; an artifact hash/cursor does not grant access. This is a replay-specific
policy, not an assumption that existing public run reads enforce ownership.

Preparation takes one consistent source snapshot: hash, observe and persist the
same captured candles and source documents, never verify one read and execute
another. Publish metadata, chunks and checkpoints atomically only after parity
checks. Concurrent preparation is single-flight by source identity, with one
preparation worker initially. Do not replace an existing immutable artifact.

Admission limits for the initial implementation, enforced before expensive
materialisation and validated by R7:
- At most 50 original pools, 100,000 source candles in total and 100,000 merged
  frames. This accommodates the 23-pool demo and a ten-pool case with 100,000
  candles total, not 100,000 candles per pool.
- At most 2,000,000 recorded events and 256 MiB decoded artifact bytes. Exceeding
  any limit refuses publication with `tooLarge`, never truncation/downsampling.
- Checkpoints at most 128 frames apart. Chunks contain at most 256 frames, 4,096
  events and 1 MiB decoded bytes, whichever bound is reached first. Dense frames
  can span chunks with sequence subranges and an explicit frame-complete marker.
- Validate ranges and cursor length (maximum 512 bytes), bind them to source
  identity, and apply SQL limits/bounded decoding before loading content. Enforce
  decoded limits too if compression is used.
- Declare replay read limits of 60 descriptor and 120 chunk reads per minute per
  client, with the global read limit still applying. No preparation POST is
  registered. Reject floods before decoding artifact content.
- Browser chunk cache is bounded by both 32 chunks and 32 MiB decoded content.
  Deduplicate seek requests; cancel obsolete requests and reject late responses
  by identity/generation even when cancellation loses the race.

Separate input availability from trace availability in the descriptor. Proposed
reads are `GET /api/runs/{id}/replay/v1` for metadata/capabilities and
`GET /api/runs/{id}/replay/v1/frames` for bounded chunks. A chunk cursor is bound to
the artifact hash, schema, global frame and pool membership. Never mix two trace
identities during seeking. Source provenance is independently `synthetic`,
`coingecko` (when supported by capture evidence) or `unknown`; a live server mode
and zero API calls do not establish the origin of the bars.

The versioned canonical sidecar integrity envelope covers source binding, full
stored result and risk-log digests, engine/build/recorder identities, `recorded`
versus `reconstructedVerified`, candles/flags, ordered frames/events, checkpoints
and chunk/index metadata. Each chunk is verified against the descriptor's
expected chunk digest and identity before use. These new digests do not replace
legacy hashes. The on-chain result anchor does **not** attest the sidecar, and a
checksum is not a signature or proof that historical instrumentation existed.
Canonical hashing excludes the digest field being calculated; event identifiers
use a source identity independent of the final artifact hash to avoid cycles.

Supported engine/build/recorder combinations form a declared compatibility map.
Unknown builds, including unidentifiable dirty historical source, cannot acquire
original-trace status by matching final outputs. Refuse unsupported reconstruction
and never load code, modules or Git revisions named by a manifest. Always identify
the implementation that generated reconstructed evidence.

Browser caches are keyed by API/data mode, run, artifact and access context.
Sign-out/account changes clear private replay data and stop playback. Swapped
chunks, checkpoints, fixture/live identities and cross-run cursors are refusals,
not display guesses.

Use a genuinely read-only database dependency and a consistent read transaction.
Existing generic dependencies open writable connections that apply schema work;
even `connect(read_only=True)` currently creates the parent directory before its
read-only branch. The new read path must not create a database/directory, write
coverage or ledger rows, instantiate ingestion, generate fixtures, or execute a
backtest. Test those absences. Keep descriptors/chunks `no-store` initially;
browser caching is keyed to verified artifact identity and bounded. Do not return
304 from a run hash alone if its backing cache has not been verified.

### Current fixture eligibility

The committed `candles.json` contains 480 synthetic candles matching
`run-synthetic` under the canonical checksum, independently checked in the data
audit. The other run fixtures (`run-dead-pool`, `run-liquidation`, `run-short`)
have no matching candle file through the current fixture client. None contains a
full authoritative decision trace. Their engine version is 0.7.0, while the
installed engine is 0.8.0.

The fixture `reproduce` client copies a stored hash and explicitly says it did
not execute the engine. Its `match: true` must not become replay verification.
Create dedicated, pristine, labelled synthetic replay artifacts for the new
scenarios using the instrumented real engine. Do not regenerate or enrich old
run fixtures to make an unavailable historical trace appear recorded.

No runtime database/cache was inspected during R1, so real-run availability is
not established by this audit.

### D. Cursor, playback and metrics

The pure controller owns `frame_index`, `status` (`paused`, `playing`, `complete`,
`unavailable`), speed and mode. It never executes a strategy. A separate clock
adapter dispatches elapsed presentation time. Speed is one of 0.5, 1, 2, 5, 10 or
20 and affects the presentation cadence only.

- Continuous advances closed frames; candle mode advances exactly one frame per
  step; trade mode jumps to the next actual trade boundary.
- Previous/next significant-event and trade lookups use indexed frame references.
  Several events in one frame retain engine order; selecting an event highlights
  it within that completed frame, without implying intrabar tick precision.
- Seeking backwards restores a checkpoint and applies bounded deltas. Do not
  subtract previously accumulated floating-point PnL or rerun a backtest.
- Every frame uses the recorded account mark. Completed trade counters and PnL
  recognise exits only when reached; open-position fees/financing come from the
  trace, not a trade's final totals borrowed from the future.
- Define gross unrealised versus net realised/cost totals explicitly and record
  their reconciliation. Slippage is already inside fill prices and must not be
  subtracted again. Final realised/fees/financing and equity must equal the stored
  result under its exact definitions.
- Current drawdown uses only reached marked equity and a cursor-bounded peak;
  compare final maximum drawdown with `engine/metrics.py`, not a newly invented
  denominator. Break-even trades are neither wins nor losses.
- Auto-pause on hidden tab, navigation, data identity changes and completion.
  Reduced motion starts paused, removes highlight animation and retains manual
  stepping; explicit Play remains available.
- Playback cannot advance into an unloaded/incomplete frame or skip events to
  catch up. A delayed seek pauses and shows a named loading state while retaining
  the last complete frame and its actual timestamp/metrics. On chunk failure show
  a persistent error with Retry/Back; retry never auto-resumes. A stale response
  cannot pair a target timestamp with old metrics.

#### Metric inventory and parity

The compact visible row contains equity, realised/unrealised PnL, return, current
drawdown, open positions, completed trades, wins/losses, liquidations and paid
costs. Additional supported metrics remain inspectable in the account panel.

| Metric group | Cursor meaning and terminal oracle |
| --- | --- |
| Equity/cash/signed position value | Recorded frame mark; terminal equality with the full stored equity point and final equity metric |
| Realised PnL | Completed trade net PnL only, recognised at the reached exit; final equality with the stored trade sum |
| Unrealised PnL | Recorded current-position mark-to-entry PnL, with open fees/financing separately named; exact account reconciliation, no guessed liquidation price |
| Return | Current recorded equity versus manifest initial equity, never final return before completion |
| Current/max drawdown and duration | Reached marked curve only; retain the existing metrics algorithm and compare final maximum/duration to the stored result |
| Trades/wins/losses/break-even/liquidations/forced exits | Reached completed exits; use existing exit reasons and strict positive/negative win/loss tests |
| Fees/slippage/borrow financing | Recorded cumulative execution/accrual facts so far; no future exit costs; final agreement with stored totals; no perpetual funding unless actually modelled and recorded |
| Win rate/profit factor/average and largest win/loss/expected payoff | Closed trades through the cursor under the existing engine definitions, including null reasons for no trades, no losses or a missing side of expectancy |
| Holding/time in market, risk/cost counters and remaining supported metrics | Use recorded held-frame counts and reached facts; no full-run denominator disguised as a cursor statistic. Terminal equality with every supported stored metric; unsupported prefix definitions are named unavailable, never invented |

Add prefix goldens for no trades, only wins, only losses, break-even trades and
an open margin position. Keep per-position effective leverage separate from the
configured account maximum; do not reuse a summary's final leverage as an entry
fact. `funding` is explicitly not applicable for this pool-margin engine; borrow
financing is the modelled cost.

### E. Progressive chart and UI

Use a dedicated `/runs/[id]/replay` route inside the existing shell. A `Back to
run` link and a visible **Historical replay · Simulation only** label distinguish
it from a live feed. The Strategy Ticket is not embedded into replay.

The root shell already wraps child routes and sidebar prefix matching keeps Runs
active. Use direct authorised run lookup, not `loadRun`'s first-page search:
the list defaults to 50 rows and can miss older deep links. Replay loading,
error and unavailable pages retain the Simulation notice too.

Layout: compact run/market/timeframe header, replay-only metric row, large candle
chart, persistent transport bar and seek slider, then equity and event/evidence
panels. On small widths panels stack/collapse, but Play, step, speed, cursor and
seek stay accessible. No changes to the sidebar/global navigation.

The initial viewport targets a configurable 60-candle window, but only reached
candles exist in the chart from the first frame. Warm-up does not justify showing
future candles. History stays available for pan/zoom within the reached prefix.
Do not fit the full run or reveal a future time-domain through hidden series.

Keep one chart instance. Append candle/volume points on forward playback; set a
reached prefix once for backward/random seek. Clip indicator series, markers,
price lines, data tables, tooltips, equity, counters and event log to the cursor.
Follow the current candle unless the user pans into reached history; offer an
explicit return-to-cursor control. Preserve crosshair/keyboard inspection, resize,
volume, TradingView attribution and full-screen support.

Do not feed a sliced prefix into `ChartWorkspace` unchanged. Specific hazards:
- `PriceChart.snapBack` can snap a future trade onto the last revealed candle
  (`price-chart.tsx:144-185`). Filter on event coordinates before marker creation.
- The current zero-candle effect returns without clearing previously painted
  data (`price-chart.tsx:505-518`). Reset clears every series, marker and hover.
- Current candle/equity data effects replace full series; indicator changes
  remove/recreate panes (`price-chart.tsx:581-664`). Separate stable topology
  from append/seek data. Cursor changes are never React mount keys.
- `buildIndicatorGroups` derives final display cutoffs and final `line.last`;
  null points are omitted and `valueAt` can carry an earlier valid value through
  an undefined interval (`web/lib/indicators/build.ts:220-235,294-330`). Replay
  uses recorded source/known-at samples, preserves null intervals and never
  treats a partial coarse chart bucket as a completed strategy operand.
- Existing historical target/liquidation annotation helpers use eventual exits;
  they are not suitable for active replay overlays (`web/lib/lab/annotations.ts`).

The installed library supports `ISeriesApi.update`, `setData`, `pop`, retained
marker plugins, bounded logical ranges, panes, price lines and series primitives.
Use `update` forward and `setData` for random/backward seek. `historicalUpdate`
does not remove future points and is not rewind. Do not use always-animated
`scrollToRealTime` for reduced-motion following.

Render only recorded target/stop changes. Do not reuse a future trade exit price
as a planned target. Prefer bounded line-series segments for position levels;
chart-wide price lines can incorrectly extend into times before entry. Avoid a
custom primitive unless line series cannot represent the recorded segment.

Future event contents/trade counts/final results remain outside the active view.
Next-event/trade controls may resolve their destination internally but must not
show its future price/PnL/reason. Final results are revealed at completion or in
an explicitly separate final-results section, never used by live replay cards.

Render names, DSL paths, evidence and errors as text only, including chart
tooltips. Bound long labels and neutralise misleading presentation control/bidi
characters without mutating provenance bytes. No HTML/Markdown interpretation or
metadata-driven executable links. Add hostile-text and long-content tests.
Include Data by CoinGecko where applicable and TradingView attribution deliberately;
the current shell must not be assumed to render `SiteFooter` automatically.

#### Accessibility acceptance contract

- Native labelled transport buttons, mode select/radios and seek range. The range
  exposes min/max/step plus frame and UTC `aria-valuetext`; arrows and Home/End
  work. Same-frame events are individually keyboard-selectable with selected
  state, pool, timestamp and model phase. Shortcuts do not intercept inputs,
  chart inspection keys or another control's Space/Enter action.
- Manual seek/event inspection pauses playback. Frame changes never steal focus
  or replace a focused event node. Collapses expose `aria-expanded`/`aria-controls`
  and remove hidden contents from tab order. Route changes announce the heading.
- Modal full-screen expansion has a name, inert background, contained focus,
  Escape/Close, reachable Pause and focus restoration. Chart-inspection Escape
  is handled before a surrounding overlay, without cascading unrelated handlers.
- Effective motion reduction is OS **OR** saved `sl:reduce-motion=true`, reactive
  to either changing. Start paused until resolved. New reduction pauses and removes
  animated following/highlights; clearing it never auto-resumes. Test all four
  combinations. Highest-speed playback has no flashing highlight loop.
- One concise polite status region for play/pause, completion, loading and manual
  seek outcomes. No per-frame candle/PnL announcements at 20x, duplicate live
  announcements or automatic focus moves. Persistent errors are announced once.
- A discoverable structured candle/indicator and equity-history table with
  captions, headers, units, UTC times and bounded keyboard-operable pagination.
  Positions and evidence are readable without canvas/hover. Future rows/labels
  are absent from the active DOM/accessibility tree, not merely hidden visually.
- Unknown/warm-up/not-evaluated/last-known marks have explicit words. Text/shape
  supplement event colours. Measure 4.5:1 text, 3:1 large text/essential control
  contrast and visible focus. Existing faint text and 36px kit buttons are not
  automatic passes; replay targets are at least 44px without overlapping hitboxes.
- Keep the transport sticky within the content flow rather than adding a second
  fixed bottom bar over the existing mobile navigation. Account for safe areas,
  short landscape heights, keyboard focus, 200% text, 400% zoom/reflow and text
  spacing. Local table scrolling must not create page-wide overflow. The chart
  must not trap touch users trying to scroll vertically.
- Loading skeletons are hidden from assistive technology, with readable busy
  status and no fabricated progress. Distinguish unavailable, empty input, valid
  no-trades replay and no filtered events. Recovery is not a transient toast.

R7 includes automated checks plus a keyboard-only and real screen-reader
walkthrough. If a screen reader is unavailable, name that gap rather than claiming
WCAG conformance from browser snapshots. The 44px floor is a project requirement;
do not mislabel it as a WCAG 2.1 AA target-size criterion.

## 4. Exact change map

All entries below are proposed, not implemented. Unrelated New Run/strategy WIP
must not be bundled into these changes.

| Milestone | Existing files to extend | New files/interfaces |
| --- | --- | --- |
| R2: evidence and trace contract | `backend/src/strategy_lab/engine/loop.py`, `strategy/compile.py`, `engine/runner.py`, `engine/runstore.py`, `engine/reproduce.py`, `store.py`, `api/app.py`, `api/deps.py`, `api/security.py`; `web/lib/contract/index.ts` | `backend/src/strategy_lab/engine/replay.py` (recorder/types), `engine/replaystore.py` (sidecar store), `engine/replay_inputs.py` (hash-verified run-bound inputs), `api/replay.py` (bounded cache-only reads), `web/lib/contract/replay.ts` (Zod mirror); tests for trace parity/store/API |
| R3: controller and loading seam | `web/lib/api/client.ts`, `web/lib/api/browser.ts`, `web/lib/prefs.ts` only for actual persisted speed/density/motion preferences | `web/lib/replay/load.ts` (direct authorised loader), `controller.ts`, `state.ts`, `use-replay.ts`, `chart-data.ts`; `web/app/api/runs/[id]/replay/v1/route.ts` and `v1/frames/route.ts`; cursor/speed/seek tests |
| R4: chart | `web/components/lab/price-chart.tsx`, `web/components/lab/ohlcv-legend.tsx` only where shared capabilities are needed; existing indicator helpers remain authoritative for ordinary Lab | `web/components/replay/replay-chart.tsx` thin adapter; no second chart engine; chart prefix tests |
| R5: historical interface | Reuse `web/components/ui/kit.tsx`, existing overlay and formatting helpers, existing chart theme | `web/components/replay/replay-screen.tsx`, `replay-controls.tsx`, `replay-timeline.tsx`, `position-panel.tsx`, `decision-panel.tsx`, `replay-data-table.tsx`; `web/app/runs/[id]/replay/{page,loading,error,not-found}.tsx` |
| R6: entry points | `web/components/runs/runs-screen.tsx`, `web/components/reports/reports-screen.tsx`, `web/components/lab/results.tsx`, `web/components/lab/lab-screen.tsx` and respective server loaders if capability metadata is needed | Shared eligible/unavailable Replay link bound to the displayed run, not the edited ticket; lightweight availability metadata, no trace generation in list reads |
| R7: proof and documentation | Existing golden/parity suites and QA conventions; `PROGRESS.md`, `DECISIONS.md`, `docs/ui-design/` | `web/scripts/generate_replay_fixtures.py`, `web/fixtures/replay/v1/`; `backend/tests/test_replay.py`, `test_replaystore.py`, `test_replay_api.py`; `web/tests/replay/` suites; `web/scripts/qa-replay.mjs`; replay usage and measured performance report |

Shared engine domain types and legacy HTTP result shapes stay unchanged unless a
separate demonstrated need requires a versioned migration.

## 5. Seven-milestone roadmap and exit gates

- [x] **R1 Audit and plan.** Source findings, reference inspection, exact change map,
  baseline checks and blockers documented. Report to the user before R2 changes.
- [ ] **R2 Event model/instrumentation.** Observe one full fold and persist a trace;
  traced/untraced hashes, full results, metrics, validation tables, risk events,
  allocation and terminal state match. Migrate a legacy database without changing
  old rows. Same-candle order and signal-versus-fill timing have golden tests.
  Pin pristine pre-instrumentation synthetic 0.8.0 output first, so traced and
  untraced implementations cannot regress together undetected. Identical capture
  identity produces identical canonical traces/checkpoints/hash on repeated runs.
- [ ] **R3 Deterministic controller.** Play/pause/resume/restart, stepping, speed,
  modes, previous/next events and arbitrary seek are pure and tested. One clock
  subscription cleans up on unmount and data identity change.
- [ ] **R4 Chart integration.** Progressive candles/volume and actual configured
  indicators never exceed the cursor; target/trailing/entry/exit overlays use
  reached recorded events only. Backward seek removes all future state.
- [ ] **R5 Research interface.** Metrics, positions, equity, event filtering and
  actual decision evidence stay cursor-consistent. Undefined and skipped rules
  are distinguishable. Final values reconcile with stored output.
- [ ] **R6 Entry points.** Runs, associated report and completed Lab output link to
  the correct run. Unavailable is explained. Back navigation preserves the Lab
  ticket and does not issue a new run or spend data quota.
- [ ] **R7 Release proof.** Full test/type/lint/build gates; independent code,
  security, test-gap and accessibility reviews; real-browser verification,
  historical parity and measured long-run performance. No live trading path.

At each milestone list paths, tests, reviewed diff, blockers and remaining
requirements here and in `PROGRESS.md`. Commit only on a green project gate;
never push without the user's explicit instruction.

## 6. Test matrix and performance targets

Use existing synthetic golden helpers and recorded fixtures, not live market
calls. Add deterministic scenarios for spot, leveraged long/short, stop/target
collision under both policies, long/short trailing, liquidation, rejected sizing,
portfolio rejection, same-frame entry/exit, terminal pool closure, no trades,
warm-up, incomplete coarser bucket, gaps, and irregular multi-pool timelines.

Required negative cases: absent trace/candles, altered checksum, changed source
result, unsupported historical engine, sidecar tampering, invalid pagination,
unbounded request, stale/mismatched chunk identity and new source data arriving
while the controller is playing.

Use a common complete-state oracle at selected frames: sequential stepping,
every supported speed, mid-play speed changes, restart, backward/forward seek
and checkpoint boundaries must produce the same positions, pending signals,
stops/targets, risk state, accrued costs, metrics and visible projection.

For no-lookahead tests use two complete equal-length datasets identical through
cursor t and different afterwards. Their revealed projections through t must
match, including a pending signal before its next pool-local fill, rule evidence,
source buckets, open-position costs and labels. Do not create the oracle by
refolding truncated inputs. Full-trace repeated-capture tests catch omissions,
duplicates and reordered events independently of result hash parity.

Also cover over-5,000-bar input recovery, flags-only changes, timeframe-key
mismatch, per-pool bounds, an append outside the original range, an insert into
an internal gap, genuine read-only storage, and no database/ledger/coverage
changes on either successful or failed GET requests. Prove no network call with
a transport that fails if invoked.

Legacy immutability checks compare original row bytes before and after migration,
successful preparation, refusal and injected sidecar-write failure. Security
cases cover signed-out/other-wallet reads, unowned legacy rows, allowlisted demo
reads, copied private cursors, hostile labels, changed risk/metrics with an
unchanged legacy result hash, corrupted checkpoints and checksum/capture races.

Browser proofs: Play/pause/Enter/Space controls, range-key seek, forward/backwards
round trip, no future marker/indicator/metric/tooltip, visible cursor, full screen,
pan/scale, event inspection, collapsed panels, unavailable/loading/error states,
navigation cleanup and reduced motion. Capture at 1672, 1440, 1024, 820, 768, 390
and 320 widths. Check console and failed requests. Playwright MCP is unavailable
in this session, so installed Playwright/Chrome is the available browser route.
Verify normal motion as well as both reduced-motion sources, and execute the
accessibility acceptance contract above. Source inspection is not a screen-reader
or rendered-accessibility pass.

Proposed measurable targets, not achieved claims:
- Short run: the existing 20-bar hand-computed golden series.
- Representative run: 10,000 candles plus a shared-account irregular portfolio.
- Long run: 100,000 deterministic candles, plus a ten-pool merged-timeline case.
- These supported-size cases must reconstruct every candle/event/checkpoint
  exactly across chunks, without omission, duplication or downsampling. Exercise
  dense same-frame events across chunk boundaries, delayed/retried loads and
  obsolete seek responses; transport waits at the last complete loaded frame.
- One chart construction per mount; no backtest calls during transport.
- Random seek state lookup p95 below 50 ms and UI response p95 below 100 ms on the
  recorded test host; disclose measurements rather than assuming them.
- Bounded chunk fetches and retained cache, stable subscription/listener counts,
  no post-unmount clock or stale async updates. Check memory over repeated seek
  and route-entry loops. If exceeded, optimise delivery/rendering, never drop
  outcome-bearing events or change the original run.

## 7. Baseline and remaining blockers

R1 changes documentation only. No engine, chart, database or API architecture has
been changed by this replay audit, and no CoinGecko call has been made.

Baseline on the existing working tree:
- `pnpm test`: **669 passed**, one Starlette/httpx deprecation warning.
- `pnpm --dir web test`: **183 passed, 8 skipped**; the live-only tests remain
  skipped. Existing Vite config warning about `__dirname`.
- `pnpm typecheck`: passed, 117 Python source files.
- `pnpm --dir web typecheck`: passed.
- `pnpm lint`: passed, 118 files formatted.
- `pnpm --dir web lint`: **failed** at `web/lib/use-media-query.ts:16`,
  `react-hooks/set-state-in-effect`. This predates replay work and is left visible,
  not suppressed or fixed as an unrelated architectural change during R1.
- Secret scan and boundary check: passed.
- `pnpm --dir web build`: passed; compiled, typechecked and generated all existing
  routes. The dev server was stopped first to run the build alone.
- Full root `pnpm check`: **failed** at that same web lint error after Python
  lint/typecheck, 669 backend tests, secret/boundary scans and web typecheck passed.
  Its web test/build stages were not reached; their separate passing runs are
  reported above. No clean-gate commit is eligible while this failure remains.

Independent read-only engine/code, data provenance, chart, security, test-gap and
accessibility planning reviews were incorporated. These were static audits, not
claims that replay, performance or screen-reader acceptance tests have passed.

Replay-specific blockers for R2 are missing traces/operand evidence, non-execution
ledger timestamps and lack of run-bound full candle delivery. They are addressed
by the additive plan above. A compatible historical engine/source is required for
old-run reconstruction; unavailable runs must stay unavailable, not be fabricated.
No architecture change is authorised by this document's existence alone: the R1
report precedes R2 implementation as the user requested.
