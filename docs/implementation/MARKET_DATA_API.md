# Cache-only market data API

8 December 2026. Backend scope only. No live provider request was made during
this implementation. All new tests use labelled synthetic temporary databases.
Nothing here places an order or changes the simulation engine.

## Audit findings and boundaries

- `ingest/client.py` remains the only CoinGecko HTTP door. Existing requests
  specify `currency=usd`, use the default base-token side, keep raw responses,
  ledger attempts and cache only settled bars. No new provider or dependency.
- The cache primary key is `(pool_id, tf, ts)`. The former chart route read the
  entire matching series before slicing it. Native chart reads now use that
  index with descending order and SQL `LIMIT limit + 1`, then reverse the page.
- The shared resampler retains partial aggregates internally; its completed-bar
  accessor refuses them. Chart reads likewise require every aligned source bar
  before publishing a target bucket. Supported execution frames still use the
  existing resampler for aggregate values.
- No shared configuration, timeframe enum, engine, replay or frontend changes.
  `30m` is **chart only**, not a strategy base timeframe.
- The cache does not store per-row provider, currency or synthetic/live markers.
  CoinGecko/USD/base provenance describes the existing ingestion contract, not
  independent verification of arbitrary database contents. Synthetic test data
  must never be passed off as real market evidence.

## Provider configuration and capabilities

`GET /api/providers/status`

This is an offline configuration/capability read, not a provider health check:

- `provider: "coingecko"`, `configured` from non-blank key presence, and
  `configured_plan: "pro" | "demo"` from existing settings.
- `connectivity: "not_checked"`, `connectivity_verified: false` unconditionally.
  Key presence, cached rows and database availability do not prove remote
  reachability, authentication, freshness or subscription entitlement.
- `cache: {available, has_candles, status}`. `has_candles` indicates stored rows,
  not fresh rows. Missing/unreadable storage is unavailable, without creating
  it or disclosing its path.
- `capabilities`: Solana, USD, base-token candles, cache-only public reads,
  closed bars with a 15-second grace, native and chart frames, response/source
  budgets, no implemented WebSocket view, and operator-only discovery needing
  Analyst or above for the megafilter.

The `pro` setting identifies an API host/key category, **not** a verified
Analyst subscription. No key, custom URL, internal host, database path,
account quota or subscription expiry is returned.

## Pool catalogue

`GET /api/pools`

Existing `{provenance, pools}` envelope and pool row fields are preserved.

| Query | Behaviour |
| --- | --- |
| `timeframe` | Existing native frame set, default `15m`. Activity uses native cached bars at that frame. |
| `q` | Case-insensitive literal substring across address, id, name, token addresses and symbols; maximum 200 characters. Explicit `solana_` ids match the normalised pool id/address exactly. `%` and `_` are not wildcards. |
| `dex` | Case-insensitive exact DEX id, maximum 100 characters. |
| `status` | `alive`, `dead`, `unknown`, using the existing seven-day last-bar heuristic. |
| `limit` | 1 to 500, default 500. |
| `offset` | 0 to 100,000, default 0. |
| `include_metadata` | Default false. When true add `total`, `limit`, `offset`, `has_more`. |

Filters apply before pagination, in stable ascending `pool_id` order. Search is
only over the cached Solana catalogue, not global discovery. No liquidity or
volume filter goes upstream. Existing `reserve_usd_seen` and
`volume_h24_usd_seen` remain running maxima, not live quotes. `dead` is a
heuristic, not proof the pool no longer exists. Forming/future cached rows do
not make a pool appear active.

`GET /api/pools/{pool_id}?timeframe=15m`

The **same envelope**, with one pool in `pools`, reuses the existing schema.
Accepts bare addresses and `solana_` ids. Unknown catalogue entries return 404
`not_found` in the existing error envelope.

## Backwards candle pagination

`GET /api/pools/{pool_id}/candles`

The existing `{provenance, pool_id, timeframe, candles}` envelope remains the
default. Candles retain `{ts,o,h,l,c,v,flags}`, sorted oldest first.

- `timeframe`: `1m`, `5m`, `15m`, `1h`, `4h`, `12h`, `1d`, plus chart-only `30m`.
  Default `15m`.
- `start` inclusive and `end` exclusive select **bar opening timestamps**, not
  an as-of decision time. Epoch seconds must be non-negative and within year
  9999. Explicit `start >= end` returns 422 `validation_error`.
- `limit`: 1 to 5,000, default 5,000. Returns the newest qualifying bars.
- A bar is readable only after `ts + timeframe_seconds + 15 <= now`, even if a
  forming/future row was manually put in the cache.
- `include_metadata=true` adds `provider: "coingecko"`, `currency: "usd"`,
  `source_timeframe`, `derived`, `has_more`, `oldest_ts`, `next_end`.
- To page backwards keep `start` and pass `end=next_end`, equal to the oldest
  returned timestamp, **not oldest minus one**: this local API is exclusive,
  unlike upstream `before_timestamp`. `next_end` is null without another page.
- `has_more` uses one extra real output bar in the selected source and bounds.
  It does not claim the provider has no older history or that cache coverage is
  exhaustive.

### Complete aggregation

Prefer native target bars when present inside the requested settled window.
Otherwise use the finest cached source that divides the target exactly.
`30m` specifically requires cached `15m` and combines complete aligned pairs.
Data is never upsampled, interpolated, forward-filled or invented.

A derived bucket starts at an epoch multiple of its target duration and must
contain every expected source timestamp. Incomplete leading, trailing and
interior buckets are omitted, leaving gaps visible. Open is the first source
open, high/low the extrema, close the final source close, volume the sum and
flags the bitwise union. The full target interval must be settled. Bounds
select target opens; the whole selected bucket is read even if `end` falls
inside its interval.

One page uses one source. Native and derived series are not spliced to hide
holes. An incomplete finer source is not silently replaced by a coarser one.
Source selection is scoped to request bounds, so inspect metadata on each
page. Provenance always names native versus derived and its source, even
without metadata. No derived row is written back to the cache.

### Resource and error limits

Native reads materialise at most `limit + 1` rows. Derived reads stream at most
100,000 source rows plus one overflow lookahead row, retain one bucket plus
at most `limit + 1` output bars,
and stop as soon as the extra complete output proves another page exists.
Exceeding that budget returns 422 `history_scan_limit`: reduce `limit`, narrow
the range or have an operator seed the native timeframe. It never claims a
false end of history. Fine-to-daily conversion may need smaller page sizes
than native daily reads.

No qualifying complete data returns 404 `no_data`, including an exhausted page,
an unavailable finer frame or an entirely gapped derived window. Broken or
missing storage returns 503 `market_data_unavailable`, without paths or
exception details. Pool/history reads open SQLite read-only and bind one
request to one snapshot. They do not create schemas, ingest data, fetch
history, invoke workers, change coverage or spend API quota.

## Frontend and run integration

Existing frontend pool/candle schemas are strict. **Do not request metadata
until optional fields are added there.** Defaults remain compatible. Pool
details reuse the pool envelope. Provider status needs its own schema/proxy.
No frontend files were changed in this backend slice.

Derived chart reads do not change run/replay inputs or native-cache
requirements. Rendering `30m` is not a claim the backtester accepts
`baseTimeframe: "30m"`.

## Official documentation evidence

Pages read on 8 December 2026, without market API calls:

- [Endpoint overview](https://docs.coingecko.com/reference/endpoint-overview.md):
  pool OHLCV/search, Analyst+ megafilter, paid WebSocket availability.
- [Pool OHLCV](https://docs.coingecko.com/reference/pool-ohlcv-contract-address.md):
  USD/default base side, minute aggregates 1/5/15 (no native 30m), hour
  aggregates 1/4/12, daily aggregate 1, maximum 1,000 upstream rows, six-month
  request ranges, inclusive `before_timestamp`, skipped empty intervals by
  default. Pro seconds exist upstream but are not supported by this product.

These pages document capabilities, not that a key worked or that the cache
contains any particular amount of real data.

## Verification of this slice

- `test_market_history.py` and `test_provider_status.py`: 63 offline tests pass.
  They cover native and derived paging, the primary-key query plan, complete
  aggregation through daily bars, gaps, flags, source preference, native-only
  execution frames, closed/grace boundaries, invalid bounds, source budgets,
  catalogue search/filter/paging/detail, unavailable storage and safe status.
  Public-route fixtures forbid constructing a CoinGecko client.
- Existing `test_api.py`: all 33 regression tests pass against synthetic data.
- Ruff lint and formatting checks pass on the four owned Python files.
- Strict mypy passes on the same four files.
- Test invocations disable the settings env file before importing the API.
  Existing API lifecycle tests point their boot database into the approved
  temporary directory rather than the developer's cache.
- The installed Starlette test client emits its existing httpx deprecation
  warning. No dependency change was made to silence it.

The extra whole-backend run, started before the missing-file exception fix,
finished red. Its ten market-status missing-file failures are resolved by the
later 63-test pass. Three cross-lane replay failures were independently rerun
and still fail: `test_replay_api.py`'s missing-database dependency test and both
`test_replay_inputs.py` path/string missing-parent cases. The shared store raises
`FileNotFoundError` at `store.py:333`, while replay's `read_connection_dep` catches
only SQLite errors and its input tests expect `sqlite3.Error`. These shared
files were not edited by this slice. The main session must align that exception
contract before claiming a whole-backend pass.

No frontend, browser, live provider or live dataset verification is claimed by
this backend slice. No commit was made.
