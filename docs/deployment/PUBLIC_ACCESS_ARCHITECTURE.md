# Strategy Lab public evaluation

**Release decision: hold public cutover.** Read [verification results and outstanding gates](PUBLIC_EVALUATION_RESULTS.md). The audit below describes the original checkout. The deployment procedure describes the new restricted mode.

## Baseline audit, 13 December 2026

Inspected the actual checkout at 970116c plus existing edits on `feat/coingecko-universe`. Many application files are modified or untracked, including the marketing site, research routes and Universe. A deployment from HEAD alone would omit them. No hosted target or external account was verified.

|Capability at entry|Status|Evidence and consequence|
|---|---|---|
|Marketing / workspace|Verified in source|Next 16.5 App Router, React 19, `web/app`, server route handlers, Zod and `web/lib/api/client.ts`; `pnpm --dir web build` then `start`. Needs a Node host. Marketing does not require a user key.|
|API deployment|Verified in source|FastAPI and Pydantic, Dockerfile runs one Uvicorn process. Compose also starts an experimental paper tick worker sharing `/data`. No hosted deployment workflow found.|
|Storage|Verified locally|`config.py` selects `DB_PATH`; `store.py` applies SQLite v4 DDL, WAL and additive column checks. Separate market and discovery schemas. No ORM, Alembic, `DATABASE_URL`, PostgreSQL or Supabase client at entry.|
|Results|Verified in source|`api/runs.py` synchronously calls the engine and risk rules. `engine/runstore.py` commits manifest, result, trades, equity, intents, risk events, frozen candles and replay descriptor/chunks together. Worker is unrelated to backtests. No durable submission lifecycle.|
|Access|Incomplete|SIWS challenge, signature check and hashed expiring session cookie in `api/auth.py`, `auth/`; hashed guest cookie and CSRF in `api/strategies.py`. Saved documents carry owner and revision. Next lacks the login round trip. Cookie forwarding misses paginated run lists. Legacy ownerless runs are readable by default outside replay and the API accepts anonymous runs.|
|Budget|Incomplete|`api/security.py` uses in-process per-address windows. `ingest/client.py` uses server-side plan-specific headers, timeouts, retries, raw local cache, in-client single-flight and `api_ledger` reservations. Candles, provenance, pool metadata, discovery and coverage live in SQLite. `api/history.py` can initiate network usage.|
|Entitlements|Missing|No judge tier, distributed limiter or persistent daily/concurrent backtest accounting.|
|Quality gates|Verified locally in part|CI checks Python, scans and image health. Pytest temporary SQLite, Vitest, Playwright sandbox and local load scripts exist. Baseline `python -m pytest backend/tests -k 'auth or run_store or runstore or test_store or test_security' -o addopts= -q`: 67 passed, 1,753 deselected, Starlette client deprecation.|
|Hosted verification|Blocked|No approved Supabase project, web/API origins, proxy configuration or judge identities supplied. Docker daemon offline; use isolated loopback PostgreSQL for development.|

## Design and boundaries

Browser → same-origin Next pages and handlers → FastAPI → private PostgreSQL schema. Only an operator imports verified market data. Use direct or session-mode pooled PostgreSQL, not the Supabase Data API. Existing verified wallet addresses are stable identifiers, so a second Supabase Auth namespace would require account linking and duplicate session management. Preserve the guest session mechanism for exploration; disable guest compute. Keep local SQLite for offline development only. Keep preferences that affect display local; risk, strategy settings, inputs and results belong to their recorded owner.

Small validated historical requests can stay synchronous with bounded compute and persistent admission state. No queue service, paper scheduler or live provider access required during judging. PostgreSQL failure must stop protected work. See [configuration](ENVIRONMENT_VARIABLES.md), [migration](SUPABASE_MIGRATION_PLAN.md), [access policy](../security/API_ABUSE_PREVENTION.md) and [judge procedure](JUDGE_ACCESS_PLAN.md).

## Staging deployment procedure

1. Review the exact source snapshot and its dependencies. Include the new untracked application modules in the release artefact. Exclude development databases, local caches, test wallets and environment files. Run the gates on that exact snapshot. Keep the prior tested build and a verified export.
2. Set up an approved PostgreSQL 16+ staging project in the API region. Complete the [migration, upgrade and role grants](SUPABASE_MIGRATION_PLAN.md). Keep `strategy_lab` private. Prefer a direct connection or the Supabase session pooler if IPv4 is required. Test the hostname and CA with `sslmode=verify-full`. The application relies on session settings. Use the runtime role for service traffic.
3. Use one Python 3.12+ container with permission to spawn a short-lived process. Build from the root Dockerfile or install `python -m pip install ./backend` and start `python -m uvicorn strategy_lab.api.app:app --host 0.0.0.0 --port 8000 --workers 1 --no-proxy-headers --limit-concurrency 24` behind private ingress. Set the [API environment](ENVIRONMENT_VARIABLES.md), including `PUBLIC_ACCESS=true`, before startup. Restrict access to Next and approved health checks. The local Compose setup also runs a paper worker and is unsuitable for this mode.
4. From the web host, check `/api/health` for `status=ok`, `/api/providers/status` for cached candles, and `/api/auth/access` for guest status. A health response alone does not prove write permissions. On the separately hosted Node service set `API_MODE=live`, `API_BASE_URL` and `SITE_URL`, use the project's pnpm version, run `pnpm --dir web install --frozen-lockfile`, `pnpm --dir web build`, then `pnpm --dir web start`. The normal web port is 3000. Keep server handlers available; a static export cannot relay sessions.
5. Configure TLS, body and request limits, network access, logging redaction and a request duration long enough for the API's bounded job plus result reads. Do not cache private or cookie-setting responses at the CDN. Rehearse the [judge workflow](JUDGE_ACCESS_PLAN.md), access refusal, replay, restart, rollback, monitoring and independent restore. Obtain approval before switching traffic.

## Capacity and free-tier limits

Confirm the actual project limits in [Supabase pricing](https://supabase.com/pricing) and the hosting dashboards on the evaluation date. Record database bytes, egress, pool availability, CPU, memory, request duration, sleep rules and backup retention. A free project can pause; hosting may impose cold starts and terminate long requests. Check service health before the window and after a cold start. Do not depend on a keep-alive loop. If a host cannot run child processes or finish a request, reduce the validated range or choose a suitable host before inviting judges.

At the default settings one API process leases up to four database sessions, plus a separate process per active backtest that currently leases one. Allow room for restarts, upgrades, backups and admin sessions. Admission is shared across instances, but database connections multiply. Each UI action can trigger several requests. The two-client rehearsal is not a public capacity estimate.

One local 720-candle replay contained 4,251,126 bytes of chunk JSON. Thirty similar runs would produce about 128 MB of raw replay JSON **per day**, before other results and indexes. PostgreSQL compression, WAL, traffic and backup sizes vary. Size the daily cap from measured on-disk growth and free space over the entire judging period. Start with a smaller cap, monitor remaining storage at least daily and alert at 70% and 85%. If headroom is inadequate, suspend submissions with `BACKTEST_GLOBAL_DAILY=0` and restart. Keep read access available. Never purge user results as a substitute for capacity planning. Back up and agree a retention policy first.
