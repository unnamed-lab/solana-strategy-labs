# ML current state audit

**Date:** 24 December 2026. **Branch:** `feat/m1-canonical-dataset-basic-claim`.
**HEAD at audit:** `8520a42 feat(modellab): training executor with snapshot
verification and worker hook (ML-03c)`.
**Companions:** [MODEL_LAB_AUDIT.md](MODEL_LAB_AUDIT.md) (Phase 0, same day),
[MODEL_LAB_LIVE_UPDATES.md](MODEL_LAB_LIVE_UPDATES.md),
[ML_RESEARCH_AND_ARCHITECTURE.md](ML_RESEARCH_AND_ARCHITECTURE.md),
[ML_DATA_AND_EVALUATION.md](ML_DATA_AND_EVALUATION.md),
[ML_TRAINING_AND_BUDGET.md](ML_TRAINING_AND_BUDGET.md),
[ML_IMPLEMENTATION_ROADMAP.md](ML_IMPLEMENTATION_ROADMAP.md),
[ML_EXTERNAL_REVIEW_BRIEF.md](ML_EXTERNAL_REVIEW_BRIEF.md).

Labels: **CONFIRMED** means read in code, docs, tests or measured locally
during this audit. **ASSUMPTION** means a planning judgement needing evidence.
**VERIFY** means nobody should rely on it until the named check has run.
Environment variable names only are recorded; no secret value was read,
printed or copied. No live provider call was made and no model was trained
on real data for this audit.

## 0. Working tree warning

CONFIRMED. The tree was dirty at audit: 15 tracked files modified (including
`backend/src/strategy_lab/ingest/client.py`,
`backend/src/strategy_lab/ingest/datasets.py`,
`backend/src/strategy_lab/modellab/store.py` and `web/lib/contract/api.ts`)
plus extensive untracked material under `docs/audit/`, `video/` and elsewhere.
This audit describes the committed Model Lab code at HEAD plus the local
database as measured. In-flight edits in the dirty tree were not audited line
by line and must not be bulk-staged. Any claim below that depends on the
dirty tree is labelled separately.

## 1. What the product is today

CONFIRMED. Strategy Lab is a simulation-only historical research lab for
Solana DEX pools and CoinGecko crypto reference assets. A user defines a
strategy as validated JSON (`strategy/v1`), backtests it through one shared
engine, sees train, validation and out-of-sample segments side by side with
costs and risk events, can run the same strategy as a forward paper session,
and can anchor a result hash on Solana with a memo transaction. There is no
live order path anywhere: no swap or exchange trading SDK is imported, and
the UI carries a Simulation badge ([AGENTS.md](../../AGENTS.md) section 1).
Paper trading is implemented locally but the public paper router stays off
in restricted deployments (ledger PAPER-003, gates M7).

The intended direction (user brief, December 2026) extends this to a
market-agnostic, self-improving research system: learn regimes and signal
quality, optimise bounded strategy parameters, compare across assets and
regimes, learn from paper outcomes, detect drift, and promote challengers
only under pre-declared evidence rules. Stocks remain blocked on calendar
and adjustment semantics (reason code R10, ledger MM-08).

## 2. Real data path today

```mermaid
flowchart LR
  subgraph Providers
    CG[CoinGecko Pro REST<br/>pools, coins, search]
    WS[CoinGecko WebSocket<br/>OnchainOHLCV display only]
    TD[Twelve Data<br/>stocks/forex chart only]
  end
  CG --> ING[ingest/client.py<br/>single door, ledger, budget guard]
  TD --> ING2[ingest/twelvedata.py<br/>chart catalogues]
  ING --> RAW[.cache/http raw JSON<br/>gzipped, hash-keyed]
  ING --> DB[(SQLite local<br/>PostgreSQL hosted)]
  ING2 --> DB
  DB --> FEAT[strategy registry<br/>23 batch indicators]
  FEAT --> ENG[engine loop<br/>signals at close, fills next open]
  ENG --> RISK[risk pre-trade / post-bar]
  ENG --> REP[metrics, splits, manifest<br/>result hash, reproduce]
  ENG --> PAP[paper fold + tick<br/>same step function]
  DB --> ML[modellab<br/>snapshots, features, labels]
  ML --> ENG2[baselines + optimiser<br/>via shared engine]
  REP --> WEB[Next.js shell<br/>Lab, Runs, Markets, Universe]
  PAP --> WEB
```

Key facts, each CONFIRMED in code:

- **One door.** Only `backend/src/strategy_lab/ingest/client.py` performs
  CoinGecko HTTP; a boundary check fails the build otherwise
  (`backend/src/strategy_lab/config.py:48-59` holds keys as `SecretStr`;
  `docs/implementation/DECISIONS.md` entry 10). Twelve Data sits behind the
  same ledger and raw-cache rules (`ingest/twelvedata.py:32,156,176`).
- **Cache first.** Closed candles are immutable (`ON CONFLICT DO NOTHING`),
  coverage comes from `fetch_log`, gaps are counted and never forward-filled,
  and raw responses are stored gzipped under `.cache/http/` keyed by a
  canonical (path, params) hash (DECISIONS entries 11 to 14).
- **Budget guard.** Every attempt including retries writes `api_ledger`;
  soft limit 200,000 and hard limit 350,000 by default
  (`config.py:52-53`, `.env.example:20-21`). Bulk seeds are dry-run prints
  unless `--yes` is passed.
- **Pool identity and timeframes.** Solana pool OHLCV via
  `/onchain/networks/solana/pools/{pool}/ohlcv/{timeframe}`
  (`ingest/client.py:910`); discovery via top, trending, new, search and
  megafilter (`ingest/client.py:311-339,768`). Coin OHLC range at
  `/coins/{id}/ohlc/range` (`ingest/client.py:536`) offers native hourly
  (31 days per call) and daily (180 days per call), Analyst and above
  (`modellab/datasets.py:48-55`). Pool paging is 1,000 rows per call.
- **Timestamps.** REST rows are candle open seconds (inferred from docs and
  day alignment, DECISIONS entry 26); coin OHLC returns close timestamps
  which the client converts to open time. The in-flight canonical dataset
  work adds a two-day revision horizon with short raw-cache ages inside it
  (`ingest/capabilities.py:55-63`, dirty tree, not committed).
- **WebSocket** (`wss://stream.coingecko.com/v1`,
  `COINGECKO_WS_URL` in `.env.example:17`) is for live display; REST closed
  bars drive decisions.

## 3. Strategy, engine, risk and paper: the reusable foundation

### 3.1 Strategy DSL

CONFIRMED. `strategy/v1` is a Pydantic document (`strategy/schema.py:328`)
with `entry`, optional `shortEntry` (`schema.py:338`), `exit`, `stops`
(stop loss, take profit, trailing, max hold bars), `sizing`, plus a separate
run-level `RiskConfig` hashed separately in the manifest (DECISIONS entry
37). Operators are `>`, `<`, `>=`, `<=`, `crossesAbove`, `crossesBelow`,
`between` with `all`/`any`/`not` groups and `lag`
(`strategy/schema.py:27`). Both entry signals firing on the same close is a
refusal, never a silent preference.

### 3.2 Indicators

CONFIRMED. The registry (`strategy/registry/core.py:398-594`) registers 23
indicators: `sma`, `ema`, `ema_cross`, `ema_slope`, `macd`, `adx`, `rsi`,
`stoch`, `atr`, `bbands`, `bollinger_pos`, `volSma`, `vwap`, `volume_spike`,
`returns`, `donchian`, `wma`, `roc`, `obv`, `mfi`, `cmf`, `realised_vol`,
plus price fields. Every spec is `BATCH_ONLY` today
(`strategy/registry/core.py:390`): no incremental `update` state machines
exist, so the paper worker recomputes from the full stored series each tick
(DECISIONS entry 65). Registration requires passing a causality probe:
mutating a future bar must leave earlier outputs bit-identical (DECISIONS
entry 68). This registry is the single feature-definition layer for both the
engine and Model Lab, which is the strongest reusable asset for ML.

### 3.3 Engine semantics

CONFIRMED (`engine/loop.py`, `engine/costs.py`, `engine/metrics.py`,
`engine/splits.py`, `engine/runner.py`):

- A signal evaluated at a bar close fills at the next bar open. A
  coarser-timeframe operand reads the last completed bar of that timeframe
  (no lookahead; tested).
- Costs always apply: fee 30 bps per side by default, flat network fee
  0.02 USD, and one of three slippage models (`engine/costs.py:22-65`):
  `volumeParticipation` (base plus impact over prior completed turnover,
  5% participation cap), `cpmmLiquidity` (needs a liquidity snapshot), and
  `referencePrice` (fixed base slippage for zero-volume coin bars, no
  participation). Sensitivity reruns scale per-unit costs at 1x and 2x.
- Accounting marks equity on every bar (cash plus open positions at close).
  Spot cash never goes negative. Margin borrows quote or base at a modelled
  daily rate, liquidates cross-margin on maintenance at the adverse
  extreme before stops, and charges financing attributed to the trade.
- A window boundary never fabricates an exit: unsold inventory marks at the
  last close (`mark-last-close/v1`). Realised and unrealised PnL are kept
  separate.
- Metrics (`engine/metrics.py:31-66`): total return, max drawdown with
  duration on marked equity, profit factor (null with a note when there are
  no losses), win rate, average win/loss, largest win/loss, expected payoff,
  trade count, time in market, fees, slippage, financing, liquidation count,
  turnover, cost contribution, plan-vs-fill fraction, expected shortfall,
  streaks, stop slippage and gap loss. Segments under 30 trades are flagged
  `LOW_CONFIDENCE_TRADES = 30` (`engine/metrics.py:17`). **Sharpe and Sortino
  do not exist**; adding them needs tested definitions in `engine/metrics.py`,
  not ad hoc notebook math.
- Splits partition one continuous run 60/20/20 by bar count; a position
  opened in train stays open in validation, which is correct for a run and
  explicitly different from labelled-sample splits
  (`engine/splits.py:1-16`, `SplitConfig` default 60/20/20). Trades belong
  to the segment their exit falls in.
- Reproducibility: the manifest stores the canonical strategy document,
  risk config, cost model, per-pool candle hashes, split, engine version
  and code provenance; `reproduce` recomputes the result hash and names the
  first differing trade or equity point on mismatch
  (DECISIONS entries 81 to 86).

### 3.4 Risk engine

CONFIRMED (`risk/config.py:69-97`). Shipped profile `conservative-v1`:
0.25% risk per trade, 2% portfolio heat, 1.5% daily and 4% weekly loss,
10% peak drawdown, 100% gross, 20% per symbol cap, 5 positions. Market mode
is `spot` or `margin` (max leverage, hard ceiling 40, short switch,
maintenance 5%, liquidation fee 50 bps, borrow 10 bps per day). Six states:
`ACTIVE`, `DAY_HALTED`, `WEEK_HALTED`, `DRAWDOWN_HALTED`, `STALE_FEED`,
`KILLED`. Portfolio limits refuse entries and never resize them, so the
binding rule stays legible. Every decision writes a `RiskEvent`. No learned
component may widen these limits; the design in
[ML_RESEARCH_AND_ARCHITECTURE.md](ML_RESEARCH_AND_ARCHITECTURE.md) keeps risk
outside every model.

### 3.5 Paper trading

CONFIRMED. The forward journal (PAPER-001) is verified: frozen
saved-strategy snapshots, owner-scoped idempotent starts, append-only keyed
events, guarded rollback on SQLite and PostgreSQL. Processing (PAPER-002)
runs the same pure fold as the backtester over closed bars only (close plus
15 seconds grace), recomputes indicators from the full stored series, and
commits bars, fold, journal and cursor in one transaction
(`paper/fold.py`, `paper/tick.py`, `paper/sync.py`). The worker ticks every
10 seconds (`worker.py:42`). Public release remains gated (PAPER-003 M7):
no supported public session exists, and the restricted API excludes the
paper router (`api/app.py:138`). Replay verification
(`POST /api/paper/sessions/:id/verify`) reruns the backtester over stored
paper bars and compares hashes; anything but an exact match is a bug.

### 3.6 AI copilot (existing, drafting only)

CONFIRMED. A browser-direct copilot (`web/components/strategies/copilot.tsx`)
drafts `strategy/v1` documents after explicit user review. Keys live only in
IndexedDB-encrypted browser storage; messages are memory-only; there is no
backend AI proxy, no automatic save or run (DECISIONS, 11 to 12 December
2026). It proves nothing about predictive power and must stay that way:
numbers come from engine evaluation, never from LLM text.

## 4. Model Lab as committed at HEAD

ML-00 to ML-07 (except ML-06 UI and ML-08 paper feed) landed on this branch
on 24 December 2026. Ledger rows ML-00 to ML-08 in
[../implementation/TASK_LEDGER.md](TASK_LEDGER.md) carry status and evidence.
The package is `backend/src/strategy_lab/modellab/` (13 modules). Each row
below is CONFIRMED by reading the module and re-running its tests offline
during this audit: **70 Model Lab tests passed** (splits, datasets, store,
baselines, models, optimise, registry, triggers, executor, build) with the
`.venv` interpreter. No test touched the network. The full `pnpm check`
was **not** rerun for this audit.

| Module | What it does | Key evidence |
|---|---|---|
| `splits.py` | Chronological train/validation/test over sample indices with purge (`horizon` bars) and embargo; tail samples with incomplete labels dropped; expanding walk-forward folds; `assert_leakage_free` refuses hand-built leaking splits | `splits.py:125-250`; 11 tests |
| `datasets.py` | Versioned snapshots (`ml-dataset/v1`): epoch-aligned exact windows, finite consistent OHLC enforced, gaps counted never filled, invented volume refused when `volume_unit` is `unavailable`; dataset hash recomputes from per-candle provenance row hashes; cold-cache call estimator from verified caps | `datasets.py:43-265`; 9 tests |
| `build.py` | Cache-first snapshot builds from pool cache or coin `market_candles`; zero provider calls; empty-cache refusal names the estimate; stock/forex refused (R10) | `build.py:60-151`; 5 tests |
| `store.py` | Additive tables `ml_datasets`, `ml_experiments`, `ml_jobs`, `ml_models`, `ml_model_events`; digest dedupe, deadline expiry, one-running claim, state-guarded transitions, owner-scoped reads; one champion per (owner, family), promotion appends an event, rollback is a new event | `store.py:104-179,332,421,685,768,855`; 14 tests |
| `baselines.py` | Stage A baselines as validated `strategy/v1` through the shared engine: buy-and-hold (marked at last close, no forced sale), EMA 10/30 trend, RSI 14 mean reversion, plus explicit `noTrade` reference; shared 10% `pctEquity` sizing so signal, not size, differs | `baselines.py:40-193`; 7 tests |
| `features.py` | Registry batch outputs at bar close; warm-up rows dropped never zero-padded; volume indicators refuse on zero-sentinel series; matrix hash recorded | `features.py:96-176` |
| `labels.py` | Next-open to horizon-close net forward labels with stated round-trip cost; incomplete tails excluded; feature/label alignment by bar index | `labels.py:47-144` |
| `regime.py` | Rule regimes only: `trending_up/down`, `ranging`, `high_volatility`, `unknown` from ADX, realised vol and EMA slope thresholds (config versioned, e.g. ADX 25, vol 0.04) | `regime.py:27-97` |
| `models.py` | Calibrated-by-measurement logistic regression (`logistic-regression-v1`): StandardScaler plus balanced logistic, trained on train segment only, validation and untouched test reported with Brier vs prevalence baseline and 5 calibration bins; single-class train refused; pickle artifact by content hash | `models.py:109-209` |
| `executor.py` | One claimed job per pass: recomputes snapshot from cache and refuses on hash mismatch, trains, writes artifact under models dir and re-hashes, registers candidate; failures fail the job and never touch the champion | `executor.py:104-209`; 4 tests incl. tampered-cache refusal |
| `optimise.py` | Bounded seeded random search over EMA fast/slow only (default max 24 candidates, eligibility caps on validation trades and drawdown); selection on validation only, holdout reported for winner once, attempts counted in result document | `optimise.py:44-273`; 6 tests incl. validation-only-score proof |
| `triggers.py` | Pure retraining triggers (schedule weekly, new evidence 500 bars, decay below -5% after 30 forward samples, drift mean-shift z at least 3) with 1-day cooldown; triggers start challengers, never promote | `triggers.py:31-155`; 8 tests |

Dependency CONFIRMED: scikit-learn is an **optional extra** `ml`
(`numpy`, `scipy`, `scikit-learn`) in `backend/pyproject.toml:22-27`,
imported lazily in `modellab/models.py:116-124` so default installs import
the package without it. Measured locally: Python 3.13.3, scikit-learn
1.10.0, numpy 2.5.5, scipy 1.18.1 on the developer machine.

### 4.1 The wiring gap (most important finding)

CONFIRMED. Model Lab has **no API router and no web UI**:

- `backend/src/strategy_lab/api/app.py:130-145` registers reference,
  research, markets, runs, replay, auth, strategies, paper, anchor,
  synthetic, history and universe routers. There is no modellab router.
- A search for `modellab`, `model-lab` or `Model Lab` under `web/` returns
  zero matches. No `/model-lab` route exists (ledger ML-06 is BACKLOG).
- The only production entry point is the worker hook:
  `worker.py:153-184` initialises the tables, then after each paper tick
  calls `run_next_training_job` once, synchronously, in the 10-second loop.

Consequence: experiments can be created only by calling Python store
functions directly. Nothing in the hosted app can queue, cancel, inspect or
promote a model. This is a wiring gap, not an engine defect, but it means
**no real-data training run has ever been driven through the product**.
All Model Lab test evidence is synthetic or cache-local (ledger ML-03b,
ML-04 notes). The smallest safe fix is specified in
[ML_IMPLEMENTATION_ROADMAP.md](ML_IMPLEMENTATION_ROADMAP.md) Phase 0.

## 5. Local data actually held (measured 24 December 2026)

CONFIRMED by read-only queries against `data/strategy-lab.sqlite`
(325 MB). These are local attempts and rows, **not** provider balances.

| Store | Measured |
|---|---|
| `api_ledger` rows | 259 (254 x HTTP 200, 2 x 404, 2 transport errors, 1 pending). Top endpoint: `/onchain/pools/megafilter` (72). |
| Pool candles (`candles`) | 38,094 rows: 15m 29,921 across 32 pools; 1h 6,850 across 5 pools; 4h 1,098 (1 pool); 1d 225 (1 pool). |
| Pools catalogued | 1,478 |
| Coin candles (`market_candles`) | 1,083 rows: BTC 1h 720, BTC 1d 180, ETH 1d 183. Volume unavailable (zero sentinel). |
| Market assets catalogue | 100 crypto assets, no stocks. |
| Runs / strategies | 13 runs, saved strategies in `saved_strategies` (7 at Phase 0 audit). |
| Model Lab tables | **Absent locally**: `ml_datasets`, `ml_experiments`, `ml_jobs`, `ml_models` do not exist in this database because `initialise` runs only from the worker or tests. No experiment has been persisted on this machine. |
| Compute | 8 logical CPUs (Windows 11). GPU present: NVIDIA Quadro M1000M, 2048 MiB (Maxwell generation). No CUDA training is assumed anywhere in this proposal (see budget doc). |

Interpretation: local coverage is ample for engine regression tests and
far too thin for credible multi-asset ML. Roughly 900 hourly coin bars
across two coins cannot support regime or signal-quality claims. Pool
history is deeper but concentrated in a handful of pools and mostly 15m.

## 6. Providers and quota: verified vs unverified

CONFIRMED (code plus Docs MCP verification recorded 24 December 2026 in
[MODEL_LAB_AUDIT.md](MODEL_LAB_AUDIT.md) section 2):

- CoinGecko Pro (`x-cg-pro-api-key` to `pro-api.coingecko.com`) is the door
  for pool OHLCV, coin catalogue (`/coins/markets`, top 100), `/search`, and
  coin OHLC range (hourly 31 days, daily 180 days per call, Analyst and
  above). Client enforces single-flight dedupe, token bucket at most 400
  requests per minute, concurrency 5, exponential backoff with jitter on
  429/5xx, raw cache, ledger and budget guard.
- Twelve Data (`ingest/twelvedata.py`) calls `/stocks`, `/forex_pairs`,
  `/time_series` (intraday, 1 to 5,000 bars) behind the same rules. Settings
  carry `TWELVEDATA_API_KEY` as an optional secret
  (`config.py:59`, `.env.example:37`); the client refuses cleanly when unset.

VERIFY (must not be assumed):

1. **Remaining CoinGecko credits.** The local ledger counts local attempts,
   not provider balance. The hosted database is a separate store. Named
   check: owner provider dashboard plus `pnpm budget` against the hosted
   database. No figure in the ML docs claims a remaining balance.
2. **Twelve Data key validity, plan limits and adjusted-price semantics.**
   December staging docs recorded an empty placeholder. Stock backtests stay
   blocked regardless (R10 calendars).
3. **Hosted training capacity.** `render.yaml:23-30` runs the API on the
   Render free plan, one instance, Docker image from `Dockerfile:20`
   (`pip install /app/backend` **without** the `[ml]` extra). Training
   would fail at import in the hosted image today. The paper worker service
   in `render.yaml:92-104` is commented out. Hosted CPU is unmeasured.
4. **Whether any learned pattern beats baselines out of sample.** That is
   ML-03's question on real data. A negative answer is a publishable result.

## 7. Gaps that matter for ML (numbered for cross-reference)

- **G1 No API or UI wiring.** No router, no `/model-lab` route, no owner
  surface for datasets, jobs, experiments, promotion or rollback. The
  worker hook alone cannot be operated by a user. (Ledger ML-06 BACKLOG.)
- **G2 No real-data training evidence.** All tests are synthetic or
  cache-local. No model has been trained on a multi-asset dataset, compared
  to baselines out of sample, or promoted. Ledger ML-03 remains BACKLOG for
  real multi-asset evidence.
- **G3 Labels are unconditional, not meta-labels.** `labels.py:53-77`
  labels every bar by next-open to horizon-close net return, long-only.
  It does **not** condition on whether a specific strategy signalled,
  what its stop/target were, or whether it was short. A short strategy
  cannot be labelled by this code as written. Signal-quality as a
  **filter on defined signals** (the useful form) still needs building.
- **G4 Label cost is a flat default, not the engine cost model.** The
  executor defaults to horizon 4 bars and 60 bps round trip
  (`executor.py:163-164`), while engine fills price fees, network fee and
  participation/impact slippage per fill (`engine/costs.py`). Labelled
  "favourable" can therefore disagree with engine PnL on the same trade.
  The label cost must come from the experiment's `CostModel` or be
  explicitly reported as an approximation with sensitivity at 1x/2x.
- **G5 Single-instrument executor.** `executor.py:134-146` trains one pool
  or one `coin:` asset per job. There is no multi-asset dataset, no pooled
  training, no per-asset dispersion report, and no cross-asset split
  discipline (same-bar leakage across assets is unhandled).
- **G6 Logistic only, no probability calibration fit.** `models.py`
  measures calibration (Brier, bins) but fits no calibrator (Platt or
  isotonic) and offers no gradient-boosted challenger. Balanced class
  weights shift probabilities away from true prevalence; reported Brier
  must be read with that in mind.
- **G7 Optimiser scope is EMA pairs only.** `optimise.py` searches fast/slow
  periods of one template. No stops, sizing, thresholds or multi-indicator
  templates, no Bayesian optimisation, no cost-sensitivity in selection.
- **G8 Split purge counts samples, not wall-clock bars.** `splits.py`
  purges `horizon` **samples** at each boundary. After warm-up alignment
  (`features.py:152-169`) sample indices are no longer contiguous bars, so
  purge width in bar time varies with gaps and warm-up length. The
  invariant "no training label uses a bar at or after the next segment"
  holds in sample-index terms but needs a timestamp assertion in tests
  before multi-asset use.
- **G9 Artifact handling stops at write.** The executor writes a pickle by
  content hash and re-hashes after write (`executor.py:173-177`), but no
  code loads an artifact for inference yet. Pickle loading is arbitrary
  code execution; any future inference path must hash-verify before load,
  load only our own training output, and preferably move to a safer format
  (for example ONNX or joblib with hashes, still treated as untrusted).
  See the security note in the roadmap.
- **G10 Training blocks the paper tick.** `worker.py:173-184` runs one
  training job synchronously inside the tick loop. On a large dataset a
  pass can delay a tick (per DECISIONS ML-03c). At bounded sizes this
  is accepted; at multi-asset sizes it needs a separate worker process or
  time-sliced folds with graceful stop.
- **G11 No Smart Money Concepts features.** A search of
  `backend/src/strategy_lab/` for order blocks, fair value gaps, liquidity
  sweeps, BOS and CHOCH returns nothing. `price_action/` implements
  pivot-confirmed trendline and formation detection with explicit
  `known_at_ts` semantics (`price_action/models.py:44-97`) but registers no
  SMC event features and no strategy conditions. UI-001 (causal overlays)
  is BACKLOG and real-market accuracy is unproven. SMC must be built as
  causal event features first, not assumed.
- **G12 Evaluation machinery is partial.** Defensible pieces exist (engine
  segments, ML-01 purged splits, walk-forward folds, attempts counters,
  `<30 trades` low-confidence flags). Missing: Sharpe/Sortino, deflated
  Sharpe or equivalent multiple-testing adjustment in code, walk-forward
  **refit** evaluation wired to the page (design contract only), bootstrap
  over stored trades (manifest seed field only), and per-regime/per-asset
  breakdowns for engine runs. See
  [ML_DATA_AND_EVALUATION.md](ML_DATA_AND_EVALUATION.md).

## 8. Defects: what would invalidate ML research, and the smallest safe fixes

No critical engine defect invalidating backtest research was found in this
audit's scope. Focused baseline suites passed before ML work (Phase 0
record) and all 70 Model Lab tests pass now. The items below are ordered by
ML impact. Each is a **recommendation**; none was fixed during this audit.

1. **Hosted image cannot train (deployment blocker, small fix).** Install
   the `ml` extra in `Dockerfile` (`pip install "/app/backend[ml]"`) or
   split training into its own image. Until then any hosted training claim
   is false. Acceptance: `python -c "import sklearn"` succeeds in the image
   and one bounded job completes on the target host class.
2. **Worker-loop training starvation (correctness risk at scale).** Move
   training claims out of the 10-second paper tick into a separate worker
   entry point, or time-slice with a deadline that preserves completed
   folds. Acceptance: a large training job does not delay a paper tick
   beyond one tick interval in test.
3. **Unconditional labels sold as signal quality (methodology risk).**
   Either rename the current target honestly ("forward direction") or
   implement meta-labels conditioned on strategy signals with engine
   fills. The roadmap recommends the latter as the primary target.
   Acceptance: label definition in the experiment record names the signal,
   entry, exit, horizon and cost model.
4. **Flat label cost vs engine costs (comparability risk).** Derive label
   costs from the experiment `CostModel` (fee plus modelled slippage at
   stated participation) and report label agreement with engine trades.
   Acceptance: favourable-rate sensitivity at 1x and 2x costs in the
   experiment document.
5. **Pickle load path (security risk, future).** No load code exists today,
   so there is no live vulnerability. Before any inference load ships:
   hash-verify, allowlist directory, refuse untrusted artifacts, and prefer
   a data-only format. Acceptance: tampered artifact refused in test.
6. **Sample-count purge across warm-up holes (leakage risk, multi-asset).**
   Assert purge in timestamp terms after alignment; add a test with gaps
   and warm-up where a training label window must not touch validation
   bars. Acceptance: timestamp-based leakage test green.

Items 1 to 6 are prerequisites for credible ML claims. None requires
replacing the engine, the DSL or the registry.

## 9. What exists that should be reused as-is

- Indicator registry with causality probes (feature definitions).
- Shared engine loop, cost models, risk engine, metrics and split reports
  (every baseline and optimiser candidate already flows through them).
- Manifest, candle hashes, provenance row hashes and `reproduce` (dataset
  and experiment identity pattern).
- `backtest_jobs` lifecycle pattern generalised into `ml_jobs`.
- Append-only promotion events and frozen paper snapshots (champion
  discipline precedent).
- Copilot as drafting-only explanation surface (never numbers of record).

## 10. Unverified summary

1. Remaining CoinGecko credits and the hosted ledger (owner check).
2. Twelve Data key validity and adjustment semantics (owner check).
3. Hosted CPU training capacity and image with the `ml` extra (measure).
4. Any out-of-sample ML improvement over baselines on real data (ML-03).
5. Full `pnpm check` on the current dirty tree (not rerun for this audit;
   last full pass recorded 14 December 2026 in PROJECT_STATE).

Next: [ML_RESEARCH_AND_ARCHITECTURE.md](ML_RESEARCH_AND_ARCHITECTURE.md)
evaluates model options against this baseline;
[ML_IMPLEMENTATION_ROADMAP.md](ML_IMPLEMENTATION_ROADMAP.md) sequences the
smallest safe fixes before any new modelling.

## Post-audit drift addendum, 25 December 2026

Concurrent commits after the audited HEAD `8520a42` changed two findings:
`bc18454` added the Model Lab API (`api/app.py:32,137`) and
`/model-lab` workspace, closing the wiring gap G1 in form (scope and
hosting role per ML_RECONCILIATION.md D11: read surfaces, training stays
local); `303b6e3` landed canonical dataset v2; `e80905e`/`435859c` added
pooled multi-asset training (`modellab/pooled.py`, joint-time splits,
scale-free features), superseding single-instrument gap G5 in form while
retaining `forward_labels` and pickle artifacts (G3/G9 open). The branch
remains unpushed with ongoing dirty-tree work; a scoped re-audit of the new
surfaces against reconciled R1/R2 contracts is required before building on
them. Engine findings re-verified 25 December on this branch: `POOL_ENDED`
never emitted, optimistic wick target fills, flat-only entries
(see ML_RECONCILIATION.md D2 to D4).
