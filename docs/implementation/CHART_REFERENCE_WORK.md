# Shared candlestick presentation

9 Dec 2026. Scope: the owner's chart anatomy reference, not its explanatory
callouts, sample figures or surrounding dashboard.

- [x] Inventory: Lab and Universe share PriceChart; Markets has a separate basic
  renderer; Historical Replay has a cursor-gated recorded-evidence renderer.
- [x] Share candle inspection and presentation, put volume under
  price, label oscillator panes, retain provenance and existing interactions.
- [x] Add regression coverage and exercise desktop/phone, missing volume,
  study replacement, keyboard inspection and replay rewind.
- [ ] In progress: close the full-project gate. Independent review completed;
  implementation checks pass but the complete test suites are not green.

Preserve the pre-existing dirty tree. No engine, API, ingestion, risk, execution,
or replay-timing changes. No provider calls or dependencies. Missing volume stays
unavailable, never zero. Visual studies never become strategy evidence.

Tooling: local read/grep/glob/patch and PowerShell for implementation; installed
Playwright for browser evidence (Playwright MCP unavailable); Vitest, TypeScript,
ESLint and pnpm check for gates; Free-review for independent read-only review.
Available MCPs: 21st, Hugeicons, OpenCode and Web3Auth. 21st candlestick reference
43205 inspected and fetched for readout/volume/keyboard hierarchy only. Existing
lightweight-charts and project icons remain. Other installed skills, agent roles
and tool descriptions are available through the harness catalogue; no slash
command execution tool is exposed. Relevant skills: Impeccable, frontend design
guidelines, accessibility testing, no AI design slop and progress screenshots.

## Result and verification

- Markets uses the shared renderer. The owner explicitly transferred ownership
  of market-chart.tsx after concurrent edits were detected. market-history.tsx
  changes only pass symbol and timeframe to it. Other Markets work is preserved.
- Lab and Universe inherit volume overlay, candle tooltip and the OHLCV readout.
  Universe's preview grows to 240px so the full tooltip fits. Lab gets reset view,
  visible selected oscillator panes, pane legends, RSI/stochastic guides and
  distinct multi-output indicator colours. Maths and warm-up stay unchanged.
- Replay shares OHLCV and pane legends while retaining its existing renderer,
  event selection, keyboard seek, transport and evidence guards.
- `pnpm typecheck`, full `pnpm exec eslint .` and `pnpm build` passed. The first
  lint invocation timed out under concurrent checks; the completed rerun passed.
- 473 targeted chart/indicator/replay tests passed in the final rerun (15 files).
  Four new presentation tests
  cover missing volume, tooltip bounds, guides and MACD output colours.
- Full web run: 646 passed, 8 skipped and 8 timeouts in the pre-existing
  `tests/lab/live-candles.test.ts` first-paint tests. A replay worker termination
  warning also appeared. No timeout or assertion was weakened. A complete green
  root check has not been obtained, so nothing is staged, committed or pushed.
- Root check completed: Python lint/format/typecheck passed; backend tests report
  1,086 passed and one failure at `backend/tests/test_market_history.py:341`,
  `test_chart_metadata_reports_derived_source_and_exclusive_cursor`. Derived
  candle metadata reports `provider: "unknown"` where the test expects
  `"coingecko"`. This session changed no backend files. Root check stops there,
  so it did not reach its remaining gates. Do not relabel unverified data merely
  to satisfy the assertion; the history/provenance lane must reconcile the test
  setup and actual source metadata.
- `node scripts/qa-chart-reference.mjs` passes. Real headless Chrome, intercepted
  synthetic market responses, engine-generated Lab/replay fixtures, zero console
  errors or failed requests in this staged flow. Markets and replay checked at
  1440, 1024, 820, 768, 390 and 320. Universe inspected from the keyboard too.
  Evidence stays gitignored in `web/screenshots/chart-reference/`.
- Whole-page overflow remains in the wider Lab result panels at tablet/phone
  sizes, outside this chart slice. Chart bounds pass. Details are recorded in
  `screenshots/chart-reference/result.json`; no whole-page layout pass is claimed.
- Impeccable `detect --json --changed` returned `[]`. Fresh Vercel guidelines
  reviewed: semantic controls, labels, focus, tabular figures and responsive
  wrapping retained. Project sentence case overrides its title-case preference.
- Accessibility: real-browser keyboard inspection, popover dismissal and focus
  checks performed; null/empty values stay explicit. No axe dependency or native
  screen reader is available, and Playwright MCP is not exposed. Local Playwright
  is a substitute, not a claimed MCP or full WCAG conformance pass.

## Independent review resolution

The first Free-review child returned no text. One retry produced a bounded
source review with no security finding and these points:

1. Right-arrow seeking beyond the current cursor is pre-existing, intentional
   replay transport behaviour, pinned by qa-replay.mjs and the reference QA.
   It advances the cursor before showing the next candle, rather than exposing
   unseen evidence under an unchanged cursor. End means latest reached candle.
2. Markets' nullable volume is adapted to a required numerical field only for
   the fixed OHLC-only study list. The original null series is rendered. Do not
   extend that list to volume-based indicators without a missing-volume policy.
3. Pane labels could read heights before layout. Fixed by measuring on the next
   animation frame with cancellation on cleanup, and testing pane replacement.

Next: resolve the complete project's red tests with their owning lanes, then
rerun `pnpm check` before considering a scoped commit. Do not stage the other
sessions' extensive uncommitted engine, Markets, replay or documentation work.

## Commit authorisation

The owner subsequently requested a commit and selected "Commit all related
work" after being told that a chart-only commit depends on uncommitted replay,
Markets and history code and that the full checks are red. This explicitly
authorises one local integration commit with those dependencies and the known
failures disclosed, not a push or a claim that the gates passed. Saved-strategy
support is included only where shared Lab/API modules already import it.
Unrelated layout tweaks, scratch probes, image references and local data stay
out. The earlier no-commit notes describe the state before this authorisation.
