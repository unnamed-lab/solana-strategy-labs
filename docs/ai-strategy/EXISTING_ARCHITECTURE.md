# Existing strategy architecture

## Inspected 11 December 2026

The actual stack is Python 3.13, FastAPI, Pydantic and SQLite plus Next.js 16.5,
React 19, TypeScript, zod, Tailwind and pnpm. The old all-TypeScript monorepo
sketch is not the runtime architecture. Tests are pytest, Vitest and Playwright.

## Lifecycle and source of truth

1. `web/components/strategies/strategy-builder.tsx` owns the form draft.
   `web/lib/strategy-builder.ts` turns `builder/v1` into `strategy/v1` and applies
   the frontend zod pre-flight validator in `web/lib/contract/strategy.ts`.
2. Explicit saves use `web/lib/api/strategies.ts`, same-origin Next API routes,
   and `backend/src/strategy_lab/api/strategies.py`. Owner/session, trusted Origin,
   CSRF and revision guards apply. Anonymous sessions are supported by the
   existing application. AI settings must not enter these calls.
3. `backend/src/strategy_lab/strategy/schema.py` is authoritative. Strict frozen
   Pydantic models refuse extras, bad parameter combinations and timeframes.
   `strategy/registry` owns indicator metadata, bounds, defaults and calculations.
   `/api/indicators` publishes that metadata; generated indicator docs have a
   drift test. No existing AI provider dependency or local encrypted vault exists.
4. `strategy/saved.py` stores a canonical document and hash plus optional visual
   settings. Optimistic revision guards prevent overwrites. Revisions are not a
   complete historical version store. Do not present them as one.
5. The builder explicitly validates cached history using `/api/dataset`, saves,
   then explicitly posts `/api/runs`. `api/build.py` validates run-level risk and
   cost assumptions, which are intentionally separate from strategy rules.
   `engine/runner.py` is the shared HTTP/CLI entry to the one execution engine.
6. The run manifest snapshots the exact strategy, risk, costs, engine version,
   requested window and candle identities. Run storage freezes data and results.
   Reports and replay read those records, not the currently edited strategy.

## UI and data

Existing routes include Lab, Strategies, Runs, Reports, Universe and Settings.
`/strategies/new` already contains the registry-backed manual form, data
validation, save and run controls. Forest/lime tokens and Instrument Sans are
established. No new theme or chatbot-first navigation is necessary.

Market data enters through `strategy_lab/ingest`, with cache, ledger, coverage
and closed-bar checks. Public research routes are cache-only. This work needs
no live market-data calls. Existing structured logs and error envelopes must
never receive provider keys or conversation payloads.

## Compatibility limits and risks

- Engine rules support nested all/any/not, between, lag and coarser timeframes.
  The incumbent visual form only represents flat AND comparisons at one
  timeframe, risk-percent sizing, a required stop and R-multiple target. Extend
  flat OR without changing the engine; refuse unrepresentable imports rather
  than silently flattening them.
- The browser validator does not validate indicator names/registry bounds. New
  import validation must add registry-backed checks before marking a draft valid.
- All indicators currently publish batch-only support. Do not promise that an
  AI-generated strategy is paper-trading eligible.
- Large pre-existing uncommitted changes include builder, history, persistence,
  reports and E2E work. Keep them intact; no destructive migration or cleanup.
- Existing progress reports three Lab test failures and an unavailable replay
  probe. Re-run gates, do not attribute old failures to successful verification.
- Direct provider access can fail CORS. Never proxy or bypass browser security.
- Same-origin encryption does not protect against active XSS, malicious browser
  extensions or compromised dependencies. Local keys are not recoverable after
  loss of the browser profile. No absolute security claim.

## Privacy boundary

Browser memory -> user-confirmed provider URL: prompt, selected context and key
(key only in authentication headers). Optional IndexedDB: encrypted provider
configuration and credential plus non-extractable AES-GCM CryptoKey. Conversation
history is memory-only in the first slice. There is no AI backend route.

Explicit normal Save -> application backend: canonical strategy and builder
settings only. No provider config, key, messages or AI response is passed to save
or run APIs. A provider necessarily receives prompts sent to it. Saving the final
strategy uploads that strategy under the existing application ownership model.
