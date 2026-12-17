# Performance audit, 16 Dec 2026

Evidence first. Every number below was measured in this session; anything not measured is labelled as such. Correctness constraints from `AGENTS.md` sections 1 to 4 apply throughout: no feature removal, no mock substitution, no silent data truncation, no quota or auth bypass, no backtest semantics change.

## Test conditions

- Production build of this checkout (`next build`, Turbopack, Next 16.5.0), served with `next start` on port 3105 from an isolated dist dir (`.next-perfbase`).
- Backend: the repo's own e2e sandbox server (`scripts/e2e-sandbox.py serve`) on port 8105 against a prepared copy of the local cache (1,478 pools, 38,094 candles, 4 universes, 0 runs). Provider keys empty: cache only, no CoinGecko calls spent.
- Browser: Playwright Chromium, 1440px viewport, sequential navigations in one tab (shared HTTP cache after the first route), PerformanceObserver for long tasks and layout shifts, 2s settle per route.
- Limitations: local loopback only (no network latency, no Render cold spin-down), sandbox DB has no runs (Runs and Reports payloads are therefore lighter than a seeded deployment), single-run timings (no percentiles), INP not directly measured. Hosted numbers remain owner-verified under DEPLOY-001.

## Baseline (production build, before fixes)

Build wall time 172.6s (compile 42s, TypeScript 65s). Static output 2.9MB across 78 files; largest JS chunk 357KB raw (the Solana web3 chunk), largest CSS chunk 77KB raw. Turbopack does not emit a per-route First Load table, so per-route JS was measured as transferred bytes in the browser.

| Route | TTFB | FCP | DOMContentLoaded | JS transfer (wire) | Layout shift | Long tasks |
|---|---|---|---|---|---|---|
| `/` | 216ms | 856ms | 367ms | 395KB cold (19 scripts) | 0 | 6 (max 274ms) |
| `/lab` (first hit) | 7,144ms | 7,636ms | 7,798ms | 76KB (shared cache warm) | 0.0032 | 3 (max 344ms) |
| `/lab` (warm) | 47ms | 188ms | 112ms | cached | n/m | n/m |
| `/runs` (first hit) | 3,080ms | 3,220ms | 8,599ms | 34KB additional | 0.0008 | 0 |
| `/strategies` | 1,028ms | 1,172ms | 1,663ms | 31KB additional | 0.0179 | 0 |
| `/universe` | 1,764ms | 1,868ms | 1,814ms | 30KB additional | 0.0817 | 0 |
| `/reports` | 35ms | 152ms | 4,398ms | 112KB additional (web3 chunk) | 0 | 1 (67ms) |
| `/settings` | 45ms | 136ms | 2,896ms | 26KB additional | 0.0008 | 0 |
| `/markets` | 1,827ms | 1,936ms | 1,915ms | 9KB additional | 0.0072 | 0 |

Direct backend timings (loopback): `/api/auth/access` 5 to 269ms across repeats (148 bytes). `/api/pools?limit=100` first hit 4,315ms, second hit 45ms (47KB). The pool SQL alone takes 44ms warm on the sandbox DB.

Two patterns in the traces matter more than any single number:

1. Every workspace page load issues 12 to 18 fetches, including prefetch requests for every sidebar destination and two to three identical `/api/auth/access` checks. On two warm navigations the access check took 2,070ms and 2,130ms in the browser while taking 5 to 14ms directly, which points at contention between the prefetch storm and the single local backend process rather than at the access handler itself.
2. Routes with their own `loading.tsx` (Runs, Strategies) stream an in-shell skeleton. Routes without one (Lab, Reports, Universe, Settings, Markets) fall back to the root full-screen splash (`web/app/loading.tsx`), so in-app navigation flashes a full-screen loader and then jumps, which is also where the Universe layout shift (0.0817) comes from.

## Issue register

### PERF-01 Full-screen loading splash on five workspace routes

- Routes: `/lab`, `/reports`, `/universe`, `/settings`, `/markets`.
- Evidence: `web/app/lab`, `web/app/reports`, `web/app/universe`, `web/app/settings` and `web/app/markets` contain only `page.tsx`; the nearest boundary is the fixed full-viewport splash in `web/app/loading.tsx:5`. Runs and Strategies already have in-shell skeletons (`web/app/runs/loading.tsx`, `web/app/strategies/loading.tsx`).
- Impact: every in-app navigation to these routes replaces the whole viewport with a splash, then jumps to content. Perceived speed and smoothness suffer on the primary journey even when the server is fast.
- Fix: add `loading.tsx` per route mirroring the Runs pattern (same PageHeader title and subtitle, Pip status line, pulse skeleton blocks sized like the final layout). The root splash then only serves the initial document and unmatched segments.
- Risk: low. Loading UI only; e2e assertions were checked and none depend on the splash text.

### PERF-02 Duplicate access checks on every page

- Evidence: browser traces show `/api/auth/access` fetched two to three times per page load. Callers: shell wallet button (`web/components/shell/wallet-access.tsx:27`), Lab (`web/components/lab/research-lab.tsx:85` and `:93`), access page (`web/components/marketing/research-access.tsx:28`). `fetchAccess` in `web/lib/auth/wallet.ts:37` has no in-flight sharing.
- Impact: wasted requests that compete with real data during hydration; refresh-on-focus semantics are deliberate and must be preserved.
- Fix: single-flight sharing in `fetchAccess`. Concurrent callers share one request; once settled, the next call re-reads the service, so focus, midnight and post-sign-in refreshes keep their current freshness. No caching of auth decisions beyond the in-flight window.
- Risk: low, covered by a new unit test counting network calls.

### PERF-03 Solana web3 library loaded on Reports before any anchor action

- Evidence: first `/reports` visit transferred 112KB of additional JavaScript; the largest build chunk (357KB raw) contains the web3 `Connection` code. `web/components/reports/anchor-panel.tsx:7` statically imports `PublicKey` from `@solana/web3.js` and `:17` statically imports the transaction builder, although both are only used inside the sign-and-send handler (`:92`).
- Impact: every Reports visitor pays parse and execute cost for a library needed only if they choose to anchor a result.
- Fix: dynamic-import both modules inside the handler. The panel, memo preview and confirmation flow are unchanged.
- Risk: low. The click already shows a busy state; the import happens behind it.

### PERF-04 Pool listing N+1 and repeated subquery evaluation

- Evidence: `_pool_page` in `backend/src/strategy_lab/api/reference.py:594` runs one `get_pool` SELECT per row (100 rows at the Lab default, up to 500). `EXPLAIN QUERY PLAN` on the sandbox DB shows the last-bar correlated subquery evaluated six times per pool across the count and page CTEs. First-hit `/api/pools?limit=100` took 4,315ms against 45ms warm.
- Impact: cold-cache pool listing (hosted spin-down, new process) is the slowest data call on the Lab journey; the Lab already bounds its prefill wait at 8s because of this class of cost.
- Fix: batch the pool metadata fetch into one `IN` query per page (same rows, same order, same response), and materialise the matched CTE once if the query plan confirms identical output. Response bytes and hashes are unchanged.
- Risk: medium-low. Query shape only; existing reference API tests must pass unchanged, plus a before/after output comparison on the sandbox DB.

### PERF-05 Marketing home long tasks

- Evidence: `/` cold load produced six long tasks, the largest 274ms.
- Status: deferred. GSAP is already imported lazily inside `web/components/marketing/marketing-motion.tsx:35`, charts are already route-split, and the remaining cost is the entrance animation itself. Changing it trades visual intent for an unmeasured gain; revisit with a cold-context trace if the marketing route becomes a judging entry point.

### PERF-06 Unused react-query dependency

- Evidence: `@tanstack/react-query` is declared in `web/package.json:32` and imported nowhere under `web/app`, `web/components` or `web/lib`.
- Fix: remove the dependency (install-time cost only, no bundle effect since it is never imported). Separate commit so the lockfile change is reviewable. Done in this slice.

### PERF-07 Research pool search rehashes every candle three times

- Found via the e2e audit failure triage, not by intuition: `/api/research/pools?q=SOL` took 4,629ms warm and returned 3.6KB.
- Root cause: `_COVERAGE_SQL` in `backend/src/strategy_lab/api/research.py` called the Python `research_evidence` UDF (which recomputes the candle provenance hash) three times per candle over every candle at the working timeframe, before any search narrowing. `_AVAILABLE_SQL` had the same shape for page pools.
- Fix: compute evidence once per candle and materialise it as a CTE (`AS MATERIALIZED`, supported by both SQLite and PostgreSQL; a `LIMIT -1` fence was tested first and rejected because PostgreSQL raises SQLSTATE 2201W on negative limits, which would have broken the hosted deployment), then reuse the single value for the coingecko count, the verified count and the retrieved-at maximum. The handler also pushes its search predicate into the coverage CTE, so a narrow search hashes only matching pools' candles. Verification semantics are unchanged: the same hash comparison still runs for every counted candle.
- Evidence of equivalence: handler output hashes (SHA-256 of the full JSON response) are identical before and after across eight cases (default, text search, address search, unverified, min_candles, page 2, 1d timeframe, text plus unverified). Timings on the sandbox DB: default 6,575ms to 2,183ms, `q=SOL` 4,503ms to 1,547ms, `q=BONK` unverified 1,701ms to 37ms, 1d 2,205ms to 898ms. The remaining cost is one Python hash per candle, which is the integrity check itself; caching evidence across requests was rejected because provenance must reflect current candle bytes.
- Note: the PostgreSQL translator renders `research_evidence(...)` as a CASE expression per DECISIONS in `postgres.py`; the single-call shape keeps that translation intact (the call arguments contain no nested parentheses).

### Checked and already good

- Heavy charts are route-split with `next/dynamic` and removed on unmount (`price-chart.tsx`, `equity-chart.tsx`, `replay-chart.tsx`).
- GSAP and ScrollTrigger load lazily on marketing pages only.
- Fonts are local variable fonts with `display: swap`; the mono face is not preloaded.
- Backdrop blur is limited to dialog backdrops and the sticky header.
- No `refetchInterval` polling was found in the web app; timers are one-shot or visibility-scoped.
- Pool SQL uses the candles primary key for last-bar lookups; no missing-index full scan was found.

## After results

Same harness and sandbox DB. Browser-cold means a fresh browser context; the servers were warm, so cold-route server costs (PERF-04 first hit) are not re-measured by these numbers.

| Route | TTFB | FCP | DOMContentLoaded | Notes |
|---|---|---|---|---|
| `/lab` (warm) | 67ms | 180ms | 226ms | In-shell skeleton streams first (document first byte 85ms) |
| `/universe` | 41ms | 144ms | 85ms | Skeleton in first stream; layout shift source removed |
| `/settings` | 51ms | 204ms | 795ms | CSS/JS parse still dominates DCL locally |
| `/markets` | 52ms | 228ms | 134ms | |
| `/reports` | 53ms | 176ms | 207ms | Cold-context script transfer 281KB total, largest chunk 72KB: the 357KB raw web3 chunk is absent until an anchor action (PERF-03) |
| `/runs` | 56ms | 188ms | 330ms | |

- Pool listing after restart: `/api/pools?limit=100&ranked=true` first hit 102ms, then 47ms and 22ms (OS page cache warm from earlier runs, so the 4,315ms fully-cold baseline is not directly comparable). Response bytes and hash stable across repeats; SQL-level equivalence (materialised CTE and batched metadata versus the original) was proven row-for-row on eight cases before the change.
- Research pool search: see PERF-07 (4.5s to 1.5s for `q=SOL`; 1.7s to 37ms for a narrow two-pool search).
- Access checks: concurrent mounts now share one request (unit-tested). Staggered island hydration can still produce a second check on the Lab; a TTL cache was rejected because it would cache tier and quota decisions (see DECISIONS).
- In-app navigation Lab to Universe: no full-screen splash observed during polling; the heading settled in about 350ms locally with the skeleton streaming first.
- Mobile: Lab at 390x844 shows no horizontal overflow (scrollWidth 375) and no console errors.

## Verification actually run

- Production build green (twice; the first attempt caught a type error in the new dedupe test, fixed and rebuilt).
- Web unit suite: 1,106 passed, 8 skipped, 0 failed. Three `load-runs` failures found and triaged as stale expectations against the deliberate envelope cap in `b2be836` (list views cap at the newest 100 runs, concurrency 3); expectations updated, file green 9/9.
- Web lint clean; TypeScript clean via the production build.
- Backend: `test_cache`, `test_pools`, `test_market_history`, `test_research_markets` green, plus a broad `-k "research or pool or cache or universe or market_history"` subset green; Ruff and strict mypy clean on touched files; secret scan and boundary check clean. The full 1,950-test backend suite was started but interrupted by the harness before completion, so it is not claimed here; the last full pass remains the 14 to 15 Dec records.
- Browser e2e audit (production server, repo harness): 46 passed and 1 failed in each of two full runs. The failure was triaged to a stale predicate left behind by `a98d369` (builder search moved to `/api/research/pools`; the spec still waited for `/api/pools?q=SOL`). Predicate corrected; the spec file then passed 5/5 in isolation, including the previously failing case. Combined evidence: 47/47 audit cases pass with the fixes, with the caveat that the full suite was not rerun end-to-end after the predicate fix.
- Playwright route timings, cold-context Reports transfer check, streaming skeleton check, in-app navigation probe and 390px Lab screenshot with console check, all on the production build.

## Deferred and residual

- PERF-05 marketing long tasks (entrance animation cost; GSAP already lazy).
- Prefetch behaviour: sidebar links still prefetch dynamic-route shells. With in-shell skeletons those shells are cheap, and the 2.1s access stalls seen once in the baseline did not recur in the after pass, but the prefetch count per page load is unchanged (17 fetches on the Lab). Revisit with hosted traces if contention appears on Render.
- `marketing.css` is imported by the root layout for every route (about 28KB of the CSS chunk). Scoping it to marketing routes needs a route-group layout and a visual pass over 18 marketing pages; deferred as low benefit against regression risk.
- Cold first-hit costs on a spun-down hosted instance (route chunk loading, OS page cache) are only partially addressed by PERF-04; the skeleton streaming (PERF-01) is what keeps those navigations feeling instant.

## Performance budget

From the warm baseline, with headroom for hosted latency:

- Workspace route document: TTFB under 500ms warm, FCP under 1,000ms on loopback.
- Additional JS per workspace route (cold, per route): under 150KB wire excluding shared chunks; Reports must not transfer the web3 chunk before an anchor action.
- Layout shift per route: under 0.05 (Universe was 0.0817 before PERF-01).
- No long task over 200ms during ordinary navigation after hydration.
- `/api/pools` warm: under 100ms at limit 100 on the sandbox DB; identical response bytes before and after PERF-04.
- Enforcement: this document plus a repeat of the route timing script at each milestone; no CI timing gate is added because shared runners make absolute timings flaky (recorded here rather than pretending otherwise).
