# Backend requests from the web lane

Ordered by the screen each one blocks. Every item says what the frontend needs,
why, and the exact shape in `web/lib/contract/`. Nothing here asks the frontend
to compute engine maths.

## 1. Runs API (blocks Lab, Runs)

No HTTP layer exists in `backend/`. The CLI proves `single_pool_run`, `RunStore`
and `reproduce_run`; the web needs them behind routes.

- `POST /api/runs` with `CreateRunRequest`. Fields the engine already supports:
  `strategy`, `initial_equity_usd`, `risk`, `costs`, `allocation`. New:
  `direction` (`long` | `short` | `both`), `leverage`, `margin_mode`,
  `universe_id` or `pool_ids`, `split`.
  - `direction` maps to `Strategy.entry` and `Strategy.short_entry`. The engine
    already refuses a short strategy unless `market_mode=margin` and
    `allow_short=true`; the route should surface that as a 422 with field paths.
  - `leverage` is a request convenience that must be written into
    `RiskConfig.max_leverage`, not kept beside it. One number, one source.
- `GET /api/runs/:id` returning `{run_id, manifest, result}` exactly as the CLI
  `--json` envelope. This is the whole Lab screen.
- `GET /api/runs` returning `RunSummary` rows. `out_of_sample_return` can now be
  read from `result.splits`'s `outOfSample` segment; the summary join is what is
  missing. `liquidation_count` is still absent from `compute_metrics`.
- `GET /api/runs/:id/risk-events`. The `risk_events` table exists; nothing writes
  it. Every rule that changes an outcome needs a row: `rule`, `observed`,
  `limit`, `action`, `state_after`.
- `GET /api/runs/:id/reproduce` wrapping `reproduce_run`.
- `GET /api/runs/:id/export?format=csv|json` wrapping `trades_csv` and the
  manifest.

## 2. Perp rows the result payload is missing (blocks Lab results, Paper)

`Trade` already carries `side` and `financing_usd`, and `ExitReason` already has
`liquidation`. These are the gaps:

- `positions: Position[]` at the end of the run, including the open one. The
  engine has `Position`; it is not in `result_payload()`.
- `funding_accruals: FundingAccrual[]`. The engine models borrow
  (`financing_usd`), not perp funding. If funding is added, it must be a separate
  accrual with `source: "modelled"` and its rate in the manifest.
- `liquidations: LiquidationEvent[]` with `reason`, `loss_usd`,
  `equity_after_usd`, `maintenance_margin_usd`. Today a liquidation is only
  visible as a trade whose `exit_reason` is `liquidation`.
- `margin: MarginState` on each `EquityPoint` for cross-margin runs:
  `margin_used_usd`, `free_margin_usd`, `margin_ratio`.
- Per-trade `leverage`, `margin_usd`, `liquidation_price`,
  `distance_to_liquidation`. None are stored on `Trade` today.
- Metrics: `net_funding_usd`, `funding_cost_bps`, `liquidation_count`,
  `min_margin_ratio`, `max_leverage_used`, `time_in_liquidation_risk`,
  `short_attribution`.

## 3. Split evaluation (resolved in the engine, still needs HTTP)

`engine/splits.py` cuts a run into three contiguous bar segments and
`engine/sensitivity.py` replays it at higher costs. `_record()` already emits
both as `result.splits` and `result.cost_sensitivity`, and both are in the
manifest, so `reproduce` covers them. The contract follows the real shapes.

Still needed for the Lab's headline panel:

- `RunSummary.out_of_sample_return` read from the out-of-sample segment, so the
  Runs list can show it without loading every run.
- `POST /api/runs` accepting `split` and `multipliers`, so the ticket can change
  them rather than always taking the defaults.

## 4. Universe activity (blocks Universe, and the honesty line on Lab)

`universe_document()` returns criteria and rows, not activity. `split_by_activity`
exists in `ingest/universes.py` but is not exposed.

- `PoolRow.last_bar_ts`, `status` (`alive` | `dead` | `unknown`), `died_at`,
  `quality` (the `candle_quality` counts).
- `UniverseDocument.activity` with `alive`, `dead`, `unknown`,
  `dead_while_open`, `active_within_days`.
- `GET /api/universes` and `GET /api/universes/:id`.

## 5. Paper trading (blocks Paper)

There is no worker, no session store and no replay endpoint.

- `POST /api/paper/sessions`, `GET /api/paper/sessions/:id`,
  `GET /api/paper/sessions/:id/events`.
- Pause, resume, stop and kill. Kill must flatten at the next bar open with the
  normal cost model and write a risk event.
- `POST /api/paper/sessions/:id/verify` re-running the backtester over the stored
  paper bars and returning `verified`, `bars`, `trades`, `first_difference`.
- Session payload: `feed` (`fresh` | `stale` | `unknown`, `last_bar_ts`,
  `age_seconds`), `next_bar_at`, `replay`, `risk_state`, `funding`.

## 6. Wallet and anchoring (blocks Wallet)

- `POST /api/auth/nonce`, `POST /api/auth/verify`, `GET /api/auth/session`,
  `POST /api/auth/signout`. Single-use nonce, domain-bound message, reject
  anything that parses as a serialised transaction.
- `POST /api/anchor/prepare` returning `memo`, `memo_program_id`, `cluster`,
  `result_hash`. The browser builds one memo instruction; the server never signs.
- `POST /api/anchor/confirm` storing the signature.
- `GET /api/verify/:signature` extracting the memo, recomputing the result hash
  from the stored run and returning `match`.

## 7. Smaller gaps

- `GET /api/indicators`: dump the registry with `component_outputs` so the rule
  builder has one list, not two.
- `GET /api/risk/presets`: named configs, so the ticket offers "conservative",
  "3x long/short" and "aggressive" without inventing limits in the browser.
- `GET /api/pools/:poolId/candles?timeframe=`: cached bars for the chart. The
  chart must show the same bars the engine ran on.
- `GET /api/health`: `{status, mode, engine_version, time}`.

## Naming note

The brief lists `maintenance_margin_rate`, `liquidation_buffer`,
`funding_rate_per_8h`, `borrow_apr`. The backend already ships
`maintenance_margin_pct` (a percentage, not a fraction) and
`borrow_rate_bps_per_day`. The contract uses the real names and adds only the
funding fields. No rename is requested: the UI divides the percentage by 100 for
display maths only, and never sends the derived fraction back.
