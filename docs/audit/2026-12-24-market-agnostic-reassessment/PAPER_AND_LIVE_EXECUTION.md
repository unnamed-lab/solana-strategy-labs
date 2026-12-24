# Paper trading, live data and execution roadmaps

Five separate workstreams. Connecting a price feed satisfies none of them
by itself. Dependencies run A, then C feeding B, then D, then E.

## A. Historical backtesting (exists)

Reproducible simulation over validated `dataset/v2` series. Entry gates for
new instruments: adapter fixture suite, capability derivation, cost model
named per instrument class (`referencePrice` for aggregated coin OHLC,
participation/CPMM for pools with real volume/liquidity snapshots).
Acceptance: hand-oracle tests, truncation invariance, reproduce parity.

## B. Forward paper trading (journal done; feed is the gap)

Exists: session journal with frozen strategy snapshots, idempotent owner
starts/controls, append-only keyed events, guarded rollback, PostgreSQL
restore drills (PAPER-001 verified). Processing exists over cached bars
(PAPER-002, REST pool sync in `paper/sync.py:84`). Public operation is off
in restricted mode (`api/app.py:137`) and stays off until the gates below.

Roadmap:

1. **Instrument-generic bars**: paper bar storage keyed by `instrument_id`
   (additive migration; no public sessions exist to preserve, experimental
   rows may be archived). Coin instruments at native 1h/1d first: cadence
   matches provider caps and revision rules (a bar is paper-ready after
   close plus revision grace for coins, close plus 15s for pools).
2. **Feed adapter interface**: `ClosedBarSource` yielding validated closed
   bars per instrument with freshness metadata. Implementations: cache
   replay (tests), REST poller (production path, ledgered, single-flight
   per instrument). WebSocket display may attach later, cosmetic only.
3. **Session lifecycle hardening**: warm-up without trades, stale/gap
   suspension with no new entries, exits still managed, restart catch-up
   equals continuous run, duplicate tick is a no-op (partly built in
   PAPER-002; needs feed-backed drills, not cache-only ones).
4. **Public safeguards**: per-owner session caps, provider budget guard in
   the poll loop, kill switch, stale banner, replay verification badge
   (`POST /api/paper/sessions/:id/verify` parity already designed).
5. **Release gate**: staging drills on the deployed topology, quota proof,
   restore-from-backup with a live session, then restricted-router change
   by explicit owner decision recorded in DECISIONS.

Failure modes to drill: provider 429/5xx backoff, gap longer than two
intervals, revised trailing coin bars after a fill (policy: fills stand,
revision recorded, verify surfaces the delta), worker crash mid-tick
(transaction per tick already the design).

## C. Live market-data ingestion (to build, deliberately boring)

- REST poller is the source of truth for decisions. Cadence per instrument
  class (pool 15m bars: poll after close plus grace; coin 1h/1d: hourly/
  daily with revision window). One round per instrument per cadence,
  shared through the existing client ledger and budget guard.
- Freshness: every bar carries `retrieved_at` and `closed_at`; staleness
  over twice the interval suspends paper entries with a visible banner.
- Gaps: coverage log distinguishes fetched-empty from not-fetched; gaps
  are events, never filled.
- WebSocket (later, display only): `OnchainOHLCV` for pool last-price
  colour; reconnect with backoff; engine unaffected by drops. Coin
  reference streaming is not assumed; plan-gated and unverified here.
- Observability: lag histogram per instrument class, poll outcome counts,
  budget burn rate. Alerts before budget exhaustion, not after.

## D. Live strategy execution (design only until gates pass)

No venue adapter, credential store or order lifecycle exists. Prerequisites,
all mandatory: supported venue with a compatible instrument mapping
(exchange-listed spot/perpetual where borrowing and shorting are real, not
aggregated reference prices); server-side credential custody decision with
encryption, rotation and scope minimisation (trade-only keys, withdrawal
disabled), reviewed as a security design before any code; order state
machine (submit, ack, partial fill, cancel, reject) with reconciliation
against venue positions on every cycle and after every restart; exposure
and loss limits enforced pre-trade server-side; explicit per-user
authorisation with a paper-parity burn-in period; kill switch that flattens
through the same order path. Acceptance starts in a venue sandbox. Real
funds are an owner decision outside any roadmap milestone's default scope.

## E. Automated stop management (engine-proven, venue-dependent)

Simulated stops, targets and trailing ratchets are engine-tested (including
short inversion and monotonic tightening). Live use needs a venue decision
per instrument: venue-native conditional orders where the venue guarantees
them, or a monitored watchdog where it does not, with the guarantee level
stated in UI copy ("venue stop" vs "monitored stop: gaps can overshoot").
Amend race policy: only tightens risk, never loosens without a new user
confirmation; failure to amend raises exposure alerts and can flatten by
predeclared policy. No stop logic may assume the backtest fill price.

## Sequencing against the main roadmap

Paper genericisation rides on M1 (`instrument_id`) and schema v2 snapshots
(M2). Feed-backed paper (B2 to B4) is Stage 5. Live data (C) lands inside
Stage 5 as the poller. Execution design (D) and stop guarantees (E) are
Stage 6 design work; implementation only after venue selection.
