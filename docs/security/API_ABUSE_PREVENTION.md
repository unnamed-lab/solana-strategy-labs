# Evaluation access policy

## Baseline and target

FastAPI enforces access. Next provides a same-origin browser adapter, not a trust decision. At audit, `api/security.py` limits by address per process (6 run submissions/minute, 20 per authentication action, 30 generic writes and 300 reads); only declared content length is checked. Session issuance, ingress size, daily work, retries and concurrency need shared limits. A proxy must overwrite client forwarding headers. Use the socket peer by default and disable automatic Uvicorn proxy processing.

Public marketing and bounded cache reads require no key. Guests can explore approved saved results; clearing a cookie never grants compute. Signed-in users own private drafts and results. Only explicitly reviewed run IDs may be published, including their exports and replay inputs. Never include a private strategy in a public example. All expensive alternative execution routes must be closed or accounted for. Provider refresh is operator-only during judging.

Keep `strategy_lab` outside exposed schemas and deny browser roles all access. This includes session, nonce, paper, replay, anchor, budget, market, immutable result and entitlement tables. Use a dedicated server role with explicit grants. There is no browser SQL path and no reason to expose these tables through PostgREST. Test role isolation separately on the hosted project before launch.

## Implemented policy

|Operation|Guest|Signed in|Judge|
|---|---|---|---|
|Marketing, catalogue, bounded previews|Yes|Yes|Yes|
|View results, replay and export|Approved examples|Own plus examples|Own plus examples|
|Persist drafts|No|Own|Own|
|New historical run|No|3 per UTC day|12 per UTC day|
|Manage grants, import history, recompute stored runs, execute paper or synthetic experiments|No|No|No|

These are evaluation defaults. The separate local SQLite developer build permits guest work. The public API does not register the ingestion, synthetic, paper or anchor routers. Reproduction endpoints refuse recomputation. A configured example is a disclosure decision covering the complete record. Legacy ownerless runs stay private unless approved. Unknown and inaccessible run IDs return the same 404. Private strategy operations use `wallet:<verified address>`, run ownership uses the verified address itself, and edits check the expected revision. Each owner can store 100 drafts and 4 MiB of document JSON including archives. A storage conflict is 409 and requires freeing space.

Sign In With Solana verifies the server-issued, expiring message using Ed25519. The API consumes its nonce once. The server issues opaque HttpOnly, SameSite=Lax cookies (`sslab_session` and `sslab_strategy_guest`, Secure on HTTPS) and looks up hashed tokens. Requests never set a tier. Private writes check the session, exact web origin, fetch site and `X-Strategy-CSRF` from the current strategy session. Sign-out invalidates the server session. Clearing local storage cannot restore wallet quota. Removing a guest cookie permits a new anonymous session but never grants save or compute access. Neither a wallet nor a network address proves a unique human. Keep the shared cap and reserve judging time if needed.

### Request limits

Restricted mode uses transactional database counters per peer and, when available, per verified owner or guest. Each request counts against an aggregate bucket and a route template, not a separate bucket for each resource ID. Fixed one-minute windows can admit traffic on both sides of a boundary. Counters older than an hour are pruned on successful requests. Defaults: 300 overall, 6 run posts, 20 per nonce or verify action, 30 strategy sessions, 30 research searches, 20 dataset previews, 60 candle pages, 60 replay descriptors, 120 replay pages, 30 other writes. See `api/security.py` and `ENDPOINT_LIMITS`. The development limiter remains process-local.

The API rejects declared and streamed write bodies over 256 KiB (413) and stops reading after 10 seconds (408). Apply the same or smaller body limit **before Next** and an upstream read deadline. The auth handler also rejects declared bodies over 8 KiB. Use exact TLS origins and no credentialed wildcards. Uvicorn must use `--no-proxy-headers`. Unless the immediate peer is explicitly trusted, use the socket address. Trusted ingress must overwrite forwarding headers; the API takes the last valid hop at that boundary. The Next handlers do not propagate a verified end-user IP; a shared Next egress address may share one budget across users. Enforce per-client limits at the public ingress and validate real traffic in staging before changing any API thresholds.

### Admission and failure accounting

1. Verify the owner, CSRF, one pool, complete half-open window, epoch alignment, settlement, caps, risk and costs. The strategy document is limited to 16 KiB. Estimated work = native bars × (1 + floor(strategy JSON bytes / 128)). Verify the preview fingerprint, complete coverage, source hashes and exact bars. Require 60 or more candles with no gaps or flags. A refused preview or invalid dataset uses request budget only.
2. In a short transaction, expire overdue jobs, check duplicates, current grants, daily usage and concurrency, then reserve a slot. PostgreSQL uses a transaction-scoped advisory lock across API processes. A SHA-256 digest covers the validated ticket including label, scoped to the owner. Identical complete submissions within five minutes return the same run ID, running or recently failed duplicates return 409. A changed ticket is a new submission. The defaults are one active run overall, one per wallet and 30 total daily attempts. At 80% of global daily usage the API logs a warning without the identity.
3. The parent waits synchronously. A short-lived child handles warm-up, execution and persistence with its own deadline. It runs the same engine and risk rules as the local path. A failed spawn or insufficient signal warm-up releases the reservation without charge. Other engine failures, interruptions and timeouts count against today's budget. The child and parent enforce the time limit. Host-level CPU and memory limits remain necessary. Disconnecting the browser does not cancel a started simulation. Check Runs before retrying.
4. Results, inputs, trades, equity, intents, risk events, replay and the conditional transition to `complete` commit together. The worker cannot publish with a missing, expired or replaced reservation. A crash can leave a running record until the next admission after its deadline (worker timeout plus 15 s). It is then marked failed, not requeued. No always-on worker is required. Database failure blocks protected work. Inspect `backtest_jobs` as the operator before resolving incidents; never manufacture a result or silently refund a completed run.

Throttling returns HTTP 429 with `error.code=rate_limited` and `Retry-After` in seconds: time to the next window, time to midnight UTC or five seconds for concurrency. The Next run handler relays the header. Never auto-resubmit a POST after a timeout. Monitor 409 duplicates separately from errors. Account usage is read on loading `/access`; reload after a role or usage change in another tab.

### Provider boundary

The evaluation site spends **zero live provider requests**. Public misses and stale snapshots require operator action. Keep the original retrieval timestamp and any stale, unknown or fixture label. A historical simulation requires verified CoinGecko candles; synthetic examples are not evidence. `GET /api/providers/status` reports configuration and cache state, not live connectivity.

For separate operator imports, `ingest/client.py` selects the official plan host, uses a server-only header, allowlists routes including Solana pool history, and disables redirects. Raw keys bind the route and sorted parameters. Compressed responses and the coverage log avoid re-fetching settled history. Discovery TTL is 300 s, detail 60 s, DEX list 86,400 s. Single-flight is per client instance. Use one operator process with one durable SQLite cache and ledger; multiple independent copies do not share a budget. The PostgreSQL ledger is an imported snapshot, not a live operator accounting service.

The client caps responses at 12 MiB, applies a per-attempt timeout and bounded retry/backoff, and counts reserved paid attempts before sending, including retries. Permanent 4xx errors are not retried. Timeouts, oversized data and invalid JSON must not produce successful simulated outcomes. Budget is cumulative across paid attempts and operator notes; fixture, cache and keyless entries do not consume the paid cap. The soft threshold blocks nonessential calls without override. The hard threshold refuses paid dispatch. Configure actual plan limits before any approved import. Check provider statements separately; a local ledger cannot account for other applications.

## Operations

Terminate TLS at the edge; limit request size and duration there too. Use exact HTTPS origins and restrict direct ingress. Prioritise a rate rule on run submission and apply auth limits in-app. Check the actual zone's [rule availability](https://developers.cloudflare.com/waf/rate-limiting-rules/) before assuming multiple rules, custom keys or challenges. No edge changes or Turnstile deployment were performed. Alert on rising 429/503 rates, timeouts, long reservations, database growth and provider budget. Log classifications and counts, not request bodies, addresses, signatures, cookies, headers, URLs with secrets or SQL parameters.

On exposure, suspend affected operations, rotate credentials with the issuer, replace only the server secret, recycle connections, revoke old access, invalidate affected sessions, inspect redacted usage and verify previous credentials are disabled before resuming.
