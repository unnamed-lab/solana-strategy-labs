# Runs and Strategies: local load test plan

Date: 13 Dec 2026
Scope: the server cost of `/runs` and `/strategies`, and the backend fan-out that
defect D2 describes. This plan is local only. It never calls CoinGecko or any
other third party.

## 1. What the test has to prove

The audit (`RUNS_STRATEGIES_API_AUDIT.md`) recorded two claims that were read
from code and not measured:

1. One page render of `/runs` or `/strategies` costs `2 + 2N` backend requests:
   one run list, one pool list, then a run envelope and a risk-event log for each
   of the N stored runs.
2. Both pages pay that cost, because `/strategies` calls the same loader.

The test has to turn both into numbers a reader can check, and it has to show
what the same pages cost after the fix. It is not a capacity test for the hosted
demo and it says nothing about behaviour under a real network.

## 2. System under test

| Part | Configuration |
| --- | --- |
| Web | `next build` and `next start` from `web/`, production mode, one Node process, `NEXT_DIST_DIR=.next-load` so the normal `.next` output is untouched |
| API | `uvicorn strategy_lab.api.app:app`, one worker, `127.0.0.1`, access log on so requests can be counted |
| Storage | SQLite copy at `.cache/load/load.sqlite`, built by `scripts/load-seed.py` |
| Identity | Anonymous, no cookie, `API_MODE=live`. All seeded runs have `owner IS NULL`, which the API treats as visible to every caller |
| Machine | The development workstation, nothing else of ours running. One background test suite is stopped before the first measurement for the same reason |

Nothing in the load path can reach the internet: the API is the sandbox server,
the seeded database has no strategies, sessions or personal data, and the page
render only reads runs and pools.

## 3. Dataset

The source database holds nine completed runs. That is too few to see the cost
of N, so `scripts/load-seed.py` builds a sandbox database in three steps:

1. copy the market evidence (`pools`, `candles`, `candle_provenance`,
   `fetch_log`, `universes`) from `data/strategy-lab.sqlite`, read-only, exactly
   as the Playwright sandbox does;
2. copy every real run row from the source database;
3. clone the newest complete run until the target row count is reached, giving
   each clone a new `run_` id, the same manifest and result documents and a
   `started_at` ten minutes apart so the list order is stable.

The clones are engine output, not invented metrics: they are byte-identical
manifests and results with distinct identities. They exist only in
`.cache/load/load.sqlite` and are never shown as product results. The results
document labels every figure taken from a cloned dataset.

Sizes measured from the source database, which is what makes N expensive:

| Item | Size |
| --- | --- |
| Manifest per run | 4.3 kB to 14 kB |
| Result per run | 289 kB to 826 kB |
| Equity points per run | about 3900 (the view keeps 180) |
| Trades per run | about 38 (the view keeps 120) |
| Risk events per run | 0 in the source database |

Three dataset sizes are measured: N = 9 (as shipped), N = 60 (past the old
50-row ceiling where D1 used to truncate), and N = 200 (the page ceiling that
`GET /api/runs` accepts). Two of the copied source runs belong to a guest
session, and the API hides those from an anonymous caller, so an anonymous page
render sees 7, 58 and 198 runs respectively. Every figure in the results
document is reported against the visible count the API actually returned.

## 4. Scenarios

| Id | Path | Dataset | Question |
| --- | --- | --- | --- |
| S1 | `/runs` | N = 7, 58, 198 | What does the run history cost as history grows? |
| S2 | `/strategies` | N = 7, 58, 198 | Does the strategies page pay the same cost? |
| S3 | `/runs` twice in a row | N = 58 | Does a second render reuse anything, or pay again? |
| S4 | `/runs` with the read limit on | N = 58, 198 | How many renders a minute does the API's own read budget allow? |

S1 runs at concurrency 1, 2, 4 and 8 with eight requests per level after one
discarded warm-up request, at the two smaller datasets. At N = 198 a single
render already takes about forty seconds of serial work, so S1 there is one
render per concurrency level: concurrency cannot shorten work that one Node
process must do in sequence, and a full ladder at that size would take hours to
produce numbers the smaller datasets already show.

S2 is one render per dataset. It exercises the same loader as S1, so the question
is whether the cost is the same, not what the curve looks like twice.

S4 uses the unpatched sandbox server, because the limit is the thing being
measured. S1, S2 and S3 use `scripts/load-serve.py`, which serves the identical
app from the identical database with `RateLimiter.hit` relaxed to admit every
request. Without that relaxation the ladder would measure refusals rather than
latency, and S4 records the refusals separately.

A request is a full page load: connect, send, read the complete HTML.
Concurrency here means concurrent page renders in one Node process, which is the
worst case the app will meet on a single always-on service. It is not a browser
population and it does not include client-side work.

## 4.1 Why the read limit is part of the result

Every authenticated read is charged twice by `RateLimitMiddleware`
(`backend/src/strategy_lab/api/security.py:168`): once against a per-template
budget and once against a global 300-requests-a-minute budget for the caller.
One page render of 58 runs makes 118 reads, and one render of 198 runs makes 398.
The limiter is correct and must not be loosened; the loader is what has to stop
asking for so much.

## 5. Measurements

Per request:

- time to last byte, in milliseconds;
- response status and byte count;
- backend requests caused by that render, counted from the API access log as a
  delta across the level, grouped by path.

Per level:

- p50, p95 and worst case latency;
- mean latency and requests per second;
- error count and error codes;
- backend calls per page render, overall and per path.

The access log delta is the only honest source for call counts: the browser and
the Next server both go through the same API process, and only the API knows
what actually arrived.

## 6. Pass criteria and stop conditions

Pass, for the fixed build:

- zero 5xx responses and zero truncated bodies at every level;
- backend calls per render equal `2 + N` exactly: one pool list, one run list,
  and one envelope per run, with no risk-event request;
- p95 no worse than the baseline at the same concurrency and dataset.

The plan first carried an absolute latency target of three seconds at N = 60.
It was dropped before the measured run, not after: a single warm-up render of
`/runs` against 58 runs already showed a page cost several seconds, which is the
per-run envelope cost described in section 7 and is outside what the web app can
change under the current API. A target the fix cannot move would have been a
number chosen to be failed.

Stop and record rather than push through if:

- a 5xx or a timeout appears (the run is reported as a failure, not retried into
  a pass);
- the machine is busy with something else of ours (the numbers would be
  meaningless);
- a level takes more than ten minutes;
- free disk falls below 1 GB.

## 7. Baseline versus fixed

The baseline is the code as committed in this working tree before Milestone 6:
`loadRuns()` always fetches a run envelope and a risk-event log per run, so
`2 + 2N` calls per render, half of them for a document neither page reads.

The fixed build makes the risk-event fetch opt-in. `/reports` and `/settings`
read risk events and keep the fetch; `/runs` and `/strategies` stop paying for
it. Both builds are measured with the same dataset, the same server and the same
script, and the results document reports the two side by side.

The load test cannot remove the per-run envelope, because the Runs screen draws
a sparkline and a trade histogram from it and no other endpoint returns those
fields. `GET /api/runs/{id}` returns the whole stored result, including about
3900 equity points per run of which the view keeps 180. That cost is measured
and reported as remaining work, with the projection that would fix it, rather
than hidden behind a client change.
