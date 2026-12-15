# Research workspace implementation

## Checklist

- [x] Audit market selection, data readiness, saved strategies and run evidence.
- [x] Implement eligibility and explicit dataset-bound research configuration.
- [x] Implement contextual completed results and immutable chart inspection.
- [x] Add regression tests and run focused automated/browser verification.
- [ ] In progress: finish integrated gates and commit verified owned changes.

## Constraints

Preserve the existing working tree, navigation, tokens and dedicated strategy builder.
No provider requests on public page loads. No automatic pool/run substitution.
No market-price ribbon. No synthetic product results. No push authorised.

## Source audit

- Previous `/lab` first paint probed up to six catalogue pools for 400 recent
  15-minute candles and automatically picked a matching or unrelated recent run.
  `LabScreen` then kept chart state independent from run state. Its chart hook
  correctly keyed pool/timeframe requests, but the page-level defaults mixed
  current cache windows with persisted result evidence. This was a workflow
  problem, not a milliseconds-versus-seconds conversion defect.
- Saved strategies are session-owned records from `/api/strategies`; rule JSON
  and `builder/v1` settings are separate. The previous Lab built requests from
  JSON with default account assumptions, ignoring saved builder history/costs.
- Runs and Reports load persisted run envelopes through `lib/view/load.ts`.
  They are not evidence that the current research configuration was executed.
  Their aggregates describe stored runs; Lab no longer auto-selects one.
- Historical readiness comes from `ingest/datasets.describe_dataset`, which
  verifies candle evidence and fetch-log coverage. It distinguishes unfetched
  intervals from fetched intervals with no swaps. Run creation rechecks the
  fingerprint and freezes the exact candles. `/api/runs/:id/dataset` checks the
  frozen content hash. No mutable-cache chart fallback is safe for an old run.
- Previous assumptions mixed current universe activity into run evidence.
  Assumptions now use the stored manifest and recorded forced-exit count only.
  Funding is unsupported for real pool OHLCV; modelled borrow stays separate.

## Verification evidence so far

- Dedicated local services: API 8001, web 3001, separate ignored build directory.
  Existing services on 8000/3000 were not interrupted.
- Browser: first visit has onboarding, no price canvas and no performance tiles.
  Saved `Research workflow verification` in the actual builder, selected it in
  Lab, selected Raydium SOL/USDC by full address, explicitly applied its available
  range, validated 2,185 source-verified hourly candles and ran the real engine.
- Run `run_2489d851d64335c5`: 45 closed trades, USD 9,660.76 ending equity,
  USD -339.24 persisted net PnL. Dataset range 11 September 2026 08:00 through
  11 December 2026 09:00 UTC exclusive, zero omitted intervals, zero flags.
  Fingerprint `7a95e0acd4742081e0bbbf92370faee6474aacf815804da70bb47d54d6024c1d`.
- Live provider smoke: operator history loader dry-run estimated at most two
  requests. Executed one CoinGecko request, with recorded raw response and
  ledger accounting. A two-month hourly window returned 1,464 verified candles,
  no gaps or flags, through 11 December 2026 11:00 UTC exclusive. This was a real
  request, not a fixture. Public reads remain cache-only.
- Independent UI and backend reviews completed. Fixed tab control references,
  stale error messages, accessible full KPI text, mixed-source warnings and
  retrieval timestamps derived only from matching provenance. Kept legacy split
  report mismatch refusal: silently blessing a known incompatible report would
   weaken the existing integrity gate and is outside this slice.

## Continuation verification, 11 December

- Fixed three replay admission failures without changing stored runs: the browser
  timer adapter needs a bound `clearTimeout`; a 30-day guest expiry exceeds the
  signed 32-bit timer ceiling and must be rearmed; a recorded `maxHold` pending
  exit legitimately has no strategy signal. Null signals remain refused for
  entries and signal-driven exits. Chunk digests and session checks are unchanged.
- Regression suite: 410 replay tests passed. Focused research/dataset backend:
  32 passed. Research readiness/route tests: 33 passed. Web typecheck and strict
  mypy passed. Full `pnpm check` also passed with 1,278 backend tests, 784 web
  tests and eight skips, all configured scans and the production build. Other
  concurrent runs hit cold-import timeouts; no deadlines were relaxed.
- The shared browser was reset by concurrent work, losing the original private
  run cookie. No bypass or ownership change was attempted. A new actual cached
  run, `run_53f6b21f99f61610`, used 2,187 hourly candles and recorded 45 trades.
  Its private replay loaded and played, paused, accepted keyboard seeking and
  stepped from candle 1,658 to 1,659 across the maximum-hold boundary.
- Research first paint has no chart; exact validation enables Run; selecting the
  already selected pool preserves validation; changing the date disables Run.
  Empty search and a labelled injected HTTP 503 recover without a substituted
  pool. Clearing filters also clears the visible search field. Keyboard focus
  has a visible outline; DOM inspection found no unlabelled inputs or selects.
- Research and replay fit 1440, 1024, 820, 768, 390 and 320 CSS-pixel widths after
  layout settles. The opt-in validated chart also fits at 390px. No page errors
  or failed requests were observed during the replay transport/width check.
- The completed-result split/curve grid initially retained its intrinsic minimum
  width on phones. An explicit single `minmax(0, 1fr)` grid track fixed it;
  completed results with the frozen chart and Trades tab now fit all six widths.
  A labelled browser-only changed content hash withheld that chart; removing the
  interception recovered the original frozen chart. No stored bytes changed.
- Local, ignored screenshots: `.playwright-mcp/replay-continuation-ready.png`,
  `.playwright-mcp/research-continuation-desktop.png` and
  `.playwright-mcp/research-validated-mobile.png`, plus
  `.playwright-mcp/frozen-result-continuation.png`.
- Independent replay review found no confirmed remaining defect. Research review
  prompted clearer missing-provenance wording, mixed-source regression coverage,
  stable server-supplied date defaults and selection invalidation fixes.
- Impeccable detector returned no findings. 21st reviewed the final lifecycle
  and selection snippets with no findings, not the whole app. A fresh Web
  Interface Guidelines review preserves the project's sentence case over the
  upstream title-case suggestion. Full axe/Lighthouse and screen-reader checks
  were not run; no WCAG conformance claim is made. Long-content and stale-feed
  flows beyond the immutable-history readiness checks remain unverified.
- Concurrent AI-strategy and end-to-end tooling work continues in the same tree
  and browser service. Those files and their checks are not this slice's work.
