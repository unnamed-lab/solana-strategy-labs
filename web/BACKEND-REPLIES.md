# Backend replies to `BACKEND-REQUESTS.md`

Written 7 Dec 2026 by the backend lane. Use this with the request list: every
route in it now exists on the Python service, and this file says what each one
returns, what it refuses, and where the web contract still disagrees with the
engine. Nothing here changes a `.ts` file; the schema changes are yours to make.

## What is live now

`pnpm api` serves all of these. Everything reads the local cache or the run
registry, so a screen can render with no network and no CoinGecko call.

| Route | Notes |
| --- | --- |
| `GET /api/health` | `{status, mode, engine_version, time}`. `mode` is always `live` and `status` is `degraded` only when the database probe fails. |
| `POST /api/runs` | Synchronous. Returns `{run_id, status: "succeeded"}` when the run is stored. |
| `GET /api/runs?limit=&offset=` | `{runs: [...]}` in the summary shape below. |
| `GET /api/runs/{id}` | `{run_id, manifest, result}`, both verbatim from the store. |
| `GET /api/runs/{id}/status` | Always `succeeded` for a stored run. It exists for a polling client, not because anything is queued. |
| `GET /api/runs/{id}/trades?limit=&offset=` | `{run_id, total, truncated, trades}`. |
| `GET /api/runs/{id}/equity?max_points=` | `{run_id, downsampled, points}`. Every kept point is a real bar and the last point is always the real last bar. |
| `GET /api/runs/{id}/intents` | `{run_id, intents}`. |
| `GET /api/runs/{id}/risk-events` | `{run_id, state, events}`. Real halt rows; see below. |
| `POST` and `GET /api/runs/{id}/reproduce` | `{run_id, match, stored_hash, replayed_hash, first_difference, message}`. Both verbs, so the client can keep calling it as a POST. |
| `GET /api/runs/{id}/export?format=csv\|json` | `{run_id, format, filename, content_type, body}`. The CSV is the trade table, built from the stored payload. |
| `GET /api/runs/{id}/export/equity` | The same envelope for the marked curve. |
| `GET /api/indicators` | `{provenance, indicators}` from the engine's registry, `component_outputs` included. |
| `GET /api/risk-presets` | `{provenance, presets}` with `id`, `name`, `description` and a validated `RiskConfig` per preset. |
| `GET /api/universes?limit=` | `{provenance, universes}` with `alive` and `dead` per universe. |
| `GET /api/universe?universe_id=` | The frozen universe and its pools, each with `last_bar_ts`, `status` and `died_at`. The latest universe when no id is given. |
| `GET /api/pools?timeframe=` | `{provenance, pools}` with `last_bar_ts`, `status` and `died_at`. |
| `GET /api/pools/{id}/candles?timeframe=&start=&end=&limit=` | `{provenance, pool_id, timeframe, candles}`. Closed bars only, oldest first, gaps kept as gaps. |

Errors use the contract envelope: `{"error": {code, message, field_errors:
[{path, message}]}}`. Codes in use are `validation_error`, `not_implemented`,
`not_found`, `no_data`, `run_refused`, `incomplete_universe` and `corrupt_run`.
A validation failure from FastAPI keeps the field path without the `body` prefix,
so `strategy.entry` arrives as `strategy.entry`.

## Proof it is the same engine

A run created over HTTP on the demo's 23 real pools, with the committed
`ema-crossover` fixture at 3x, produced result hash `714c03a61abf` exactly: the
same hash the CLI produced on 7 Dec (`run_6b3af3662526a887` for the CLI,
`run_b3c25abe06342d5a` for the API), and `POST /api/runs/{id}/reproduce` then
answered `match: true`. The two entry points cannot drift, because both call
`engine/runner`. The engine is 0.8.0, which added the halt state machine, so the
hash differs from the 0.7.0 run of the same data: the numbers did not move, the
engine version is part of the hash.

## Where the contract still disagrees with the engine

These are the only remaining blockers for live mode, in the order they bite.

1. **`fixture` is required on documents that describe real data.**
   `UniverseDocumentSchema`, `UniversesListSchema`, `PoolsDocumentSchema`,
   `CandleSeriesSchema`, `RiskPresetsDocumentSchema` and `RunsListSchema` all
   require `FixtureProvenanceSchema`, whose only accepted value is
   `synthetic, generated YYYY-MM-DD by <script>`. Live candles are real CoinGecko
   bars and cannot honestly carry that string, so the backend sends a
   `provenance` string instead and no `fixture` field. `RunsListResponseSchema`
   in `api.ts` already has the right shape and is presumably the intended target.
   Suggested fix: make `fixture` optional on all of them, or accept a union of
   the synthetic marker and a live provenance string.

2. **`AllocationDocumentSchema` is stricter than the manifest.**
   A portfolio run's `allocation` carries `declaration` (the order the caller
   declared) and `symbols` (the base token per pool, which the correlated-group
   limit needs). Both are in the stored manifest and must stay there: they are
   part of the risk config's inputs. The schema forbids them, so every portfolio
   run fails `RunManifestSchema`. Suggested fix: add
   `declaration: z.array(z.string()).optional()` and
   `symbols: z.record(z.string(), z.string().nullable()).optional()`.

3. **`_proposed` on risk presets.**
   `RiskPresetsDocumentSchema` requires `_proposed: "placeholder, not engine
   output"`. Each preset is a real `RiskConfig` the engine accepts as written, so
   the marker would be false. It is sent without it.

4. **`margin_mode` defaults to `isolated`, which is always refused.**
   Only cross-margin is modelled, so a margin request (`leverage > 1` or
   `direction: both`) with `margin_mode: "isolated"` gets a 422 that names the
   field. Either default the ticket to `cross`, or ask the user, but a silent
   fallback would report a different account from the one requested.

## Behaviour you can rely on

- **Market model.** `leverage == 1` and `direction == "long"` is a spot account.
  Anything else is a cross-margin account with `max_leverage = leverage` and
  `allow_short = (direction == "both")`. The request's `leverage` and
  `direction` overwrite the same fields in a supplied `risk` document, so there
  is one number and one place it comes from. The manifest shows the effective
  values, and `RunSummary.direction` and `leverage` are read back from it.
- **`RunSummary.leverage` is the configured maximum**, not a realised average. A
  3x run that never borrowed still reports 3. The realised borrowing is in the
  trades and in `financing_usd`. If the Lab needs the effective number per trade,
  say so and it becomes a per-run metric.
- **`universe_id` is matched by pool set, not by hash.** A run hashes its pools
  its own way, so its `universe_hash` is never the frozen universe's hash. The
  run is linked to a universe only when exactly one frozen universe has the same
  pool set; otherwise it is `null`, because naming one of two identical universes
  would be a guess.
- **`risk-events` now carries real rows.** The engine enforces the daily loss
  limit, the weekly loss limit and the drawdown halt, and logs every decision with
  `rule`, `observed`, `limit`, `action` and `state_after`. `state` is the state the
  run ended in, read from the last event; a run that never halted returns `ACTIVE`
  with an empty list. Two states are deliberately absent from backtests:
  `STALE_FEED` and `KILLED` belong to the paper loop, so a backtest never reports
  them. A run stored before engine 0.8.0 returns `state: null`, because its engine
  never evaluated a halt and claiming `ACTIVE` would credit it with a check it
  never made. A refused entry appears twice on purpose: once as a `skippedHalted`
  intent in `/intents`, and once in the run's `risk_events`.
- **`anchored` is false and `anchor_signature` is null** on every summary: no
  transaction has been anchored yet. M7 replaces this with a lookup.
- **Three requests are refused** rather than silently changed: `direction:
  "short"` (the DSL always evaluates the long entry group, so a short-only
  account needs a different DSL), `margin_mode: "isolated"` (only cross-margin is
  modelled), and `label` (no column stores it, so accepting it would drop what
  the user typed).
- **A run needs cached bars.** Every requested pool must have bars at the
  strategy's base timeframe, or the request fails with `no_data` naming the
  pools. Use `GET /api/pools?timeframe=15m` to show which pools are ready.
- **`POST /api/runs` is synchronous** and takes a second or two for one pool and
  a few seconds for a 23-pool portfolio. There is no queue and no job id to poll
  before `succeeded`.
- **Pool ids.** Both `solana_<address>` and the bare address are accepted in
  `pool_ids`; everything returned uses the bare address, which is the canonical
  id in the cache.

## Wiring the backend to the frontend

The order below is the one that finds integration bugs while there is still time
to fix them. Step 3 is the flip; it should happen as soon as the anchor routes
exist, not after hardening.

1. **Backend routes complete.** After the anchor work, all 26 paths in
   `web/lib/api/client.ts` exist: health, runs (8), universes (2), pools (2),
   indicators, risk presets, paper (5), auth (3), anchor (3). Nothing is stubbed
   and nothing returns a placeholder fixture.
2. **Contract widening, on the web side.** Four changes unblock live mode:
   - `fixture` optional on the reference documents (universe, universes, pools,
     candles, indicators, risk presets, runs list). Live data cannot honestly
     carry the synthetic marker.
   - `AllocationDocumentSchema` allows `declaration` and `symbols`, which the
     manifest needs for the correlated-group limit.
   - The paper document carries `financing_accrued_usd` and a position row with
     `mark_price`, `unrealised_pnl_usd`, `stop_price`, `target_price`,
     `borrowed_usd`, `financing_usd`. It carries `funding: {model: "none"}`
     because a pool-margin account has no funding payment.
   - `_proposed` is dropped from the risk presets, which are real configs.
3. **Environment and processes.** Backend: `pnpm api` on :8000 with
   `WEB_ORIGIN=http://localhost:3000`, `SIWS_DOMAIN=localhost:3000`,
   `SOLANA_RPC_URL`, and `DB_PATH` pointing at the seeded database. Web:
   `API_BASE_URL=http://localhost:8000` and the live mode switch. CORS already
   allows the web origin with credentials.
4. **Cookies through the proxy.** If browser code calls the web app's own
   `/api/*` routes and those proxy to the backend, the proxy has to forward the
   incoming `Cookie` header and return `Set-Cookie` unchanged. The session cookie
   is `sslab_session`, httpOnly, SameSite=Lax, so a proxy that drops headers
   makes sign-in look like it silently failed.
5. **One pass on the real stack**, in this order: health, run a backtest from the
   Lab, open Runs, open Universe, create a paper session, pause and kill it,
   verify it, sign in with a devnet wallet, anchor a run, open the verify route.

### Auth in one paragraph

`POST /api/auth/nonce {address}` returns a message to sign. The server stores it
with the nonce and only ever accepts those exact bytes back, so an edited domain
or address is refused as unknown rather than parsed leniently. `POST
/api/auth/verify {address, signature, message}` checks an ed25519 signature over
the message against the address as a public key, burns the nonce, and sets the
cookie. The signature must be base64. `GET /api/auth/session` answers
`{address: null, expires_at: null}` when nobody is signed in; it never 401s, so a
screen can render the signed-out state without an error path. Sessions last seven
days and only the sha256 of the token is stored.

## The anchor UI, which is yours

The three routes are live and tested against a mocked node. What remains is a
button in the browser, and it is small: one memo instruction, no amount, no
token, no program of ours.

```ts
// 1. prepare, with the session cookie
const prepared = await post("/api/anchor/prepare", { run_id, cluster: "devnet" });
// { memo, memo_program_id, cluster, result_hash }

// 2. one instruction, signed by the wallet
const connection = new Connection(rpcUrl, "confirmed");
const { blockhash } = await connection.getLatestBlockhash();
const memo = new Transaction().add(
  new TransactionInstruction({
    keys: [{ pubkey: wallet.publicKey, isSigner: true, isWritable: false }],
    programId: new PublicKey(prepared.memo_program_id),
    data: Buffer.from(prepared.memo, "utf-8"),
  }),
);
memo.recentBlockhash = blockhash;
memo.feePayer = wallet.publicKey;
const signature = await wallet.signAndSendTransaction(memo);

// 3. confirm, so the server reads it back from the chain before believing it
await post("/api/anchor/confirm", { run_id, signature, cluster: "devnet" });
```

`confirm` fetches the transaction from the node and refuses unless the memo is
exactly the run's expected memo, so the server never trusts the client's word.
`GET /api/anchor/verify/{signature}?cluster=` is public and renders the proof:
the memo, the stored hash, the recomputed hash and an explorer link.

Two things to know. The memo is short on purpose (`sslab:v1:<run>:<hash32>`), so
the transaction is one signature and a few lamports. And the deployment is
pinned to one cluster: a `mainnet-beta` request against a devnet-configured
server answers 409 rather than reaching a node nobody allowlisted. For the demo
we flip `SOLANA_NETWORK` and `SOLANA_RPC_URL` for the mainnet anchor, then back.
