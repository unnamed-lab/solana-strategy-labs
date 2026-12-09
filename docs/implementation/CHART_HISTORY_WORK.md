# Lab real-data history integration

8 December 2026. Frontend lane only. No commits, resets, fixture deletions,
credential reads or provider requests were made. Existing replay, strategy and
chart-label work is preserved.

## Work list

- [x] Inspect the existing Lab, API boundary, tokens and project context.
- [x] Request selected-interval cache pages instead of silently loading 15m.
- [x] Preserve historical viewport, deduplicate pages and guard request races.
- [x] Make live cached data the default and retain explicit test fixtures only.
- [x] Add an in-shell Lab backend-outage state with recovery instructions.
- [x] Run focused tests and static checks.
- [x] Remove unsupported 2h/6h choices to match backend support.
- [x] Separate cached chart catalogue from the frozen universe; prefer rich history.
- [x] Refresh CSRF session before live run creation.
- [x] Put Markets first, including when Solana data is unavailable.
- [ ] Parent integration: browser checks against real data and an API outage.

## Behaviour

- `API_MODE` defaults to `live`. Only explicit `API_MODE=fixtures` enables
  generated datasets. Unknown values fail configuration validation. The
  `NEXT_PUBLIC_API_MODE` variable no longer selects the server's data source.
- The Lab server page reads the backend's real universe, runs and candles in
  live mode. It does not substitute fixture scenarios or retry against fixtures.
- `web/lib/lab/candle-history.ts` is a small selection-scoped request store used
  by the existing `use-candles.ts` hook. It is not a provider client or an engine.
- Every chart selection sends its actual timeframe. Pages contain at most 400
  bars; the initial chart viewport targets 240 bars where that many exist.
- Left-edge requests debounce for 180ms. Only one history page per selection
  can be in flight. A selection generation prevents a late old response from
  publishing into, or releasing the lock for, a new selection.
- Older pages use an exclusive opening-timestamp upper bound. Merge by timestamp,
  sort ascending and retain gaps. A non-progressing page ends history loading.
  Empty or failed older pages never erase already displayed history.
- Prepending shifts the logical viewport by the number of prepended bars,
  preserving fractional zoom and right-side space rather than reframing to now.
- Missing finer history stays unavailable. The chart never draws 15m prices
  under a 1m label. Transport errors have distinct retry states.
- Source/provenance, native versus derived source interval and latest candle
  close appear above price action. The timestamp is explicitly the latest
  stored candle close, not a claim that the cache was refreshed just now.
- Strategy overlays and studies keep the existing indicator/parity implementation.
  A strategy indicator finer than the selected candle source remains unavailable,
  not recomputed against a falsely labelled source.
- The selector uses a separate cached pool catalogue. Frozen universe contents
  and counts are unchanged. The UI identifies pools outside that universe and
  submits the selected pool explicitly rather than substituting a universe.
- Initial selection ranks by cached quality row counts or counts in up to six
  stored run manifests, then inspects at most six cached candle series. It prefers
  at least 150 bars; otherwise it keeps the longest thin series. Thin history
  remains selectable with its real count and an indicator warm-up warning.
- Live `postRun` refreshes `/api/strategies/session` each time and forwards
  `x-strategy-csrf`. A failed refresh prevents the write. Explicit fixture QA
  skips the live session read.
- Fixture-mode coarser candles use complete epoch-aligned buckets. Incomplete
  or gapped buckets are dropped, never presented as completed candles. This path
  is unreachable in live mode.

## Backend contract consumed

```
GET /api/pools/{encodedPoolId}/candles
  ?include_metadata=true
  &timeframe=<selected chart interval>
  &end=<exclusive oldest opening timestamp, omitted on first page>
  &limit=400
```

Ascending rows must belong to exactly that pool and interval. Public reads must
remain cache-only. `404` with code `no_data` means absent history; other transport,
permission, validation or service failures must not masquerade as empty data.

`CandleSeriesSchema` remains strict. Explicit optional additions:

- `provider: "coingecko" | "unknown"`
- `currency: "usd"`
- `source_timeframe: string | null`
- `derived: boolean`
- `has_more: boolean`
- `oldest_ts: integer | null`
- `next_end: integer | null`

Existing fixture/provenance and candle fields remain intact. Unknown fields are
still rejected. The BFF prefers the backend's exact `has_more`; old servers
without metadata retain full-page inference as a compatibility fallback.

The frontend now offers only 1m, 5m, 15m, 30m, 1h, 4h, 12h and 1d. Unsupported
2h/6h choices are removed. Only explicit `provider: "coingecko"` receives a
CoinGecko source heading. Unknown or missing origin says "Local cache, origin
unverified". Merging an unverified page downgrades the merged window's provider
claim. These labels do not attest the legacy cache.

## Backend outage recovery

Expected `ApiClientError` failures are caught in `web/app/lab/page.tsx` and render
inside the existing layout, not through the RSC development error overlay.
The error surface shows no raw exception, backend address, generated prices or
invented metrics. `Retry Lab` reloads with the existing run/strategy parameters.
Operator instructions explain `pnpm api`, server-only `API_BASE_URL`, and real
cache seeding. Next internals and global performance instrumentation are unchanged.

`MarketBrowser` leads `/lab` and remains present during Solana data errors. The
existing Solana Lab is inside native details, closed by default and open for an
explicit run or strategy parameter, with a 44px summary. Recovery uses an h2
instead of a second h1. The parent-owned market component internals are unchanged.

## Verification

Passing focused command, 91 tests in seven files, including mixed-origin history:

```
pnpm --dir web exec vitest run tests/lab/live-candles.test.ts tests/lab/candle-history.test.ts tests/lab/run-session.test.ts tests/lab/data-mode.test.ts tests/lab/chart-data.test.ts tests/lab/candles.test.ts tests/api/client.test.ts --maxWorkers=1
```

Covers direct interval requests and bounds; strict source metadata; input
validation; single-flight and stale-response isolation; merging, duplicate and
non-progressing pages; missing finer data; retry after failure; viewport maths;
complete fixture aggregation; explicit live/fixture mode; and offline Lab recovery.
No global timeout was changed. Cold module imports under concurrent machine load
previously timed out; the final focused run passes with bounded workers and a
mock of the unrelated shared header/icon dependency in server-page tests.

- Latest full `tsc --noEmit --incremental false` passes.
- Latest targeted ESLint over the Lab page, workspace/screen, history state,
  timeframe catalogue, browser/session clients, candle contract and lane tests
  passes. Concurrent chart callout code was not overwritten. Earlier cross-lane
  lint/typecheck blockers were reported to the parent and are no longer present
  in the latest typecheck.
- Impeccable detector over the changed page/chart surfaces returned `[]`.
- Installed Next route-handler documentation was read before route changes.
- Fresh Vercel interface guidelines were reviewed. New recovery controls use
  semantic links/buttons, visible focus, 44px targets, token colours and concise
  error recovery. New loading motion respects reduced-motion preferences.
- No real-browser pass, measured contrast pass, screen-reader pass, full build
  or full-repository gate is claimed by this lane. The parent is responsible for
  integration screenshots and browser verification because Playwright MCP is not
  exposed here.

## Design reference

Impeccable Operate mode preserves the incumbent forest/lime tokens and Instrument
Sans. As a delegated bounded integration task, the supplied brief and existing
context replace a separate design interview. The required 21st search compared
[Finance Chart](https://21st.dev/@airbnb-visx/components/finance-chart) and
[Portfolio Chart](https://21st.dev/@arihantcodes_1f7b8c4d/components/portfolio-chart).
No component source, library, icons, palette or faux data was imported. The
existing lightweight-charts implementation remains authoritative.
