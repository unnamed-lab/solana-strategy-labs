# Paper trading: continuity decision and MVP design

13 December 2026. The [audit](../implementation/PAPER_TRADING_CURRENT_STATE.md)
is the baseline. Only the first section describes the immediate correction.
The remaining sections are requirements for later milestones, not deployed behaviour.

## First decision: preserve the publication boundary

**Approaches.** Keep the shared 0.9.0 refold and publish only the new tail. It
costs CPU proportional to history but preserves indicator warm-up and gives
an independent check of prior results. A wholesale replacement tests value
equality but still destroys recorded rows. A second incremental simulator would
need its own indicator, risk and fill semantics. Neither is suitable.

1. Apply the same settled-candle boundary on initial cache copy and refresh:
   `open_ts + interval_seconds + CLOSE_GRACE_SECONDS <= now`. Reject a start
   if any declared pool has no eligible data. Keep experimental multi-pool
   refresh independent per pool and reject a late backfill if it changes a
   published prefix. Never manufacture a terminal trade.
2. Preserve the first observed version of a session candle. Exact repeats do
   nothing. When a conflicting observation actually reaches paper, retain that
   original and log a deduplicated discrepancy with the pool, candle time and
   fingerprints. Corrections require a separate experiment, never a replacement
   fill. Refresh checks the previous cursor in the shared cache and new bars.
   It does not spend quota refetching the past. The upstream cache can suppress
   corrections before paper sees them. Older corrections are only detected
   if those observations are supplied to the session store again.
3. Treat `paper_bars` as staged input. Invalidate the old verification in the
   same transaction as newly staged bars. A restart may have **zero newly
   fetched** rows while still having unpublished input. Creation stores the
   session, initial snapshot and creation event together. Its first fold remains
   a separate tick so an interrupted start can resume from `starting`.
4. In one publication transaction, compare all previously published trades,
   risk rows and equity points with the corresponding beginning of the complete
   fold. A shorter or altered history is an error, not a reason to truncate.
   Insert only the suffix using the original sequence offsets and timestamps.
   Update the current inventory, lifecycle and heartbeat atomically. Equity's
   last timestamp is the last published mark; the ingestion cursor may be ahead.
5. To verify locally, reopen a copy of the database with the exact engine,
   load `PaperStore.get(id)` and `read_bars(id)` and use `verify_session`.
   Compare the stored and replayed trades, equity, risk and remaining inventory.
   Verification covers the full snapshot, including staged bars. An unpublished
   tail normally gives a mismatch: retry after the tick, never auto-approve.
   Fold outside the SQLite writer lock. Recheck the session and append-only
   input count, compare published rows and save the badge under a single lock.
   A concurrent change returns a retry result without replacing a newer badge.
   On mismatch retain both the failure and original rows. Do not repair by
   deleting history, relabelling the engine or substituting today's prices.

This change needs no migration. The lock serialises local writes, not provider
requests or computation. The store assumes session inputs cannot be rewritten
by another application. It does not turn historical refolds into an incremental
worker or establish exactly-once provider delivery. The worker can still log
repeated stale notices and the feed timestamp can be ahead of published equity.

## Candidate forward session

Use one authenticated owner, one saved `strategy/v1` document at one revision,
one vetted Solana spot pool and native **15m** execution. SOL/USDC is a candidate,
subject to fresh pool provenance and market verification. No public allowlist
entry is implied by a catalogue entry or a passing historical run. Default deny
when network, pool address, base/quote mints, base decimals, USD orientation,
fee assumption, warm-up, provenance or coverage cannot be verified. Reject
synthetic, short, margin, leveraged and unsupported interval requests. The
virtual USD balance must be finite and positive, bounded like historical runs.

Freeze the canonical strategy, hash, owner, saved ID, revision, semantic version,
start boundary, instrument details, interval, risk and costs. Also pin the paper
schema, engine, execution (`prior-bar/v1`) and valuation (`mark-last-close/v1`)
versions. Saved-document edits must have no effect. Use pre-start bars for
indicators only. Start flat at initial cash. The first eligible signal is at
the close of the first interval opening at or after start. Persist this as a
shared engine eligibility input, not a filter over completed trades.

### Causal execution and exposure

- Reuse the [historical execution contract](../execution-integrity.md). Evaluate
  close conditions on completed candles; simulate the following open once that
  candle has settled. Store both the model time/phase and actual observation time.
  A fill is a simulation reconstructed from OHLCV, never an exchange receipt.
- Use the shared risk monitor, sizing and cost model at order time. Apply the
  spot profile, one position, verified lot increment, exposure and loss limits,
  affordability including fees and prior-bar participation. Require a supported
  risk budget and valid levels. Record acceptance, resizing or rejection.
  A rejection has no cash, fee or inventory effect. No spot financing, funding,
  liquidation or short inventory. Volume is a participation proxy, not reserves.
- Cash decreases by bought notional plus fees, increases by sale proceeds less
  fees. Mark inventory at the last accepted close. Net change equals closed PnL
  plus gross open PnL less open fees. Do not deduct slippage twice. Missing
  liquidity leaves inventory and a recorded unresolved exit. Never use the
  completed fill interval's total volume for its opening order.

### Durable state and recovery

Extend existing direct SQL stores and migrations for SQLite and PostgreSQL.
Use versioned, additive changes. Leave old experiments readable with their
original semantics and without fabricated events. Do not mix experimental and
forward sessions in discovery. Proposed storage responsibilities:

| Record | Key and contract |
| --- | --- |
| `paper_sessions` | Immutable inputs plus versioned status, cash, realised PnL, risk state, high water, pending intent, data condition, last processed candle, last successful observation, heartbeat, transition times, reason and failure. Owner/start/ID index for history. Unique active owner across starting, running, paused and stopping. |
| `paper_bars` | Frozen OHLCV once per session/pool/open. Immutable session supplies network and interval. Store source hash and observed time. Unique semantic key: network, pool, interval and UTC opening second within a session. |
| `paper_events` | Append by session and sequence. Add unique event key, market and recorded timestamps, phase, candle identity, kind, relevant order/fill/position/trade ID and structured numeric payload/reason. Deterministic keys use the candle, phase, action and ordinal, or a control request ID. |
| `paper_trades`, `paper_risk_events`, `paper_equity` | Append closed trades, decisions and per-candle marks. Link execution evidence to event IDs. Never edit booked prices, quantities, fees or exit reasons. |
| `paper_positions`, `paper_replay` | Mutable, version-bound read models. Position identity survives marks. Verification describes precisely one processed prefix. |

Journal creation, start, controls, errors, data transitions and discrepancies;
for each new candle journal evaluation, signal, rejection or approval, simulated
order, fill or refusal, fee, position and protection changes as applicable.
Keep one candle copy. An outstanding next-open intent is pending, not a permanent
`unfilledNoBar` just because the current query ended. Record price, side,
quantity, notional, fee and impact for each simulated fill, including open trades.

Fetch outside the write lock. Under a session lock or conditional revision check,
reload ownership, status, expected cursor and pending work. Accept the next
eligible settled candle in order. Write its evidence, changes, mark and cursor
together. On conflict discard the stale computation and reload. On interruption
retry from the last committed cursor. No financial effect is committed twice.
Rebuild on an isolated copy by replaying the frozen inputs, accepted candles
and recorded eligibility/control times with the pinned engine, checking each
mark and ledger key in order. A mismatch blocks further trading on that session.

### Controls, admission and operation

Extend `/api/paper/sessions`, retaining create-and-start as a single transaction.
Use SIWS, the saved-strategy owner mapping, trusted Origin and CSRF on writes.
Scope every query including verification to its owner. Reject guest starts.
Use the existing error envelope: 401 sign-in, 403 invalid guard, 404 unavailable
resource, 409 revision or lifecycle conflict, 422 invalid plan and 429 quota.
Resolve the saved document server-side. Require an owner-scoped request key
and input hash for retried commands. Return the first result for an identical
retry and reject a changed payload. Reserve one active slot, daily starts,
duration, compute and global limits persistently before work. Bound judge use
by the same checks; no browser setting grants entitlement.

Expose owner-scoped list and detail, positions, trades and event pages ordered
by stable sequence with an exclusive cursor and bounded limit. `starting` becomes
`running` or `error`. `pause` disables new exposure, including pending entries;
keep risk-reducing actions eligible. `resume` requires reconciliation and never
enters retroactively during a pause. `stop` blocks entries and requests the
existing kill semantics; remain `stopping` until flat, or terminate with explicitly
unresolved inventory and reason at the duration cap. Terminal sessions cannot
restart. Invalid configuration or incompatible versions require a new session.

**Deployment choice for planning: foreground-bound beta only.** Hosted persistent
capacity has not been verified. A visible authenticated session may request
bounded backend progress. A GET is read-only. The browser supplies no candles,
execution decisions or balances. With no foreground interaction there is no
processing promise, including for stops. On return, reconcile gaps before new
entries. Keep disabled until a server-managed, budgeted feed can supply fresh
data without altering the public historical snapshot. Public clients cannot
trigger arbitrary provider fetches. Do not run the SQLite worker against a
PostgreSQL deployment. An always-on worker requires separate approval and
measured lifetime, lease expiry, fair discovery, bounded concurrency and cost.

Track source and worker health separately. A newly due missing bar is delayed;
age exceeding two intervals from the last accepted open is stale. A gap,
source error, rate limit or stale feed suspends new exposure. Record condition
changes once. Use bounded client retries, respect `Retry-After`, then defer
with backoff. Keep the last mark and inventory and show their age. Reject
unsupported intervals before admission. Resume only on verified consecutive
input and an unchanged publication prefix. Cancel pending new exposure on a gap.
If the missing interval remains unavailable after the bounded recovery window,
fail with the last inventory unresolved and require a new session. No substitute
candles or fill prices.

The [roadmap](../implementation/PAPER_TRADING_ROADMAP.md) gates the Lab and Runs
workflow, operational verification and any public claim.
