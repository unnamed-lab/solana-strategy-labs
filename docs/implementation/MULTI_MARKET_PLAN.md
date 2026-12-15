# Multi-market expansion: audit and smallest implementation plan

Date: 2026-12-15. Status: audit complete, implementation in progress.
Evidence is source lines in the working tree unless a local cache count is named.
Local cache counts are from `data/strategy-lab.sqlite` read-only on 2026-12-15.

## 1. Current architecture (verified)

- Python FastAPI backend (`backend/src/strategy_lab/{api,ingest,engine,strategy,risk,paper,markets}`),
  Next.js web app (`web/`), SQLite locally, direct SQL. One CoinGecko door:
  `ingest/client.py` is the only HTTP importer, enforced by a boundary check.
- Engine 0.9.0: `engine/runner.single_pool_run` / `portfolio_run`, fills at next open,
  prior-bar volume participation, 1x/2x cost sensitivity, 60/20/20 splits, frozen
  dataset snapshots, `reproduce_run` hash gate. SPOT long-only and synthetic MARGIN.
- Solana pools are fully wired end to end: cache search (`api/research.py`), one-call
  live discovery (`api/history.py:51`), mint-bound history load (`api/history.py:160`),
  dataset validation (`ingest/datasets.py:67`, source_type `pool_ohlcv`, network `solana`),
  Lab wizard stages 0-3 (`web/components/lab/research-lab.tsx`), runs, reports, replay,
  SIWS wallet, SPL Memo anchor, verify page. Wallet is optional for Lab/backtests.

## 2. CoinGecko asset (coin-level) infrastructure that already exists

Verified against CoinGecko docs on 2026-12-15 (docs MCP).

| Capability | Where | Status |
|---|---|---|
| `GET /coins/markets` top-100 by market cap | `ingest/client.py:387 fetch_top_crypto` | Implemented, tested (`test_coin_market_data.py:14`) |
| `GET /coins/{id}/ohlc/range` hourly (31d/call) and daily (180d/call), close timestamps converted to open seconds, no volume | `ingest/client.py:459 fetch_coin_ohlc`; Analyst plan and above per docs | Implemented, tested (`test_coin_market_data.py:44`) |
| `GET /coins/list` identities | `ingest/client.py:428 fetch_coin_list` | Implemented, no caller |
| Coin catalogue + candles tables | `markets/store.py` (`market_assets`, `market_candles`) | Implemented; crypto rank 1-100 required (`markets/models.py:62`) |
| Operator catalogue/candle import CLI | `markets/__main__.py` | Implemented; dry-run by default |
| Cache-only markets API | `api/markets.py` (`/api/markets/assets`, `/candles`, `/status`), all responses `chartOnly: true` | Implemented |
| Markets browser UI | `web/components/markets/*`, `web/lib/markets/contracts.ts` | Implemented but not routed: no nav item, no `app/markets` page, no Lab handoff |
| Live asset search (`GET /search`) | docs confirm `/search?query=` resolves name/symbol to coin id | Missing |

Local cache on 2026-12-15: `market_assets` = 100 crypto (bitcoin rank 1, ethereum rank 2);
`market_candles` = bitcoin 1d, 180 bars only. No ETH candles, no 1h candles.
Pools cache: 1,478 pools, 38,094 candles. API ledger: 252 attempts.

## 3. What blocks asset backtests today

1. Cost model: `volumeParticipation` (default) and `cpmmLiquidity` both need prior-bar
   volume or a liquidity snapshot (`engine/costs.py:114 _depth`). Coin OHLC has no volume
   (`markets/store.py:169` refuses crypto bars with volume). With volume 0 every entry and
   exit is refused, which would look like a zero-trade result. A fixed-bps
   reference-price model is required; it must not invent volume or participation.
2. Runs resolve only the pool-keyed `candles` table (`api/build.py:210 resolve_pools`)
   and dataset validation is pool-only (`api/runs.py:173`, `ingest/datasets.py` literals).
3. Dataset preview route is pool-only (`api/reference.py:408`).
4. Web contracts pin `source_type: "pool_ohlcv"` and `network: "solana"`
   (`web/lib/contract/dataset.ts:12`); Lab state, coverage, identity and review copy all
   assume a Solana pool.
5. `MarketAsset` requires market-cap rank 1-100 for every crypto asset, so a
   search-discovered coin outside the top 100 cannot be stored.

## 4. Smallest coherent change (chosen approach)

One engine, one run store, one Lab wizard. An asset-reference instrument is identified
as `coin:<coin_id>` in the existing `pool_id` slots. No new engine, no new tables:
asset candles stay in `market_candles`, converted to engine `Candle` rows with internal
`v=0.0` while every user-facing description states volume is unavailable.

Rejected alternatives:

- Copying asset candles into the pool `candles` table: pollutes the 1,478-pool universe,
  needs fake pool provenance, breaks the verified-only pool picker semantics.
- Building OHLC from `market_chart` price points: fabricates high/low. Rejected by spec.
- Routing only the chart browser: charts without backtests do not deliver the workflow.

## 5. Implementation stages and acceptance mapping

1. Engine: add `SlippageModel.REFERENCE_PRICE` (`referencePrice`): fixed base slippage
   bps per side, no volume, participation, liquidity snapshot or impact curve. Existing
   models unchanged. Refuse a liquidity snapshot with this model.
   Acceptance C: fees visible; zero-trade vs refused distinguished by dataset validation.
2. Asset dataset: `describe_asset_dataset` in `ingest/datasets.py` (same description
   shape plus `source_type: "coin_ohlc"`, `volume_unit: "unavailable"`,
   endpoint `/coins/{id}/ohlc/range`); `MarketStore.candles_range` and per-asset
   coverage (`history` in `/api/markets/assets` for crypto, 1h/1d counts and bounds).
   `MarketAsset` allows rank `None` for search-discovered crypto; top-100 import stays strict.
   Acceptance A: discovery vs data availability separated.
3. Live asset search: `CoinGeckoClient.fetch_coin_search` (`GET /search`, canonical
   allowlist, raw cache, ledger) + `POST /api/markets/search` mirroring pool discovery
   guards (CSRF, hourly limit, timeout, explicit errors, no calls when restricted/offline).
   Acceptance A: dynamic discovery beyond the top 100, BTC/ETH regression cases.
4. Asset history load: `POST /api/research/asset-history` mirroring pool history:
   cache-first, fetch only missing provider chunks (1h 31d, 1d 180d per call), CSRF,
   budget and single-flight guards, saves through `MarketStore.save_candles`.
   Acceptance A/B: real coverage, no silent timeframe substitution (only 1h/1d offered).
5. Runs: `resolve_pools` resolves all-`coin:` selections from `market_candles`; mixed
   pool+coin selections refused. Asset runs require `referencePrice` costs and SPOT
   long-only risk; mismatches are named 422 refusals, never substitutions. Dataset
   validation branch uses the asset descriptor with the same fingerprint, span, gap and
   warm-up gates. Frozen snapshots make `reproduce` work unchanged.
   Acceptance B/C: pool path unchanged; asset path reaches the shared engine.
6. Dataset preview: `/api/pools/{pool_id}/dataset` branches on `coin:` prefix.
7. Web: Lab stage 0 gains a Solana pool / Asset reference choice. Asset mode uses the
   cached catalogue search, the live search button, 1h/1d pills only, an asset history
   form posting to stage 4, and the existing wizard stages with asset identity and
   reference-price cost copy at review. `researchRequest` sends `referencePrice` costs
   for asset selections. Markets browser gets a routed page linked from the Lab asset
   picker with a handoff back into Lab (`?asset=`). Dataset zod unions accept
   `coin_ohlc`. Fix the anchor verify link to carry `?cluster=`.
   Acceptance A/B/C user journey; wallet stays optional.
8. Verify: backend unit/API tests (offline fixtures labelled synthetic), web unit tests,
   `pnpm check`, live operator imports for ETH 1d and BTC 1h (one call each, ledgered by
   the client), then a real-browser Playwright pass: BTC asset run and one Solana pool
   run, console/network clean, screenshots for the README.
9. Docs: this plan, `DECISIONS.md` entries, `TASK_LEDGER.md` rows, README multi-market
   sections with real endpoint claims and limitations, screenshots.

## 6. Regression risks

- `resolve_pools` is shared with paper sessions (`api/paper.py:81`): the `coin:` branch
  must not change pool resolution order, dedupe or errors.
- Engine cost changes touch every fill path: existing cost tests and golden hashes must
  pass unchanged for the two existing models.
- Dataset schema relaxation must keep pool descriptions byte-identical for pool runs.
- `chart_only` semantics: markets API responses stay chart-only for the browser; Lab
  backtests consume run-store datasets, not chart responses. Copy must keep that split clear.

## 7. Deferred, with blockers (2026-12-15 follow-up)

Covered since the first version: long-only synthetic margin on asset reference
closes (shorts refused), asset-only portfolios through the shared portfolio
engine, and reproduce plus historical-replay input reads for coin runs without
a frozen dataset (market-cache fallback keyed by manifest candle hashes).

Still blocked, deliberately not faked:

- Mixed pool+asset portfolios: one run carries one cost model. Pool pricing
  needs prior-bar volume or a liquidity snapshot; reference pricing forbids
  both. Per-instrument cost dispatch would touch sizing, fills, sensitivity
  and replay; refused with a named 422 until that exists.
- Asset shorts: an aggregated reference series has no borrowable base or
  venue to sell into. Refused by name.
- Asset paper sessions: forward paper syncs closed pool bars from the pool
  cache. Asset paper needs a maintained coin-bar feed and worker admission
  (PAPER-003 gates); no such feed is claimed.
- Stock/forex backtests: those catalogues are chart-only by model design.
  Stocks need exchange-calendar and adjustment semantics that do not exist
  (reason code R10); neither is a CoinGecko-core dataset.
- 15m/4h asset data: the provider offers native hourly/daily coin OHLC only
  on this endpoint. 4h operands resample from a 1h base in the engine; finer
  bases are refused, never substituted.

## 8. Hackathon feature statement

New in the eligible period: unified multi-market research with Solana on-chain pool
validation and risk-aware backtesting. A user discovers a CoinGecko asset (cached
top-100 catalogue or live `/search`), inspects its real 1h/1d OHLC coverage, loads and
validates an exact window, runs a saved or starter strategy through the shared engine
under explicit reference-price costs, and reads a report that names the instrument,
source, range and limitations. The existing Solana pool workflow (discovery, mint-bound
history, pool costs, dead-pool universe) is preserved unchanged alongside it.
