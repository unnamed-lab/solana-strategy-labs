# Strategy Lab Implementation Roadmap

Prioritised, file-specific implementation plan following Milestone 0. Each milestone is scoped to be independently testable without breaking existing passing checks.

Use the [task ledger](TASK_LEDGER.md) for current status and the [state](PROJECT_STATE.md) for the next action. The milestones below describe scope. Earlier gate results are historical and may refer to a different working tree.

## Animated Backtest Replay, requested 7 Dec

This is a separate seven-step feature track, prefixed R1 to R7 so it does not
renumber the architecture milestones below. The audit and exact file/interface
plan are in [ANIMATED_BACKTEST_REPLAY.md](ANIMATED_BACKTEST_REPLAY.md).

- [x] R1: read-only engine/data/chart/reference audit and reviewed implementation plan.
- [x] R2: additive trace contract and authoritative engine observation, immutable sidecar.
- [x] R3: deterministic playback/controller and indexed seek.
- [x] R4: progressive chart and cursor-bounded recorded indicators/annotations.
- [x] R5: account metrics, positions, timeline, explanations and accessible data view.
- [x] R6: run-bound links from Runs, Reports and completed Lab results.
- [ ] R7: exact parity, long-run performance, browser/accessibility and safety gates.

R2 to R6 are included in local integration commit `50d71d5`; it also includes
shared Markets, history and saved-strategy dependencies. R7 remains open: the
production build, ESLint and focused replay suites pass, but the default web run
still hits five-second Lab first-paint timeouts and a full authenticated browser
session/accessibility pass is outstanding. The isolated Lab file passes all 33
tests with a 15-second budget. No push has been made.

## Milestone 0: Audit and planning (Complete)

- Audited backend (`backend/src/strategy_lab`), frontend (`web/`), database schema (`store.py`), and quality gates.
- Produced `STRATEGY_LAB_CURRENT_STATE.md`, `ARGUS_INTEGRATION_MAP.md`, `ENGINE_CONTRACTS.md`, `STRATEGY_LAB_ROADMAP.md`, and `ACCEPTANCE_CRITERIA.md`.

## Milestone 1: Target contracts and smallest safe refactor

**Goal**: Resolve the documented live-mode contract mismatches and run-summary gaps so the existing backend and web layers speak one verified contract.

- `web/lib/contract/universe.ts`, `indicators.ts`, `risk.ts`, `runs.ts`, `manifest.ts`:
  - Make `fixture` optional (or accept `provenance`) on live reference documents (`web/BACKEND-REPLIES.md` #1).
  - Allow `declaration` and `symbols` in `AllocationDocumentSchema` (`web/BACKEND-REPLIES.md` #2).
  - Drop required `_proposed` from `RiskPresetsDocumentSchema` (`web/BACKEND-REPLIES.md` #3).
  - Default `margin_mode` to `cross` when margin is enabled (`web/BACKEND-REPLIES.md` #4).
- `backend/src/strategy_lab/store.py` & `engine/runstore.py` & `api/runs.py`:
  - Add backward-compatible `label TEXT` column to `runs` via `_migrate` in `store.py` so `POST /api/runs` can persist `request.label` instead of returning 422 `not_implemented`.
  - Join `anchors` table in `api/runs.py` `_summary` so `anchored` and `anchor_signature` reflect real stored anchors rather than hardcoded `False`/`None`.
- Commit the clean, verified uncommitted `web/lib/indicators/` parity layer once confirmed.

## Milestone 2: Unify indicator calculations and regression tests

**Goal**: Keep one authoritative indicator system across Python engine and TypeScript chart, and add missing approved indicators/streaming support where needed.

- `backend/src/strategy_lab/strategy/indicators.py` & `registry/core.py`:
  - Add `vwap` (session/rolling or anchored where volume semantics apply) if needed by strategies, and incremental `update` state machines (`StreamingMode.INCREMENTAL`) for core indicators used by `paper/fold.py` / `worker.py`.
  - Regenerate `docs/indicators.md` via `python -m strategy_lab.strategy.registry docs`.
- `web/lib/indicators/series.ts` & `web/tests/lab/indicator-parity.test.ts`:
  - Keep golden parity fixtures in sync and add edge-case regression tests (short series, flat series, zero volume, warm-up alignment).

## Milestone 3: Verify and strengthen deterministic backtesting

**Goal**: Ensure manifest/provenance completeness, dataset fingerprinting, and edge-case determinism.

- `backend/src/strategy_lab/engine/loop.py`, `manifest.py`, `runner.py`, `reproduce.py`:
  - Verify duplicate-timestamp, gap, and invalid-candle handling at the engine boundary.
  - Ensure `reproduce_run` and `cost_sensitivity` 1x determinism checks cover all new fields.

## Milestone 4: Centralise risk-policy validation and structured risk events

**Goal**: Unify risk-policy decision envelopes and ensure every intervention is traceable.

- `backend/src/strategy_lab/risk/events.py`, `sizing.py`, `portfolio.py`:
  - Add `policy_version` and traceable `event_id` to `RiskEvent` and `SizingDecision`.
  - Verify risk-reducing actions (exits, stops, covers, liquidations) are never blocked by entry-gating halts.

## Milestone 5: Improve instrument-aware execution and cost modelling

**Goal**: Strengthen Spot AMM vs Synthetic Cross-Margin separation and cost stress scenarios.

- `backend/src/strategy_lab/engine/costs.py`, `runner.py`, `api/build.py`:
  - Require an explicit liquidity assumption for `cpmmLiquidity`. Catalogue maxima and turnover cannot establish historical reserves. This supersedes the proposed catalogue fallback (execution contract, section 4 under Information and execution).
  - FIN-04: verify fixed-notional price impact at 1x and 2x before adding named scenarios. Keep structural capacity, stored results and ordinary execution separate from stress reporting.
  - Add named cost/liquidity stress presets (`baseline`, `elevated`, `adverse`) alongside `CostModel.scaled`.
  - Ensure UI and API clearly distinguish Spot AMM vs Synthetic Margin (no fabricated perp funding).

## Milestone 6: Multi-account simulation and robustness analysis

**Goal**: Support saved virtual account profiles for side-by-side comparison and add the research validation suite.

- `backend/src/strategy_lab/engine/walkforward.py` (new): Chronological walk-forward (`refit: "none"` stability test and `refit: "sweep"` overfitting test).
- `backend/src/strategy_lab/engine/bootstrap.py` (new): Seeded trade bootstrap confidence intervals (suppressed below 30 trades per `DECISIONS.md` #52).
- `backend/src/strategy_lab/engine/pbo.py` (new): Probability of Backtest Overfitting (suppressed below 8 variants / 8 folds per `DECISIONS.md` #51).
- `backend/src/strategy_lab/api/` & `store.py`: Named virtual account presets / multi-account comparison endpoint over shared `candle_checksum`.

## Milestone 7: Integrate decision logs, Runs and Reports

**Goal**: Surface full intent/risk decision timelines, chronological splits, sensitivity, and robustness tables in `Runs` and `Reports`.

- `web/components/runs/runs-screen.tsx` & `web/components/reports/reports-screen.tsx`:
  - Display `intents` + `risk_events` timeline, provenance hashes, split tables, cost sensitivity, and walk-forward/bootstrap results with explicit empty/loading/error/unavailable states.

## Milestone 8: Optional AI-assisted research and validated stop proposals

**Goal**: Add isolated, schema-validated AI research assistance and tighten-only stop proposal validation.

- `backend/src/strategy_lab/risk/stop_proposal.py` (new): Pure `validate_stop_tighten` enforcing direction-aware non-loosening invariants, finite bounds, and tick rounding.
- `backend/src/strategy_lab/ai/` (new, optional): Run explanation, PnL/drawdown attribution summary, overfitting flags, and parameter suggestions validated against `Strategy` and `registry` schemas; graceful fallback when unconfigured.

## Milestone 9: Cross-page integration, regression testing and release verification

**Goal**: Full live-mode verification across all 6 pages, Playwright QA, security/boundary checks, and production build.
