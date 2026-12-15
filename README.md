![Strategy Lab banner with Pip, the Strategy Lab mark](docs/submission/graphics/readme-banner.png)

# Strategy Lab

Test a rule-based setup against historical market data: Solana DEX pool candles
with pool-specific costs, or aggregated CoinGecko asset reference prices for
BTC, ETH and other catalogue assets. Inspect what filled, what costs changed
and what remained unsold before revising the rules.
**Historical simulation only.** No live orders. No wallet required for this path.

![Strategy Lab workspace](docs/submission/graphics/02-strategy-lab.png)

![Strategy testing view](docs/submission/graphics/04-strategy-testing.png)

BTC reference-price backtest in the Lab: EMA crossover on hourly CoinGecko OHLC,
720 verified candles, train/validation/out-of-sample beside the trade ledger.

![BTC asset-reference backtest result](docs/submission/graphics/06-asset-reference-result.png)

Pip explains the workflow. He is the Strategy Lab mark standing up: same three bars, turned upright, waving hello. He never trades.

![How Strategy Lab works in four steps, explained by Pip](docs/submission/graphics/infographic-how-it-works.png)

## Judge quick start

Live staging site: <https://strategy-labs.vercel.app> (API health:
<https://strategy-lab-api-3emg.onrender.com/api/health>).

Judges: open the [Access page](https://strategy-labs.vercel.app/access),
enter the judge access code from [JUDGE_ACCESS.md](JUDGE_ACCESS.md), then
open the Lab and run the cached experiment. The code activates judge
access in that browser for 7 days and allows 12 new backtests per UTC
day on staging. No wallet is needed for the code path, and the site stays
simulation only.

## Run locally

Use Python 3.12+, current Node LTS and pnpm 12.11.2. From the repository root:

```bash
pnpm install
pnpm setup
pnpm --dir web install --frozen-lockfile
pnpm api                     # terminal 1, FastAPI on port 8000
pnpm --dir web dev           # terminal 2, Next.js on port 3000
```

Open [Lab](http://localhost:3000/lab) in cache-backed mode. Inspect the cached
experiment, check the pool, exact UTC dates, rules and costs, then run it.
Open the report and recorded replay where available. Return to setup to change
one rule and compare a separate run in Runs. Guest access depends on retaining
the browser session. A starter does not require saving a strategy first.

An empty database cannot run a historical experiment. Operators should follow
[docs/RUNBOOK.md](docs\RUNBOOK.md) and the example environment settings. Prepare verified
CoinGecko history in the API's persistent database. `pnpm seed -- --pool
<address> --tf 1h --days 30` previews an import; review `pnpm budget` before
authorising provider calls. Never put credentials in browser code. Cached
history remains usable without a provider refresh while the application has
access to the database. The paper worker is unnecessary for this workflow.

## Feature status

Status describes this build and local evidence, not deployed availability.

| Feature | Evidence | Status | Dependencies | Public description |
|---|---|---|---|---|
| Builder and Lab | `web/components/strategies/strategy-builder.tsx`, `api/runs.py` | Implemented | API, session, eligible dataset | Edit, validate and test historical rules |
| Execution and costs | `engine/loop.py`, `test_execution_integrity.py` | Verified offline | Closed candles, configured risk and fees | Simulated spot fills, refused orders, marked exposure |
| Portfolio and margin | `test_portfolio_loop.py`, `test_margin.py` | Engine/API | Risk profile, aligned data | Synthetic borrowing and maintenance, no venue funding |
| Coverage | `api/research.py`, `ingest/datasets.py` | Cache-dependent | Operator imports and provenance | Inspect indexed pools and available history |
| Reports and comparisons | `engine/report.py`, `web/components/reports` | Implemented | Stored runs | Compare results, chronological segments and execution costs |
| Historical replay | `engine/replaystore.py`, `api/replay.py` | Implemented for admitted traces | Recorded frames, matching hashes, access | Inspect a completed simulation |
| Paper sessions | `paper/fold.py`, `paper/tick.py` | Experimental | Private worker, authorised session, maintained feed | No supported continuous public service |
| Asset reference research | `api/markets.py`, `api/history.py` (asset history), `engine/costs.py` (`referencePrice`) | Implemented | Analyst plan for live coin OHLC and search; spot long-only | BTC, ETH and other catalogue assets backtested on reference prices |
| Wallet and memo | `api/auth.py`, `api/anchor.py` | Implemented | Wallet optional; RPC for anchoring | Sign in and anchor a result hash; hashes do not verify fill accuracy |
| Notifications | Settings preferences | Delivery not verified | Delivery service | No alert delivery promise |
| Live orders, account coordination, automated live stops | [Roadmap](docs/implementation/PRODUCT_EVOLUTION_ROADMAP.md) | Planned only | Separate future integrations | Unavailable |

Backend paths above are relative to `backend/src/strategy_lab`; tests live in
`backend/tests`. See [product scope](docs/PRODUCT.md) and [capabilities](docs/marketing/capabilities.md).

## How the CoinGecko API is used

The server caches USD pool OHLCV and source evidence. Public research validates
15m, 1h, 4h and 1d where supported by the selected pool. Missing intervals stay
missing. Chart display options do not confer execution support.

Asset reference research uses a separate, explicit path:

- The asset catalogue is the market-cap top 100 from `GET /coins/markets`,
  imported by an operator into the local cache. It is not a hardcoded list.
- Live identity search uses `GET /search`, one explicit call per search behind
  the same session, budget and single-flight guards as pool discovery. A hit
  proves identity, not historical coverage.
- History comes from `GET /coins/{id}/ohlc/range` (Analyst plan and above):
  native hourly candles in chunks of at most 31 days and daily candles in
  chunks of at most 180 days, from February 2018. Timestamps are candle close
  times and are converted to open times. Only missing chunks are fetched.
- Coin OHLC reports no candle volume. Volume is shown as unavailable, never
  as zero, and asset backtests are priced with fixed reference-price slippage
  plus the configured fee. There is no participation or liquidity model for
  reference prices. Asset runs are long only: long margin is synthetic modelled
  borrowing on reference closes (labelled as such), and shorts are refused
  because an aggregated reference series has no base to borrow.
- The Markets page charts the same stored candles for inspection. Charts do
  not confer execution support; Lab backtests consume validated, frozen
  datasets.

Operators seed asset data with:

```bash
python -m strategy_lab.markets catalogue --provider crypto --yes
python -m strategy_lab.markets candles --asset coingecko:crypto:ethereum --tf 1d --yes
python -m strategy_lab.markets candles --asset coingecko:crypto:bitcoin --tf 1h --yes
```

Research is **survivorship-aware**. Creation-window discovery can retain indexed
inactive pools. The cache cannot reconstruct all delistings, missing markets or
past index membership. A frozen selection records the pools chosen then. A run
identifies the pools and candles actually used. Check exclusions from discovery
limits, current filters, missing coverage, quality flags and warm-up before
comparing cohorts. Historical inactivity alone does not prove termination.

## How Solana is used

The inputs describe Solana DEX pools. Rules, risk checks, accounting and storage
run locally on the server. No swap or exchange trading account is involved.
Pool research keeps pool identity, both token mints, DEX, liquidity and volume
observations and pool-specific costs visible, including for inactive pools that
remain indexed.

On a local build, wallet connection is optional. On the hosted
(public-access) deployment it is compulsory unless a judge access code is
configured: anonymous visitors can browse, but saving strategies, loading new
history and running backtests require Sign In With Solana on the free tier
(3 backtests a day by default), or the judge code on the Access page
(12 a day, shared read access to stored runs). When used, Sign In With Solana
attaches saved work to an address, and a run
result hash can be anchored with one SPL Memo transaction that the wallet
signs in the browser (devnet by default). The public verify page recomputes
the hash from the stored run.

```text
CoinGecko REST -> ingestion and SQLite cache -> historical validation
  -> compiled rules + risk + execution -> stored run and optional trace
  -> FastAPI -> Next.js Lab, Reports, Runs and Replay
```

## Methodology and reproduction

Engine **0.9.0** attempts signals at the next open using prior completed volume.
Participation is a proxy. A failed exit leaves inventory exposed. Equity includes
last-close marks; closed-trade statistics exclude open positions. Default splits
are chronological 60/20/20 slices of one simulation, not independent fits.
Read [execution assumptions and compatibility](docs/execution-integrity.md).

Asset reference runs share the same engine, splits and reporting, with one
named difference: aggregated reference candles have no volume or venue depth,
so fills use fixed reference-price slippage and the configured fee, with no
participation cap. A run that completes with zero trades is shown as a valid
zero-trade result, distinct from a blocked or failed run. Asset-only
portfolios run through the shared portfolio engine. Mixed pool and asset
portfolios are refused because one run carries one cost model, and asset
shorts are refused because a reference series cannot be borrowed.

Hackathon feature (built from 1 December 2026): unified multi-market research
with Solana on-chain pool validation and risk-aware backtesting. New work
includes dynamic CoinGecko asset discovery, native hourly/daily coin OHLC
loading and validation, the reference-price execution model, asset backtests
in the shared Lab wizard, and the routed Markets chart browser with a Lab
handoff. See [the audit and plan](docs/implementation/MULTI_MARKET_PLAN.md).

`pnpm cli reproduce <runId>` checks compatible inputs and results. To compare a
legacy run, reopen its strategy and validate the same market and dates before
running again. Check fingerprints before attributing differences to the engine.
Use the original build to reproduce older methodology. `pnpm test` runs offline
backend tests; `pnpm --dir web test` runs Vitest; `pnpm check` is the combined gate.

Data by [CoinGecko](https://www.coingecko.com). Simulation only, not financial
advice. Built from 1 December 2026 for the Superteam x CoinGecko Long Tail
hackathon. Licence pending.
