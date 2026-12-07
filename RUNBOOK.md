# Runbook

Everything an operator needs, in the order they would need it. Written for one
instance: a single API process and a single paper worker over one SQLite file.
Two replicas would double the rate limits and contend for the write lock, so
scale by making the instance bigger, not by adding one.

Simulation only. Nothing here places an order, and no credential in this
deployment can move funds.

## Deploy

```bash
cp .env.example .env          # fill in the CoinGecko key and a session secret
docker compose up --build -d
curl -s localhost:8000/api/health
```

The health check answers `{status, mode, engine_version, time}`. `mode` is always
`live`, because this service only ever reads the real cache; `status` is
`degraded` when the database probe fails.

The container runs as an unprivileged user and keeps its database in the
`lab-data` volume at `/data/strategy-lab.sqlite`. The database is the only state:
deleting the volume deletes the runs, the paper sessions and the anchors, and
rebuilding them costs CoinGecko calls.

### Without Docker

```bash
pnpm setup                                   # .venv plus the package in editable mode
pnpm api                                     # uvicorn on :8000
pnpm worker                                  # a tick every ten seconds
```

## Seed the data a demo needs

The public app never fetches arbitrary CoinGecko data. Seeding is an operator
action, and it prints the call plan before it spends anything:

```bash
pnpm universe -- --days 90                     # dry run
pnpm universe -- --days 90 --yes               # freeze a universe
pnpm seed -- --pool <address> --tf 15m --days 30          # dry run
pnpm seed -- --pool <address> --tf 15m --days 30 --yes
pnpm budget                                    # what the ledger says
```

Only settled bars are stored, a second seed of the same pools costs zero calls,
and a range is capped at six months per request.

## Rotate the CoinGecko key

1. Create the new key in the CoinGecko dashboard.
2. Update `COINGECKO_API_KEY` in `.env` (or the host's secret store).
3. `docker compose up -d api worker` so both processes reload it.
4. `pnpm budget` and confirm the ledger still writes rows under the new key.
5. Revoke the old key in the dashboard.

Never put the key in the repository, in a screenshot, in the video or in a chat
message. `.env` is gitignored and `scripts/secret_scan.py` runs in CI on every
tracked file.

## Restore the cache

The database is the cache: bars, runs, universes, paper sessions and anchors.
Back it up with a copy of the volume, and take the copy while the worker is
stopped so the WAL is quiet.

```bash
docker compose stop worker
docker run --rm -v solana-strategy-lab_lab-data:/data -v "$PWD":/backup \
  alpine tar czf /backup/lab-$(date +%F).tar.gz -C /data .
docker compose start worker
```

Restoring is the reverse, then `curl localhost:8000/api/health`. A restored
database keeps every run's manifest, so `pnpm cli reproduce <runId>` still proves
a stored result after a move.

## Stop, pause or kill a paper session

The Paper screen does this with buttons; the same calls work from a shell.

```bash
curl -s localhost:8000/api/paper/sessions/current            # what is running
curl -sX POST localhost:8000/api/paper/sessions/<id>/pause   # stop new entries
curl -sX POST localhost:8000/api/paper/sessions/<id>/resume
curl -sX POST localhost:8000/api/paper/sessions/<id>/kill    # flatten at the next open
curl -sX POST localhost:8000/api/paper/sessions/<id>/verify  # recompute and compare
```

A kill is terminal for the session. It closes every open position at the first
open after the request, through the normal exit cost, and it never invents a
price: a pool with no bar after the kill closes on its own next bar. The worker
keeps ticking a killed session until that close has landed.

## When the feed is stale

The banner appears when the newest stored bar is older than twice the base
timeframe. The session keeps its position and takes no new entry; it does not
invent bars. Fix it by letting the worker fetch, or by seeding the pools again:

```bash
pnpm seed -- --pool <address> --tf 15m --days 7 --yes
```

If the calls fail, check `pnpm budget` first: past the soft limit the client asks
for confirmation before bulk work, and past the hard limit it refuses everything
that is not essential. The reserve is for the demo and the judges.

## Deploy behind a proxy

Set `TRUST_PROXY=true` only when a proxy you control is in front of the service,
because the rate limiter keys on the first `X-Forwarded-For` entry. Set
`WEB_ORIGIN` to the site's real origin with its scheme; `https://` turns on HSTS
and the secure cookie flag. `SIWS_DOMAIN` must be the exact host the wallet
displays (for example `lab.example.com`), or a signature that looked fine in the
wallet will be refused.

## Anchor a result

1. Sign in with a wallet, run a backtest from the Lab.
2. The anchor button calls `POST /api/anchor/prepare` and gets one memo.
3. The wallet signs and sends one SPL Memo instruction with it.
4. `POST /api/anchor/confirm` reads the transaction back and stores the
   signature only if the memo matches.
5. `GET /api/anchor/verify/<signature>?cluster=` recomputes the run and reports
   match or mismatch, with an explorer link.

The deployment is pinned to one cluster. To anchor on mainnet, set
`SOLANA_NETWORK=mainnet-beta` and `SOLANA_RPC_URL` to a mainnet endpoint, restart,
do the anchor, then set them back. A request for a cluster the deployment is not
configured for is refused rather than sent to a public node.

## Upgrade

```bash
git pull
docker compose up --build -d
```

The schema is additive (`CREATE TABLE IF NOT EXISTS`), so an upgrade does not
drop a run. `reproduce` refuses a run whose engine version or candles no longer
match, which is a refusal rather than a silent recompute.

## What to check when something looks wrong

| Symptom | First check |
| --- | --- |
| `/api/health` says `degraded` | the volume is mounted and writable by uid 10001 |
| Every request is 429 | the limiter is per process; restart, and check `TRUST_PROXY` |
| A paper session shows `STALE_FEED` | the worker is running and the pools have new bars |
| `verify` says false | the stored result was edited, or the candles changed |
| `reproduce` refuses | same, plus the engine version: a new engine is a new hash |
| Sign-in is refused | `SIWS_DOMAIN` must match the host the wallet shows |
| Anchor confirm says 404 | the node has not confirmed the transaction yet |
