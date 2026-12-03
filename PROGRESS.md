# Progress

Updated 3 Dec 2026. A fresh session should be able to resume from this file alone.

## Handoff, 3 Dec 2026

Written by the lane that produced the risk rulebook, stopped at commit `898241f`. Another lane was working in the same tree at the time, so read this before touching anything.

**State of the tree.** `engine/` and `strategy/schema.py` carry uncommitted edits from the engine lane (costs with separate entry and exit slippage, a semantic validator requiring a stop for `riskPct` and for an `rMultiple` target). `backend/src/strategy_lab/risk/`, `engine/loop.py` and `strategy/compile.py` are untracked and belong to that lane. Nothing in this handoff assumes they are correct.

**The gate is red**, from `risk/config.py` (RUF022 unsorted `__all__`, SIM102 nested `if`) and one format diff in `risk/sizing.py`. Nothing else. Run `pnpm check` and read the three findings, fix them, and the gate closes.

**Do not tune a limit to improve a historical result.** The order is fixed in `docs/risk-rulebook.md` section 14: equity and sizing, then stops and gaps, then heat and the six states, then halt behaviour in the paper loop, then stress and reporting. The acceptance tests in section 12 are the gate for M3, not a nice-to-have.

**Five things in a risk engine that are usually wrong, and where to check them:**

1. `unit_risk` must price the stop fill through the cost model, and must not add slippage twice when it is already inside the fill prices. Rulebook 4.1.
2. Sizing is two passes, not one, because costs depend on notional and notional depends on size. Record the residual. Rulebook 4.2.
3. Heat uses the **current** stop, so a trailing stop lowers heat. A position pending a dead-pool exit contributes zero. Rulebook 5.3.
4. Ladder bands are half-open. Exactly 5.000% is half risk, not full risk. Rulebook 5.6 and the test `test_ladder_boundary_at_five_percent_is_half_risk`.
5. Exits are never refused by the participation cap; only entries are. `engine/costs.py` now splits `entry_slippage_bps` from `exit_slippage_bps` for this reason. Do not re-merge them.

**Before starting work**, `git status` and `git log -5`. Two lanes wrote to this tree at once on 3 Dec and one lane's commit landed mid-session. If the tree is dirty with work you do not recognise, stop and ask rather than reverting it.

## Done

- Read every doc in `docs/` and reconciled the stack conflict: Python backend plus Next.js, per `docs/solana-strategy-lab-build-doc.md`. Recorded in `DECISIONS.md`.
- Monorepo skeleton: root `package.json` with cross-platform task runner (`scripts/run.mjs`), `.env.example`, `.gitignore`, `.editorconfig`.
- Python package `backend/src/strategy_lab` with `config.py` (masked key), `store.py` (SQLite schema for pools, candles, fetch log, ledger, universes, runs, trades, equity, risk events), `cli.py`, `api/app.py` (health only).
- Data layer, M1 in progress: token-bucket limiter with jittered backoff and Retry-After, SQLite candle cache, interval coverage arithmetic, flagging validation (gaps, OHLC consistency, range and reversal spikes, zero volume), ledger with budget guard, CoinGecko client with paging, single-flight dedupe, raw response store, offline replay and call accounting.
- `strategy/indicators.py`: sma, ema, rsi (Wilder), true range, atr (Wilder), macd, bollinger (population deviation), stochastic, donchian, volume sma, returns. Every series returns `float | None` with `None` during warm-up and no zero padding.
- Guard rails: `scripts/secret_scan.py` and `scripts/check_boundaries.py` (one door to CoinGecko, no trading SDKs), both wired into `pnpm check`.
- Tests: interval maths, validation flags, cache idempotency and coverage, ledger and budget levels, limiter pacing and backoff, client paging, dedupe, retries, budget refusal, offline replay, key never in the URL, settings masking, and hand-computed indicator values.
- `pnpm check` is green: ruff check, ruff format check, mypy strict over `backend/src` and `backend/tests`, 112 tests, secret scan, boundary check.
- Build doc gained section 14 (indicator registry, streaming modes, causality probe, TA-Lib bridge gate), with the corresponding decisions recorded in `DECISIONS.md` entries 21 to 24.
- The five open CoinGecko questions are answered in `DECISIONS.md` entries 25 to 29, with six follow-on facts in entries 30 to 35. The auth header, the 1,000 limit, the empty-interval flag and the plan limits all match what the code already assumes. Two gaps surfaced: the client only speaks the Pro API (a judge with a free Demo key gets error 10002 or 10011), and the Demo plan has no WebSocket, so the live view needs a paid key while the engine does not.

- `docs/strategy-catalogue.md`: the full strategy, pattern and indicator catalogue (twenty families, candlestick and chart patterns, indicator catalogue, risk methods, evaluation tests), annotated with a scope tag and a reason code per entry for this product, plus a priority-ordered indicator backlog and the checklist for adding a strategy. `AGENTS.md` section 2.1 now points at it.

- `docs/risk-rulebook.md`: the risk engine implementation contract. A multi-asset, leverage-capable risk specification filtered down to this lab: nine of its fifteen acceptance tests kept as written, three adapted, three replaced by structural tests, and the rest rejected with a reason code so a judge gets an answer instead of a gap. Decided in `DECISIONS.md` entries 36 to 46. The additions over build doc 5.4 are portfolio heat, a weekly loss window, the drawdown ladder, six risk states, risk-budget breach metrics, and the rule that exits are never refused by the participation cap. Catalogue reason codes gained R8 and R9 for the two new `out` reasons.

- `docs/research-framework.md`: the implementation contract for everything around the risk engine. A supplied ten-module, multi-asset research framework filtered to this product: point-in-time pool gating, a three-state fill ledger, partial fills as a participation haircut, the portfolio allocator and its policies, rolling walk-forward with optional refit, the parameter sweep and evaluation count, the PBO reporting gate, a seeded block bootstrap, regime segmentation, per-pool attribution, the run manifest with `reproduce`, and replay parity for paper sessions. Twenty acceptance tests and a twelve-step build order. `AGENTS.md` section 2.1 now points at it. Decided in `DECISIONS.md` entries 47 to 55, including reason code R10 for the missing calendar model.

## In progress

- M2 engine loop. `engine/{types,costs,metrics,resample}.py` are landed with tests (commit `67c4c15`). Still to write: `engine/loop.py`, the signal-at-close and fill-at-next-open step, and the lookahead truncation test.
- The working tree carries uncommitted edits to `engine/costs.py` (separate entry and exit slippage, the exit-refusal fix) and `strategy/schema.py` (riskPct and rMultiple both require a stop loss). Both match the rulebook and are green.

## Next actions

1. Add `strategy/schema.py` cross-field rules beyond the stop requirement: reject a strategy whose entry has no stop, no target and no `maxHoldBars` when the run profile sets `require_defined_risk`.
2. Wire `strategy/registry/` per build doc section 14: `IndicatorSpec`, registration checks and the causality probe, wrapping the existing indicator functions rather than rewriting them.
3. Add the golden backtest fixture: a 20 bar synthetic series with a known buy and sell, PnL computed by hand including fees and slippage.
4. Add `engine/loop.py`: one `step()` fold over merged bars, signal at bar close, fill at next open, the documented intra-bar event order from rulebook 6.5, marked equity, and the lookahead truncation test.
5. Add `risk/` as M3 in the order rulebook section 14 sets: equity and sizing first, then stops and gaps, then heat and the six states. Every acceptance test in rulebook section 12 exists before a limit is tuned.
6. Add `ingest/universes.py` wiring: pool discovery and a frozen universe with `universe_hash` including dead pools, against fixtures until the key exists.
7. Make the client plan-aware: pick the host and the header name from the key type (Pro key to `pro-api` with `x-cg-pro-api-key`, Demo key to `api` with `x-cg-demo-api-key`), so a judge can seed from the README with a free key. Map 10002, 10010 and 10011 to a plain message that names the mismatch.
8. The research framework build order is `docs/research-framework.md` section 14. It starts at step 1, the run manifest and `reproduce`, which needs `engine/loop.py` landed first, so it follows the M2 and M3 lanes rather than competing with them. Steps 1 to 5 are the credibility floor: manifest, fill ledger, entry clamp, allocator, universe gating.

## Blocked

- No CoinGecko key yet. Everything is built against fixtures and the offline replay path, so nothing is blocked; live seeding needs the key in `.env`.
- `pnpm check` was red when the risk rulebook landed, by explicit instruction, because a second session was writing `backend/src/strategy_lab/risk/` at the same time and its two files failed lint and format. Nothing in the rulebook commit causes it. Fix the three findings in `risk/config.py` and `risk/sizing.py` and the gate goes green.
- Two sessions were editing this tree at once on 3 Dec. Before a lane starts, check `git status` and `git log` for work that is not yours. The M2 slice landed as `67c4c15` mid-session, and `engine/costs.py` and `strategy/schema.py` carry uncommitted edits from that other lane.

## Boundaries that must not be crossed

- Simulation only. No live order, no broker or exchange key, no swap SDK import.
- Never commit `.env`, cached CoinGecko data or a key.
- Never fabricate a result, a screenshot or a log line.
