# Solana Strategy Lab

Survivorship-bias-free backtesting and 24/7 paper trading for Solana DEX pools.
Define a setup in plain rules, test it against pools that died as well as pools
that survived, and see fees, slippage and hard risk limits next to every number.

**Simulation only.** No code path places a live order, holds a broker or exchange
key, or imports a swap SDK. The UI says so on every screen.

## Status

Built in public during the Superteam x CoinGecko "Long Tail" hackathon, from
2 December 2026. This README is honest about what exists today:

| Area | State |
| --- | --- |
| Data layer: CoinGecko client, limiter, ledger, budget guard, cache, validation | Built and run against the live API (189 calls) |
| Universe builder, survivorship aware, frozen and hashed | Built; a 59-pool September universe froze in 3 calls and a 23-pool demo portfolio is cached |
| Indicator registry (20 indicators), rule DSL, single-pool engine, risk engine | Built, tested offline |
| Portfolio engine: several pools on one timeline, shared cash, allocator | Built and run on 12,008 real 15m bars, 54 trades, exact replay |
| Account models: spot and a synthetic margin account (long or short, carry, liquidation) | Built, tested offline; a margin portfolio run replays exactly |
| Risk control: sizing, portfolio limits, stops, daily and weekly loss halts, drawdown halt, liquidation, event log | Built and tested; 511 tests, every threshold pinned |
| Run registry: manifest, stored trades and equity, `reproduce` | Built; a real-data run reproduced from cache |
| Splits, cost sensitivity, portfolio runs through the runner and CLI | Built, tested offline |
| HTTP API: runs, exports, reproduce, indicators, universes, pools | Built and tested; a run created over HTTP produced the same hashes as the CLI |
| Paper trading loop, dashboard, wallet sign-in, onchain anchoring | Not started |

There are no performance numbers in this README yet, and there will be none that
a `reproduce` command cannot recompute from a stored run.

## Quick start

```bash
docker compose up --build -d   # API on :8000, worker ticking sessions, one volume
pnpm setup          # or locally: creates .venv and installs the backend with dev tools
cp .env.example .env   # add your own CoinGecko key, set COINGECKO_PLAN
pnpm check          # lint, types, tests, secret scan, boundary check
pnpm universe -- --days 90   # dry run: prints the discovery plan and stops
pnpm seed -- --pool <solana pool address> --tf 15m --days 30   # dry run first
pnpm budget         # what the ledger says you have spent
pnpm cli backtest --strategy fixtures/strategies/ema-trend-pullback.json --pool <address>
pnpm cli backtest --strategy fixtures/strategies/ema-trend-pullback.json --pool <a> --pool <b> --market-mode margin --max-leverage 3   # one cash account
pnpm cli reproduce <runId>   # re-runs from cache, asserts the result hash
pnpm api            # FastAPI on :8000, docs at /docs
pnpm worker         # ticks paper sessions every ten seconds
```

`RUNBOOK.md` has the deploy, the key rotation, the backup and the two ways to
stop a paper session. `docker-compose.yml` runs the API and the worker over one
volume; the image is built and probed in CI.

`pnpm universe` and `pnpm seed` print the planned API call count and stop. Add
`--yes` to spend it. Nothing is fetched without a key; the client can replay
recorded responses with `--offline`.

The API serves the same runs the CLI writes: `POST /api/runs` takes a strategy
document with a universe or an explicit pool list, and an `id` from the response
opens every read route, from trades and the marked equity curve to the JSON and
CSV exports and `POST /api/runs/{id}/reproduce`. It is read-mostly: nothing
places an order and there is no venue credential anywhere in the service. A run
needs bars in the local cache, so `GET /api/pools?timeframe=15m` is the honest
way to ask which pools are ready.

## How the CoinGecko API is used

- **Pool OHLCV** (`/onchain/networks/solana/pools/{address}/ohlcv/{timeframe}`) is
  the input to backtests and to paper trading bars. History pages backwards with
  `before_timestamp`, `limit=1000` per page, one range capped at six months. Only
  bars that have closed are requested and stored, so a partial bar can never enter
  a run.
- **Pool discovery** (`/onchain/pools/megafilter`, newest first) resolves the
  universe, including pools that later died. Survivorship bias is the problem this
  project exists to remove, so the universe is frozen with the criteria that
  produced it and hashed into every run. The API's reserve and volume filters are
  deliberately not sent: they filter on today and would drop exactly those pools.
  A creation window goes to the API as a pool-age band, because Solana creates
  about 43,000 pools a day and paging back three months would cost about 195,000
  calls. Age is a fact about the past, so the band keeps dead pools too.
- **WebSocket** (`OnchainOHLCV`) is planned for the live display only. Closed REST
  bars remain the source of truth for decisions.
- **Token metadata** (market cap, pool age) will supply context filters.

Attribution: data by [CoinGecko](https://www.coingecko.com), shown with the badge
on every screen and in every export once those screens exist.

### Call discipline

The key is personal and non-shareable. Every request goes through one module, is
rate limited to 400 requests per minute, is recorded in an `api_ledger` table, and
is refused once the call budget is exhausted. Raw responses are stored locally so
a parser fix never needs the network again. Closed candles are immutable and are
never refetched.

## How Solana is used

- Solana pool data from CoinGecko drives the universe, the backtests and the paper feed.
- Wallet sign-in (Sign In With Solana) will scope saved strategies and runs to a
  wallet address. No private key is ever requested or stored.
- A finished run will be anchored onchain as a memo containing its result hash,
  with a public verify page that recomputes the hash and reports match or
  mismatch. Devnet by default.

## Architecture

```
CoinGecko REST / WebSocket
        |
  ingest/      client, limiter, ledger, budget guard, cache, validation
        |
  strategy/    indicators, rule DSL schema, compiler
  engine/      event loop, fills, costs, portfolio, metrics, manifest
  risk/        sizing, pre-trade gate, portfolio limits
  paper/       24/7 loop over closed bars                       (next)
        |
  api/         FastAPI
  web/         Next.js dashboard                                (next)
```

Rule that keeps the numbers trustworthy: the engine is a pure function of
`(config, data)`. No clock, no network, no randomness inside it. A run manifest
records the strategy hash, universe hash, per-pool candle hash, cost model, risk
config and call count, so `reproduce` can recompute any published number.

## Methodology and honest limits

- A signal is evaluated on a bar close and can only fill at the next bar's open.
- A coarser timeframe is read only after its last base bar has closed.
- A missing bar means no trades. Gaps are flagged and never forward-filled.
- Costs are explicit: fee basis points per side, a flat network fee, and a
  slippage model that rejects orders above a share of bar volume.
- Two account models share one engine. Spot is long only and cannot borrow.
  Margin is a simulated account marked against the same real pool candles: it
  can go long or short, pays a modelled daily rate on what it borrows, and is
  liquidated when equity at a position's adverse extreme falls to maintenance.
  There is no funding rate, no order book and no mark price beyond the pool's own
  close, and no screen presents it as venue data. At one times leverage, long
  only, it reproduces the spot result exactly.
- Splits are time based, and train and out-of-sample results are always shown
  side by side, never blended.
- Known limits today: single-venue fills, bar granularity, and USD candles that
  mix a token's move with SOL's on SOL-quoted pools.

## Reproducibility

Every run is stored with a manifest: the engine version, the strategy document
and its hash, the risk config, the allocation, the universe hash, a hash of the
cached candles, the bar window, the cost model, the git state and the result
hash. `pnpm cli reproduce <runId>` re-reads those candles, refuses if their hash
no longer matches, re-runs the engine and asserts the same result hash. The
engine has no randomness to seed. When the hashes disagree, the command names
the first differing trade or equity point rather than just reporting a mismatch.

A run made from a dirty or uncommitted tree records `code_dirty: true` and no
commit, so a result never claims provenance it does not have.

## Attribution, licence and disclaimer

- Data by CoinGecko.
- Licence: to be added before submission.
- Not financial advice. Nothing here is a promise of future performance.

## Built during the hackathon

All code in this repository was written from 2 December 2026.
