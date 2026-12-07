# Strategy Lab Current State Audit

Audited on 7 Dec 2026 against the live working tree of `solana-strategy-labs`.

## 1. Repository overview and toolchain

- **Monorepo layout**: Root `package.json` (`pnpm@12.11.2`) delegates cross-platform tasks through `scripts/run.mjs`.
- **Backend**: Python 3.13 (`backend/src/strategy_lab`), managed in `.venv` via `pip install -e "backend[dev]"`.
  - Web API: FastAPI (`strategy_lab/api/app.py`), served by Uvicorn (`pnpm api`).
  - Database: SQLite via Python standard library `sqlite3` (`strategy_lab/store.py`, `SCHEMA_VERSION = 2`, WAL mode, foreign keys on, `busy_timeout = 5000`).
  - Validation and logging: Pydantic v2 (`strategy_lab/config.py`, `strategy_lab/strategy/schema.py`, `strategy_lab/api/schemas.py`), `structlog` (`SecretStr` masking).
  - Quality tools: `ruff` (lint and format), `mypy` (strict mode), `pytest`, `scripts/secret_scan.py`, `scripts/check_boundaries.py`.
- **Frontend**: Next.js 16.5.0 App Router with Turbopack (`web/`), React 19.3.1, TypeScript 5.9.3 (`strict`), Tailwind CSS 4.3.5, TanStack Query 5.108.4, Zod 4.6.7, `lightweight-charts` 5.3.0, `@hugeicons/react`, `@web3icons/react` 4.1.26.
  - Six-page navigation in `web/components/shell/sidebar.tsx`: `Lab` (`/lab`), `Runs` (`/runs`), `Strategies` (`/strategies`), `Universe` (`/universe`), `Reports` (`/reports`), `Settings` (`/settings`).
  - Browser-facing API proxy routes: `web/app/api/candles/route.ts` and `web/app/api/runs/route.ts` calling `server-only` `web/lib/api/client.ts`.
  - Quality tools: `tsc --noEmit`, `eslint .`, `vitest run`, `next build`, plus Playwright QA scripts (`qa:pages`, `qa:chart`, `qa:readability`).

## 2. Observed quality gate status (7 Dec 2026)

- `pnpm lint`: passed (`ruff check backend` and `ruff format --check backend`, 118 files).
- `pnpm typecheck`: passed (`mypy --config-file backend/pyproject.toml backend/src backend/tests`, 117 source files).
- `pnpm test`: passed (`pytest backend/tests`, 615 passed).
- `scripts/secret_scan.py`: clean.
- `scripts/check_boundaries.py`: clean.
- `pnpm --dir web typecheck`: passed (`tsc --noEmit`).
- `pnpm --dir web lint`: passed (`eslint .`).
- `pnpm --dir web test`: passed (`vitest run`, 11 test files, 138 tests passed).
- `pnpm --dir web build`: passed (`next build` compiled and generated all routes).
- Note: `web/` currently has uncommitted working-tree changes implementing the chart indicator parity layer (`web/lib/indicators/`, `web/tests/lab/indicator-parity.test.ts`, and Lab UI updates).

## 3. Capability classification

### 3.1 Market data adapters and caching

- **Classification**: Implemented and verified.
- **Evidence**:
  - `backend/src/strategy_lab/ingest/client.py`: Single HTTP door to CoinGecko (`scripts/check_boundaries.py` enforces that only `strategy_lab/ingest` imports `httpx`). Supports `pro` and `demo` plans, token-bucket rate limiting (`ingest/limiter.py`), jittered backoff, `Retry-After`, single-flight deduplication, gzipped raw response replay (`.cache/http/`), settled-bar clamping (`ts + timeframe + 15s <= now`), and 6-month range caps.
  - `backend/src/strategy_lab/ingest/cache.py`: `CandleCache` stores immutable bars (`ON CONFLICT DO NOTHING`) and tracks coverage in `fetch_log`.
  - `backend/src/strategy_lab/ingest/ledger.py`: `ApiLedger` and `BudgetGuard` record every attempt and enforce soft/hard call limits.
  - `backend/src/strategy_lab/ingest/pools.py` and `universes.py`: Megafilter discovery with inward-rounded pool-age bands, local filtering (preserving dead pools), and frozen universe hashing.
  - `backend/src/strategy_lab/ingest/validate.py`: Flags gaps, OHLC inconsistencies, range/reversal spikes, and zero-volume bars without silently forward-filling.
  - Tests: `test_client.py`, `test_cache.py`, `test_ledger.py`, `test_limiter.py`, `test_pools.py`, `test_ranges.py`, `test_universes.py`, `test_validate.py`.

### 3.2 Shared indicator calculation system

- **Classification**: Implemented and verified (with uncommitted frontend parity layer ready to commit).
- **Evidence**:
  - `backend/src/strategy_lab/strategy/indicators.py`: Pure functions returning `list[float | None]` with `None` during warm-up (no zero padding): `sma`, `ema`, `rsi` (Wilder), `true_range`, `atr` (Wilder), `adx` (`adx`, `plus_di`, `minus_di`), `macd`, `bollinger`, `stochastic`, `donchian`, `volume_sma`, `returns`.
  - `backend/src/strategy_lab/strategy/registry/core.py` and `probe.py`: 15 registered `IndicatorSpec` entries (`sma`, `ema`, `rsi`, `atr`, `bbands`, `donchian`, `macd`, `stoch`, `adx`, `volSma`, `returns`, `bollinger_pos`, `volume_spike`, `ema_slope`, `ema_cross`), parameter resolution, generated docs (`docs/indicators.md`), and the causality probe verifying zero lookahead.
  - `web/lib/indicators/series.ts` and `catalogue.ts`: TypeScript mirror for chart rendering, pinned against Python golden outputs by `web/tests/lab/indicator-parity.test.ts` (46 tests passing).
  - **Gap**: All 15 core specs are `StreamingMode.BATCH_ONLY`. Incremental `update` state machines for streaming paper ticks are not yet implemented (`registry/core.py` lines 6-10). `vwap` is not in the core registry.

### 3.3 Strategy representation and rule evaluation

- **Classification**: Implemented and verified.
- **Evidence**:
  - `backend/src/strategy_lab/strategy/schema.py`: Strict Pydantic v2 DSL (`SCHEMA_ID = "strategy/v1"`, frozen, `extra="forbid"`), supporting `entry`, `short_entry`, `exit`, `stop`, `target`, `trailing`, `max_hold_bars`, `sizing`, and `strategy_hash()`. Cross-field validation enforces stop presence for `riskPct` sizing and `rMultiple` targets.
  - `backend/src/strategy_lab/strategy/compile.py`: `compile_strategy` computes indicator series once per run, resamples coarser timeframes via `resample.py` and `ResampledSeries.index_closed_at` (blocking in-progress bar reads), and uses three-valued logic (`True`, `False`, `None`).
  - Tests: `test_schema.py`, `test_compile.py`, `test_resample.py`.

### 3.4 Deterministic backtesting engine

- **Classification**: Implemented and verified.
- **Evidence**:
  - `backend/src/strategy_lab/engine/loop.py` (`ENGINE_VERSION = "0.8.0"`): `run_compiled` and `run_portfolio` share per-pool bar logic in rulebook 6.5 order: pending signal exit at open, pending entry at open, stop (gap-first then intrabar) and target (`ambiguous_bar_policy` default `stopFirst`), trailing ratchet, time exit, strategy close evaluation, marked equity.
  - `backend/src/strategy_lab/engine/manifest.py`, `runner.py`, `runstore.py`, `reproduce.py`: Self-contained manifest, atomic SQLite persistence (`runs`, `trades`, `equity_points`, `intents`, `risk_events`), and `reproduce_run` verifying candle checksums, manifest hashes, result hashes, derived split/sensitivity tables, and risk event logs.
  - `backend/src/strategy_lab/engine/decisions.py`: Strict 3-stage `FillLedger` (`proposed` -> `approved`/`rejected` -> `filled`/`unfilled`) with deterministic `pool:kind:barIndex:sequence` intent IDs.
  - `backend/src/strategy_lab/engine/allocate.py`: Deterministic `(policy_key, pool_id)` portfolio allocator (`liquidityFirst`, `equalWeight`, `riskFirst`).
  - Tests: `test_loop.py`, `test_portfolio_loop.py`, `test_allocate.py`, `test_decisions.py`, `test_manifest.py`, `test_runstore.py`, `test_reproduce.py`, `test_kill_switch.py`.

### 3.5 Centralised risk manager and sizing

- **Classification**: Implemented and verified.
- **Evidence**:
  - `backend/src/strategy_lab/risk/config.py`: `RiskConfig` with strict finite/bounds validation, `MarketMode` (`spot`, `margin`), `DrawdownBand` ladder (`DEFAULT_LADDER` half-open bands), `RiskState` (`ACTIVE`, `DAY_HALTED`, `WEEK_HALTED`, `DRAWDOWN_HALTED`, `STALE_FEED`, `KILLED`).
  - `backend/src/strategy_lab/risk/sizing.py`: Single sizing authority (enforced by `scripts/check_boundaries.py`), 2-pass unit-risk solver, drawdown ladder scaling, token increment rounding, cash/symbol caps, `affordable_quantity`.
  - `backend/src/strategy_lab/risk/portfolio.py`: `permit_entry` enforces `maxPositions`, `portfolioHeat`, `grossExposure`, `symbolNotional`, `correlatedGroup`, `cash`, `minNotional` without silent resizing.
  - `backend/src/strategy_lab/risk/events.py`: `RiskMonitor` tracks daily UTC loss, weekly UTC Monday loss, drawdown ladder/halt, and kill switch, emitting `RiskEvent` rows.
  - **Gap**: Risk presets in `api/reference.py` are hardcoded to 3 presets; user-configurable per-account/per-run risk preset saving is not persisted. `STALE_FEED` applies only in paper mode.

### 3.6 Instrument-aware execution and cost modelling

- **Classification**: Implemented and verified (for Spot AMM and synthetic Cross-Margin); Partially implemented for full Perp semantics.
- **Evidence**:
  - `backend/src/strategy_lab/engine/costs.py`: `CostModel` models `fee_bps`, `network_fee_usd`, `volumeParticipation` and `cpmmLiquidity` slippage, entry participation clamping (`entry_fill_notional`, `filled_fraction`), uncapped exits (`exit_slippage_bps`, `cover_price`), and `dead_pool_haircut`.
  - `backend/src/strategy_lab/engine/loop.py` and `risk/config.py`: `MarketMode.MARGIN` models synthetic cross-margin on pool candles (long/short, quote/base borrow at `borrow_rate_bps_per_day`, cross-margin liquidation at adverse bar extreme before stops, `liquidation_fee_bps`).
  - **Gaps**:
    - Perp funding (`funding_accruals`, `net_funding_usd`, `funding_cost_bps`), per-bar `MarginState`, per-trade `leverage`, `margin_usd`, `liquidation_price`, and `positions` array are optional/placeholder in `web/lib/contract/` (`_proposed: "placeholder, not engine output"`) and not emitted by the Python engine (`web/BACKEND-REQUESTS.md` section 2).
    - `CostModel` uses a single run-level `liquidity_usd` snapshot rather than per-pool or per-bar liquidity metadata from the pool catalogue.

### 3.7 Multiple simulated accounts and paper trading

- **Classification**: Implemented and verified (backend); Partially wired (frontend live mode).
- **Evidence**:
  - Backtest runs are isolated per `run_id` with independent `RiskConfig`, `CostModel`, `initial_equity_usd`, and `MarketMode` (`spot` vs `margin`).
  - `backend/src/strategy_lab/paper/`: `models.py`, `store.py`, `fold.py`, `sync.py`, `tick.py`, `service.py`, and `worker.py` implement 24/7 paper sessions with bar snapshotting (`paper_bars`), idempotent ticking, stale-feed detection, owner-scoped pause/resume/kill, and replay verification (`verify_session`).
  - **Gaps**:
    - No first-class named "Virtual Account" / "Profile" entity to group or compare multi-account paper/backtest runs under saved account templates.
    - Frontend runs in `fixtures` mode by default (`web/lib/api/client.ts`); live mode is blocked by 4 documented schema mismatches in `web/BACKEND-REPLIES.md`.

### 3.8 Robustness, validation and advanced research

- **Classification**: Partially implemented.
- **Evidence**:
  - Implemented and verified: `engine/splits.py` (continuous 60/20/20 chronological `train`/`validation`/`outOfSample` segmentation, trade attribution by exit bar, `LOW_CONFIDENCE_TRADES` flag, `holdout_evaluations`), `engine/sensitivity.py` (1x/2x cost scaling with 1x hash determinism check), and `engine/metrics.py` (return, drawdown, profit factor, R multiples, gap loss, breach rate, turnover, expected shortfall, losing streak).
  - **Missing**: Walk-forward analysis (both stability `refit: "none"` and sweep `refit: "sweep"`), parameter sensitivity grid/surface, liquidity stress scenario presets beyond manual cost scaling, Probability of Backtest Overfitting (PBO, gated at >8 variants and >8 folds per `DECISIONS.md` #51), trade bootstrap confidence intervals (explicit seed, >=30 trades per `DECISIONS.md` #52), and regime-aware performance summaries.

### 3.9 Explainable decision and event logs

- **Classification**: Implemented and verified (backend); Partially integrated (frontend Runs/Reports).
- **Evidence**:
  - `engine/decisions.py` (`intents` table), `risk/events.py` (`risk_events` table), `paper/store.py` (`paper_events` and `paper_risk_events` tables), and `api/runs.py` (`/intents`, `/risk-events`) expose full decision provenance.
  - **Gap**: `web/components/runs/runs-screen.tsx` and `web/components/reports/reports-screen.tsx` read fixture/run summaries, but full cross-run comparison and deep intent-level decision timeline filtering need verification in live mode.

### 3.10 AI-assisted research and tighten-only stop proposals

- **Classification**: Missing.
- **Evidence**:
  - No AI research module, LLM client, structured proposal schema, or tighten-only stop proposal validator exists in `backend/src/strategy_lab/` or `web/lib/`.

### 3.11 Authentication, anchoring, security and six-page UI

- **Classification**: Implemented and verified (backend auth/anchor/security + web fixtures UI); Partially wired (web live mode, wallet anchor UI, saved strategies).
- **Evidence**:
  - `backend/src/strategy_lab/auth/` (`siws.py`, `store.py`, `service.py`) and `api/auth.py`: SIWS nonce, ed25519 verification, `sslab_session` httpOnly cookie, transaction-payload rejection.
  - `backend/src/strategy_lab/anchor/` (`memo.py`, `store.py`) and `api/anchor.py`: `prepare`, `confirm` (fee-payer and memo verified on-chain via `ingest/rpc.py`), and public `verify`.
  - `backend/src/strategy_lab/api/security.py`: `BodySizeMiddleware`, `SecurityHeadersMiddleware`, `RateLimitMiddleware`.
  - **Gaps**:
    - `web/` does not yet wire the 4 schema widenings from `web/BACKEND-REPLIES.md`, nor the browser wallet SIWS/anchor button, nor a live cookie-forwarding proxy for auth/paper/anchor routes.
    - `POST /api/runs` rejects `label` (`runs.py` line 121) because `runs` table lacks a `label` column.
    - `RunSummary.anchored` and `anchor_signature` in `api/runs.py` line 107 are still hardcoded `False`/`None` instead of joining `anchors`.
    - Saved strategies per address (`M7b` in `PROGRESS.md`) is unimplemented.

## 4. Highest-risk gaps

1. **Web-to-Backend live contract drift (`web/BACKEND-REPLIES.md`)**: `web/` defaults to `fixtures` mode and its Zod schemas reject real backend `provenance`, portfolio `declaration`/`symbols`, and non-`_proposed` risk presets, preventing end-to-end live execution from the UI.
2. **Hardcoded `anchored: false` and missing `label` persistence (`api/runs.py`)**: Even when a run is anchored in the `anchors` table, `GET /api/runs` reports `anchored: false`.
3. **Missing robustness suite (`splits` + `sensitivity` only)**: Walk-forward, parameter sweeps, PBO, and seeded bootstrap from `docs/research-framework.md` are not yet built.
4. **Missing AI-assisted research & tighten-only stop proposal boundary**: Required by Phase 8 with strict schema validation, provenance separation, and no-loosen stop invariants.
5. **Chart vs Engine indicator parity uncommitted**: The new `web/lib/indicators/` parity layer is sitting uncommitted in the working tree and needs to be verified and committed cleanly.
