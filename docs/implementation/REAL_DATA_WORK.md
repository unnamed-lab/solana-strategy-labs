# Real data integration and validation

8 December 2026. Extends the current implementation, including uncommitted replay
and saved-strategy work. Those files are not a clean baseline and must not be
discarded or swept into a commit.

## Work list

- [x] Audit current implementations, provider documentation and baseline checks.
- [ ] Extend cache-first provider capabilities, historical reads and opt-in live validation. **In progress**
- [ ] Connect chart timeframes, pagination and indicator presentation to those reads.
- [ ] Validate actual engine replay, persistence and real-data provenance end to end.
- [ ] Run checks and independent reviews, document results and remaining limits.

## Tool map

- Local tools: read, glob, grep, patch, shell, question, webfetch, websearch,
  execute, skill and subagent; parallel wrapper for independent calls.
- MCP servers: 21st (UI references), Hugeicons (existing icons), OpenCode
  (sessions/resources), Web3Auth (not needed). No CoinGecko docs or Playwright
  MCP is exposed; official HTTP documentation and installed Playwright are the
  available alternatives. No MCP browser pass will be claimed.
- Agents: explore and general. Project instructions request parallel lanes and
  independent code, security, test-gap and accessibility reviews.
- Skills: the installed skill catalogue in the session is available. Relevant
  specialities are API integration, CoinGecko, frontend-design-guidelines,
  Impeccable, testing and browser automation. No separate plugin or slash-command
  inventory tool is exposed; package scripts are the project commands.

## Constraints

- One existing CoinGecko client, Python engine and SQLite store. No live trading
  or wallet changes, no new provider without a demonstrated need.
- Public reads cannot spend API quota. Explicit operator ingestion remains the
  network door; chart paging reads stored history.
- All actual live calls must use the existing ledger/budget client. No key files
  are read or printed. Synthetic fixtures remain explicitly labelled.
- Only this task's files/hunks may be committed after green checks. Existing
  uncommitted work remains untouched unless an integration fix is necessary.

## Implementation map and gap analysis

| Area | Existing implementation | Work in this slice |
| --- | --- | --- |
| Frontend | Next.js 16.5 App Router, React 19, local hooks/preferences, TanStack Query installed; six-page shell | Preserve routes and visual tokens; normal runtime defaults to real data |
| Backend | Python, FastAPI, pydantic boundaries, request-scoped SQLite connections | Extend reference reads, reuse `engine/runner` for all runs |
| Storage | Standard-library SQLite, additive idempotent schema in `store.py`; raw responses in ignored gzip files | No replacement ORM; new work reuses existing tables |
| Provider | `ingest/client.py`, httpx, ledger, budget guard, limiter, coverage log, settled-only ingestion | Known-address metadata, bounded provider validation, safe errors and retry reserve guard |
| History | `api/reference.py` read-all then slice; web proxy pages by exclusive end | Bounded SQL reads, truthful exhaustion and complete-bucket chart aggregation |
| Chart | lightweight-charts 5.3, candle/volume series, separate study panes, indicator parity fixtures | Request selected interval, meaningful viewport and preserved backwards paging |
| Indicators | Python registry/compiler and parity-tested web series; null warm-up, completed coarse buckets | Reuse, do not add a competing engine |
| Backtests | Pure Python spot/modelled margin, next-open signals, costs/stops/trailing/liquidation, persisted manifests/trades/equity/risk | Validate frozen actual candles and observed/unobserved parity |
| Replay | Existing uncommitted recorder, immutable sidecar/chunks, pure cursor, chart and controls | Exercise actual data end to end; correct run-to-replay identity integration |
| Tests | pytest/MockTransport; Vitest contracts/indicators/replay; installed Playwright scripts | New opt-in network suite lives outside default offline tests |

Provider choice: keep CoinGecko Onchain. Official endpoint overview, pool OHLCV
and pool-address reference fetched on 8 December. Pro sends `x-cg-pro-api-key`;
native intervals used here are 1m, 5m, 15m, 1h, 4h, 12h and 1d. REST also
documents seconds, deliberately not added to the strategy DSL. 30m is a
complete-bucket aggregation, not a native request. Each page has at most 1,000
rows and each range at most six months. No-swap intervals remain absent.

Birdeye's official legacy token OHLCV reference was reviewed: it has 30m and
other intervals, uses `X-API-KEY`, and separates token volume `v` from `vUsd`.
It is deprecated in favour of V3 and would introduce token-versus-pool identity,
credentials, provenance and plan concerns without solving a current gap. No
second provider or silent fallback is added. No Birdeye live call was made.

Initial gates were not green: root check stopped at pre-existing mixed line
endings in `api/app.py` and `store.py`. Initial web run found an impossible daily
viewport test expectation (minimum 23,040 and maximum 20,000), plus three timeout
failures under 24 concurrent workers. These are baseline findings, not passing
results. Focused tests and a bounded-worker rerun follow implementation.

User steering on 8 December: remove synthetic data from normal product use.
Keep explicitly selected fixture mode only for deterministic tests and UI QA.
Real-data errors must never load a generated scenario.

## Approved scope extension

The user requested top-100 crypto, global stocks and forex pair search. Clarified
and approved: **search and candlestick charts first**, **global stocks**.
Non-Solana instruments must remain chart-only, never sent into the pool execution
engine. Preserve six-page navigation by placing browsing in the Lab. Crypto
rankings mean CoinGecko market-cap rankings; forex is a supported-pair catalogue,
not a fabricated market-cap ranking. Another provider is required for stock and
forex data. Credentials remain server-only; missing access is an unavailable
state. Public reads must not become an unlimited external API proxy.
