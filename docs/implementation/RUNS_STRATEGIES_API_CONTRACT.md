# Runs and Strategies: API contract

Date: 13 Dec 2026
Status: describes the contract that exists at HEAD, plus the additive changes
planned for Milestones 1 to 3. Planned items are marked **planned** and do not
exist yet.

## 1. Principles

1. One door. The browser never calls the Python API directly and never sees
   `API_BASE_URL`. Route handlers under `web/app/api/*` call
   `web/lib/api/client.ts`, which is `server-only` (`client.ts:1`).
2. Every response is validated by a Zod schema in `web/lib/contract` before it
   reaches a component. A mismatch is a 502 to the caller, never a partial
   render.
3. Ownership is enforced on the server. A caller sees runs and drafts it owns,
   plus runs listed in `settings.replay_public_run_ids`. Anything else is 404,
   not 403.
4. No route invents a field. Every number on screen traces to a stored run
   envelope, manifest or saved draft.

## 2. Transport and identity

| Concern | Value |
| --- | --- |
| Backend base | `API_BASE_URL`, default `http://127.0.0.1:8000` (`client.ts:100`) |
| Web to backend forwarding | `web/app/api/runs/route.ts`, `web/app/api/strategies/route.ts` |
| Session cookie | `sslab_session` (wallet session) or `sslab_strategy_guest` (guest) |
| Cookie forwarding | `client.ts:171` forwards both cookies on run routes only |
| CSRF | `X-Strategy-CSRF`, obtained from `GET /api/strategies/session` |
| Origin guard | `_mutation_guard` requires `Origin == settings.web_origin` and rejects `Sec-Fetch-Site: cross-site` (`strategies.py:69`) |
| Guest lifetime | `GUEST_TTL_SECONDS`, surfaced in the UI as 30 days |

Run reads require no CSRF. Run writes require it only when an identity exists
(`runs.py:147`).

## 3. Existing endpoints

### 3.1 `GET /api/runs`

Query:

| Name | Type | Default | Bounds |
| --- | --- | --- | --- |
| `limit` | int | 50 | 1 to 200 |
| `offset` | int | 0 | >= 0 |

Response, validated by `RunsListSchema` (`web/lib/contract/runs.ts:44`):

```json
{ "runs": [RunSummary] }
```

`RunSummary` (`runs.ts:22`) is a strict object:

| Field | Type | Source |
| --- | --- | --- |
| `id` | string | `runs.id` |
| `label` | string or null | `runs.label` |
| `created_at` | epoch seconds | `runs.started_at` |
| `strategy_name` | string | manifest strategy document |
| `strategy_version` | string | manifest strategy document |
| `direction` | `long`, `short` or `both` | strategy and `risk.allow_short` (`runs.py:99`) |
| `leverage` | non-negative number | `risk.max_leverage`, the configured ceiling (`runs.py:117`) |
| `universe_id` | string or null | looked up from the pool set via `cache.universe_id_by_pool_set()` |
| `universe_hash` | 64 hex | manifest |
| `result_hash` | 64 hex | stored result hash, falling back to the manifest |
| `total_return` | number | `$.metrics.total_return`, 0.0 when null |
| `max_drawdown_fraction` | non-negative | `$.metrics.max_drawdown_fraction` |
| `out_of_sample_return` | number or null | `outOfSample` split segment, null if absent |
| `liquidation_count` | int or null | `$.metrics.liquidation_count` |
| `anchored` | boolean | whether an anchor signature exists |
| `anchor_signature` | string or null | latest anchor |
| `status` | `queued`, `running`, `succeeded`, `failed` | stored status mapped at `runs.py:67` |

Ordering: `started_at DESC, id` (`runstore.py:301`).

**Gap (D1)**: the client sends neither parameter today
(`client.ts:243`). Milestone 2 will send `limit` and `offset` and surface the
window in the UI.

### 3.2 `GET /api/runs/{run_id}`

Returns the stored envelope, validated by `RunDetailResponseSchema`:

```json
{ "run_id": "...", "manifest": {...}, "result": {...} }
```

`manifest` is the engine's own manifest, including `strategy` as a JSON string,
`risk_config`, `cost_model`, `window_start`, `window_end`, `candle_hashes`,
`allocation.pool_ids` and `validation`. `result` carries `trades`, `equity`,
`intents`, `metrics`, `splits`, `engine_version`, `base_timeframe`,
`initial_equity_usd` and `result_hash`.

404 when the run does not exist or is not owned by the caller and is not a
public replay id (`runs.py:51`).

### 3.3 `GET /api/runs/{run_id}/risk-events`

Returns `{ "run_id": ..., "events": [...], "state": string | null }`
(`RiskEventsDocumentSchema`). `state` is null for runs stored before the halt
engine existed, deliberately (`runs.py:448`).

### 3.4 `GET /api/runs/{run_id}/trades`

`limit` 1..5000 default 500, `offset` >= 0. Returns
`{ run_id, total, truncated, trades }` (`TradesResponseSchema`).

### 3.5 `GET /api/runs/{run_id}/equity`

`max_points` 10..20000 default 2000. Returns
`{ run_id, downsampled, points }`. Points are real bars, never averaged
(`runs.py:416`).

### 3.6 `GET /api/runs/{run_id}/intents` and `/dataset`

`intents` returns the decision log. `dataset` returns the frozen single-pool
dataset with a content hash that is re-verified on read (`runs.py:343`) and 409
on mismatch.

### 3.7 `GET /api/strategies`

| Name | Type | Default | Bounds |
| --- | --- | --- | --- |
| `limit` | int | 50 | 1 to 100 |
| `offset` | int | 0 | >= 0 |

Returns `{ "strategies": [SavedStrategy] }` (`strategies.py:185`), validated by
`SavedStrategiesSchema` (`web/lib/contract/saved-strategies.ts:17`).

`SavedStrategy`:

| Field | Type |
| --- | --- |
| `id` | string, 1 to 64 |
| `document` | `strategy/v1` document (`StrategySchema`) |
| `strategy_hash` | 64 hex |
| `revision` | positive int, increments on every write |
| `created_at`, `updated_at` | epoch seconds |
| `archived_at` | epoch seconds or null |
| `builder` | free-form object or null, the visual builder projection |

Ordering: `updated_at DESC, id` (`saved.py:245`). Owner cap: 100 drafts,
archived included (`saved.py:390`).

Reads require a CSRF token in practice because `listSavedStrategies()` calls
`getCsrfToken()` first (`strategies.ts:52`), which also establishes the guest
identity if none exists.

**Gap (D3)**: `web/app/api/strategies/route.ts:45` drops the query string, so the
browser cannot page. **Planned**: forward `limit` and `offset` unchanged.

### 3.8 `GET /api/strategies/session`

Returns `{ "csrf_token": string }` (`StrategySessionSchema`). Creates a guest
identity and sets `sslab_strategy_guest` when the caller has neither a wallet
session nor a guest cookie (`strategies.py:168`). Sets `HttpOnly`, `SameSite=Lax`
and `Secure` when the web origin is HTTPS.

### 3.9 `POST /api/strategies`, `GET /api/strategies/{id}`, `PATCH /api/strategies/{id}`

Writes are Origin and CSRF guarded. `PATCH` requires `expected_revision` and
returns 409 on a stale revision. `archived` is tri-state: omit to leave it,
`true` to set `archived_at` once, `false` to clear it.

### 3.10 `POST /api/runs`

Synchronous. Validates the dataset, refuses unverified history, unseeded ranges,
insufficient warmup and changed fingerprints with distinct 422 and 409 codes
(`runs.py:163` to `runs.py:236`). Returns `{ run_id, status: "succeeded" }`.
The web route then reads the run and its risk events back before answering
(`web/app/api/runs/route.ts:66`), so the response carries
`{ mode, run, risk_events, notice }`.

## 4. Error shape

Every backend error is:

```json
{ "error": { "code": "...", "message": "...", "field_errors": [{ "path": "...", "message": "..." }] } }
```

`field_errors` is present only for validation failures. The web route handlers
pass `status`, `code`, `message` and `field_errors` through unchanged
(`web/app/api/runs/route.ts:82`) and never expose a stack trace.

Codes the two screens handle explicitly:

| Code | Meaning | UI behaviour |
| --- | --- | --- |
| `backend_unreachable` | the FastAPI process did not answer | retry affordance, no fabricated data |
| `contract_mismatch` | a response failed its Zod schema | 502 with a plain message |
| `origin_refused` | Origin or Sec-Fetch-Site refused | explains the workspace address |
| `csrf_refused` | token missing or stale | clears the cached token, asks for a retry |
| `not_found` | run or draft not visible to this owner | empty state, never a guess |
| `dataset_changed` | history changed between preview and run | asks for a re-validate |
| `unverified_history` | cache rows are not CoinGecko verified | refuses the run |
| `partial_history` / `insufficient_history` | range not fully cached | refuses, offers seeding |
| `insufficient_warmup` | indicators cannot warm up | refuses, names the cause |

## 5. Derivation rules in the web layer

These are not endpoints. They are the rules the screens apply to real data, and
they are part of the contract because a change here changes what a user sees.

| Derived value | Rule | Location |
| --- | --- | --- |
| `RunView` | one per `RunSummary`, built from the envelope and the pool catalogue | `web/lib/view/runs.ts` |
| `StrategyGroup` | runs grouped by `strategyHash`, newest first | `web/lib/view/runs.ts` |
| Run code `R-0001` | index against the full ordered list, so codes are stable | `web/lib/view/load.ts:43` |
| Total strategies | currently `groups.length + savedStrategies.length` | `strategies-screen.tsx:286` (defect D5) |
| Archived records | run groups from localStorage plus drafts with `archived_at` | `strategies-screen.tsx:287` (defect D6) |

## 6. Planned additive changes

All are additive, keep every existing field, and are backward compatible with
the current backend.

| Change | Milestone | Contract effect |
| --- | --- | --- |
| `listRuns(limit, offset)` sends the parameters the route already accepts | 2 | none server side |
| `loadRuns()` reads only the window being shown, and reports `hasMore` | 2 | none server side |
| `/api/strategies` proxy forwards `limit` and `offset` | 3 | none server side |
| `listSavedStrategies({ limit, offset })` sends them | 3 | none server side |
| A single `visibleTotal` derived from the union of run groups and drafts, keyed so a run and its draft resolve to one row | 1 | no response shape change |
| `loading.tsx` and `error.tsx` for `/runs` and `/strategies` | 3 | none |

Deliberately not planned, because the backend does not support it and inventing
it would be fabrication:

- a `strategies` endpoint that returns run-derived strategy groups. The groups
  are a projection of runs and must stay one;
- server-side archive for run-derived groups. There is no strategy entity to
  archive. Milestone 1 will present archive state consistently instead of
  adding an endpoint;
- cursor pagination. The schema has no stable cursor column beyond
  `(started_at, id)`, and offset paging is adequate for a user-initiated run
  history.
