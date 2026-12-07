# Engine and Subsystem Contracts

This document records the authoritative subsystem boundaries, data contracts, and invariants for Solana Strategy Lab.

## 1. Subsystem dependency graph

```text
strategy_lab.ingest (HTTP / CoinGecko / SQLite cache / universe discovery)
    │  produces: Candle, PoolMeta, Universe, candle_checksum
    ▼
strategy_lab.resample + strategy_lab.strategy (DSL schema, registry, compiler)
    │  produces: CompiledStrategy, Series (float | None), 3-valued predicates
    ▼
strategy_lab.risk (RiskConfig, sizing, portfolio permission, RiskMonitor)
    │  produces: SizingDecision, Permission, RiskEvent, RiskState
    ▼
strategy_lab.engine (loop, costs, FillLedger, allocate, splits, sensitivity, research)
    │  produces: BacktestResult, Manifest, RunOutcome, CostSensitivityRow, SegmentReport
    ▼
strategy_lab.paper / strategy_lab.api / strategy_lab.cli
    │  persists via: store.py (SQLite), RunStore, PaperStore, AuthStore, AnchorStore
    ▼
web/lib/contract (Zod schemas) ◄── HTTP JSON /api/* ──► web/lib/api/client.ts (server-only)
```

## 2. Core domain contracts

### 2.1 Canonical candle (`ingest/models.py`)

- Fields: `ts: int` (epoch seconds, candle open, aligned to timeframe), `o: float`, `h: float`, `l: float`, `c: float`, `v: float` (quote USD volume), `flags: int` (bitmask).
- Invariants: Strictly ascending unique `ts`, finite positive OHLC, `l <= min(o, c)` and `h >= max(o, c)`, `v >= 0`, settled only (`ts + timeframe.seconds + 15 <= now`), gaps never forward-filled.

### 2.2 Indicator contract (`strategy/indicators.py` & `strategy/registry/`)

- Every indicator returns `Series = list[float | None]` of length `len(candles)` with `None` during warm-up.
- Every registered spec must pass `strategy/registry/probe.py` (causality probe: mutating future bars must leave all prior outputs bit-identical).
- Frontend chart parity (`web/lib/indicators/series.ts`) must match `web/tests/fixtures/indicators-golden.json` generated from Python.

### 2.3 Strategy DSL (`strategy/schema.py`)

- `SCHEMA_ID = "strategy/v1"`, frozen Pydantic models with `extra="forbid"`, camelCase JSON.
- `strategy_hash()` is a SHA-256 digest of the canonical JSON.
- Cross-field invariant: `RiskPercentSizing` or `RMultipleTarget` requires a defined `stop`.

### 2.4 Risk boundary (`risk/config.py`, `risk/sizing.py`, `risk/portfolio.py`, `risk/events.py`)

- `RiskConfig` is hashed separately from `Strategy` (`risk_hash`).
- `size_entry` is the sole authority for converting sizing intent into `quantity` (enforced by `scripts/check_boundaries.py`).
- `permit_entry` is the sole authority for portfolio-level limits (`maxPositions`, `portfolioHeat`, `grossExposure`, `symbolNotional`, `correlatedGroup`, `cash`, `minNotional`) and never silently resizes.
- `RiskMonitor.observe` evaluates daily UTC loss, weekly UTC Monday loss, and drawdown ladder/halt at each closed bar's end, emitting `RiskEvent` records.
- Risk-reducing actions (exits, stops, targets, liquidations, tighten-only stop adjustments) are never blocked by entry-gating halts or participation caps.

### 2.5 Execution and fill ledger (`engine/loop.py`, `engine/costs.py`, `engine/decisions.py`)

- Signal evaluated at bar `i` close -> pending order fills at bar `i + 1` open.
- Intra-bar order (Rulebook 6.5):
  1. Pending signal exit at open
  2. Pending entry at open (sized by `risk/sizing.py`, clamped by `CostModel.entry_fill_notional`)
  3. Liquidation check at adverse extreme (if `MarketMode.MARGIN`) -> Stop (gap-first, then intrabar) -> Target (`stopFirst` on ambiguous bars)
  4. Trailing stop ratchet (effective next bar)
  5. Time exit arming (`max_hold_bars`)
  6. Carry accrual (margin) -> `RiskMonitor.observe` -> Strategy close evaluation
  7. Marked equity point
- `FillLedger` enforces strict state transitions: `proposed` -> `approved`/`rejected` -> `filled`/`unfilled`.

### 2.6 Manifest and reproduction (`engine/manifest.py`, `engine/reproduce.py`)

- `manifest_hash()` hashes strategy, risk, costs, allocation, validation config, pools, candle checksum, timeframe, initial equity, engine version, and git dirty/commit state (excluding `started_at`, `finished_at`, `api_calls`).
- `result_hash()` hashes trades, equity points, entry decisions, and fill ledger intents.
- `reproduce_run` verifies candle checksum, stored result hash, re-executed hash, splits, sensitivity rows, and risk events.

### 2.7 Tighten-only stop proposal contract (to be added in Milestone 8)

- Inputs: `side` (`long` | `short`), `current_stop: float`, `proposed_stop: float`, `mark_price: float`, `tick_size: float`.
- Rules:
  - Reject non-finite, `<= 0`, or stale inputs.
  - For `long`: `proposed_stop > current_stop` and `proposed_stop < mark_price`.
  - For `short`: `proposed_stop < current_stop` and `proposed_stop > mark_price`.
  - Idempotent/repeated application cannot loosen a stop.
