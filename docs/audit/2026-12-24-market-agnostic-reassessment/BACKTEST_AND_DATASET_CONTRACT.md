# Backtesting correctness and canonical dataset contract

## Verdict

The engine is suitable for long-term use as the single simulation core. Its
contract (close evaluation, next-open fills, prior-bar capacity, no forward
fill, cost models per instrument type, splits with opening equity, manifest
reproduction) is clearly stated in code and heavily tested. The gaps are at
the edges: dataset identity and capability, direction expression, trailing
edge revisions, and mixed-instrument portfolios. None requires replacing the
loop; all require the M1 dataset contract and M2 schema work.

## What the code guarantees (evidence)

- Signals evaluate at bar close, fill at next bar open; warm-up bars feed
  indicators only (`engine/loop.py:1651`, entries gated by `entries_from_ts`).
- Both-direction same-close signals refuse with a recorded decision
  (`loop.py:1692`), never a guessed preference.
- Halted or suspended entries are refused and recorded, exits preserved
  (FIN-02 verified).
- Liquidation obligations persist across missing bars and precede stops
  (FIN-03 verified; `_liquidation_check` at `loop.py:1846`).
- No forced sale at window end; inventory marked at last close (FIN-11).
- Trade attribution by exit timestamp in splits (FIN-01); opening equity
  prepended per segment (FIN-06, report v3; v2 reproduced unchanged).
- Costs: `volumeParticipation`, `cpmmLiquidity` (recent snapshot only) and
  `referencePrice` (`engine/costs.py:22`); stress scales base and impact
  together (FIN-04: fixed $500 example 105 then 210 bps at 2x).
- Datasets refuse invalid, duplicate, misaligned or forming candles and
  state gaps explicitly (`ingest/datasets.py:68`, `:207`).
- Indicator registration requires a causality probe (mutate future, earlier
  outputs unchanged) per DECISIONS entry 22.

Targeted verification 24 Dec 2026: `test_asset_runs`, `test_margin`,
`test_datasets`, `test_client`, `test_loop`, `test_execution_integrity`
green (198 tests, exit 0). Full-suite freshness is a December record, not a
today claim.

## Correctness gaps

| # | Gap | Severity | Fix home |
|---|---|---|---|
| G1 | Coin OHLC revises up to 2 days upstream; client caches closed ranges for 1 year (`client.py:547`) with 15s grace only. Newest bars can be stale-revised while labelled verified | High for coin datasets | M1: trailing-edge refetch window (at least 2 days + grace) for coin adapter; `retrieved_at` already in fingerprint; warn in dataset doc when window ends inside revision horizon |
| G2 | Unavailable volume stored as `0.0` (`datasets.py:276`). API refuses volume strategies for coins (`api/runs.py:366`), but the sentinel relies on every future reader checking `volume_unit` | Medium | M1: canonical `volume: null` plus unit enum; adapters refuse to emit zero |
| G3 | Direction is derived, not declared: manifest direction from `short_entry` presence and `allow_short` (`api/runs.py:110`); five derivations across web layers; short-only inexpressible; one shared exit/stops/sizing; no flip policy | High (product correctness) | M2 schema v2 (see migration doc) |
| G4 | Mixed pool+coin portfolios refused at submission (one cost model). Selection UI gives no pre-run signal | Medium | M1 capabilities per instrument plus M3 picker grouping by execution model |
| G5 | Pool dataset identity hard-codes `network: solana`, `token_side: base`, USD (`datasets.py:124`) | Medium | M1 `dataset/v2` instrument identity; pool adapter supplies network/side as source metadata |
| G6 | Stock/forex have no calendar, session or cost model; datasets refuse them (`datasets.py:222`) yet catalogue presents them beside backtestable coins, all stamped `chart_only` | Medium | M1 capability states; keep chart-only labelling honest until R10 model exists |
| G7 | Referenced-but-unproven surfaces: R7 maximum-size replay timeline, PBO/bootstrap suppression reasons in UI, AI draft verification | Low | Fold into M2/M3 acceptance tests |

## Canonical dataset contract (`dataset/v2` proposal)

One validated bar series, provider-independent, produced by adapters:

```text
DatasetV2 {
  instrument_id        canonical, provider-independent (see below)
  provider             coingecko | twelvedata | synthetic
  provider_resource    endpoint family + provider ids (source layer only)
  asset_class          crypto | pool | stock | forex | synthetic
  quote_currency       e.g. usd
  native_interval_seconds
  bars[] {
    ts_open_utc        epoch seconds, aligned, strictly increasing
    o, h, l, c         finite positive, l <= min(o,c) <= max(o,c) <= h
    volume             float | null
    volume_unit        traded_base | shares | pool_volume_usd | unavailable
    flags              bitset, never silently repaired
  }
  coverage { requested_start, requested_end, actual_start, actual_end,
             missing_intervals, unfetched_ranges, coverage_complete }
  provenance { retrieved_at, source_endpoint, revision_horizon_seconds,
               content_hash, fingerprint }
  execution_hints { cost_models_allowed[], volume_readable bool,
                    short_model: none | margin_borrow | hypothetical_reference }
  warnings[]
}
```

Rules:

- Timestamps are candle **open** times in UTC epoch seconds. Adapters convert
  (coin close-time conversion already correct, `client.py:572`).
- No fabricated OHLC from reference prices. `market_chart` series may back a
  line-chart dataset kind (`reference_series`) that backtests refuse by type.
- No upsampling. Resampling only to coarser epoch-aligned intervals by local
  aggregation; coarser operands read last completed bar (existing compiler
  rule, keep).
- Gaps stay gaps: counted, ranged, warned. Signals take the next available
  native bar; no forward fill (pool adapter must never send
  `include_empty_intervals`).
- Duplicates: identical repeats deduplicated by adapter with a count in
  provenance; conflicting duplicates refuse the dataset.
- Volume null means unavailable. Zero is a real measurement only when the
  source reports it.

Instrument identity: `instrument_id = <asset_class>:<provider>:<provider_key>`
for storage joins, with a stable public form for strategies. Concretely:
`crypto:coingecko:bitcoin`, `pool:coingecko:solana:<address>`,
`stock:twelvedata:<hash>`. Strategy documents reference `instrument_id`
only; provider keys stay in the data layer. Existing `coin:<id>` run ids and
pool addresses map deterministically (migration doc), so stored runs keep
their meaning.

Adapters: `PoolOhlcvAdapter` (Solana now, network parameterised),
`CoinOhlcRangeAdapter` (1h/1d, revision window), `ReferenceSeriesAdapter`
(market chart, later, chart-only), `TwelveDataAdapter` (catalogue/charts
only until calendar model). Each adapter must pass the same validation
suite against recorded fixtures before any live call.

## Long/short correctness test plan (M2 acceptance core)

Oracle tests with hand-computed cash, fees and fills, per direction:

1. Long entry, signal exit, stop, target, trailing (monotonic ratchet).
2. Short entry, cover exit, inverted stop/target, trailing ratchet downward
   only (`loop.py:1524` behaviour pinned).
3. Short-only strategy on pools: all trades short, no long entry evaluated.
4. Both signals after exit fill: flat-first timing pinned (exit at open,
   next evaluation at that bar's close); flip policy variants explicit.
5. Both signals same close: refusal with decision record (existing rule).
6. Gap through stop, both directions; stop-first ambiguity counted.
7. Borrow accrual: long quote borrow only on uncovered part; short base
   borrow marked per bar; closed-at-open bar not charged (`loop.py:1809`).
8. Liquidation precedence over stops in margin; spot refuses short config
   before bar one (`loop.py:713`).
9. End-of-data: long inventory and short liability marked, never force-sold.
10. Halted/suspended pending entries drop without debit (FIN-02 pattern)
    for both directions.
11. Asset reference runs: long-only enforced; if a hypothetical-short mode
    is approved by owner, it must be labelled hypothetical in manifest,
    reports and UI, with fixed reference slippage and no borrow claim.
12. Mixed direction portfolio across instruments sharing one account model.

Every oracle asserts trades, cash reconciliation, fee/slippage
non-negativity and decision-ledger reasons, plus `reproduce` parity.
