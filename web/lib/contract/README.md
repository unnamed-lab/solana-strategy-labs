# Web contract

The single source of truth for what the frontend sends and receives. Every
payload is a zod schema in this folder, and every call in `lib/api/client.ts`
parses a response through one of them. A backend rename should fail a test, not
render as `undefined`.

## Cost sensitivity

Read `manifest.validation.cost_sensitivity.version` with the recorded slippage
model. For `cpmmLiquidity`, version 2 scales both base slippage and reserve
impact. Older reports (missing version or 1) scaled base slippage alone.
`volumeParticipation` is unchanged. Unknown versions fail validation.
`cost_model.cpmm_impact_multiplier` is optional stored evidence for an already
scaled baseline. Ordinary baselines omit it. Run and paper creation reject it
as an override. The scenario multipliers and rows remain in `result.cost_sensitivity`.

## Rules

- **The strategy document is camelCase. Everything else is snake_case.** The DSL
  is camelCase in `backend/src/strategy_lab/strategy/schema.py`; run payloads are
  `dataclasses.asdict` output and are snake_case. Do not translate between them.
  One exception follows the backend: the split config inside `splits` is
  `trainPct` / `validationPct` / `outOfSamplePct`, because `SplitConfig.document()`
  emits it that way. The contract mirrors the wire, not a preferred style.
- **Real fields are required.** If the engine returns it today, the schema
  requires it. If the backend stops sending it, the fixture test fails.
- **Missing is not zero.** Optional perp fields are `nullish`, and the UI says
  "not reported" rather than drawing a zero. A zero is a number the engine
  measured.
- **Proposed fields are optional and listed in `web/BACKEND-REQUESTS.md`.** A
  fixture that carries them also carries `_proposed: "placeholder, not engine
  output"` at the top of the document, and a `fixture` string that says it is
  synthetic, when it was generated and by which script.
- **The frontend never computes engine maths.** Liquidation price, funding,
  margin ratio, PnL and every metric arrive in the payload. The UI formats and
  compares them; it does not derive them. The only exception is the placeholder
  script that builds fixtures, and its output is labelled.
- **Funding is modelled, always.** No historical funding series exists for a
  Solana DEX pool. Every funding number carries `source: "modelled"` and the
  screen says so beside the number, not in a footnote.

## Endpoints

| Method | Path | Request | Response | State |
| --- | --- | --- | --- | --- |
| GET | `/api/health` | - | `HealthResponse` | proposed |
| GET | `/api/indicators` | - | `IndicatorCatalogue` | proposed |
| GET | `/api/universes` | - | `UniversesList` | proposed |
| GET | `/api/universes/:id` | - | `UniverseDocument` | proposed |
| GET | `/api/pools/:poolId/candles?timeframe=15m` | - | `CandleSeries` | proposed |
| POST | `/api/runs` | `CreateRunRequest` | `CreateRunResponse` | proposed |
| GET | `/api/runs` | - | `RunsListResponse` | proposed |
| GET | `/api/runs/:id` | - | `RunDetailResponse` (`RunEnvelope`) | proposed |
| GET | `/api/runs/:id/status` | - | `RunStatusResponse` | proposed |
| GET | `/api/runs/:id/trades` | - | `TradesResponse` | proposed |
| GET | `/api/runs/:id/equity` | - | `EquityResponse` | proposed |
| GET | `/api/runs/:id/intents` | - | `IntentsResponse` | proposed |
| GET | `/api/runs/:id/risk-events` | - | `RiskEventsResponse` | proposed |
| GET | `/api/runs/:id/export?format=csv` | - | `ExportResponse` | proposed |
| POST | `/api/runs/:id/reproduce` | - | `ReproduceResponse` | proposed |
| GET | `/api/risk/presets` | - | `RiskPresetsDocument` | proposed |
| POST | `/api/paper/sessions` | `PaperCreateRequest` | `PaperCreateResponse` | proposed |
| GET | `/api/paper/sessions/:id` | - | `PaperSession` | proposed |
| GET | `/api/paper/sessions/:id/events` | - | `PaperEventsDocument` | proposed |
| POST | `/api/paper/sessions/:id/pause` | `PaperActionRequest` | `PaperActionResponse` | proposed |
| POST | `/api/paper/sessions/:id/resume` | `PaperActionRequest` | `PaperActionResponse` | proposed |
| POST | `/api/paper/sessions/:id/stop` | `PaperActionRequest` | `PaperActionResponse` | proposed |
| POST | `/api/paper/sessions/:id/kill` | `PaperActionRequest` | `PaperActionResponse` | proposed |
| POST | `/api/paper/sessions/:id/verify` | - | `PaperVerifyResponse` | proposed |
| POST | `/api/auth/nonce` | `NonceRequest` | `NonceResponse` | proposed |
| POST | `/api/auth/verify` | `SignInVerifyRequest` | `SignInVerifyResponse` | proposed |
| GET | `/api/auth/session` | - | `SessionResponse` | proposed |
| POST | `/api/auth/signout` | - | `SessionResponse` | proposed |
| POST | `/api/anchor/prepare` | `AnchorPrepareRequest` | `AnchorPrepareResponse` | proposed |
| POST | `/api/anchor/confirm` | `AnchorConfirmRequest` | `AnchorConfirmResponse` | proposed |
| GET | `/api/verify/:signature` | - | `AnchorVerifyResponse` | proposed |

"Proposed" means the route does not exist in `backend/` yet. `lib/api/client.ts`
implements it against fixtures today and against `API_BASE_URL` when
`NEXT_PUBLIC_API_MODE=live`.

## Modes

- `NEXT_PUBLIC_API_MODE=fixtures` (default): the client reads
  `web/fixtures/*.json` on the server, validates it, and returns it. No network.
- `NEXT_PUBLIC_API_MODE=live`: the client calls the backend resolved by
  `lib/api/backend-url.ts` (server only): `API_BASE_URL` for the hosted
  backend, else `http://127.0.0.1:8000` locally (`BACKEND_URL` only when a
  service binding injects it). The CoinGecko key is never in the browser
  and never in this package.

Browser code never imports `lib/api/client.ts`. It calls the app's own
`app/api/*` routes, which call the client. That keeps the server-only boundary
real and makes the fixtures/live switch one place.

## Fixtures

| File | Contents | Real parts | Proposed parts |
| --- | --- | --- | --- |
| `run-synthetic.json` | Long margin run, 3x, on a wavy series | `manifest`, `result` from `single_pool_run`, `splits`, `cost_sensitivity` | `positions`, `funding_accruals`, perp metrics |
| `run-liquidation.json` | Long margin run, 15x, on a crash | `manifest`, `result`, a real `liquidation` trade, `splits` | `liquidations`, `positions` |
| `run-short.json` | Short margin run, 3x, on a decline | `manifest`, `result`, real short trades, `splits` | `positions`, `funding_accruals` |
| `run-dead-pool.json` | Long run whose pool dies mid-position | `manifest`, `result`, a real `poolEnded` exit | `positions`, `funding_accruals` |
| `paper-session.json` | Short surviving and long near liquidation | none | all |
| `paper-events.json` | Session log | none | all |
| `universe.json` | 7 pools, alive and dead | `criteria`, `pools` via `universe_document` | `activity`, `status`, `died_at`, `quality` |
| `pools.json` | Pool list for pickers | derived from `universe.json` | - |
| `candles.json` | The base series for one pool | derived from the generator | - |
| `runs-list.json` | Four run summaries | derived from the run envelopes | `out_of_sample_return`, `anchored` |
| `indicators.json` | Registry dump | `IndicatorSpec` via `model_dump` | `component_outputs` |
| `risk-presets.json` | Three risk configs | `RiskConfig` document shape | the presets themselves |

Two real shapes the screens must not flatten:

- `liquidation_price` and `distance_to_liquidation` are `null` at or below 1x.
  A fully funded position has no liquidation price, so the UI says "not
  applicable" rather than drawing a price of zero.
- Effective leverage can sit below 1x on a thin pool, because the participation
  cap fills part of the order. `RunSummary.leverage` is non-negative for that
  reason, and the Lab shows the effective number beside the requested one.

Regenerate with `pnpm --dir web fixtures`. The script writes to a temporary
SQLite database and never touches `data/`, `.cache/` or the network.
