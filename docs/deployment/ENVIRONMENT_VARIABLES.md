# Configuration inventory

Use separate secret stores, databases and origins for development, staging and production. Never print the environment. No browser database SDK or Supabase publishable/service key is required.

`DATABASE_URL` (server secret) selects PostgreSQL. Example format: `postgresql://ROLE:PERCENT_ENCODED_PASSWORD@HOST:5432/postgres?sslmode=verify-full&sslrootcert=/run/secrets/ca.pem`. Only numeric loopback hosts are accepted without verification for tests. Omit entirely for SQLite. `DB_POOL_SIZE` defaults to 4 per process (2–16); budget replicas × workers × pool size plus headroom. Pool wait 4 s, lock wait 2 s, SQL timeout 10 s. Use different migration and runtime roles.

- Next server: `API_MODE=live`, `API_BASE_URL` pointing to FastAPI, `SITE_URL` equal to the external web origin for browser origin checks, FastAPI forwarding and canonical metadata. Set it at build and runtime. `FIXTURES_DIR` is only for explicit fixture mode. No credentials in `NEXT_PUBLIC_*`. Keep optional AI integrations disabled on the evaluation host.
- API: `WEB_ORIGIN` is the exact web origin, `SIWS_DOMAIN` the matching host including non-default port. `API_PORT` for local scripts. `REPLAY_PUBLIC_RUN_IDS` is a JSON list of approved saved example IDs only. `SESSION_SECRET` is a legacy setting; sign-in uses opaque database sessions. `TRUST_PROXY` defaults false. `SOLANA_NETWORK` and `SOLANA_RPC_URL` are for optional chain functionality.
- Local operator: `DB_PATH` defaults to `data/strategy-lab.sqlite`, `CACHE_DIR` to `.cache`. `COINGECKO_API_KEY`, `COINGECKO_PLAN` (demo/pro), `COINGECKO_BASE_URL`, `COINGECKO_WS_URL`, `COINGECKO_BUDGET_SOFT`, `COINGECKO_BUDGET_HARD`, `COINGECKO_MAX_RPM`, `COINGECKO_MAX_CONCURRENCY`, `COINGECKO_REQUEST_TIMEOUT_SECONDS`, `COINGECKO_MAX_ATTEMPTS`, `WEB_HISTORY_HOURLY_LIMIT` control provider use. `TWELVEDATA_API_KEY` is optional for other market imports. Leave live keys absent on public services.
- Tests: no real keys. `backend/tests/conftest.py` isolates the developer file and DB. Use the Playwright cache-only sandbox with the actual local web origin. Never point tests at production.

## Public evaluation settings

Set `PUBLIC_ACCESS=true` explicitly on the API. A PostgreSQL URL or a non-loopback web origin also selects restricted mode. Startup requires PostgreSQL schema version 2, a matching SIWS host and an exact HTTPS origin (HTTP only on loopback). An unset `DATABASE_URL` with local defaults selects the permissive SQLite developer build. Never expose that build or the local Compose worker to the internet.

|FastAPI setting|Default|Meaning|
|---|---:|---|
|`BACKTEST_FREE_DAILY`|3|Successful or charged attempts per free wallet per UTC day, 0–50|
|`BACKTEST_JUDGE_DAILY`|12|Replacement allowance during a grant, 0–100|
|`BACKTEST_GLOBAL_DAILY`|30|Shared daily admissions, 0–500. Zero suspends new work.|
|`BACKTEST_MAX_CONCURRENCY`|1|Across all workers, 1–4. One per wallet even if higher.|
|`BACKTEST_MAX_DAYS`|90|Maximum days in the requested interval, 1–366|
|`BACKTEST_MAX_CANDLES`|1000|Native candles per request, 60–3000|
|`BACKTEST_MAX_WORK`|50000|Size-weighted candle budget, 60–300000|
|`BACKTEST_TIMEOUT_SECONDS`|25|Worker deadline, 1–90. Keep below Next's 40 s request timeout with room for DB and validation.|
|`ENDPOINT_LIMITS`|`{}`|JSON object overriding per-minute route templates, e.g. `{"ALL":200,"POST /api/runs":4}`|
|`TRUSTED_PROXIES`|`[]`|Exact peer IP addresses, JSON array. Only effective with `TRUST_PROXY=true`.|

Production example using placeholders: `SITE_URL=https://lab.example.org`, `WEB_ORIGIN=https://lab.example.org`, `SIWS_DOMAIN=lab.example.org`, `API_BASE_URL=https://api.example.org`. No trailing slash, origin wildcard or path. Keep `DATABASE_URL` exclusively on the Python side. Use a separate owner credential for the migration process. The API login must be `lab_api` or an equivalent non-owner. Keep `COINGECKO_API_KEY` and `TWELVEDATA_API_KEY` absent from both hosts. Do not copy a developer environment file to either host.

## Test-only settings

`DATABASE_URL` for the PostgreSQL integration tests must refer to `127.0.0.1` and `lab_eval` with **no** query parameters. `LAB_TEST_OPERATOR_URL` is only for the judge test fixture, using a separate operator login on the same local server. The import test instead requires an empty local `lab_import_test`. Keep secrets out of command arguments, traces and shell history. For the separate SQLite browser audit leave `E2E_BASE_URL` unset; `E2E_SOURCE_DB` selects an authorised snapshot, `E2E_WEB_PORT`/`E2E_API_PORT` default to 3105/8105, `E2E_CHANNEL=chromium` selects full Chromium, and `NEXT_DIST_DIR` separates generated builds. `E2E_SERVER_MODE=production` requires the dedicated E2E build. Leave `MARKET_DATA_INTEGRATION_TESTS` off. The signed browser check uses the dedicated loopback ports in [the evidence report](PUBLIC_EVALUATION_RESULTS.md).
