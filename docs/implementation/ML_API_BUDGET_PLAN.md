# Model Lab: CoinGecko API budget

27 December 2026 | [Roadmap](ML_ADVANCED_RESEARCH_ROADMAP.md) · [Power and decision rules](ML_EVALUATION_AND_PROMOTION_POLICY.md)

**Owner request, 27 December:** train with the paid API. No candle request has been dispatched. A1 evidence integrity, A2 trial reservation and A3 synthetic controls now pass their scoped offline gates. `/key` usage was checked through the ledgered client: plan `Other`, 500,000 monthly credits, 641 calls made, 499,359 remaining. A 20% reserve is 99,872 credits, leaving at most 399,487 before endpoint weights and outstanding commitments. No exact manifest is approved. The key expires on 31 December, before the first permitted fresh window on 1 January 2027; do not prefetch substitutes.

## What was verified locally

| Source | Observation | Meaning |
| --- | --- | --- |
| `pnpm budget`, `api_ledger` and `budget_notes` | 648 total: 633 REST, 13 cache, 2 keyless, no notes | 633 paid-budget attempts. Includes failed or pending paid reservations by design. Not a provider invoice. |
| Configured `BudgetGuard` | Soft 200,000, hard 350,000; local headroom 199,367 / 349,367 | Cumulative local limits. Soft can be bypassed for essential or explicitly allowed work; hard refuses reservations. Neither measures the subscription. |
| [Stage A records](SESSION_LOG.md), [universe report](MODEL_UNIVERSE_50_REPORT.md) | 190 paid attempts for Stage A against about 350 allowed; earlier universe probe 145 | Historical context within ledger activity, not extra deductions. Eight hourly series and three partial pools. |
| Owner report and current request | Training permission confirmed; paid-API training requested on 27 Dec | The request permits preparation of training but does not approve an exact manifest or verify endpoint billing weights or broader account terms. |
| Provider `/key` | 500,000 monthly credits; 641 calls made; 499,359 remaining; plan `Other` | Point-in-time provider response, not a candle-data allowance. The queried key expires 31 December 2026, before the permitted fresh window. Endpoint billing weights and renewal/reset after expiry remain unknown. |

The `/key` observation is verified for that request time only. A 27 December no-spend dry run of
`python -m strategy_lab.modellab fetch --subset` reported a maximum of 192
cold hourly calls for the two-year legacy subset plus coverage-dependent pool
work. That is not the incremental call count for the proposed 120-day
expectancy window, and the command's legacy `all` path is not authorised for
execution. No call was made by this dry run.

`ingest/ledger.py` reserves each charged attempt before dispatch. Paid counts exclude `fixture`, `cache` and `keyless`, and include manual notes. `ingest/client.py` is the network boundary. Do not change global limits to approximate a provider balance or launch the bulk `all` workflow for a narrow window.

## Future release of funds

1. Before any post-expiry request, obtain a fresh provider balance **Q**, endpoint costs in the same units, reset/expiry, account access for the evaluation dates and outstanding concurrent commitments **C**. Verify `pnpm budget` and the active guard again. If unknown, defer. Do not subtract the historical 641 provider calls or 633 local paid attempts again from a provider-reported remaining balance. On 27 December `pnpm budget` showed 648 local attempts, 633 paid-budget attempts and 349,367 local guard headroom; this does not measure provider credits.
2. Reserve `ceil(0.20 × Q)` or more. Research credits available = `max(0, Q - reserve - C)`. Enforce both credits and attempts: sum of worst-case request charges must fit available credits; attempts must fit the explicit owner ceiling and both remaining local limits. Example only: verified 300, no commitments and one credit per attempt gives 60 reserved, at most 240 spendable. No allocation of the surplus.
3. Use the offline `modellab.manifest` builder to freeze a dry-run request manifest after deduplicating overlapping ranges against immutable cache and `fetch_log`. The operator entry point is `python -m strategy_lab.modellab manifest --config <path>`; its JSON `coverage` must already be reconciled from those sources because the CLI reads only the supplied JSON and does not inspect a database or `fetch_log`. It emits the manifest plus power decision without opening a provider client, records warm-up, settlement, missing fragments, canonical params hashes, cold and incremental calls, and explicit credit and attempt caps. Obtain approval for the exact assets, periods, purpose, credit and attempt caps. Recheck quota per tranche; reconcile third-party usage. Require an atomic per-run cap or an isolated, tightly capped client before dispatch. The global guard alone is insufficient.
4. Run sequentially; first approved chunk is the format/coverage check and counts towards the plan. Check timestamps and schema only, without inspecting holdout outcomes. No default retry allowance in the example. The current max-fetch CLI configures up to three attempts, so 24 requests could cost 72 attempts. Do not use it unchanged. Stop before any unplanned retry, extra page, changed fee, coverage mismatch, 429, unauthorised response, unexpected ledger delta or reserve breach. Replan rather than borrowing from the reserve.
5. Append per attempt: run/trial, purpose, ordinal, endpoint, params digest, canonical asset, timeframe, UTC range, cache hit, retry number, status, quality/rows, snapshot hash, attempts and billed credits if known. Reconcile starting/ending guard and provider counters, actual minus estimate, reason and decision. Record unknown charges as unknown. No keys or raw responses in Git.

## Call arithmetic and an illustrative manifest

[OHLC range](https://docs.coingecko.com/reference/coins-id-ohlc-range) gives **close** timestamps, up to 31 days hourly or 180 days daily, subject to [plan access](https://docs.coingecko.com/reference/endpoint-overview). Convert to the canonical bar clock exactly once. Count `sum(ceil(missing contiguous hours / 744))` across instruments and gaps, using the client's exact aligned chunk boundaries. One uninterrupted 31-day month is one request per asset; 730 days is 24 per asset. No native 15-minute coin OHLC in this integration.

For **one** illustrative 120-day hourly window with no cache hits, known IDs, no retries, no extra warm-up and start `S` at midnight UTC, use `GET /coins/{id}/ohlc/range` with USD and `hourly`. Canonical bar-open bounds below are half-open. Translate them to provider close bounds in the adapter. Example `S = 2027-01-01` only if untouched, frozen in time and sufficiently powered.

| Requests | Calendar offsets from S | Purpose |
| --- | --- | --- |
| 1 to 8 | [0,31) days | First chunk, format check on request 1 |
| 9 to 16 | [31,62) days | Continue same sealed evaluation |
| 17 to 24 | [62,93) days | Continue without interim scoring |
| 25 to 32 | [93,120) days | Complete same evaluation |

Within **each** row use `bitcoin`, `ethereum`, `solana`, `binancecoin`, `dogecoin`, `litecoin`, `near`, `sui` in order. Thus call 10 is Ethereum, second chunk. Expected 23,040 asset-hours, not independent trials. Suppress cache hits; record them against the original ordinal. A separate contiguous warm-up or bridge of up to 31 days per coin could add eight requests. A later non-overlapping 120-day confirmation costs another 32 under those assumptions, only if the first passes. The cheaper 90-day alternative (24 requests) fails the 30-block floor at 96 hours. These are planning quantities, not a quota commitment. If power requires a longer window, fix its length **before** any look.

[Pool OHLCV](https://docs.coingecko.com/reference/pool-ohlcv-contract-address) uses a specific network, pool, token side and aggregate. At 15 minutes, 90 full days require 8,640 rows, about nine 1,000-row pages per pool before pagination overhead. Sparse history, no-swap gaps, page windows and terminal probes alter that count. Do not fill gaps. The three Stage A pools contained 22,865, 4,657 and 2,301 bars, not two years each.

## Ranked questions, in decision order

| Rank | Information gained / competing explanations | Data quality, independence and power | Incremental cold attempts / local compute | Negative decision |
| --- | --- | --- | --- | --- |
| 1 | Can net magnitude and uncertainty beat vetoing at random, or is apparent lift just fewer losses? | Authorised development only, existing eight hourly series. No new independent evidence. Forecast effective counts, paired variance and minimum detectable effect (MDE) before spending. | 0 / one bounded CPU run | No viable policy or too little power: stop before purchase. |
| 2 | Does frozen expectancy beat no-trade and the unfiltered strategy in new time? | Highest new information. Joint hourly blocks across assets, 80% power gate. At effective n=200, one-sided 2.5%, paired MDE about 0.20 SD. Calendar time may be limiting. | 32 for 120 days or 48 for 180 days / one replay plus resampling | Failure stops this candidate. Inconclusive is not evidence to expand. |
| 3 | Does the same policy survive a later regime? | Independent later time, same power gate; no changes after first look. | Another 32 for 120 days / one replay | No confirmation, no champion. |
| 4 | Is the effect confined to large liquid assets? | Only after a supported edge. Preselect two contrasting assets by prior liquidity/volatility; two series in the same period cannot prove time transfer. Power a separate interaction first. | 6 for 90 days plus any identity/warm-up / small | Restrict scope, do not broaden. |
| 5 | Does pool liquidity or censoring reverse a reference-price result? | New microstructure, weak available coverage and survival bias. Require point-in-time dead and surviving pools and enough independent blocks. | Roughly 27 pages for three dense pools over 90 days plus discovery / multiple cost replays | Keep pool claims out. |

ML-03e ranks below these: 33 additional two-year series alone could require 792 hourly requests before cache and retries, with little new calendar independence. Do not buy breadth to compensate for inadequate power.
