![Strategy Lab banner with Pip, the Strategy Lab mark](docs/submission/graphics/readme-banner.png)

# Solana Strategy Lab

Test a rule-based Solana spot setup against cached pool candles. Inspect what
filled, what costs changed and what remained unsold before revising the rules.
**Historical simulation only.** No live orders. No wallet required for this path.

![Strategy Lab workspace](docs/submission/graphics/02-strategy-lab.png)

![Strategy testing view](docs/submission/graphics/04-strategy-testing.png)

Pip explains the workflow. He is the Strategy Lab mark standing up: same three bars, turned upright, waving hello. He never trades.

![How Strategy Lab works in four steps, explained by Pip](docs/submission/graphics/infographic-how-it-works.png)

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
| Wallet and memo | `api/auth.py`, `api/anchor.py` | In development | Wallet, RPC and public integration | Optional infrastructure; hashes do not verify fill accuracy |
| Notifications | Settings preferences | Delivery not verified | Delivery service | No alert delivery promise |
| Live orders, account coordination, automated live stops | [Roadmap](docs/implementation/PRODUCT_EVOLUTION_ROADMAP.md) | Planned only | Separate future integrations | Unavailable |

Backend paths above are relative to `backend/src/strategy_lab`; tests live in
`backend/tests`. See [product scope](docs/PRODUCT.md) and [capabilities](docs/marketing/capabilities.md).

## How the CoinGecko API is used

The server caches USD pool OHLCV and source evidence. Public research validates
15m, 1h, 4h and 1d where supported by the selected pool. Missing intervals stay
missing. Chart display options do not confer execution support.

Research is **survivorship-aware**. Creation-window discovery can retain indexed
inactive pools. The cache cannot reconstruct all delistings, missing markets or
past index membership. A frozen selection records the pools chosen then. A run
identifies the pools and candles actually used. Check exclusions from discovery
limits, current filters, missing coverage, quality flags and warm-up before
comparing cohorts. Historical inactivity alone does not prove termination.

## How Solana is used

The inputs describe Solana DEX pools. Rules, risk checks, accounting and storage
run locally on the server. No swap or exchange trading account is involved.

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

`pnpm cli reproduce <runId>` checks compatible inputs and results. To compare a
legacy run, reopen its strategy and validate the same market and dates before
running again. Check fingerprints before attributing differences to the engine.
Use the original build to reproduce older methodology. `pnpm test` runs offline
backend tests; `pnpm --dir web test` runs Vitest; `pnpm check` is the combined gate.

Data by [CoinGecko](https://www.coingecko.com). Simulation only, not financial
advice. Built from 1 December 2026 for the Superteam x CoinGecko Long Tail
hackathon (branch `feat/coingecko-universe` from `970116c`). Licence pending.
