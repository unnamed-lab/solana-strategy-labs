# CoinGecko capability audit

Question: what does the current integration actually use, what can it access,
and what must never be inferred? Sources: client code, tests, DECISIONS
facts confirmed 3 Dec 2026, Docs MCP pages read 24 Dec 2026, and session-log
records of ledgered calls in December. No live call was made for this audit;
plan-gated behaviour is therefore marked as code assumption until sampled.

## Plan and quota context

- Project key class: Analyst plan, 500,000 calls to 31 Dec 2026 (project
  AGENTS §3). **Seven days remain at audit date.** After lapse the hosted
  demo must run from stored data. A Demo key (10,000 credits/month, weaker
  history and no WebSocket) is the documented fallback, not a silent equal.
- All calls pass one door: `ingest/client.py` (boundary check enforces it),
  with token bucket, ledger per attempt, budget guard, gzip raw store and
  cache coverage (`client.py:1`, DECISIONS entries 10 to 17). This part is
  reusable unchanged for every adapter below.
- Auth: Pro header `x-cg-pro-api-key` only, never in URL (DECISIONS entry 25).

## Endpoint families in use

| Family | Code | What it proves | What it does not prove |
|---|---|---|---|
| `GET /coins/markets` (top 100) | `client.py:387` | Identity, symbol, name, market-cap rank for the top page | That history exists, or rank beyond page 1 |
| `GET /coins/list?include_platform=false` | `client.py:428` | Canonical coin ids (identities only) | Tradability, pivotability, history |
| `GET /search` | `client.py:459` | Identity resolution by name/symbol | Any data availability (docstring states this) |
| `GET /coins/{id}/ohlc/range` | `client.py:511` | OHLC bars, hourly/daily, USD | Volume; sub-hourly bars in this product; immutability of the newest 2 days |
| `GET /onchain/networks/solana/pools/{address}/ohlcv/{timeframe}` | `client.py:616` | Pool OHLCV incl. volume | Non-Solana networks (product hard-codes `solana`) |
| Pool discovery: top/trending/new/search, DEX list, megafilter | `client.py:319`, `pools.py:63` | Pool identities and metadata | History for any discovered pool |
| Pool metadata `GET /onchain/networks/solana/pools/{address}` | `client.py:580` | Base/quote/dex identity; historical maxima, not live liquidity | Current reserves for execution modelling |

## Verified provider semantics (Docs MCP, 24 Dec 2026)

- **Coin OHLC range**: `interval` is `daily|hourly` (paid plans). Response
  timestamps are candle **close** times. Auto granularity without interval:
  30m (1 to 2 days), 4h (3 to 30 days), 4d (31+ days). Values may revise for
  up to 2 days. Last completed UTC day available after 00:35 UTC next day.
  Basic-plan history is restricted to 2 years; Analyst and above has full
  range. The client converts close ms to open seconds and rejects conflicts
  (`client.py:572`), which matches the documented semantics.
- **Coin markets**: up to 250 ids per request; defaults return top 100 by
  market cap. The client pages only page 1 by design (catalogue seed), which
  is a product choice, not an API limit.
- **Pool OHLCV**: timeframe `minute|hour|day` with `aggregate` (for example
  minute aggregate 15). Max 6 months per call; page back with
  `before_timestamp` = oldest minus 1. Rows are
  `[timestamp, o, h, l, c, v]`. Empty intervals are skipped by default;
  `include_empty_intervals=true` forward-fills the previous close, which the
  product deliberately never sends. Analyst history starts September 2021
  subject to pool tracking start.
- **WebSocket** (`wss://stream.coingecko.com/v1`, `OnchainOHLCV` channel):
  documented, subscription counted per unique stream, no Demo-plan access.
  The product configures the URL (`config.py:51`) but has no subscriber;
  the reference API publicly reports `"websocket": False`. Treat live
  display as unimplemented, not degraded.

## Application-imposed caps (not provider caps, do not confuse)

- Coin OHLC per call: hourly range at most 31 days, daily at most 180 days
  (`client.py:524`); responses over 745 rows rejected (`:549`).
- Dataset window: at most 366 days and 40,000 intervals (`datasets.py:28`).
- Pool fetch: 6-month single-range cap, page limit 1,000 (`client.py:56`).
- Futures: multi-chunk assembly exists for asset history (31-day hourly
  chunks per December records). A 12-month hourly coin backtest therefore
  costs at least 12 calls per asset before retries; budget plans must count
  chunks, not assets.

## Gaps and incorrect assumptions found

1. **Trailing-edge revision** (see `BACKTEST_AND_DATASET_CONTRACT.md` G1):
   one-year `cache_max_age` (`client.py:547`) freezes coin ranges that the
   provider may still revise for two days after each bar.
2. **Discovery implies nothing**: correct in code docstrings, wrong in
   product feel. Search hits enter the catalogue as `chart_only=True`
   blanket records; nothing distinguishes "searched", "chart has bars",
   "dataset complete at 1h", "backtest ran". M1 adds derived states.
3. **Solana-only pool routes**: the allowlist regex (`client.py:60`) and all
   pool paths hard-code network `solana`. GeckoTerminal network slugs are
   generic (`eth` example in docs), so this is a product constraint to lift
   in the adapter, with per-network tests, not a provider limit.
4. **Unused families worth a decision**: `/coins/{id}/market_chart/range`
   (reference price series with finer granularity by range, still no OHLC
   body and no volume) could power reference-price line charts for assets
   without OHLC range coverage. It must never be converted into fabricated
   candles. `GET /simple/price` could serve freshness spot checks. Neither
   is used today; both are optional M1-adjacent adapters behind the same
   ledger.
5. **Plan expiry cliff**: every live-verified statement above was recorded
   under the Analyst key. After 31 Dec, re-verification with any renewed
   arrangement is a new sampling exercise capped at three calls per new
   assumption (project rule), then fixture recording.

## Capability derivation rule (for M1)

An asset is:

- **Discoverable** when identity resolves (`/search`, `/coins/list`, top-100
  or pool discovery) and is stored with provider id and retrieval time.
- **Reference-chartable** when a provider price series exists for the shown
  window (coin OHLC, market chart, or pool OHLCV close series).
- **Candlestick-analysisable** when native OHLC bars pass validation for a
  stated interval and window.
- **Backtestable** when a complete-or-explicitly-gapped canonical dataset
  satisfies the strategy's required inputs (interval, volume need,
  direction eligibility) under a named cost model.
- **Paper-capable** when a closed-bar feed meets freshness and cadence
  rules for that instrument (see paper roadmap).
- **Live-eligible**: no asset today. Requires a venue adapter, none exists.

Each state derives from stored coverage and validated rows, never from a
catalogue row alone.
