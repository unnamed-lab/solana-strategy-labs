# Public evaluation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Run the existing simulator on durable data under finite, owner-scoped access.

**Architecture:** Keep API-owned SQL and SIWS. Use PostgreSQL for hosted access, SQLite only locally. Use the original runner, a synchronous bounded admission path and cache-only demo.

**Tech Stack:** Python 3.12+, FastAPI, Psycopg 3, PostgreSQL 17, Next 16 and Zod.

**Spec:** `docs/deployment/PUBLIC_ACCESS_ARCHITECTURE.md` and linked policies.

## Global Constraints

No real provider calls, live deployment, destructive migration, staging existing edits or commits. The current handoff requires preserving uncommitted work. Record test outcomes and review each slice in `task_plan.md`.

## Review Focus

Lost connection must not select SQLite. Preserve binary64 and hash bytes. Keep private lists private. Handle concurrent identical tickets once. Stop incomplete work before publishing metrics.

### Task 1: storage
- [ ] Test configuration, migration and read-only snapshots in `backend/tests/test_postgres.py` and isolated PostgreSQL. Expect no PostgreSQL selection initially.
- [ ] Add `postgres.py`, `migrate.py`, and `Settings.database_url`; route API stores through a bounded session pool. Verify `python -m pytest backend/tests/test_postgres.py` and count-checked migration of a backup. Reject nonempty targets.

### Task 2: admission
- [ ] Test signed and guest ownership, persistent limits, retry and interruption in `backend/tests/test_public_access.py`. Expect anonymous work before policy.
- [ ] Implement `api/access.py`, `api/security.py`, `api/runs.py`, `engine/runstore.py` with atomic admission, expiry and transactional result link. Run `python -m pytest backend/tests/test_public_access.py`.

### Task 3: demo
- [ ] Test authenticated proxy and paginated history in `web/tests/api`. Add SIWS round trip and sample navigation. Verify targeted Vitest, typecheck and browser.

### Task 4: provider
- [ ] Test `ingest/client.py` failures with offline transport; bound upstream work and verify `python -m pytest backend/tests -k 'client or ledger or web_history'`.

### Task 5: persistence
- [ ] Use isolated PostgreSQL and real verified cached bars with API sign-in, draft, run, restart, export and replay. Compare persisted hashes.

### Task 6: pressure
- [ ] Use local TestClient only, one then two simultaneous reads, bounded submissions. Record actual timings and stop on unexpected errors.

### Task 7: release decision
- [ ] Run `pnpm check` and `pnpm --dir web test:e2e` with isolated settings. Review code, evidence and blockers; update deployment docs and handoff.
