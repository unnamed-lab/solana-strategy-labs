# Runbook

**Public evaluation:** follow [the PostgreSQL runbook](docs/deployment/PUBLIC_ACCESS_ARCHITECTURE.md), [migration and recovery](docs/deployment/SUPABASE_MIGRATION_PLAN.md) and [judge checklist](docs/deployment/JUDGE_ACCESS_PLAN.md). The SQLite service and paper worker below are for the separate local workflow.

Pip guards the budget and explains the operator path. Cache first, network last.

![Operator path from empty clone to demo, explained by Pip](docs/submission/graphics/infographic-operator-path.png)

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
pnpm --dir web install --frozen-lockfile     # separate terminal
pnpm --dir web dev                           # browser on :3000/lab
```

## Seed the data a demo needs

### Public users do not run ingestion commands

Engine 0.9.0 changes participation, exit execution and terminal valuation. Old
results remain immutable. Current `reproduce` explicitly refuses a different
engine version rather than silently recomputing under the new fill semantics.
For historical reproduction, use the original engine build and the stored
inputs. Create a new run for corrected fills; never replace an old result hash.

Visitors use the deployed browser UI. The administrator prepares market history
in the server's persistent database using the private tools below. A local import
does not populate a different deployed database. Ship the service with verified
coverage for the advertised pools and intervals, then maintain that coverage.

In Lab, open the cached experiment when available. In New Strategy, visitors
can use **View available history**, explicitly select
cached dates, validate, save and run. Calendar-month requests end at the latest
settled interval, so an older cache can leave an unfetched trailing range. The UI
must refuse that request, not invent candles. Choosing the available range is an
explicit alternative, not an automatic shortening of the original request.

There is no new general history-refresh scheduler or public ingestion queue in
this change. The existing paper worker is not a catalogue-wide refresh service.
Until a bounded maintenance scheduler is implemented, arrange administrator
refreshes using the private tooling and review each dry-run budget. Do not expose
an arbitrary import endpoint or give visitors the server's provider key.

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

## Experimental backend only: stop, pause or kill a paper session

There is no supported Paper screen. `pnpm worker` is optional and can consume
provider quota. These route examples require the authorised session context.

```bash
curl -s localhost:8000/api/paper/sessions/current            # what is running
curl -sX POST localhost:8000/api/paper/sessions/<id>/pause   # pause all processing
curl -sX POST localhost:8000/api/paper/sessions/<id>/resume
curl -sX POST localhost:8000/api/paper/sessions/<id>/kill    # request flattening
curl -sX POST localhost:8000/api/paper/sessions/<id>/verify  # recompute and compare
```

A kill blocks entries. An exit requires capacity and a new bar. Check remaining
positions rather than treating a killed session as flat. Keep old sessions on
their original build. Late backfills that change a published prefix require a
separate experiment. On resume the experimental worker catches up on missed
bars. It does not manage stops while paused. See the [continuity decision](docs/architecture/PAPER_TRADING_DESIGN.md)
for the distinction between stored bars and published account history.

## When the feed is stale

The experimental API reports stale when the newest stored bar's opening time
is older than twice the base timeframe. This can include the settlement grace
period. The flag is computed after simulation and does not enforce an entry
halt. Check each pool, the worker heartbeat and the provider budget before any
operator refresh. A dry run shows the intended work:

```bash
pnpm seed -- --pool <address> --tf 15m --days 7
```

Check `pnpm budget` first. The hard limit also applies to essential refreshes.
Re-seeding the shared cache does not replace a session's accepted bars. If a
discrepancy persists, preserve the original and investigate in a separate session.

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
