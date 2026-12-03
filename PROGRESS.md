# Progress

Updated 3 Dec 2026. A fresh session should be able to resume from this file alone.

## State

`pnpm check` is green: ruff check, ruff format check, mypy strict over `backend/src` and `backend/tests`, 246 tests, secret scan, boundary check. Nothing is pushed.

The M2 and M3 lanes landed together in one slice: the rule compiler, the risk config and sizing module, the single-pool bar loop with the rulebook's intra-bar order, and their tests. The data layer (M1) is complete against fixtures. Live seeding still waits on a key in `.env`.

## Before you touch the engine

1. `unit_risk` prices the stop fill through the cost model and never adds slippage twice, because it is already inside the fill prices. Rulebook 4.1.
2. Sizing is two passes, because costs depend on notional and notional depends on size. The residual is recorded on the decision. Rulebook 4.2.
3. Ladder bands are half-open: exactly 5.000% drawdown is half risk, not full risk. Test `test_the_ladder_scales_the_budget_at_a_five_percent_drawdown`.
4. Exits are never refused by the participation cap; only entries are. `engine/costs.py` splits `entry_slippage_bps` from `exit_slippage_bps` for this reason. Do not re-merge them.
5. The engine does no sizing arithmetic. It calls `risk/sizing.py`, and `scripts/check_boundaries.py` fails the build if any other module names a sizing type or `quantity_increment`.
6. A signal is decided on a closed bar and filled at the next bar's open. `_entry` uses `signal_index = index - 1` for ATR reads; using `index` would be lookahead.
7. Do not tune a limit to improve a historical result. The order in `docs/risk-rulebook.md` section 14 is equity and sizing, then stops and gaps, then heat and the six states, then halt behaviour in the paper loop, then stress and reporting.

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
- `scripts/secret_scan.py` and `scripts/check_boundaries.py` (one door to CoinGecko, no trading SDKs, sizing only in `risk/`), both wired into `pnpm check`.
- Tests, 246 total: interval maths, validation flags, cache idempotency and coverage, ledger and budget levels, limiter pacing and backoff, client paging, dedupe, retries, budget refusal, offline replay, key never in the URL, settings masking, hand-computed indicators, DSL hashing and errors, timeframe alignment, three-valued logic, the rulebook sizing cases, every cap, the golden 20-bar round trip, lookahead truncation, gap stops, ambiguous bars, forced exit, metrics.
- `docs/strategy-catalogue.md`: the full strategy, pattern and indicator catalogue, annotated with a scope tag and a reason code per entry, plus a priority-ordered indicator backlog and the checklist for adding a strategy.
- `docs/risk-rulebook.md`: the risk engine implementation contract (sizing order, bar order, ladder, states, metrics, reason codes).
- `docs/research-framework.md`: the implementation contract for everything around the risk engine (manifest and `reproduce`, fill ledger, allocator, walk-forward, PBO, bootstrap, attribution, replay parity) with a twelve-step build order.
- The five open CoinGecko questions are answered in `DECISIONS.md` entries 25 to 29, with six follow-on facts in 30 to 35. Two gaps surfaced: the client only speaks the Pro API, and the Demo plan has no WebSocket.

## In progress

- Nothing mid-edit. The tree is clean apart from the next task.

## Next actions

1. Add `strategy/registry/` per build doc section 14 and catalogue section 19: `IndicatorSpec` metadata, registration checks, the causality probe, and the existing indicator functions wrapped rather than rewritten. Start with backlog items 1 to 5 (`ema_cross`, `ema_slope`, `adx` with DI+ and DI-, `bollinger_pos`, `volume_spike`). `Evaluator._compute` gains a branch per name, so the registry and the evaluator must land together.
2. Wire `ingest/universes.py` to pool discovery and a frozen universe with `universe_hash`, including dead pools, against fixtures until the key exists. Use `include_inactive_source` and `last_trade_timestamp` (decision 34) rather than inferring death from a quiet tail.
3. M4 engine slice: a global timeline across pools, the allocator and its tiebreak, portfolio heat, splits at 60/20/20, the run manifest, `pnpm cli backtest` and `reproduce <runId>`. The manifest comes first in `docs/research-framework.md` section 14 and needs nothing new from the loop.
4. Make the client plan-aware: pick host and header from the key type (Pro to `pro-api` with `x-cg-pro-api-key`, Demo to `api` with `x-cg-demo-api-key`), map 10002, 10010 and 10011 to a plain message that names the mismatch, so a judge can seed from the README with a free key.
5. M5 web shell and the Lab screen against recorded run data, then M6 paper trading, M7 wallet and anchor, M8 hardening.

## Blocked

- No CoinGecko key yet. Everything is built against fixtures and the offline replay path, so nothing is blocked; live seeding needs the key in `.env`.

## Boundaries that must not be crossed

- Simulation only. No live order, no broker or exchange key, no swap SDK import.
- Never commit `.env`, cached CoinGecko data or a key.
- Never fabricate a result, a screenshot or a log line.
