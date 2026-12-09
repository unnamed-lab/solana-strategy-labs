# Cache-only multi-asset markets

Approved scope: searchable market-cap top-100 crypto, global stock catalogue and
forex pairs, for search and charts only. No instrument in this catalogue enters
the Solana pool backtester. No public route calls a provider. No production seed
is synthetic. Implementation lane owns `markets/`, `api/markets.py`,
`ingest/twelvedata.py` and `test_markets*.py` only.

## Work list

- [x] Contracts, validated metadata and separate market storage.
- [x] Operator-only bounded ingestion and CLI, with a request ledger.
- [x] Final offline checks and integration handoff. Main owns live imports and UI QA.

## Integration contract (published before implementation)

Main session registers `strategy_lab.api.markets.router`, adds
`Settings.twelvedata_api_key: SecretStr | None = None`, documents the environment
variable and permits `ingest/twelvedata.py` in the HTTP boundary checker. It must
not initialise the market tables on application startup or any read route.

Main session adds **one method** on the existing `CoinGeckoClient`:
`async fetch_top_crypto() -> list[dict[str, object]]`. It uses that client's
existing raw cache, request ledger, budget guard and limiter for `/coins/markets`,
`vs_currency=usd`, `order=market_cap_desc`, `per_page=100`, `page=1`,
`sparkline=false`. Each validated row includes `id`, `symbol`, `name`,
`market_cap_rank` (integer 1..100). No other module opens a CoinGecko connection.
Prices are not needed. This is an operator call, never called by a public read.

Main also provides `CoinGeckoClient.fetch_coin_ohlc(coin_id, timeframe, *, start,
end) -> list[list[float]]`, where timestamps are UTC opening seconds (converted
from upstream closing milliseconds). Explicit `1h` accepts at most 31 days;
explicit `1d` at most 180 days. Both require epoch-aligned bounds and return only
closed bars. Rows contain `[open_ts, open, high, low, close]`, no volume. The
operator CLI uses these methods only and caps CoinGecko retry attempts at three.

The final API supports both the compact wire contract requested during parallel
work and additive aliases from the initially published contract. Aliases always
have identical values; clients may consume either naming convention. This is not
a second data source or a fallback.

### `GET /api/markets/assets`

Query: `kind` optional `crypto|stock|forex`; `q` optional literal substring,
maximum 100 characters; `exchange` optional literal exact match, maximum 100;
`limit` 1..100 (default 50); `offset` 0..10000 (default 0). SQL metacharacters
are literal, not wildcards or executable SQL. No DEX filter is claimed for these
non-pool instruments; the existing pool endpoint retains DEX filtering.

Response:

```ts
type MarketAsset = {
  id: string;               // same value as asset_id
  asset_id: string;          // opaque stable identity, use unchanged
  provider_asset_id: string; // provider identity, never the displayed symbol alone
  symbol: string;
  name: string;
  kind: "crypto" | "stock" | "forex";
  exchange: string | null;
  mic_code: string | null;
  country: string | null;
  currency: string | null;
  rank: number | null;       // CoinGecko crypto market-cap rank ONLY
  source: "coingecko" | "twelvedata";
  provider: "coingecko" | "twelvedata"; // same as source
  updated_at: number;        // same as retrieved_at
  retrieved_at: number;      // UNIX seconds UTC; not a claim of price freshness
  chartOnly: true;
  chart_only: true;
};
type AssetPage = {
  assets: MarketAsset[];
  total: number;            // total matching local rows
  limit: number;
  offset: number;
  has_more: boolean;
  cache_only: true;
  chartOnly: true;
  message: string | null;    // explicit missing catalogue/operator instructions
  notice: string | null;     // same as message
};
```

A missing database or uninitialised market tables returns HTTP 200 with an empty
page and operator instructions, without creating a file. A valid populated cache
with no search matches also returns empty but does not imply provider failure.
Stock ordering is alphabetical, **not top-100**. IDs distinguish the same symbol
on different exchanges and countries.

### `GET /api/markets/candles`

Query: `asset_id` required (maximum 256 characters); `timeframe` default `15m`,
one of `1m|5m|15m|30m|1h|4h|1d`; `before` optional positive UNIX seconds UTC,
exclusive; `limit` 1..1000 (default 500).

```ts
type MarketCandlePage = {
  asset: MarketAsset | null;
  asset_id: string;
  timeframe: string;
  candles: { ts: number; o: number; h: number; l: number; c: number;
             v: number | null; open: number; high: number; low: number;
             close: number; volume: number | null }[]; // ascending, identical aliases
  has_more: boolean;          // more LOCAL rows before this page, not provider history
  next_before: number | null; // oldest returned ts if has_more; exclusive cursor
  cache_only: true;
  chartOnly: true;
  timezone: "UTC";
  source: "coingecko" | "twelvedata" | null;
  provider: "coingecko" | "twelvedata" | null; // same as source
  currency: string | null;
  retrieved_at: number | null;
  volume_unit: "shares" | "base" | "unknown" | "unavailable";
  delay: "unknown";          // never describe this cache as real-time
  adjustment: "none" | "unknown";
  message: string | null;
  notice: string | null; // same as message
};
```

Unknown assets or absent history return an explicit empty document. A cached
catalogue does not imply a chart has been imported. Forex volume stays null when
not supplied, never zero. Present volume has source units, never assumed USD.
Only validated, completed bars are stored; no gap filling or synthetic
aggregation. Daily intervals are supported for CoinGecko crypto only. Twelve Data
ignores UTC for daily output, so daily stock/forex charts remain explicitly
unavailable pending exchange-calendar semantics. Crypto uses only explicit native
`1h` or `1d` CoinGecko intervals and null candle volume labelled `unavailable`.
No automatic interval is relabelled as one-minute history and no coin borrows a
Solana pool's candles. Other crypto intervals return an empty page explaining
which intervals are supported. Latest normal Lab chart: Bitcoin, rank #1 crypto,
using the explicitly imported daily cache. UI initial selection is owned by main.

### `GET /api/markets/status`

```ts
type MarketStatus = {
  cache_only: true;
  chart_only: true;
  connectivity: "not_checked";
  cache_available: boolean; // database readable AND market tables present
  providers: {
    kind: "crypto" | "stock" | "forex";
    provider: "coingecko" | "twelvedata";
    configured: boolean;   // local presence only, never a paid verification
    cached_assets: number;
    updated_at: number | null;
    ranking: "market_cap_top_100" | "unranked_catalogue";
    timeframes: string[];
  }[];
  delay: "unknown";
  notice: string;
};
```

All three routes use bounded reads of a read-only SQLite URI. They do not call
`strategy_lab.store.connect` in writable mode and do not import ingestion clients.
Corrupt or otherwise unreadable existing storage fails safely, not with paths or
SQL in the response. Public response bodies never include secrets or raw provider
errors.

## Operator commands

```text
python -m strategy_lab.markets catalogue --provider crypto
python -m strategy_lab.markets catalogue --provider stocks --page 1
python -m strategy_lab.markets catalogue --provider forex --page 1
python -m strategy_lab.markets catalogue --provider stocks --page 2 --yes
python -m strategy_lab.markets candles --asset <asset_id> --tf 15m --limit 500
python -m strategy_lab.markets candles --asset <asset_id> --tf 15m --limit 500 --yes
python -m strategy_lab.markets candles --asset coingecko:crypto:bitcoin --tf 1d --limit 180 --yes
python -m strategy_lab.markets candles --asset coingecko:crypto:bitcoin --tf 1h --start <utc_seconds> --end <utc_seconds> --yes
```

Dry run is the default, with no writes or network. `--yes` permits one logical
catalogue page or one historical page (1..5000 bars), with at most three counted
attempts. Stock and forex pages contain at most 1000 records, with no country
filter, so imports are globally scoped but a single page is **not a complete
global catalogue**. Operators explicitly import further pages. Crypto replaces
only the current top-100 membership; stock/forex pages upsert without erasing
previous pages. Missing credentials refuse before a request or database creation.
This backend lane made no provider market-data request. Main owns any explicit
operator validation against configured keys and records that separately.

The new SQLite tables are `market_assets`, `market_candles` and
`market_request_ledger`. All are created only by explicit `--yes` CLI ingestion.
The Twelve Data ledger counts every HTTP attempt, including transport errors and
retries. Only fixed endpoints on the fixed HTTPS host are accepted. Redirects
are refused, external proxy environment settings are ignored, requests time out,
responses are capped at 8 MiB and Retry-After supports seconds and HTTP dates.
Delays above 60 seconds refuse rather than retrying earlier than requested.
Successful provider JSON is retained as a gzip envelope with the original
retrieval timestamp under `.cache/markets/twelvedata/`. Replaying the same
historical request reads that envelope without spending quota or claiming a new
retrieval time. The key is header-only, absent from request hashes and redacted
if a provider echoes it. Provider error bodies and transport exception details
are never shown, logged or persisted. No new dependency was added.

## Official documentation reviewed

- https://twelvedata.com/docs/market-data/time-series
- https://twelvedata.com/docs/asset-catalogs/stocks-list
- https://twelvedata.com/docs/asset-catalogs/forex-pairs-list
- https://twelvedata.com/docs/introduction

The documented authentication header is `Authorization: apikey <key>`; no key is
put in a URL. Fixed HTTPS host `api.twelvedata.com`, redirects disabled. Stocks
and forex catalogues cost one credit per request and time series one per symbol;
plan permissions, redistribution and exchange entitlements remain the operator's
responsibility. No real-time or universal plan-access claim is made. Intraday
requests explicitly use `timezone=UTC`, `prepost=false`, `adjust=none`, bounded
`outputsize`, one symbol, and no batches.

## Verification in this backend lane

- Ruff check and format check: clean across all nine new Python files.
- Strict mypy: clean across all nine new Python files.
- Focused `test_markets*.py`: **50 passed**, entirely offline. Includes the actual
  CLI integration with mocked existing CoinGecko methods, daily range clamping,
  missing-key no-write refusal, catalogue identity collisions, literal search,
  exclusive cache pagination, invalid OHLC, null forex/crypto volume, read-only
  missing/corrupt-cache APIs, redirect refusal, retry caps, HTTP-date Retry-After,
  sanitised provider/transport errors and original raw retrieval provenance.
- Combined markets and provider-integrity/status regression run before the two
  final CLI tests were added: **70 passed**.
- `scripts/check_boundaries.py`: clean. `scripts/secret_scan.py`: clean.
- One existing Starlette/httpx deprecation warning; no new dependency added.
- Full `pnpm check`, independent review, live provider validation and browser QA
  remain main-session integration gates. This lane made no live provider calls,
  staged no files and made no commit, as requested for the shared worktree.
