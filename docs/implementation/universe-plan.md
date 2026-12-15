# CoinGecko Universe implementation plan

Date: 12 December 2026

## Task state

- [complete] Audit the existing Universe, Lab, data service and official API contracts.
- [complete] Finalise the scoped design, endpoints, file map and acceptance tests.
- [complete] Add tested server-side discovery, metadata and candle services.
- [complete] Connect the existing Universe interface and Lab hand-off to validated data.
- [in progress] Exercise error, stale, empty, race and responsive states; independent reviews.
- [pending] Run integrated gates, record evidence and commit only owned changes if green.

## Constraints

- Preserve the existing Python/FastAPI/SQLite backend and Next.js frontend.
- Keep provider requests inside the existing ingest boundary and protect the quota.
- Keep existing emerald tokens, shell, chart library and simulation notice.
- Never turn missing data into zero, infer death from a request failure, or substitute fixtures.
- Preserve unrelated working-tree changes. No push is authorised.

## Design and approaches

The supplied implementation brief fixes the intended outcome. Reuse Python ingestion,
SQLite, Next route handlers, browser preferences and lightweight-charts. Keep the
sidebar and forest/lime tokens. At 1672 by 941 the reference has a 225px sidebar,
approximately 1045px table column and 347px detail column. Stack the detail below
the table on narrower screens. Replace unsupported funding/volatility figures with
observed activity and trustworthy age. Keep 44px touch controls and keyboard selection.

Alternatives considered: a browser/API-key client is unsafe; public on-demand paid
ingestion conflicts with the existing quota policy; a background indexer adds unjustified
operational cost. Chosen: explicit bounded operator ingestion plus cache-only public
browsing. A missing cache is an unavailable/empty state, never an example response.

Discovery is a limited imported dataset, not a survivorship-complete frozen research
universe. Existing frozen-universe membership, maxima, run manifests and engines do
not change. Store latest market snapshots separately from historical maxima. Activity
means positive observed 24h volume/transactions; inactive requires explicitly zero
volume and transactions for a pool at least 24h old. Otherwise unknown. An old bar,
outage or unavailable metric is never proof of death. Stale snapshots retain their
as-of label and never claim current market conditions.

## Verified official endpoints, 12 December 2026

Network: `solana`. Pro base `https://pro-api.coingecko.com/api/v3`, header
`x-cg-pro-api-key`; Demo uses `https://api.coingecko.com/api/v3` and
`x-cg-demo-api-key`. No implicit host/key fallback.

| Purpose | Path below API base | Parameters and access |
| --- | --- | --- |
| Top | `/onchain/networks/solana/pools` | `include=base_token,quote_token,dex`, `page`, `sort=h24_tx_count_desc` or `h24_volume_usd_desc` |
| Trending | `/onchain/networks/solana/trending_pools` | same include/page, `duration=24h` |
| New | `/onchain/networks/solana/new_pools` | same include/page; past 48h only |
| Search | `/onchain/search/pools` | `network=solana`, `query`, same include/page; name/symbol/token or pool address, not arbitrary DEX search |
| Detail | `/onchain/networks/solana/pools/{address}` | same include; validate response identity |
| DEX IDs | `/onchain/networks/solana/dexes` | `page`; names from returned metadata |
| OHLCV | `/onchain/networks/solana/pools/{address}/ohlcv/{timeframe}` | existing cache-first ingestion, USD/base, limit 1000, empty intervals off, before timestamp pagination |

Top/trending/new/search return at most 20 pools per page; beyond ten pages requires
Analyst+. This application caps imports at ten pages irrespective of plan. Native
chart intervals: 1m, 5m, 15m, 1h, 4h, 12h, 1d. Pro seconds exist but remain unsupported.
Provider cache frequency: discovery 30s paid/60s public, details and OHLCV 10s paid/60s
public, DEX 60s. Application reuse: discovery 300s, detail 60s, DEX 86400s; closed
candles remain immutable. These are application policies, not freshness guarantees.

Sources: official CoinGecko Docs MCP and endpoint pages under
`https://docs.coingecko.com/reference/`; GeckoTerminal Swagger landing page;
`https://www.coingecko.com/en/api`; `https://github.com/coingecko/skills`.
The official skill was installed with `npx skills add coingecko/skills --skill
coingecko --agent opencode --global --yes`, listed for OpenCode and invoked after
installation. Static review: text-only runtime instructions, approved with domain
and secret-access constraints. Publisher-only CI is not executed. No telemetry.

## File map and storage

- New `backend/src/strategy_lab/ingest/universe_models.py`: strict normalised models,
  defensive parsing, stable `solana:address` discovery IDs, bare engine IDs.
- New `backend/src/strategy_lab/ingest/universe_store.py`: one small additive discovery
  snapshot cache table, latest snapshot in existing pool metadata JSON, cache-only
  query/detail, metrics and freshness. No duplicate candle or favourites tables.
- Extend `ingest/client.py` with allowlisted, TTL-reused, coalesced discovery/detail/DEX
  methods through existing ledger, raw recorder, timeout and bounded retry transport.
- New `ingest/universe_cli.py`: dry-run import, explicit `--yes`, bounded pages and
  optional selected-pool history through existing OHLCV importer. No worker/indexer.
- New `api/universe.py`, register router in `api/app.py`: read-only scoped catalogue
  and exact detail. Existing reference routes remain compatible.
- New `web/lib/contract/discovery.ts`, `web/lib/universe/{model,server}.ts`,
  `web/app/api/universe/{route.ts,pools/[poolId]/route.ts}`: validated seams, no key.
- Replace only `web/app/universe/page.tsx` and `components/universe/universe-screen.tsx`;
  add focused pool-detail/chart components using existing candle controller/PriceChart.
  Leave Settings' legacy loader unchanged.
- Minimal `web/app/lab/page.tsx` and `components/lab/research-lab.tsx` hand-off: resolve
  exact identity, carry network/address/DEX/base/quote/timeframe/source, show a clearly
  labelled selected-market preview, retain strategy execution timeframe and readiness.
- Documentation: this plan, a bounded report, state files and environment examples
  only if new configuration is actually necessary. No new dependency planned.

## Test-first delivery

1. Parser/store tests: null versus zero, malformed fields, duplicate pool IDs, XSS text,
   negative/non-finite numbers, unknown creation, status evidence, correct scoped sums,
   maxima preserved, empty cache, stale cache and read-only public routes.
2. Client tests: exact endpoint/params/header, no retries on 4xx, bounded 429/5xx/timeout
   retries, raw-cache reuse and equivalent in-flight calls including cancellation.
3. UI model/contract tests: filters, search including DEX and mints, null-last sorting,
   pagination, favourite identity compatibility, URL hand-off and missing data.
4. Browser tests with synthetic transport fixtures: non-first duplicate-pair selection,
   chart identity, interval change, older data, empty/error/retry/stale/partial data,
   favourites/reload, Universe to Lab, blocked invalid lookup, all six viewport widths.
5. Opt-in real API smoke outside default tests, at most three attempts per newly
   verified endpoint, through the ledger/raw store only. State actual outcomes.
6. Root `pnpm check`, dependency audit, production build, independent code/security/
   test-gap/accessibility review, Impeccable/21st/web-guidelines checks. Do not claim
   complete acceptance or commit if gates fail.

## Risks and boundaries

- Existing large dirty tree and concurrent browser use: no unrelated staging, resets,
  cache deletion or server termination. Use own ports/output and name blocked checks.
- Browser search is over the imported catalogue; remote search imports are operator-only.
  Top/new/trending have selection bias and cannot prove all historical dead pools exist.
- A chart does not prove native execution-history coverage; Lab gates stay unchanged.
- The 21st reference comparison used Financial Markets Table, Market Watchlist and
  Trade Journal Table previews. Code retrieval was quota-locked, so no external code,
  sample data, theme or dependency is copied.
- Shared MCP browser was navigated by another task during baseline capture. Isolate
  automated acceptance in its own browser and avoid treating an old snapshot as current.

## Available capability map

Available native tools: read/glob/grep/patch/shell/question/skill, webfetch/websearch,
execute, parallel wrapper and explore/general/free-review agents. No todo tool exposed;
task state is tracked above. MCP catalogues: CoinGecko Docs (documentation, not data),
21st, Hugeicons, Playwright, OpenCode and Web3Auth. Use only applicable approved servers.
Installed skill catalogue was listed using `skills list -g -a opencode`; the harness
also exposes Superpowers skills. No slash-command execution tool or plugin-management
tool is exposed. Process: brainstorming/writing-plans/TDD; API: coingecko; UI: impeccable,
frontend-design-guidelines and screenshot replica; verification: Playwright plus tests;
reviews: independent free-review, maximum two children at once, no model override.

## Verification ledger

- Parser/store/client/API suites: 40 tests passed after review corrections. Web model
  and hand-off suites: 20 tests passed. Full gates and browser acceptance not yet run.
- Live top-pools import: one ledgered provider attempt, successful validated response
  stored in the existing database/raw cache. No browser-triggered provider request.
- Independent backend review findings: whole-operation attempt ceiling, transactional
  pool writes, contradictory token identity, malformed optional image URLs, empty-page
  observation time and cache-versus-network attempt accounting addressed. Added tests.
- Ruling: continue in place on feature branch with no worktree copying. The user asks
  to integrate the extensive existing uncommitted Lab/chart work; a clean HEAD worktree
  would omit those dependencies. Preserve all unrelated changes and stage owned hunks only.
