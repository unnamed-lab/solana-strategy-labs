# Solana Strategy Lab: Phase 1-2 Groundwork

Backtester, risk engine and rule builder for the Long Tail hackathon (Trading & Financial Markets track). Build window Dec 1-15, results Dec 22. Written Dec 2, 2026.

## 0. How to read this

This is the engineering spec to build from, either by hand or by handing sections to a coding agent. CoinGecko API facts marked ✅ were checked against the live docs on Dec 2. Items marked ⚠️ are unverified: confirm them with the CoinGecko Docs MCP before coding against them.

## 1. Scope and assumptions

Change any of these now, not on day 5.

1. All-TypeScript pnpm monorepo. One language across data, engine and UI keeps a solo build fast. Python (pandas, Optuna) only wins if the stretch optimizer matters more than speed.
2. Spot, long-only, market orders. Pool tokens can't be shorted, so a sell signal means exit.
3. USD candles (currency=usd). Caveat: on SOL-quoted pools, USD candles mix the token's moves with SOL's moves. Quote-denominated candles (currency=token) can be a later toggle.
4. SQLite (better-sqlite3) for cache and run history. Move to Postgres only if the hosted demo needs it.
5. The engine is a pure, deterministic function: runBacktest(config, data) returns a result. No network, no clock, no randomness inside it.
6. Phase 1 (Dec 2-4): foundation, data layer, single-pool backtester. Phase 2 (Dec 5-9): rule DSL, portfolio engine, risk engine, validation, rule builder UI. Phase 3 (Dec 10-14, not covered here): paper trading, dashboard, wallet connect, README, demo.
7. Out of scope: MT5, live execution, price-prediction models.

## 2. CoinGecko data facts

✅ Verified

- Pool OHLCV endpoint: GET https://pro-api.coingecko.com/api/v3/onchain/networks/{network}/pools/{pool\_address}/ohlcv/{timeframe}. Solana's network ID is solana.
- timeframe: day, hour or minute. aggregate: day = 1; hour = 1, 4, 12; minute = 1, 5, 15.
- Query params: before\_timestamp (integer seconds), limit (max 1000, default 100), currency (usd or token), plus a token param.
- Each candle: \[timestamp, open, high, low, close, volume\].
- Analyst plan and above: history from September 2021 to present, depending on when the pool started tracking. Earlier ranges return empty.
- Max 6-month range per call. Page back with before\_timestamp = oldest returned timestamp minus 1.
- Paid cache refresh: 10 seconds. Hackathon key: 500,000 calls, 500 requests per minute, valid until Dec 31.

⚠️ Verify before coding

- Auth header name on the pro API (expected x-cg-pro-api-key).
- Whether the timestamp is the candle open time (assumed throughout) and whether the response is newest-first. Always sort ascending after fetching.
- The hackathon listing mentions second-level history, but the OHLCV reference I found lists only day, hour and minute. Plan around 1m as the finest resolution.
- Names and params for pool discovery (new pools, top pools by token, megafilter), pool info (liquidity, fee, DEX) and pool trades.
- Whether empty intervals can be included (an include\_empty\_intervals-style flag).

Call budget, so you know the limits are generous:

- 1m candles: 1000 per call is about 16.7 hours, so 30 days = 44 calls per pool.
- 15m candles: 1000 per call is about 10.4 days, so 90 days = 9 calls.
- 1h candles: 1000 per call is about 41 days.
- A 200-pool universe at 30 days of 1m is about 8,800 calls, roughly 18 minutes at 500 RPM. Target 400 RPM to leave headroom.

## 3. Repo layout

```
strategy-lab/
  packages/
    core/           pure logic, no I/O
      indicators/   sma ema rsi atr macd bbands stoch volsma donchian
      rules/        zod schema, compiler, evaluator
      engine/       event loop, fills, costs, accounting
      risk/         limits, state machine, event log
      metrics/      stats, splits, reproducibility hashes
    data/           CoinGecko client, rate limiter, cache, universe, validation
  apps/
    web/            Next.js: rule builder, run results, risk event log
    cli/            seed, universe, backtest, reproduce
  fixtures/         synthetic candles for tests only
  .env.example      COINGECKO_API_KEY, COINGECKO_BASE_URL, DB_PATH
```

Rule: packages/core never imports from packages/data or apps. Data goes in as typed arrays. That keeps results reproducible, and it lets the Analytics project reuse packages/data untouched.

## 4. Data layer

### 4.1 Universe (the survivorship story)

A universe is a frozen list of pools plus the criteria that produced it.

- Select by creation window, DEX (Raydium, Orca, Meteora) and a minimum liquidity or volume seen at some point, so pools that later died are included, not only today's survivors.
- Never build the universe from today's top pools alone. That is exactly the survivorship bias the project claims to remove.
- Store as universes(id, criteria\_json, pool\_ids, created\_at, universe\_hash). Every run references a universe\_hash.
- Report per universe: pools total, still active, dead (no volume in the last 7 days), so the UI can show survivors and dead pools separately.

### 4.2 Fetcher

- Page backward: before\_timestamp = now (or the requested end), limit = 1000, stop at the requested start or an empty page.
- Token-bucket limiter at 400 RPM, concurrency 5, retry on 429 and 5xx with exponential backoff plus jitter, respecting Retry-After.
- fetch\_log records (pool, timeframe, from\_ts, to\_ts, rows). A re-run fetches only uncovered ranges. Acceptance: a second seed run makes 0 API calls.
- Count every API call; show it in the CLI and write it into the run manifest.
- The API key comes from env only. Never log it, never commit it.

### 4.3 Cache schema (SQLite)

- pools(pool\_id, network, address, dex, base\_token, quote\_token, created\_at, meta\_json, fetched\_at)
- candles(pool\_id, tf, ts, o, h, l, c, v, flags), primary key (pool\_id, tf, ts)
- fetch\_log(pool\_id, tf, from\_ts, to\_ts, rows, fetched\_at)
- universes(id, criteria\_json, pool\_ids, universe\_hash, created\_at)
- runs(id, manifest\_json, status, started\_at, finished\_at, result\_json)
- trades, equity\_points, risk\_events, all keyed by run\_id

### 4.4 Validation (flag, don't silently fix)

- Sorted ascending, unique timestamps. Finite, positive OHLC. low <= min(open, close) and high >= max(open, close). Volume >= 0.
- Count gaps (missing intervals). A gap means no trades, so never forward-fill candles. Indicators run on the candles that exist, and the engine does not trade across a gap longer than N bars (configurable).
- Flag suspicious candles: a high/low range above 50% on tiny volume, or a one-bar spike that fully reverses. Flags are stored, and strategies can exclude flagged bars through dataFilters.
- Produce a per-pool quality summary (rows, gaps, flagged bars, first and last timestamp) and show it in the UI.

### 4.5 Timeframes and alignment

- Fetch one base timeframe per run: the finest timeframe any rule uses. Derive every coarser timeframe locally by resampling (it must be an integer multiple of the base). This guarantees alignment and costs one fetch.
- Resample on epoch-aligned boundaries: open of the first bar, max high, min low, close of the last bar, sum of volume.
- A resampled bar is complete only once its last base bar has arrived. Section 6.3 covers how rules read higher timeframes.

### 4.6 Data-use caution

The Analyst key and CoinGecko data are for your own hackathon project, and the access terms bar sharing the key or reselling data. Do not commit cached CoinGecko candles to the public repo. Tests use synthetic fixtures that are labeled synthetic and never shown as results. In the README, tell judges to run the seed script with their own key (a free Demo key should cover recent history, but ⚠️ confirm its limits), and host a live demo so nobody has to. Show CoinGecko attribution wherever data appears, including exported reports, per the attribution guide.

## 5. Core types

```ts
type Tf = '1m' | '5m' | '15m' | '1h' | '4h' | '12h' | '1d';

interface Candles {            // columnar for speed
  ts: Float64Array;            // candle open time, seconds
  o: Float64Array; h: Float64Array; l: Float64Array;
  c: Float64Array; v: Float64Array;
}

interface PoolData { poolId: string; tf: Tf; candles: Candles; meta: PoolMeta; flags: Uint8Array }

interface BacktestConfig {
  strategy: StrategyV1;        // validated rule document, section 6
  universeHash: string;
  range: { from: number; to: number };
  split: SplitConfig;          // section 7.9
  costs: CostModel;            // section 7.3
  risk: RiskConfig;            // section 8
  initialEquityUsd: number;
  engineVersion: string;
}

interface Trade {
  poolId: string; entryTs: number; exitTs: number;
  entryPx: number; exitPx: number; sizeUsd: number;
  feesUsd: number; slippageUsd: number; pnlUsd: number; rMultiple: number | null;
  exitReason: 'signal' | 'stop' | 'takeProfit' | 'trailing' | 'riskHalt' | 'killSwitch' | 'poolEnded';
}

interface RiskEvent {
  ts: number; rule: string; observed: number; limit: number;
  action: 'rejectOrder' | 'resizeOrder' | 'flatten' | 'haltDay' | 'kill';
}

interface RunResult {
  manifest: RunManifest;       // hashes, versions, costs, split, api call count
  segments: Record<'train' | 'validation' | 'oos', SegmentStats>;
  trades: Trade[];
  equity: { ts: number; equity: number }[];
  riskEvents: RiskEvent[];
}
```

## 6. Rule DSL (the rule builder's contract)

The UI builder produces this document and the engine only ever consumes it. It is stored as JSON and shown here as YAML. A zod schema validates it, and every validation error is shown in the UI by field path.

```yaml
schema: strategy/v1
name: EMA trend + RSI bounce
version: 1.0.0
baseTimeframe: 15m
entry:
  all:
    - { left: { ind: ema, tf: 1h, period: 20 }, op: '>', right: { ind: ema, tf: 1h, period: 50 } }
    - { left: { ind: rsi, tf: 15m, period: 14 }, op: crossesAbove, right: 30 }
    - { left: { field: volume, tf: 15m }, op: '>', right: { ind: volSma, tf: 15m, period: 20 } }
exit:
  any:
    - { left: { ind: rsi, tf: 15m, period: 14 }, op: '>', right: 65 }
stops:
  stopLoss: { type: atr, tf: 15m, period: 14, mult: 2 }
  takeProfit: { type: rMultiple, r: 2 }
  trailing: { type: atr, tf: 15m, period: 14, mult: 3 }   # optional
  maxHoldBars: 96                                          # optional
sizing: { type: riskPct, pct: 1 }
```

### 6.1 Operands and operators

- Indicator: ind + tf + params. v1 set: sma, ema, rsi, atr, macd (line, signal, hist), bbands (upper, mid, lower, width), stoch (k, d), volSma, donchian (highest, lowest), returns(n).
- Price field: open, high, low, close or volume at a timeframe.
- Constant number. Add lag: n to any operand to read n bars back.
- Operators: >, <, >=, <=, crossesAbove, crossesBelow, between. Combinators: all, any, not, nestable.

### 6.2 Compilation

Compile the document once into closures over precomputed arrays. Every indicator series is computed vectorized per pool before the loop, identical requests are deduplicated, and each bar then only reads indices. The event loop does no indicator math.

### 6.3 No-lookahead rules (these decide whether the numbers are right)

1. A signal is evaluated on a bar's close and can only fill at the next bar's open.
2. A coarser-timeframe operand reads the last completed bar of that timeframe at the evaluating bar's close time. For base bar i closing at time T, use the coarse bar whose close time is <= T. Reading the in-progress coarse bar is lookahead, and it is the most common backtest bug.
3. Warm-up: a rule is false until every operand has a valid value. Never pad with zeros.
4. A cross compares the current and previous valid values of the same operand.
5. Test: truncating all data after bar t must not change any decision made at or before t (section 9).

## 7. Backtest engine

### 7.1 Loop

- Single-pool mode first (Phase 1), then the global timeline (Phase 2): merge every pool's base-bar timestamps into one sorted axis and, at each timestamp, process the pools that have a bar against one shared account.
- Per bar, in this order: (1) fill orders queued at the previous close using this bar's open; (2) check stops and targets against this bar's high and low; (3) update mark-to-market equity; (4) run risk checks; (5) evaluate exit and entry rules on this bar's close and queue orders.

### 7.2 Fill model

- Buy fill = open x (1 + slippage). Sell fill = open x (1 - slippage). Fees apply to notional on both sides.
- Stop gaps: if a bar opens beyond the stop, fill at the open, not at the stop price.
- If one bar's range touches both stop and target, assume the stop was hit first (conservative). Make this configurable.
- Reject an order that exceeds the participation cap (7.3) instead of assuming it fills.

### 7.3 Costs (printed next to every result)

- feeBps per side: a placeholder default of 30 bps, to be set per DEX from pool info. It is an assumption, so display it.
- networkFeeUsd per transaction: small flat amount (default 0.02), plus an optional priority tip.
- Slippage model, selectable:
  - volumeParticipation (default, works for dead pools): slippageBps = baseBps + k x (orderUsd / barVolumeUsd) x 10,000, and reject orders above maxParticipation (default 5% of bar volume).
  - cpmmLiquidity: constant-product approximation, slippage of about 2 x orderUsd / liquidityUsd (liquidity split evenly across both sides). Historical liquidity is not in OHLCV, so this is only valid with a liquidity snapshot on recent windows. Label it as such.
- Cost sensitivity: every run can repeat at 1x and 2x costs. A strategy that dies at 2x costs is fragile.

### 7.4 Sizing

- riskPct: size = (equity x pct) / (entry - stop), capped by exposure limits and the participation cap.
- fixedUsd and pctEquity as simple alternatives.

### 7.5 Stops and exits

Stop loss (percent or ATR multiple, ATR read at signal time), take profit (percent or R multiple), optional trailing stop, optional max hold bars, plus the rule-based exit.

### 7.6 Dead pools

When a pool's data ends with a position open, force-close at the last candle's close with the slippage model applied, exitReason = poolEnded. Add a configurable terminalHaircutPct (default 0; set it deliberately). Show the count of poolEnded exits at the top of every result: a strategy that holds into collapses must be seen doing it.

### 7.7 Accounting

- Equity = cash + sum of open positions marked to market, recorded on every timeline step and not only at trade closes, so drawdown reflects real unrealized losses.
- Invariants checked in tests: equity never uses a future price; fees and slippage are never negative; cash never goes below zero (spot, no leverage).

### 7.8 Metrics (implement these definitions exactly)

- Total return = final equity / initial equity - 1.
- Max drawdown = largest peak-to-trough fall of the mark-to-market equity curve, as a percent of the peak. Also report its duration.
- Profit factor = gross profit / gross loss. With no losing trades, return null and say why.
- Expected payoff = average net PnL per trade = winRate x avgWin - lossRate x avgLoss.
- Also: win rate, average win, average loss, largest win and loss, trade count, average holding time, time in market, total fees and slippage, average R multiple.
- Win/loss distribution: histogram of net PnL per trade and of R multiples.
- Mark any segment with fewer than 30 trades as low-confidence in the UI.

### 7.9 Splits and validation

- Time-based split per run: train 60%, validation 20%, out-of-sample 20% (configurable). Tune only on train, compare on validation, evaluate out-of-sample last.
- The manifest keeps an oosEvaluations counter and the UI shows it. Repeatedly peeking at out-of-sample data is overfitting, and showing the count is the honest answer.
- Walk-forward (rolling windows) is a stretch once the single split works.
- Always show train and out-of-sample results side by side, never one blended number.

### 7.10 Reproducibility

- RunManifest = { strategyHash, universeHash, per-pool candle hash, costModel, riskConfig, split, engineVersion, apiCallCount, createdAt }. runId = hash of everything except createdAt.
- CLI: reproduce \<runId> re-runs from the cache and asserts the result hash matches. A mismatch is a bug and fails loudly.
- The engine has no randomness. Any later Monte Carlo or bootstrap takes an explicit seed stored in the manifest.

## 8. Risk engine

A pure module that runs inside the loop at two hook points: pre-trade (can reject or resize an order) and post-bar (equity-based checks that can flatten or halt).

Config:

- maxRiskPerTradePct (enforced through sizing)
- maxPositions (concurrent)
- maxExposurePct per pool and in total
- maxParticipationPct of bar volume, and a minPoolLiquidityUsd filter
- dailyLossLimitPct, measured on mark-to-market equity against the UTC day's opening equity
- maxDrawdownPct from the equity peak
- maxSimulatedLossUsd (absolute cumulative loss cap)
- emergency kill switch (manual flag; paper mode uses it later)

State machine:

- ACTIVE to DAY\_HALTED: daily limit breached. Flatten, then resume at the next UTC day open.
- ACTIVE or DAY\_HALTED to KILLED: max drawdown, max loss or manual kill. Flatten and stop the run. Terminal.
- Entering a halted state flattens every position at the next open using the normal cost model.
- Every decision that changes an outcome writes a RiskEvent with the rule, observed value, limit and action. The UI shows the event log and the final state, because this track judges whether risk is visible.

## 9. Test plan

Build these as you go, not at the end.

1. Indicator tests against hand-computed values on a small fixture. Document the smoothing method (Wilder for RSI and ATR) and test that one.
2. Golden backtest: a 20-bar synthetic series with a known buy and sell, expected PnL calculated by hand including fees and slippage.
3. Lookahead test: run on full data and on data truncated at bar t; decisions up to t must be identical.
4. MTF alignment test: a 1h operand changes value only at hour boundaries, and only after that hour's last base bar.
5. Determinism: run twice, identical result hash. The reproduce CLI passes.
6. Risk tests: one per limit, tripping at the exact threshold with the expected action and event.
7. Dead pool test: data ends mid-position and the forced exit is recorded.
8. Invariants: equity reconciles (cash + marked positions), no negative fees, no fills outside the bar range except gap stops.

## 10. Day-by-day plan (Dec 2-9)

Each day ends with its acceptance check passing.

- Dec 2 (Phase 1): scaffold the monorepo, env and .env.example, API client, limiter, pager, cache, validation. Accept: pnpm seed --pool \<address> --tf 15m --days 30 fills the cache, the second run makes 0 calls, and the quality summary prints.
- Dec 3: universe builder and manifest, columnar loaders, indicators with tests, resampling and MTF mapping with tests. Accept: indicator and alignment tests green.
- Dec 4: single-pool engine with a hard-coded strategy: loop, fills, costs, accounting, trade log, metrics. Accept: golden and determinism tests pass, and a first real equity curve from a real pool prints.
- Dec 5 (Phase 2): rule DSL schema, compiler and evaluator, replacing the hard-coded strategy. Accept: the JSON strategy reproduces Dec 4's result exactly, and the lookahead test passes.
- Dec 6: global timeline and portfolio account, sizing modes, stops, take profit, trailing, dead-pool exits. Accept: a multi-pool run on a small universe passes the invariants.
- Dec 7: risk engine, state machine, event log, one test per limit. Accept: every limit trips in a test and shows up in a run's event log.
- Dec 8: splits, run registry, manifest, reproduce CLI, JSON and CSV report export, cost-sensitivity runs at 1x and 2x. Accept: reproduce passes on a stored run.
- Dec 9: rule builder UI (form to document, live validation, presets) and a minimal run page (equity curve, metrics, risk events, cost assumptions). Accept: build a strategy in the UI, run it, see results.

The CMC deadline also falls on Dec 9. Treat Dec 7 (risk engine) as the last hard backend day. The Dec 9 UI work can slip to Dec 10 without breaking Phase 3, because paper trading and the dashboard start on Dec 10.

## 11. Stretch: adaptive parameter search (only after Dec 12)

- Because runBacktest is pure, an optimizer is a loop: propose parameters, evaluate on the train segment only, keep the top 3, and show each candidate's validation and out-of-sample results next to its train result.
- Random search with successive halving is enough in TypeScript. Do not build a price-prediction model.
- Label it in the README and demo: optimization on historical data, not a guarantee of future performance.
- Pool clustering (liquidity, volume, volatility, age) is a later extra that lets results say which kind of pool a setup works on.

## 12. Decisions to confirm

1. TypeScript for everything (assumed) or a Python engine.
2. USD candles (assumed) or quote-token candles.
3. Universe v1: which DEXes, which creation window, what minimum liquidity. Suggested start: 3 months of Raydium, Orca and Meteora pools, 100-200 pools, filtered by a minimum liquidity seen at least once.
4. Demo hosting: Vercel needs Postgres (no persistent SQLite), while a small VPS or Railway keeps SQLite.
5. The Analytics project reuses packages/data unchanged, so keep strategy logic out of that package.
