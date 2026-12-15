# Synthetic Market Lab implementation

## Acceptance ledger

- [x] Audit existing interfaces and define bounded contracts.
- [ ] **In progress:** integrate and test generation, production evaluation and API contracts.
- [ ] Deterministic calendar-month generator, scenario truth and integrity tests.
- [ ] Production detector adapter, coverage, geometry/timing evaluation and causal audit.
- [ ] Integrated chart, reached-only overlays, inspector, playback and exports.
- [ ] Unit/integration/browser checks, independent review and actual benchmark report.

Current continuation also fixes the cache-only market selector and explains the
confirmed Xingchi third-party access restriction in Copilot. No exposed credential
is used, no provider policy is bypassed and no new data-provider calls are planned.

## Existing system, inspected 12 December 2026

- Python immutable `Candle` records and UTC `Timeframe` underpin ingestion and the
  deterministic strategy engine. Real datasets require source-verified coverage.
- Shared `PriceChart` uses lightweight-charts 5.3 with price-coordinate manual
  annotations. Manual drawings are not detector evidence or strategy rules.
- `price_action/detector.py` is the actual resistance-trendline detector. Strict
  high/low pivots become available after two right-hand candles. The latest two
  confirmed flat/descending highs form a boundary. Close crosses emit breakout;
  maximum age, supersession and gaps expire structures. It does not implement
  catalogue-wide recognition, retests or post-breakout failures.
- The registry exposes fixed `pa_resistance_breakout_v1` to real backtests.
  The catalogue has 154 specification-only entries, not 154 executable detectors.
- Existing historical replay presents recorded strategy decisions and account
  states. Synthetic pattern replay must not masquerade as a trading result.
- There is no trained pattern classifier or calibrated probability model.
  Browser-direct AI Copilot is optional and stays outside deterministic scoring.
- pytest, Vitest and Playwright exist. No new dependencies or provider calls are
  needed. Synthetic candles must never enter the real CoinGecko cache.

## Direction and boundaries

Operate mode. Reuse the forest/lime tokens, Instrument Sans, shared shell and
native controls. A chart-first workspace contains generation controls, one
transport, detector evidence, benchmark metrics and catalogue coverage. Call it
Synthetic Market Lab inside Strategy Labs; this is not a product rebrand.

The first integrated slice exercises the existing resistance-breakout detector.
It does not invent missing implementations to meet a coverage percentage.
Catalogue rows are loaded from the source library and show unsupported reasons.
Candidate, retest, failure monitoring and ML states that the detector cannot emit
remain unavailable. Two defining anchors do not establish a meaningful fit score.
Scores and probabilities remain N/A unless a documented implementation exists.

## Contracts and sequence

1. Version generation configuration and UTC calendar-month policy. Generate
   immutable OHLCV plus a separate truth artefact, using a seeded local PRNG.
   Focused scenarios include clean, noisy, unconfirmed, failed-follow-through,
   wick-only near miss, ambiguous and insufficient evidence. Construction truth
   is independent of detector output; incidental structures are not labelled as
   negatives. Never repair the expected labels to make a failed benchmark pass.
2. Detector input is only candles, timeframe and `DetectorConfig`. A separate
   evaluator receives truth after predictions. Match event kind, time and anchor
   geometry with explicit tolerances. Report denominators and null undefined
   metrics. Unlabelled background predictions are indeterminate, not invented FP.
3. Replay shows causal detector records by `known_at_ts`, including immutable
   event boundary snapshots. Audit selected prefixes against the full causal walk
   and disclose whether exhaustive/incremental testing was actually performed.
4. Add bounded stateless local APIs and a same-origin web proxy. No database,
   synthetic-to-real provider fallback, trading or cloud inference path. Export
   candles, truth, predictions, manifest and evaluation as distinct files.
5. Render actual detector anchors/boundaries through the existing chart library.
   Ground truth is opt-in evaluation content and never passed to the detector.
   Exercise generation, cancellation, errors, seek/rewind, annotation toggles,
   geometry under resize/zoom/pan and responsive widths in Playwright.

## Previous browser acceptance checkpoint

On 11 December the browser created `run_eb46e2aaec6d6dd7`, using 4,392 verified
hourly SOL/USDC candles over 11 June to 11 December, 19:00 UTC. Its actual result
was 91 trades, -4.92%, ending equity $9,508.24. Save/reopen, drawing CRUD/history,
mobile keyboard drawing and replay to the last candle were exercised. Reproduction
after drawing operations matched hash
`65a4e4710576c2375a3adccadf38e32d9aa5956f8d1d1722f86703cae802f314`.
The browser session was lost during a harness restart. Private access was not
bypassed; the route's 500 on inaccessible results was fixed with a safe recovery
state and regression tests. Root check remains pending, not an acceptance pass.
