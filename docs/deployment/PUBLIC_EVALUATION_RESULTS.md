# Public evaluation verification, 13 December 2026

**Decision: hold public release.** PostgreSQL migration, local restore, the signed browser journey and the judge API journey worked on loopback. The twelve previously failing SQLite browser cases now pass in a targeted rerun; the full browser suite has not been rerun. Hosted Supabase, TLS, edge configuration and the deployed resource budget remain unverified.

Scope: Windows development checkout `970116cf` plus substantial working changes on `feat/coingecko-universe`, PostgreSQL 17.9 on loopback, FastAPI and Next.js 16.5. The working tree also changed during testing. Results refer to the checks run at the stated stages. No live market calls, deployment, DNS changes or paid resources were required.

## Persistence and access

|Check|Observed result|
|---|---|
|SQLite backup|Read-only source, online backup, integrity OK and no foreign key errors. See [source checksum](SUPABASE_MIGRATION_PLAN.md).|
|PostgreSQL import|29 tables copied and count-checked, including 37,944 candles, 23,462 provenance rows, 9 runs, 6 saved strategies, 37 replay chunks and 248 provider ledger entries. A second bootstrap refused the existing schema.|
|Read-only mode|Individual and batch writes refused. Runtime login could read the catalogue, run list and health endpoint.|
|Judge|An isolated Ed25519 account signed in, received an operator grant, saved and revised a strategy, validated 720 native 15m SOL/USDC candles and ran EMA 20/50. The API issued one result for the original and completed duplicate. A different signed-in account received 404 for the draft, report, export, replay and dataset. After the API lifespan restarted, the owner retrieved the same report, revision, hash and fingerprint. All 720 replay equity values agreed with the result. The draft was deleted and the grant revoked.|
|Runtime permissions|The final judge test used `lab_api` for application work and a separate operator connection for fixture setup, grant removal and provider accounting. The runtime login lacked grant insertion rights. `run_f83254a4439551f3` completed in 14.100 s after batching. The provider count stayed unchanged. Two earlier attempts timed out opening the local operator connection before the test ran.|
|Browser|Headless Chromium at 1440×900, production Next build and restricted FastAPI. A temporary, unfunded browser test wallet signed the real server challenge. The guest saw the saved sample link, signed in, ran a new cached experiment (`run_51e5fc0a1b9e275d`), reopened its private report, saw 1/3 used and signed out. External browser requests were blocked. This did not test a hardware wallet or browser extension.|
|Access page|Keyboard activation, no-wallet message, saved-example navigation, visible focus and no horizontal overflow at 1440, 1024, 820, 768, 390 and 320 px checked in the browser. A cold development request timed out. The production-build journey passed. No formal WCAG audit or full set of wallet rejection states was completed.|
|Physical restore|Stopped the dedicated test database, copied it to a new backup and then a separate restore directory. SHA-256 matched for all 1,767 files. The restore ran on another port. A fresh process saw 14 runs, 56 chunks, 248 ledger entries and 5 jobs at backup time. All 9 original run records, 6 strategy records and 37 replay payloads matched SQLite for the compared fields. The browser-created private run was linked to a complete job and unavailable to guests. The published sample `run_f4f2f932c7766402` loaded, matched its export and replayed all 720 checkpoints. A later restart of the recovery copy timed out during local file synchronisation. The clean original test cluster restarted and served the final judge test.|

The local physical copy does not demonstrate a managed Supabase restore. Keep protected backups outside deployment bundles. Sessions are omitted on SQLite import; existing guest-owned records have no automatic cross-installation recovery. No production data was replaced.

## Bounded pressure test

`backend/integration_tests/test_public_capacity.py` used FastAPI TestClient, one database instance, at most two request threads, an isolated wallet, one permitted active job, one daily attempt for that test user and a 25-second worker limit. The read threshold was 5 seconds. The initial run stopped on a PostgreSQL row-unpacking error. After correcting the adapter, the final run recorded:

|Stage|Measurements|
|---|---|
|One reader|Health 218 ms, pool search 248 ms, market assets 454 ms, discovery 147 ms, research 428 ms, history 48 ms|
|Two read threads|16 reads, median 40 ms, maximum 436 ms|
|Two simultaneous identical submissions|240 candles, one 200 and one expected 409 in 13.178 s elapsed; one job charged|
|Read while a job remained active|History returned in 55 ms|
|Next distinct ticket|429, `rate_limited`, positive `Retry-After`|
|Resources|Parent Python CPU 1.20 s. Pool cap 4, database connection limit 24, shared buffers 32 MiB. One 720-candle replay's chunk JSON totalled 4,251,126 bytes.|

No unexpected statuses in the successful pass; 0/23 measured reads failed. These timings exclude public network latency. CPU excludes the worker and PostgreSQL. Peak memory, peak connection usage, host cold starts, long-duration storage growth and paid-host capacity were not measured. One separate database size query exceeded the 10-second statement timeout under local contention. Do not extrapolate these results to a fleet or a free-plan service level.

## Build and regression checks

- Initial baseline: 67 Python tests passed. Focused provider/ledger/history suite: 86 passed with offline transports. Access/auth/security: 40 passed. Access/dataset: 25 passed. Sets overlap.
- `pnpm check` passed on the intermediate checkout: 1,831 Python tests, 1,037 web tests, 8 web tests skipped, Python checks, secret scan, boundary checks and Next production build. Subsequent fixes included the per-request SQLite lock, loopback origin handling, preserving newer v4 access tables, an independent worker deadline and batched result writes.
- After those changes, targeted runs passed for the held-writer SQLite read, worker timeout, private access-table migration, nine Next proxy/error tests, web typecheck, production web build, ten run-store tests and the restricted-role judge lifecycle. The batch regression first counted 720 individual equity insert calls. The revised path uses one `executemany` batch and checks all 720 rows. No remote speedup is claimed.
- Full Chromium was used because the bundled headless shell was absent. The broader SQLite browser audit initially passed 31/47 in 50.4 minutes. A failed-only rerun passed 4/16 in 26.5 minutes; twelve remained at that point. On 14 December, a targeted production-build rerun of those twelve cases passed all twelve: pool selection now uses verified hourly markets, the Lab handoff no longer hard-blocks on the duplicate server check, the imported-strategy journey chooses the available cached range explicitly and executes through export unblocked, and the 820px overflow from the hidden table-header span (which escaped the table scroller) is fixed. The full 47-case suite has not been rerun. No failing cases were removed.
- Focused Ruff and mypy checks passed for the public-access work. A fresh full `pnpm check` on 14 December passed after the rollback/replace and browser fixes: Ruff lint/format, strict mypy over 206 sources, 1,926 backend tests, secret and boundary scans, web TypeScript/ESLint/Vitest (1,074 passed, 8 skipped) and the Next.js production build.

## Repeat locally

1. Follow [migration and grants](SUPABASE_MIGRATION_PLAN.md) in a dedicated local `lab_eval` database, using a protected backup with the verified sample interval. Set `DATABASE_URL` for the runtime login and `LAB_TEST_OPERATOR_URL` for a separate fixture operator on the same numeric loopback host and port. Set `COINGECKO_API_KEY` empty. Never use a hosted target for these scripts.
2. Run `python -m pytest backend/integration_tests/test_postgres.py -qs --tb=line`. The test creates a real run and temporary identities. Use only the runtime login for `python -m pytest backend/integration_tests/test_public_capacity.py -qs --tb=line`. The import regression `python -m pytest backend/integration_tests/test_pg_import.py` needs a separate empty `lab_import_test` and its local bootstrap role; it rolls back its schema.
3. Approve a safe example via [judge setup](JUDGE_ACCESS_PLAN.md). For the signed browser check set API `WEB_ORIGIN=http://127.0.0.1:18270`, `SIWS_DOMAIN=127.0.0.1:18270` and run `python -m uvicorn strategy_lab.api.app:app --host 127.0.0.1 --port 18271 --no-proxy-headers --no-access-log`. Leave the default free allowance at three. Never pass the fixture operator URL to either server.
4. Set Next `API_MODE=live`, `API_BASE_URL=http://127.0.0.1:18271` and `SITE_URL=http://127.0.0.1:18270`. Run `pnpm --dir web build`, then `pnpm --dir web exec next start --hostname 127.0.0.1 --port 18270`. Run `node web/scripts/e2e-public-access.mjs` once. It creates one new account and requests one genuine simulation. Browser screenshots go to ignored local storage. Keep test evidence private.
5. Run `pnpm check` and `pnpm --dir web test:e2e` with the [test environment](ENVIRONMENT_VARIABLES.md). The general browser suite uses a separate cache-only SQLite sandbox and assumes local guest-write capability.

## Changed files for this work

The checkout already contained unpublished work. These groups identify paths touched for public evaluation; they do not attribute every change in a shared file to this work.

- Configuration and tracking: `.env.example`, `Dockerfile`, `backend/pyproject.toml`, `DECISIONS.md`, `DESIGN.md`, `RUNBOOK.md`, `PROGRESS.md`, `docs/implementation/task_plan.md`, `docs/implementation/notes.md`, `docs/superpowers/plans/2026-12-13-public-evaluation.md`.
- Storage and engine under `backend/src/strategy_lab/`: `config.py`, `store.py`, `postgres.py`, `migrate.py`, `upgrade.py`, `auth/store.py`, `engine/runstore.py`, `ingest/client.py`, `ingest/ledger.py`.
- Under `backend/src/strategy_lab/api/`: `access.py`, `app.py`, `auth.py`, `deps.py`, `errors.py`, `markets.py`, `reference.py`, `research.py`, `runs.py`, `security.py`, `strategies.py`, `universe.py`.
- Under `backend/tests/`: `conftest.py`, `test_postgres.py`, `test_public_access.py`, `test_entitlements.py`, `test_client.py`, `test_web_history.py`, `test_runstore.py`. Under `backend/integration_tests/`: `test_postgres.py`, `test_pg_import.py`, `test_public_capacity.py`.
- Web: `web/app/(marketing)/access/page.tsx`, `web/components/marketing/research-access.tsx`, `web/lib/contract/api.ts`, `web/lib/api/client.ts`, `web/lib/api/strategy-proxy.ts`. Under `web/app/api/`: `auth/[action]/route.ts`, `runs/route.ts`, `strategies/route.ts`, `strategies/[id]/route.ts`, `strategies/session/route.ts`, `research/history/route.ts`.
- Web tests: `web/scripts/e2e-public-access.mjs`, `web/scripts/e2e-run.mjs`, `web/tests/api/auth.test.ts`, `web/tests/e2e/audit/guided-workspace.spec.ts`, `web/tests/e2e/support/journey.ts`.
- Operator docs: `docs/deployment/PUBLIC_ACCESS_ARCHITECTURE.md`, `ENVIRONMENT_VARIABLES.md`, `SUPABASE_MIGRATION_PLAN.md`, `runtime-grants.sql`, `JUDGE_ACCESS_PLAN.md`, this report and `docs/security/API_ABUSE_PREVENTION.md`.

## Required before release

Resolve the remaining regression cases, repeat gates on a stable release snapshot, verify hosted TLS and private-role isolation, restore a logical backup into an empty staging project, test the actual ingress and hosting limits with an authorised browser and complete the judge checklist. The deployment owner must approve a cutover separately.
