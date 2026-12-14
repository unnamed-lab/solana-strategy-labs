# Paper trading implementation plan

**Goal:** Preserve the history of simulated trades before adding a forward session to Lab and Runs.

**Architecture:** Reuse Strategy Lab's Python engine, REST ingestion and server-owned SQL stores. Publish only new results from the shared fold. Keep access restricted until the product gates below pass.

**Stack:** FastAPI, SQLite locally, existing PostgreSQL adapter for the hosted path, Next.js and Zod. [Design](../architecture/PAPER_TRADING_DESIGN.md) · [Test plan](PAPER_TRADING_TEST_PLAN.md)

## M0: evidence and first correction

- [x] Compare `970116c` with the actual working tree. The [audit](PAPER_TRADING_CURRENT_STATE.md) records the changing `poolEnded` exit on 0.8.0 and the already-correct terminal mark on 0.9.0. Independent traces covered data, deployment, identity and web contracts.
- [x] Baseline offline checks: 115 tick, store and execution tests plus 20 API tests passed when split after a 120-second combined timeout. Starlette emitted an httpx deprecation warning. No live API calls, schema or deployment changes.

### Task 1: Preserve the published history

- [x] `paper/store.py` now validates the entire published history and appends only new rows. `paper/tick.py` checks current lifecycle and staged input before publishing. `backend/tests/test_paper_store.py` and `test_paper_tick.py` protect the original database rows, including simulated fills and fees, under append and retry.
- [x] Bar staging invalidates verification transactionally. A repeated discrepancy records one feed warning with the original and observed hashes. Tests cover reopening between staging and publication and rollback at the final heartbeat write.
- [x] `paper/service.py` and `paper/sync.py` share the settled cache boundary. `backend/tests/test_paper_api.py` uses a fixed paper clock and the actual worker with synthetic cache updates, a connection restart, duplicate input and pause/resume.
- [x] Ran the [offline checks](PAPER_TRADING_TEST_PLAN.md#checks), reviewed the diff and recorded the outcomes below. No historical engine change or migration is required for this correction. The repository-wide gate is still blocked.

Independent reviews identified a race between verification and a changed trade,
an older failing worker overwriting a newer control, staging after a pause, and
an interrupted creation leaving a session without bars. Each failed in an
isolated regression before the follow-up changes to `paper/service.py`,
`paper/sync.py` and `worker.py`. The initial session and its bars now commit
together. Verification compares the four published sets inside its write
transaction. A stale worker checks the session again before staging or recording
a failure. See [operating limits](../../RUNBOOK.md#when-the-feed-is-stale).

The code paths above are relative to `backend/src/strategy_lab/` unless
qualified. Documentation changes comprise the four paper documents, the
runbook and the project decisions, progress and planning notes.

### Local verification, 13 December 2026

- **148 passed** across `test_paper_api.py`, `test_paper_tick.py`,
  `test_paper_store.py` and `test_execution_integrity.py`. Includes the five
  follow-up failures above, the final heartbeat rollback, unchanged slippage
  and correction deduplication across database reopens. One existing
  Starlette/httpx deprecation warning.
- Separate offline process checks used fresh temporary SQLite files. Five new
  Python processes ran `tick_all` with the cache-only stub over prefixes of
  6, 7, 7, 8 and 8 bars. Counts added were 6, 1, 0, 1 and 0. The number of
  closed trades was 0, 1, 1, 1 and 1. All stored trades, equity, open positions
  and risk rows matched the uninterrupted fold each time. Two FastAPI
  `TestClient` processes also observed the same paused session ID, equity
  and last candle on either side of an application restart. This only checks
  the local experimental API, whose current-session read is still global.
- `pnpm lint` passed (207 files formatted), `pnpm typecheck` passed (201
  sources), `scripts/check_boundaries.py` passed, and all four paper documents'
  local links and anchors resolved. No provider, browser or staging acceptance
  is claimed for this backend correction.
- **Repository gate blocked:** `pnpm check` passed all 1,846 backend tests
  with the same deprecation warning. Secret and architectural boundary scans
  passed. Web TypeScript then stopped at `web/tests/lab/synthetic-replay.test.ts:182`
  (TS2353: `confirmed` is absent from `SyntheticVisibility`). This separate
  synthetic replay work is outside the paper change. Web lint, Vitest and the
  Next.js build were not reached. No release or commit.

### Task 2: Forward state and journal (M1)

- [x] Preserve v4 import compatibility; migrate a copy, reopen, validate old experiments and exercise rollback. Rehearse on a disposable PostgreSQL database. Done 14 Dec: SQLite and PostgreSQL 17 drills pass, including older v4 layouts missing nullable columns and a populated forward-session restore.
- [x] Pin the owner, saved revision, instrument, cost and engine versions. Start flat with verified warm-up only, never via experimental discovery. Done 14 Dec, covered by the forward-session tests.
- [x] Write stable, immutable event and observation identities alongside each change. Test competing starts, controls, request retries and partial writes. Done 14 Dec: competing starts and controls, owner-scoped retries, fault-injected last writes, session-scoped fill identity and keyed corrections all pass.
- [x] Run `python -m pytest backend/tests/test_paper_forward.py backend/tests/test_paper_store.py backend/tests/test_paper_tick.py backend/tests/test_paper_api.py backend/tests/test_execution_integrity.py -o addopts= -q`. Expect only passes, review and record the repository gate separately. Done 14 Dec: 184 passed, independent review ready-to-commit; the affected suites reran green after the review fixes, and the full `pnpm check` passed (1,924 backend, 1,073 web, production build) with the final fixes covered by those focused reruns and drills.

## Remaining release gates

Each row requires a changed-file record, executed checks and outcomes, known
limits, database changes and hosting requirements before closing the milestone.

| Milestone | Work and acceptance | Dependencies |
| --- | --- | --- |
| 1. State and events | Extend `store.py` and `paper/{models,store,service}.py` for owner/saved revision, frozen instrument and costs, transactional start, status versions and uniquely keyed execution events. Reopen a migrated copy and compare the original sessions. | Additive SQLite and PostgreSQL schema and restore rehearsal. |
| 2. Processing | Extend `paper/{fold,tick}.py` and the shared engine eligibility inputs. Warm up without pre-start trades. Gate stale/paused entries while managing exits. Record pending intents, risk, fills, fees, inventory versions, failed exits and last processed candle. Rebuild from accepted candles and controls. | Pinned engine and event versions, bounded refolds, concurrency tests. |
| 3. Data and operation | Verify one Solana spot pool, lot scale, fee model and native 15m coverage. Use existing ingestion and server budget. Distinguish delayed, stale, missing, invalid, cached and rate-limited observations. Test bounded foreground progress, recovery and shutdown. | Operator-supported supply of fresh data. Hosted snapshot is currently immutable. No proven always-on plan. |
| 4. Private API | Extend `api/paper.py`, `api/schemas.py` and existing admission and guard code. Validate saved strategy ownership and revision, idempotency, list/detail, stop, positions, trades and paginated events. Enforce persistent per-owner and global quotas. | Owner index, active slot, daily and work limits. Keep restricted router off until safe. |
| 5. Product workflow | `ResearchLab` preflight: saved version, pool, interval, availability, virtual equity, risks, costs and simulation limits. Extend `RunsScreen` with separate paper results and contextual detail, not the Lab ticket. Reuse the chart for simulated fills and levels. Show actual equity, PnL, fees, positions, feed age, event pages and controls. | Same-origin server proxy and matching Zod contracts, six-page navigation, real persisted state and an explicit foreground limitation. |
| 6. Regression and load | Run financial, lifecycle, fault, concurrent writer, API and browser suites on isolated databases. Measure processing latency, request limits, memory and provider budget under overlapping sessions. | Cache-only sandbox and a disposable PostgreSQL database. |
| 7. Controlled release | Exercise a bounded staging session end to end with an authorised real feed. Record cost, delivery lag, downtime, restart, restore and rollback. Verify all definition-of-done items before changing product copy. | Staging access, approved provider budget and hosting evidence. Blocked today. |

After MVP, separately evaluate an always-on scheduler, multi-account or
portfolio orchestration, autonomous AI and a marketplace. Real execution is
outside this simulation product. No deposits or private-key handling.
