# Capability matrix

Statuses as defined in `README.md`. "Verified" is scoped: local tests,
sandbox browser records, or hosted records, each dated. Files are under
`backend/src/strategy_lab/` unless stated.

## Market data and datasets

| Capability | Status | Evidence and limits |
|---|---|---|
| Solana pool OHLCV fetch, cache, coverage log | Implemented | One-door client `ingest/client.py`, `fetch_log` coverage, raw store replay; live seeding needs approved budget; hosted seed blocked (MM-10) |
| Pool universe (frozen, incl. inactive) | Implemented | `ingest/universes.py`, `seed_universe.py`; dry-run and zero-call repeat by design; delisted pools absent from index cannot be recovered (DECISIONS §35) |
| Pool metadata and mint-bound history | Implemented | `client.py:580` `fetch_pool_metadata`; DATA-003 refusal-first history; real provider discovery answer still unrun (ledger DATA-003) |
| Coin catalogue: top-100 `/coins/markets` | Implemented | `client.py:387`; 24h cache; identity and rank validation |
| Coin catalogue: `/coins/list`, `/search` | Implemented | `client.py:428`, `:459`; search is identity-only, docstring states history is proven at load time |
| Coin OHLC history 1h/1d via `/coins/{id}/ohlc/range` | Implemented | `client.py:511`; close-time conversion at `:572`; app caps 31d hourly / 180d daily per call (`:524`); chunked assembly in `api/history.py` |
| Coin OHLC volume | Unavailable by source | No volume field upstream; stored as internal `0.0` with `volume_unit: unavailable` (`datasets.py:276`, `:336`); run-time refusal for volume rules (`api/runs.py:366`) |
| Stock/forex catalogue (Twelve Data) | Partial, chart-only | `markets/models.py:12` kinds exist; `datasets.py:222` refuses non-crypto asset datasets; no calendar/cost model (catalogue reason R10) |
| Non-Solana GeckoTerminal pools (eth/base) | Planned | Client routes hard-code `solana` (`client.py:61`, `:909`); docs endpoint is network-generic but product code is not |
| Capability flags (chartable/backtestable/paper/live) | Broken | `chart_only=True` literal for every asset (`markets/models.py:50`); no coverage-derived flags exist |

## Engine and backtesting

| Capability | Status | Evidence and limits |
|---|---|---|
| Spot long-only backtest, next-open fills | Verified (local) | `engine/loop.py` close-phase evaluation (`:1612`); FIN ledger verified; targeted suites green 24 Dec |
| Synthetic margin: borrow, liquidation, leverage caps | Verified (local) | `risk/config.py:29` modes; borrow accrual `loop.py:1809`; cross-margin liquidation `:1846`; `test_margin.py` green 24 Dec |
| Short entries in pool margin runs | Verified (local) | `shortEntry` compiled (`compile.py:423`); both-signal refusal `loop.py:1692`; short trailing inversion `:1524` |
| Short-only strategy from the product | Broken | Schema requires `entry` (`schema.py:337`); ticket emits both entries (`web/lib/lab/ticket.ts:100`); builder allows `long\|both` only (`web/lib/strategy-builder.ts:36`). Engine can run all-short fixtures with an inert entry; users cannot express that intent |
| Long-and-short (both) pools | Implemented | Needs margin plus `allow_short` (`loop.py:713` guard); ticket/builder paths exist |
| Long/short on coin reference series | Refused by design | `api/runs.py:383`: no borrowable base in aggregated reference price. No labelled hypothetical-short mode exists |
| Reversal / flip policy | Partial | No flip setting. Positions exit via shared `exit` rule or stops (`loop.py:1613`); entries evaluated only when flat (`:1656`) |
| Per-direction exit, stops or sizing | Planned | One shared `exit`, one `stops`, one `sizing` in `schema.py:339` |
| Cost models: volumeParticipation, cpmmLiquidity, referencePrice | Verified (local) | `engine/costs.py:22`; FIN-04 stress scaling verified; 1x/2x sensitivity |
| Train/validation/out-of-sample splits, cost attribution by exit time | Verified (local) | FIN-01, FIN-05, FIN-06 ledger verified; opening equity in drawdown (v3 reports) |
| Window-end inventory (no forced sale) | Verified (local) | FIN-11; marked at last close, realised/unrealised separated; legacy runs keep old semantics |
| Reproduce from manifest | Verified (local) | `engine/reproduce.py`, `manifest.py`; BTC run reproduced exactly Dec 2026; coin runs without snapshots fall back to `market_candles` reads (MM-06) |
| Mixed pool+coin portfolios | Refused by design | One cost model per run (MM-06); refusal at submission, not shown during selection |
| Walk-forward with parameter refit | Planned | Fixed-rule folds labelled stability test only (DECISIONS entry 50) |
| Higher-timeframe operands without lookahead | Implemented | Completed-bar reads via resampling (`resample.py`, schema guard `schema.py:384`); browser/test evidence in ledger R7 rows |

## Strategy definition and indicators

| Capability | Status | Evidence and limits |
|---|---|---|
| `strategy/v1` document, hashing, validation by field path | Verified (local) | `strategy/schema.py:328`; web contract mirror `web/lib/contract/strategy.ts:317`; 28 web tests green 24 Dec |
| Rule DSL: all/any/not, crosses, lag, price fields | Implemented | `compile.py`; depth/member caps `schema.py:298` |
| 22 registered indicators | Implemented | `strategy/registry/core.py:409` registrations: sma, ema, ema_cross, ema_slope, macd, adx, rsi, stoch, atr, bbands, bollinger_pos, volSma, vwap (rolling), volume_spike, returns, donchian, wma, roc, obv, mfi, cmf, realised_vol |
| Indicator causality probe on registration | Implemented | DECISIONS entry 22; probe module `registry/probe.py` |
| Price-action/SMC catalogue (154-pattern library) | Specification only | `price_action/specification.py:48` statuses `specification_only` / `experimental_runtime`; explicitly "not runtime registration" (`:101`) |
| Causal chart overlays from price-action runtime | Partial | `price_action/` detector exists; UI-001 backlog (reached-only detection, rewind parity) unproven on real markets |
| Visual builder (saved strategies) | Implemented | `web/lib/strategy-projection.ts`; direction derived as both/long (`:96`); projection edits can synthesise `shortEntry` (`:186`) |
| Guided ticket (EMA/RSI/ATR template) | Implemented, misleading direction | `web/lib/lab/ticket.ts`; fixed 15m base, pool-oriented request builder (`:185` `pool_ids`) |
| AI-assisted strategy drafts | Partial | `web/lib/ai/strategy.ts`; verification doc referenced in ledger ROADMAP-001; not re-audited line by line here |

## Paper, live data, execution

| Capability | Status | Evidence and limits |
|---|---|---|
| Forward paper journal (M1): sessions, idempotent starts, rollback | Verified (local + PG drills) | PAPER-001 ledger verified; `paper/forward.py`, `paper_schema.py` |
| Forward processing over cached bars (M2) | Implemented, cache-bound | `paper/sync.py:84` REST `fetch_pool_ohlcv` only; no feed freshness guarantee on hosted immutable history |
| Paper API and Runs panel (M4/M5) | Implemented | PAPER-003 `IN_PROGRESS`; restricted mode excludes paper router (`api/app.py:137`) |
| Supported public paper session | Planned / Blocked | Needs M7 staging, feed budget, operator markets (DEPLOY-001) |
| Live WebSocket display feed | Planned | URL in `config.py:51` only; reference API reports `"websocket": False` (`api/reference.py:120`); no subscriber code found |
| Live execution of any kind | Planned | `docs/PRODUCT.md:21` states planned, not available. No venue adapter exists |
| Automated live stop management | Planned | Simulated stops/trailing exist in engine; no venue stop support, amend or reconciliation code |

## Platform

| Capability | Status | Evidence and limits |
|---|---|---|
| Wallet sign-in (SIWS), guest and judge access | Verified (local + hosted record) | WALLET-001, MM-09; hosted session verified 15 Dec by Playwright record |
| Result anchoring (memo) and public verify page | Implemented | `anchor/memo.py`, `web/app/verify/[signature]`; mainnet anchor deliberately not exercised by agent (ledger) |
| Run/strategy isolation, quotas, CSRF | Implemented | `api/security.py`, `run_access.py`; owner-only reads in ledger P0.5/P0.6 (hosted recheck under DEPLOY-001) |
| Historical replay with recorded evidence | Implemented | R7 row: limits present, six-month recording and max-size timeline still to prove |
| CI: lint, types, tests, secret/boundary scans, build, image probe | Implemented | `.github/workflows/ci.yml`; actions pinned by tag (`@v4/@v5`), not SHA: violates AGENTS §4.3 pin rule |
| Full `pnpm check` green | Verified Dec 2026, stale | Last full pass 15 Dec (1,971 backend, 1,097 web). 16 Dec slice did not rerun full backend. Not rerun in this audit |
| Hosted deployment (Render API + Vercel web) | Partial / Blocked | DEPLOY-001: services live per Dec records; agent sandbox cannot TLS-verify; catalogue seeding blocked (MM-10); release held |
