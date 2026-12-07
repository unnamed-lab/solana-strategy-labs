# Argus Integration Map

## 1. Source availability statement

The Argus repository is **not** present in this workspace or accessible from the local filesystem. Per the project specification, no Argus source files, module names, or APIs are assumed or invented. This document maps only the **transferable architectural patterns and capabilities** described in the integration specification onto the existing **Solana Strategy Lab** codebase.

## 2. Pattern-by-pattern mapping

| Argus pattern / capability | Existing Strategy Lab equivalent | Gap / Delta | Target integration owner |
| --- | --- | --- | --- |
| **Shared technical indicator calculation system** | `backend/src/strategy_lab/strategy/indicators.py` + `strategy/registry/` + `web/lib/indicators/` (golden-tested mirror) | `BATCH_ONLY` streaming mode; no incremental `update` state machines for paper worker; `vwap` absent | `strategy/indicators.py`, `strategy/registry/` |
| **Deterministic historical backtesting** | `backend/src/strategy_lab/engine/loop.py` (`run_compiled`, `run_portfolio`), `manifest.py`, `runner.py`, `reproduce.py` | Solid core; needs run `label` persistence, `anchors` join in `RunSummary`, and explicit engine/dataset fingerprint surfacing | `engine/runner.py`, `engine/runstore.py`, `api/runs.py` |
| **Centralised risk policies** | `backend/src/strategy_lab/risk/` (`config.py`, `sizing.py`, `portfolio.py`, `events.py`) | Solid boundary; needs structured `RiskDecision` envelope unifying pre-trade sizing + portfolio permission + halt checks, and policy version tag in events | `risk/events.py`, `risk/portfolio.py`, `risk/sizing.py` |
| **Simulated trade execution** | `engine/loop.py` + `engine/decisions.py` (`FillLedger`) | Clean 3-stage intent lifecycle (`proposed` -> `approved`/`rejected` -> `filled`/`unfilled`) | `engine/decisions.py`, `engine/loop.py` |
| **Instrument-aware execution & cost modelling** | `engine/costs.py` (`CostModel`), `risk/config.py` (`MarketMode.SPOT` / `MARGIN`) | Pool-level `liquidity_usd` metadata not auto-wired per pool in portfolio runs; perp funding/margin fields in `web/lib/contract/` are placeholder-only | `engine/costs.py`, `engine/types.py`, `engine/report.py` |
| **Multiple independent simulated accounts** | Isolated `RunStore` runs + `paper/` sessions with `owner` | No saved account/profile templates or side-by-side multi-account comparison service over identical candle snapshots | `engine/runner.py`, `paper/`, `api/` |
| **Robustness, validation & OOS evaluation** | `engine/splits.py` (60/20/20 continuous) + `engine/sensitivity.py` (1x/2x costs) | Missing walk-forward (`refit: none` / `sweep`), parameter sensitivity grid, liquidity stress presets, PBO (>8 variants, >8 folds), seeded bootstrap (>=30 trades) | `engine/research/` (new pure module under `engine/`) or `engine/walkforward.py`, `engine/bootstrap.py` |
| **Explainable decision & event logs** | `intents` table + `risk_events` table + `paper_events` table | Needs unified timeline/event query or clean UI surfacing in `Runs` and `Reports` | `api/runs.py`, `web/components/runs/`, `web/components/reports/` |
| **Risk-aware trade management & tighten-only stop proposals** | `loop.py` trailing ratchet (ratchets favourable only) | No external/AI-proposed stop-adjustment validator (`propose_stop_tighten`) enforcing direction-aware non-loosening invariants | `risk/` (new pure validator) + `paper/service.py` |
| **AI-assisted research & explainability** | None | Optional, isolated research assistant (`strategy_lab/research_ai/` or `ai/`) with strict Zod/Pydantic output validation, provenance separation, and graceful fallback when unconfigured | Backend AI service + `web/` advisory panels |
| **Clear boundary for future live execution** | `scripts/check_boundaries.py` + `FillLedger` + `CostModel` | Maintain strict simulation-only guard; keep `ExecutionAdapter` / `FillLedger` boundary clean without importing any live swap/broker SDK | `engine/decisions.py`, `scripts/check_boundaries.py` |

## 3. Non-duplication rules

1. **Do not create a second backtester**: Extend `engine/loop.py` and `engine/runner.py`.
2. **Do not create a second indicator library**: Extend `strategy/indicators.py` and `strategy/registry/core.py`, and keep `web/lib/indicators/series.ts` parity-tested against Python golden fixtures.
3. **Do not bypass `risk/sizing.py` or `risk/portfolio.py`**: `scripts/check_boundaries.py` enforces sizing isolation; all new risk checks live in `strategy_lab/risk/`.
4. **Do not rewrite the 6-page UI**: Preserve `Lab`, `Runs`, `Strategies`, `Universe`, `Reports`, `Settings`, the market strip, and the chart + Strategy Ticket workspace.
