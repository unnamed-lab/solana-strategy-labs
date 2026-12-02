# Progress

Updated 2 Dec 2026. A fresh session should be able to resume from this file alone.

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

## In progress

- Nothing red. Next up is M2: the rule DSL schema and the single-pool engine loop.

## Next actions

1. Add `strategy/schema.py`: the rule DSL as pydantic models (entry and exit condition trees, stops, sizing, timeframes), with zod-equivalent field-path errors and round-trip JSON tests.
2. Add `strategy/registry/` per build doc section 14: `IndicatorSpec`, registration checks, and the causality probe, wrapping the existing indicator functions rather than rewriting them.
3. Add the golden backtest fixture: a 20 bar synthetic series with a known buy and sell, PnL computed by hand including fees and slippage.
4. Add the single-pool engine loop: signal at bar close, fill at next bar open, costs, marked equity, metrics, plus the lookahead truncation test.
5. Add `ingest/universes.py` wiring: pool discovery and a frozen universe with `universe_hash` including dead pools, against fixtures until the key exists.
6. Make the client plan-aware: pick the host and the header name from the key type (Pro key to `pro-api` with `x-cg-pro-api-key`, Demo key to `api` with `x-cg-demo-api-key`), so a judge can seed from the README with a free key. Map 10002, 10010 and 10011 to a plain message that names the mismatch.

## Blocked

- No CoinGecko key yet. Everything is built against fixtures and the offline replay path, so nothing is blocked; live seeding needs the key in `.env`.

## Boundaries that must not be crossed

- Simulation only. No live order, no broker or exchange key, no swap SDK import.
- Never commit `.env`, cached CoinGecko data or a key.
- Never fabricate a result, a screenshot or a log line.
