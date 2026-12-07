# Plan: M6 paper trading, M7 wallet and anchor, M8 hardening

Written 7 Dec 2026. Target: all three landed and pushed by the end of 8 Dec,
leaving 9 Dec for the submission package. Ordered by dependency, not by size.

Read `AGENTS.md` sections 4, 6.7, 6.8 and 8 first. This file says how those are
built, in which order, and what gets cut if the clock runs out.

## Shape of the work

M6 is the biggest, so it goes first and is split so that every slice ends with a
green `pnpm check` and a commit. M7 depends on nothing in M6 and could run in
parallel, but one agent does them in sequence, wallet second because the anchor
proof needs a stored run and a page to view it.

| Milestone | Slice | Ends with |
| --- | --- | --- |
| M6a | Kill switch in the engine | `kill_at_ts` flattens at the next open, `KILLED` event, tests |
| M6b | Paper tables and the session store | create, read, list, events, one transaction per write |
| M6c | Bar sync and the fold | a tick ingests closed bars, folds them, rewrites derived rows |
| M6d | Routes and the worker | create/current/events/pause/kill/verify, `pnpm worker` |
| M6e | Restart, duplicates, replay parity | the three acceptance tests from AGENTS 8.9 |
| M7a | SIWS nonce, verify, session | signed cookie, five rejection tests |
| M7b | Saved strategies per address | owner column used, IDOR test |
| M7c | Anchor prepare, confirm, verify | memo determinism, mismatch test, explorer link |
| M7d | Real anchors | one devnet and one mainnet signature recorded |
| M8a | Rate limits and security headers | write routes limited, headers set, tests |
| M8b | Deploy and runbook | Dockerfile, health check, `RUNBOOK.md` |
| M8c | Reviews and fixes | security, test-gap and accessibility passes |

## M6: paper trading

The decision that shapes everything: **a paper session is a fold over its own
stored bars, recomputed each tick, not an incremental state machine.** The engine
is already a pure fold with no randomness, so recomputing it over the session's
bar snapshot is the same function the backtester runs. That is what makes the
three acceptance tests true by construction instead of by careful bookkeeping:
a restart changes nothing, a tick run twice changes nothing, and replay parity is
exact because replay is the same call. The cost is a recompute per tick, a few
hundred milliseconds over a few thousand bars, once every 15 minutes.

Bars are snapshotted into `paper_bars` at ingest, so re-seeding the shared cache
can never rewrite a session's history after the fact.

- **M6a kill switch.** `BacktestConfig.kill_at_ts: int | None`. At the first bar
  at or after it, close every open position at that bar's open through
  `CostModel.sell_price` / `cover_price`, reason `riskHalt`, record the intent and
  the exit, set `KILLED`, block entries from that bar on. In a portfolio, a pool
  with no bar at that timestamp is closed on its own next bar, as liquidation
  already does. Default `None`, so every existing run keeps its hash.
- **M6b tables.** `paper_sessions`, `paper_bars`, `paper_equity`, `paper_trades`,
  `paper_events`, `paper_replay`. One row per session holds the config document
  (strategy, risk, costs, market model, pools), status, timestamps and counters.
  `paper_bars` is keyed `(session_id, pool_id, ts)`, so a duplicate bar is
  impossible rather than merely unlikely.
- **M6c sync and fold.** `paper/sync.py` asks the data client for closed bars the
  session is missing, per pool, respecting the budget guard; it copies rows into
  `paper_bars` and never touches the shared `candles` table. `paper/fold.py` runs
  `run_portfolio` (or `run_backtest` for one pool) over the snapshot and returns
  trades, equity, the final state and the events. `paper/tick.py` writes them in
  one transaction and advances `last_tick_at`.
- **M6d routes.** `POST /api/paper/sessions`, `GET /api/paper/sessions/current`,
  `GET .../current/events`, `POST /api/paper/sessions/{id}/pause`,
  `POST .../kill`, `POST .../verify`. `pnpm worker` loops every 10 seconds over
  running sessions and does one tick each. Pause stops new entries and keeps
  managing stops; kill flattens once and is terminal.
- **M6e proof.** Restart mid-session equals an uninterrupted session, a repeated
  tick writes no duplicate bars, and `verify` recomputes the fold and compares
  trades, equity and events hash for hash.

Not doing in v1, and why: WebSocket-built bars (REST is the source of truth and
the display can poll), partial exits, adding to a position, a pending order book.

## M7: wallet and anchor

- **M7a SIWS.** `auth/nonce.py` stores `(nonce, address, expires_at)` and burns it
  on use; `auth/siws.py` builds and validates the Sign In With Solana message and
  verifies the ed25519 signature against the address. Session is a random token,
  sha256 stored, httpOnly SameSite=Lax cookie, 7 day expiry. Rejections: wrong
  domain, expired nonce, replayed nonce, tampered signature, and any message that
  parses as a serialised transaction.
- **M7b saved strategies.** `strategies` table with `owner`; create, list, delete,
  owner-scoped. Anonymous use still works. IDOR test: another address cannot read
  or delete someone else's strategy.
- **M7c anchor.** `anchor/memo.py` builds `sslab:v1:<run id prefix>:<hash prefix>`
  deterministically. `POST /api/anchor/prepare` returns memo, memo program id and
  cluster; `POST /api/anchor/confirm` stores the signature; `GET
  /api/anchor/verify/{signature}` fetches the transaction over RPC, reads the
  memo, recomputes the stored run's hash, and reports match or mismatch with an
  explorer URL. New `ingest/rpc.py`, allowlisted to the configured RPC host.
- **M7d real anchors.** One devnet transaction through a wallet, then one mainnet
  transaction for the demo run. The signature goes in the README and the video.
  Signing happens in the wallet; the server never holds a key.

## M8: hardening and ship

- **M8a.** In-process sliding-window rate limit on every write route, keyed by
  address when signed in and by IP otherwise. Security headers middleware
  (CSP, HSTS, nosniff, frame-ancestors none, referrer policy). No stack traces or
  paths in error bodies.
- **M8b.** Dockerfile, `/api/health` already reports the probe, `RUNBOOK.md`
  (deploy, rotate the key, restore the cache, kill a session), and a single
  documented start command. Deploy needs a host decision from the human.
- **M8c.** Parallel review passes: security (IDOR, XSS in pool names, secrets in
  the bundle), test-gap, accessibility on whatever UI exists. Fix what is found.

## Order and cut line

Day one: M6a, M6b, M6c, M6d, M6e. Day two: M7a to M7d, then M8a and M8b.

If the clock runs out, the cut order is M8c, then M7b, then M8b's deploy, then
M6d's worker loop (the routes and the fold still let a judge create a session and
tick it by hand). M6e and M7a are never cut: they are the claims the demo rests on.

## Risk register

| Risk | Mitigation |
| --- | --- |
| Recompute-per-tick is slow on a 30 day session | Cap the backfill window, measure, and fall back to a shorter window rather than an incremental engine |
| Live bars arrive late, so a tick sees a bar twice | `paper_bars` primary key makes a duplicate a no-op; the fold is idempotent |
| A kill mid-fold changes the equity curve of an existing run | `kill_at_ts` defaults to `None` and is not in `result_hash`; a parity test pins it |
| RPC outages at demo time | The verify page reports the fetch failure plainly and the stored signature still proves the transaction exists |
| Wallet signature format differs between wallets | Verify the raw message bytes, not a parsed structure, and test with a real Phantom signature |
| Two days is not enough | The cut line above, and every slice is committed green so nothing is half-finished |
