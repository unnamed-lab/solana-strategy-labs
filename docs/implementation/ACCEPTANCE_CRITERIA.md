# Acceptance Criteria

Every milestone is complete only when all applicable criteria below are verified by automated tests and direct observation.

## Global gates (required for every milestone)

1. `pnpm lint` (`ruff check backend` + `ruff format --check backend`) passes with 0 errors.
2. `pnpm typecheck` (`mypy` strict on `backend/src` and `backend/tests`) passes with 0 errors.
3. `pnpm test` (`pytest backend/tests`) passes with 0 failures.
4. `scripts/secret_scan.py` and `scripts/check_boundaries.py` return exit code 0.
5. `pnpm --dir web typecheck`, `pnpm --dir web lint`, `pnpm --dir web test`, and `pnpm --dir web build` all pass with 0 errors.
6. No live order execution, private key storage, or swap/broker SDK imports exist anywhere in the repository.

## Milestone-specific criteria

### Milestone 1 (Contracts and smallest safe refactor)

- [x] `web/lib/contract/` validates live backend responses from `GET /api/universes`, `GET /api/pools`, `GET /api/indicators`, `GET /api/risk-presets`, `GET /api/runs`, and `GET /api/runs/{id}` (including portfolio `declaration` and `symbols`) without requiring synthetic `fixture` or `_proposed` markers.
- [x] `POST /api/runs` accepts and persists `label` in SQLite `runs` table (with backward-compatible migration in `store.py`) and returns it in run summaries/details.
- [x] `GET /api/runs` joins `anchors` so anchored runs report `anchored: true` and their `anchor_signature`.
- [x] Migration test verifies upgrading a pre-migration SQLite DB preserves all existing runs, trades, equity points, and paper sessions.

### Milestone 2 (Unified indicator system)

- [x] All indicators in `strategy/registry/core.py` pass `strategy/registry/probe.py` (zero lookahead).
- [x] `docs/indicators.md` matches `python -m strategy_lab.strategy.registry docs` (`test_registry_docs.py` passes).
- [x] `web/lib/indicators/series.ts` matches Python golden outputs for all drawable indicators (`indicator-parity.test.ts` passes).
- [x] Incremental state machines: none added, so nothing to compare. `paper/fold.py` refolds the full stored series each tick and the registry keeps every spec `BATCH_ONLY` (DECISIONS 206). Re-open this line the day a streaming spec is registered.
- [x] `vwap` is registered, drawn by the chart and pinned on both sides: a hand-calculated window, a zero-volume window that publishes `None`, a flat series at the window price, and a short series that publishes nothing.

### Milestone 3 (Deterministic backtesting)

- [ ] Identical inputs produce identical `manifest_hash()` and `result_hash()`.
- [ ] `reproduce_run` detects altered candles, altered stored results, or altered derived split/sensitivity/risk-event tables.
- [ ] Incomplete/unsettled bars are rejected by ingestion and never evaluated as completed signals.

### Milestone 4 (Centralised risk manager)

- [ ] Every trade intent passes through `risk/sizing.py` and (for portfolios) `risk/portfolio.py`.
- [ ] Rejected entries never mutate cash, positions, or equity, and are recorded in `intents` and/or `risk_events`.
- [ ] Exits, stops, targets, and liquidations are never blocked by entry-gating halts.

### Milestone 5 (Instrument-aware execution & cost modelling)

- [ ] Spot AMM and Synthetic Cross-Margin capabilities are explicitly separated; spot never charges borrow or liquidates.
- [ ] Cost sensitivity scenarios (`baseline`, `elevated`, `adverse` / 1x, 2x) are deterministic and reproducible.

### Milestone 6 (Multi-account simulation & robustness)

- [ ] Walk-forward splits are strictly chronological and respect warm-up; `refit: "none"` is labelled stability, not OOS optimisation.
- [ ] Bootstrap is suppressed below 30 trades and requires an explicit seed.
- [ ] PBO is suppressed below 8 variants and 8 folds with an explicit reason.
- [ ] Multi-account comparisons isolate positions, balances, and risk locks per account.

### Milestone 7 (Decision logs, Runs and Reports)

- [ ] `Runs` and `Reports` display intents, risk events, splits, sensitivity, and provenance with explicit empty, loading, error, and unavailable states.
- [ ] Six-page navigation (`Lab`, `Runs`, `Strategies`, `Universe`, `Reports`, `Settings`) and the `Lab` chart + Strategy Ticket layout remain intact.

### Milestone 8 (AI-assisted research & tighten-only stop proposals)

- [ ] AI outputs validate strictly against Pydantic/Zod schemas and reject unknown indicators, parameters, or actions.
- [ ] AI failures degrade gracefully without breaking backtests or UI rendering.
- [ ] `validate_stop_tighten` rejects any loosening, non-finite, or stale stop proposal for both `long` and `short` positions.

### Milestone 9 (Cross-page integration & release verification)

- [ ] End-to-end flow verified: configure strategy -> run backtest -> inspect Runs/Reports -> verify replay -> check all 6 pages with Playwright QA.
