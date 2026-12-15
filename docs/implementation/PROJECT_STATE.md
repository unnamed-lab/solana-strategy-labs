# Strategy Lab: current state

**Last verified update:** 2026-12-15 · [Ledger](TASK_LEDGER.md) · [Session log](SESSION_LOG.md)

## Status and branch

Simulation-only historical research. **Release on hold.** Local branch `feat/coingecko-universe` started at `970116c` (154-pattern specification library). The working tree is materially ahead of that commit: 187 tracked modifications and 405 untracked files at intake, none staged. This includes engine 0.9.0, history, replay, web, deployment, migration, paper, tests, audit and media work. A clean checkout of the starting commit uses 0.8.0. Preserve the local files. Do not bulk-stage them or assume another worktree contains them.

## Milestone and tasks

- **Current milestone:** execution and persistence integrity. Paper is experimental; the restricted API excludes the router.
- **Last completed:** FIN-04 after ENG-001 (`970371e`). New CPMM stress reports scale both base and impact: the fixed $500 example now costs 105 then 210 bps. Legacy reproduction keeps the original method. See the log for Git versus local pricing paths.
- **Latest slice:** DATA-003 market discovery and mint-bound history, IMPLEMENTED and uncommitted. Cache search now separates a hidden cache hit from a filtered one, discovery is a separate authenticated bounded call, a selected pool binds both mints, and history with gaps or flags is refused rather than shortened. Both owner-supplied Tesla and SpaceX strings are token mints, not pools. A loopback-blocked browser pass covered six widths and reached review for the SpaceX xStock Orca pool, whose 2,184 verified hourly candles span the exact requested window; no live provider answer and no executed backtest were made.
- **Multi-market slice (2026-12-15):** MM-01 to MM-05 implemented and browser-verified locally: `referencePrice` execution, asset datasets/history/search, `coin:` instruments in the shared engine, Lab asset mode and Markets page. Live local runs: BTC 1h `run_7ec8e7757759ed4e` (CLI reproduce exact), ETH 1d `run_a5d81326113c9b46` (valid zero trades), SOL/USDC pool regression `run_4c43582b9852c92f`. Follow-up MM-06 to MM-09: reproduce fallback, asset portfolios, long margin, hosted history registration, PostgreSQL-portable market store (verified on disposable PG17), judge access-code gate with compulsory wallet fallback. Plan: [MULTI_MARKET_PLAN.md](MULTI_MARKET_PLAN.md).
- **Latest completed slice:** PAPER-001 forward journal (M1), verified locally and committed on this branch. Frozen saved-strategy snapshots, owner-scoped idempotent starts and controls, append-only keyed events, guarded SQLite/PostgreSQL rollback, v4 import including older nullable-column layouts, and a populated forward-session restore rehearsed on disposable PostgreSQL 17. No supported public paper session: processing, API and UI remain M2 to M7.
- **Latest QA slice:** the rollback lock and recursive-trigger fixes, Universe-to-Lab handoff without the duplicate hard block, Access status refresh on focus and UTC midnight, the 820px hidden-header overflow fix, and the imported-strategy browser journey now pass on the production build. The full 47-case browser suite was rerun clean on 2026-12-15 (47 passed); see docs/qa/development-readiness-report.md. A later same-day slice makes the access page and shell wallet button degrade honestly while the account service is unavailable, with in-place retry and guest access instead of a reload dead-end; the hosted backend itself remains blocked on DEPLOY-001 provisioning (DECISIONS 242).

## Blockers and known checks

- `pnpm check` passed in full on 14 Dec: Ruff lint/format (213 files), strict mypy (206 sources), 1,924 backend tests, secret and boundary scans clean, web TypeScript/ESLint/Vitest (1,073 passed, 8 skipped) and the Next.js production build. The run started before the final fill-scope and correction fixes; those were verified by the focused suites (184, then 77 on the affected files) and both PostgreSQL drills, so no fresh 35-minute rerun was spent. A fresh full rerun after the rollback/replace and browser fixes also passed (1,926 backend tests, 1,074 web tests passed with 8 skipped, production build). Browser regression suite (QA-002, full run) and hosted checks remain separate.
- DATA-003 is cache and refusal evidence only: a real CoinGecko discovery answer, and any Tesla or SpaceX run, still need an approved provider call. Both markets are illiquid and the Tesla pool covers one month with 188 gaps and 108 flagged candles.
- The 12 previously failing SQLite browser cases now pass in a targeted production-build rerun (full Chromium, isolated cache-only sandbox); the full 47-case suite passed clean on 2026-12-15. Hosted access, TLS, restore, ingress and approved feed budget are outstanding. No public cutover.
- Prior work has mixed ownership and is not a reproducible Git snapshot (ENG-002). Keep release and clean-checkout evidence separate from working-tree checks.

## Decisions and defects

Open: forward feed and worker lifetime on immutable hosted history, legacy ownerless records, signal versus fill counting. Additional findings to check: first-bar split drawdown (FIN-06), report histogram denominator (FIN-07) and complete run history (D1). Preserve terminal marks, prior-bar capacity and published paper prefixes. Never substitute catalogue liquidity maxima for historical reserves.

## Exact next action

Start PAPER-002 (M2 forward processing) only behind its admission and feed gates; keep the public paper router off. QA-002 full suite reran clean on 2026-12-15; hosted DEPLOY-001 gates (deploy with seeded cache, mainnet anchor, video) remain blocked and are next.

## References

[Operating instructions](../../AGENTS.md) · [Decisions](DECISIONS.md) · [Research rules](../research-framework.md) · [Risk rules](../risk-rulebook.md) · [Roadmap](STRATEGY_LAB_ROADMAP.md) · [Acceptance](ACCEPTANCE_CRITERIA.md). Local handoffs also include `docs/execution-integrity.md`, `docs/audit/REMEDIATION_PLAN.md`, `docs/implementation/PRODUCT_EVOLUTION_ROADMAP.md`, `docs/implementation/PAPER_TRADING_ROADMAP.md` and `docs/deployment/PUBLIC_EVALUATION_RESULTS.md`. These local references were untracked at intake.
