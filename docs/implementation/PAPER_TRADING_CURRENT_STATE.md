# Paper trading: Milestone 0 audit

13 December 2026. **Experimental backend only.** No supported public session. This
is the state found **before** the continuity patch. See the [change record](PAPER_TRADING_ROADMAP.md),
[design](../architecture/PAPER_TRADING_DESIGN.md) and [test plan](PAPER_TRADING_TEST_PLAN.md).

The checkout contains substantial work beyond `970116c`. In particular, the shared
engine is already 0.9.0 here. Checking only Git HEAD or only the current tests
would give different, incomplete answers.

## What changed when one candle arrived?

The [audit, FIN-11](../audit/BACKTEST_AND_DATA_CORRECTNESS.md) identifies the
forced close at a data boundary. The older investigation in `docs/implementation/notes.md` places it
at seconds 3600 then 4500 on 0.8.1. We could run the committed 0.8.0 and the
working 0.9.0, not an exact 0.8.1 checkout. Both runs used the same synthetic
15-minute `test_paper_tick.session()` and `bars()`, a fresh SQLite store and a
clock 15 seconds after each close. Equity starts at 10,000 virtual USD. Entry
is close > 10, exit is close > 12, fixed 1,010 USD, 100-bar holding limit.

| Build and stored prefix | Result at the boundary | Exit price | Fees USD | Realised PnL USD | Ending equity USD |
| --- | --- | ---: | ---: | ---: | ---: |
| 970116c, 5 bars | `poolEnded`, +3600 s | 11.79395944 | 6.641748 | 173.940839 | 10173.940839 |
| 970116c, 6 bars | **same entry**, `poolEnded`, +4500 s | 12.49359227 | 6.853628 | 244.355848 | 10244.355848 |
| Working tree, 5 bars | One open long | none | entry only | 0 | 10178.142373 |
| Working tree, 6 bars | Still open, exit signalled | none | entry only | 0 | 10248.806327 |
| Working tree, 7 then 8 bars | One `signal` exit at +5400 s | 11.99385463 | 6.702285 | 194.059423 | 10194.059423 |

These are measured fixture results rounded for display. The [reproducer](PAPER_TRADING_TEST_PLAN.md#reproduce-the-original-mutation)
compares whole records. A shorter 4 to 5 bar probe also failed on HEAD.

**Root cause:** `paper/fold.py` runs the shared loop over every stored bar.
In 0.8.0 `_close_phase(is_last=True)` sold any open inventory at the last
close. A later bar moved that artificial end. `PaperStore.replace_derived`
then deleted and regenerated the closed trade. This was neither a corrected
source price nor a genuine second exit. In 0.9.0 the window ends with a mark,
and a real close needs an executable event. No legacy rows should be converted.

**Remaining failures reproduced in the edited tree:**

- Guarding `paper_trades` against deletes with a temporary SQLite trigger failed
  at the eighth bar. The values matched, but the tick still deleted every trade,
  equity point and risk row before reinserting them. The prefix comparison in
  `paper/tick.py` protected values only on that call path.
- With seven cached bars, 60 seconds into bar seven, creation accepted all seven
  and recorded the sale. Only six bars had settled. Refresh filters by close
  plus grace, but `paper/service.py:create_session` only set a lower time bound.
  The old `test_paper_api.py` even expected the currently opening interval
  on creation. Its forming-bar check covered only refresh.
- Verifying seven bars, appending one, then simulating restart with `new_bars=0`
  left `verified=true, bars=7` beside eight bars. Only the volatile count cleared
  the badge. A conflicting repeat at the same timestamp kept the first candle
  but produced no discrepancy event.
- The original restart cases reopened the same stored snapshot. They did not
  compare a catch-up across a trade boundary with uninterrupted execution.

## Capability inventory at audit time

Paths below are relative to `backend/src/strategy_lab/` unless specified. Verified
means exercised locally, partial means a known requirement is missing. Experimental
means code exists without operational acceptance. Blocked means release depends
on evidence or infrastructure outside that code.

| Area | Classification | Evidence and limits |
| --- | --- | --- |
| Shared simulation | Verified locally | `paper/fold.py` chooses `run_backtest` for one declared pool, `run_portfolio` otherwise. Refuses missing or incompatible engine versions. No exchange calls. |
| Evaluation | Verified locally for the regression | `strategy/compile.py` uses the registry, deduplicates series, reads only completed coarse buckets and withholds unready operands. Batch recomputation, no durable incremental indicators. |
| Risk, costs and inventory | Partial | `engine/loop.py`, `engine/costs.py`, `risk/sizing.py` and the risk monitor supply the historical model. Paper drops the detailed intent ledger and some open cost fields. No per-pool decimals/fee eligibility check. |
| Session definition | Experimental | `paper/models.py`: `paper/v1`, owner, ID, timestamps, error, embedded canonical strategy and version, pool IDs/symbols, USD equity, risk, costs, allocation and engine. No saved revision link, explicit network/token scale or separate execution version. |
| Lifecycle | Partial | Create starts immediately, copying up to 30 days of cached history and **trading it**, not just warming indicators. `starting → running ↔ paused`; kill records a cut-off, may leave inventory awaiting liquidity. Tick failure sets `error`. `stopped` exists without a normal stop operation. |
| Persistence | Partial | `store.py` schema v4, direct SQL and local SQLite WAL. `paper_sessions`, `paper_bars`, `paper_positions`, `paper_trades`, `paper_equity`, `paper_risk_events`, `paper_events`, `paper_replay`. Session/pool/UTC open second deduplicates bars. Session fixes the interval; network is implicit. No separate execution cursor or worker lease. |
| Verification | Partial | `paper/service.py:verify_session` hashes trades, marks, risk events and open positions against a refold. It excludes lifecycle events and does not certify source quality, complete execution evidence or delivery timing. |
| Event history | Partial | Lifecycle/feed rows use `(session_id, seq)`. `api/paper.py:_events` combines these with risk events and creates entry/exit text from **closed** trades. Open fills, order IDs, rejections and fees are not an append-only event stream. Only a tail limit is available. |
| Data refresh | Experimental | `paper/sync.py` uses existing REST ingestion and a session snapshot. Staging, account publication and creation are separate commits. Reopening SQLite and replaying is tested; interruption between commits and overlapping writers are not certified. |
| Foreground product | Missing | No operational Lab start, Runs paper list, session detail, controls or paper chart. Fixture contracts and historical playback do not implement this workflow. |
| Public or judge release | Blocked | Restricted API omits the router. No verified hosted feed, account admission, process lifetime, cost or recovery evidence. |

## Execution and data boundaries

The [0.9.0 contract](../execution-integrity.md) supersedes the old pool-end
assumption. Close signals stage orders for the next local open. Opening capacity
uses **only adjacent prior** USD volume. A gap or zero volume supplies no
capacity. Stop/target touches use OHLC, opening gaps take precedence and the
default ambiguous bar hits the stop first. Trailing changes apply next bar.
Failed full exits retain inventory. Slippage is in price, fees are charged on
executed notional plus a flat cost. Equity is cash plus marked inventory.
`api/build.py` selects spot for long-only 1x; the optional synthetic cross-margin
model has borrow costs and maintenance liquidation, no funding. Its existence
does not establish borrowing on any Solana pool. The current response even
labels spot margin mode `cross`.

`worker.py:tick_all` scans the newest 200 sessions serially, then `_loop` waits
10 seconds by default. Paused sessions skip **all** processing, including stops;
resume catches up without recording an entry blackout. Killed sessions can keep
running until the engine can flatten. `last_tick_at` measures a tick, not source
success. Staleness uses the newest bar's **open** across pools, strictly older
than two intervals. It is computed after folding, so it cannot itself prevent
stale entries. A fresh pool can mask a stale one. The worker lacks a lease,
fair discovery for older sessions and durable retry scheduling.

The [CoinGecko pool OHLCV reference](https://docs.coingecko.com/reference/pool-ohlcv-contract-address)
documents 10 s paid and 60 s public cache updates, Unix timestamps, up to 1,000
rows and six months per call. Longer history depends on plan and tracking start.
These are documentation limits, **not measured delivery guarantees**. No-swap
intervals are normally absent. The application maps native 1m, 5m, 15m, 1h, 4h,
12h and 1d (`timeframes.py`); none is certified for public paper. It treats
timestamps as UTC opens and allows 15 s settlement grace. There is no tick feed.

`ingest/client.py` pages backwards, validates prices and volume, caches settled
rows, limits calls and retries transient errors. `ingest/ledger.py` reserves
paid attempts; refresh is essential but still subject to the hard limit. A
200-page bound and a 180-day request bound are not a catch-up guarantee.
`ingest/cache.py` records coverage even for empty intervals and keeps the first
value. `sync_session` asks beyond `MAX(ts)` and treats all `ValueError`s as no
work. Missing, late or revised earlier bars may never reach paper. No provider
requests were made for this audit.

## API, browser and deployment

`api/app.py` mounts `/api/paper/sessions` only when `Settings.restricted` is
false. Public mode, a database URL or a non-loopback web origin restrict it.
Restricted startup also checks PostgreSQL migration version 2 and the configured
web origin against the SIWS domain. There is no independent supported-paper flag.
At audit time:

- `POST /` (collection, no trailing slash required) accepts an inline strategy
  and either a universe or explicit pool list. SIWS login is required. Checking
  for one live session before insert is not atomic and omits killed sessions
  still trying to sell inventory. `POST /{id}/pause`,
  `/resume` and `/kill` check the wallet. Paper does not use the saved-strategy
  Origin and CSRF guard.
- `GET` collection, `/current` and `/current/events` select globally;
  `POST /{id}/verify` also lacks an owner check. These are release blockers.
  The local per-process limits (six starts/minute, ten verifies/minute) do not
  enforce persistent daily or compute quotas. `api/access.py` governs historical
  jobs only. `api/strategies.py` uses `wallet:<address>` or a guest owner key,
  unlike the raw address in paper.
- `web/app/lab/page.tsx` renders `ResearchLab` or `CompletedRun`;
  `web/app/runs/page.tsx` loads historical runs. Historical Replay binds a run
  ID and recorded artifact hash. `web/lib/api/client.ts` has partial paper
  helpers with fixture alternatives. Automatic wallet cookie forwarding covers
  runs only; there is no paper proxy/browser path.
  `web/lib/contract/api.ts` requires a universe where the backend allows an
  explicit list instead. The existing marketing limitation is accurate.

Compose shares `/data` between the API and a local worker. The worker opens
`settings.db_file`; the API can instead use PostgreSQL. The [public migration
plan](../deployment/SUPABASE_MIGRATION_PLAN.md) specifies an immutable market
snapshot and excludes this worker. A health check or successful historical
import cannot establish an incoming feed or continuous service.
