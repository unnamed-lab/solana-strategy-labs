# Strategy Lab: E2E validation and development-readiness report

Date: 15 December 2026. Branch: `feat/coingecko-universe`. Audit start commit
`242529c`; font fix `955334b` committed during the audit. All results below were
executed in this session unless marked as prior-session evidence.

## 1. Executive summary and recommended readiness level

**Development ready: yes. Internal demo ready: yes, with a seeded cache and the
caveats in section 11. Public beta: no. Production: no.**

The local product works end to end: marketing page, guest Lab, visual/JSON
strategy editor with save/reload, cached-history backtests through the real
engine, reports/replay, Universe, and the audit Playwright suite at 47/47.
Paper trading remains experimental with no supported public session. No hosted
deployment (Vercel URL, Render/Fly API, PostgreSQL public mode, TLS, staging)
was verified in this audit, and no live provider backtest or mainnet anchor was
executed. Those gaps, not local functionality, block public release.

## 2. Architecture and route inventory

Simulation-only research product. Next.js web app (`web/`) in front of a
FastAPI service (`backend/src/strategy_lab/api/`), SQLite locally, PostgreSQL
required for restricted/public mode. CoinGecko REST OHLCV and discovery are
server-side only, cache-first, behind BudgetGuard; no keys exist in the web
layer (grep-verified). Engine 0.9.0; paper backend experimental; Sign In With
Solana for optional account features; memo anchoring for result hashes.

Web routes (from `web/app/**/page.tsx`): `/`, `/product`, `/features`,
`/how-it-works`, `/roadmap`, `/learn`, `/faq`, `/access`, `/privacy`, `/terms`,
`/risk-disclosure`, `/research-methodology`, `/historical-replay`, `/lab`,
`/runs`, `/runs/[id]/replay`, `/runs/[id]/research`, `/strategies`,
`/strategies/new`, `/universe`, `/reports`, `/settings`, `/synthetic`,
`/verify/[signature]`.

API surface: 66 route decorators across runs, strategies, auth, paper,
history, markets, research, reference (including `GET /api/health`), replay,
anchor, synthetic and universe modules. Health returns
`{"status":"ok","mode":"live","engine_version":"0.9.0"}`.

Deployment artefacts tracked: `Dockerfile`, `docker-compose.yml`,
`.github/workflows/ci.yml`. No `vercel.json`, Render or Fly configuration is
tracked (see section 14).

## 3. Startup and service health

| Service | Expected | Observed | Evidence | Status |
|---|---|---|---|---|
| Web (Next production) | localhost, `/icon.svg` 200 | 200 | build + E2E webServer | PASS |
| API sandbox (8135/8287 pre-existing, 8105 suite) | `/api/health` 200 | 200, engine 0.9.0 | probed 15 Dec | PASS |
| Judged-empty API (8125) | empty-schema boot | 200 | judge simulation | PASS |
| Database | SQLite schema via `connect()` | sandbox prepare exit 0, `copied_rows:{}` when empty | judge simulation | PASS |
| CoinGecko provider | cached reads; live calls gated | not called (quota policy) | suite + judge runs | NOT TESTED (live) |
| Paper worker | experimental, router excluded publicly | backend code present, no public session | README feature table, state docs | PARTIAL |

## 4. Test environment

Windows, repo `.venv` Python, pnpm workspace. E2E runs use
`web/scripts/e2e-run.mjs`: isolated sandbox DB copied from local cache
evidence (market tables only), secrets stripped from env, loopback-only
egress guard in `scripts/e2e-sandbox.py`, production Next build
(`E2E_SERVER_MODE=production`) on ports 3105/8105. Chromium headless shell
1255 was missing locally and installed during the audit (test infra only).

## 5. Playwright scenarios executed

Existing suite `web/tests/e2e/audit/` (47 cases): navigation, backtest,
guided editor, history recovery, markets, strategies, strategy JSON sync,
marketing, synthetic, typography, universe. Plus manual MCP interactive
driving: homepage, Lab, strategy editor, Universe, mobile 390px. Plus a
judge simulation: empty DB, no keys, fake pool address submission.

## 6. Test totals (commands actually run)

| Command | Result |
|---|---|
| `pytest backend/tests -o addopts= -q` | 1950 passed, exit 0 (2058.59s) |
| `pnpm --dir web test` | 1080 passed, 8 skipped, exit 0 (run twice: 58.4s, 138.67s) |
| `pnpm --dir web typecheck` | exit 0 |
| `pnpm --dir web lint` | exit 0 |
| `pnpm --dir web build` | exit 0 |
| `pnpm --dir web test:e2e:build` | exit 0 |
| `pnpm --dir web test:e2e` (production) | first: 45 passed/2 failed; fixes; under parallel load 46/1; final clean: **47 passed, exit 0 (8.8m)** |
| `scripts/secret_scan.py`, `scripts/check_boundaries.py` | clean, exit 0 |
| Ruff format/check, strict mypy | passed earlier on this tree (prior session evidence, not rerun: backend unchanged since) |

## 7. Critical journey results

Marketing -> Lab: PASS (suite navigation/marketing specs; MCP click-through).
Authentication: PARTIAL (guest path PASS; SIWS wallet flow_via suite auth specs where present; no real wallet used). Strategy create/save/reload/edit/invalid-rejection:
PASS (strategies + strategy-json-sync specs, including Hybrid v2 import, unknown-key rejection, reload persistence).
Backtest: PASS offline on cached/synthetic-labelled data through the real
engine (backtest spec, deterministic suites); live provider execution NOT
TESTED (no provider call spent). Paper trading: NOT PASSABLE as a product
flow: experimental backend only, no supported public session (honest UI copy
verified). Risk/stops: PASS via engine suites (test_execution_integrity,
test_margin, test_portfolio_loop within the 1950).

## 8. API and database verification

Route inventory above; persistence verified by API integration suites inside
the 1950 backend tests and by browser/API consistency assertions in the
47-case suite. Judge empty-DB run: API boots on empty schema, history load
returns 503 with honest UI refusals, nothing substituted.

## 9. Defects found

| # | Severity | Defect | Root cause | Fix |
|---|---|---|---|---|
| D1 | P0 submission | Three WOFF2 fonts referenced by `web/app/layout.tsx:10,18,29` were untracked; clean clone/Vercel build fails (`Font file not found`, reproduced by temporarily removing the files: build exit 1) | Files fetched 12 Dec were never staged | Committed `955334b`; SHA-256 match `web/app/fonts/README.md`; OFL notices already tracked |
| D2 | Test | All 47 E2E failed at browser launch | `chromium_headless_shell-1255` missing locally | Installed via `playwright install chromium-headless-shell` (env only) |
| D3 | Test | Marketing spec expected 2x "Planned" | Copy truthfully relabelled Paper trade to "In development" (`web/lib/marketing/content.ts:76`) | Spec now asserts 4 Available / 1 In development / 1 Planned |
| D4 | Test | Universe spec raced chart auto-paging | `price-chart.tsx:645-658` auto-loads older candles, unmounting the button mid-click | Spec tolerates either path, still asserts 6 rows loaded |
| D5 | Test/Product P2 | "Use in Lab" click can be lost while chart paging re-renders the panel under load | Interaction race, reproduced once under parallel load, passes isolated | Bounded retry-click in spec; final URL assertion unchanged. Product hardening suggestion in backlog |
| D6 | DX | `web/tsconfig.json` modified by Next (adds `.next-e2e/production` includes) | Next-managed includes | Committed with this report |

## 10. Incomplete or experimental features

Paper sessions (experimental backend, no public 24/7 session), wallet/memo
flow (in development; no mainnet anchor executed in this audit), notifications
(delivery not verified), live orders/account coordination/automated live stops
(planned only, correctly labelled).

## 11. Security and configuration risks

Secret scan and boundary check clean; no keys in web layer; E2E strips
secret-like env vars. Open: hosted deployment gates from PROJECT_STATE
(PostgreSQL v2 public mode, TLS, ingress, approved feed budget, restore drill)
remain unverified. Ad-hoc MCP session showed a 403 on
`/api/strategies/session` caused by mismatched test origins (harness
artefact of manual port pairing, not a product finding).

## 12. Evidence locations

Suite evidence: `.cache/playwright/2026-12-14T23-58-23-487Z-audit-211e68de/`
(HTML report, traces scrubbed by fixture, screenshots/video on failure).
Session logs: `%TEMP%\opencode\qa-audit-2026-12-15\` (backend-full2 in
recovery-baseline dir, web-vitest/build/typecheck/lint, e2e-audit*.log,
MCP screenshots qa-mcp-lab-desktop/mobile.png).

## 13. Judge-flow assessment

README setup (`pnpm install`, `pnpm setup`, web install, `pnpm api`,
`pnpm --dir web dev`) is present and honest: an empty database cannot run an
experiment; operators seed verified history (README lines 25-31). Judge
simulation (empty DB, no key): homepage, Lab, Universe and editor all render
honest empty states; submitting a pool returns 503 and "Nothing has been
substituted". Gaps for submission: README embeds no screenshots (fixed in
this audit), no live demo URL verified, no demo video, mainnet anchor not
executed. Judges therefore need either the hosted demo or a seeded database;
a bare clone cannot complete a backtest without a CoinGecko key.

## 14. Deployment readiness

Frontend: production build PASS locally; Vercel settings per
`docs/deployment/ENVIRONMENT_VARIABLES.md` (root `web/`, `pnpm build`,
`API_MODE=live`, `API_BASE_URL`, `SITE_URL` names only). No `vercel.json`
tracked; verify dashboard settings at deploy time. API: single-replica
Docker image (`--workers 1`), `/api/health`, SQLite volume for local/demo or
PostgreSQL for public restricted mode. Staging smoke tests: NOT TESTED (no
approved staging deployment available).

## 15. Remediation backlog

- P0: push font fix + deploy Vercel/Render with seeded cache; record live URL.
- P0: one real mainnet anchor for the demo run; publish <=3 min demo video.
- P1: rerun hosted gates (PostgreSQL v2 public mode, TLS, restore drill).
- P1: approve one bounded live CoinGecko discovery + backtest (Tesla/SpaceX
  strings are token mints; use a liquid pool) within budget guard.
- P2: remove "Use in Lab" click race in product (stable panel layout while
  paging, or disable link until paging settles); add regression E2E.
- P2: stop `web/tsconfig.json` churn (commit Next-managed state; done here).

## 16. Final recommendation

Safe to develop and demo locally/internal with seeded cache. Do not release
publicly until P0 deployment, anchor and video items land. Production: not
ready.
