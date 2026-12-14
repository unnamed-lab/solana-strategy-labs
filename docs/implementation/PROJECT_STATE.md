# Strategy Lab: current state

**Last verified update:** 2026-12-14 · [Ledger](TASK_LEDGER.md) · [Session log](SESSION_LOG.md)

## Status and branch

Simulation-only historical research. **Release on hold.** Local branch `feat/coingecko-universe` started at `970116c` (154-pattern specification library). The working tree is materially ahead of that commit: 187 tracked modifications and 405 untracked files at intake, none staged. This includes engine 0.9.0, history, replay, web, deployment, migration, paper, tests, audit and media work. A clean checkout of the starting commit uses 0.8.0. Preserve the local files. Do not bulk-stage them or assume another worktree contains them.

## Milestone and tasks

- **Current milestone:** execution and persistence integrity. Paper is experimental; the restricted API excludes the router.
- **Last completed:** FIN-04 after ENG-001 (`970371e`). New CPMM stress reports scale both base and impact: the fixed $500 example now costs 105 then 210 bps. Legacy reproduction keeps the original method. See the log for Git versus local pricing paths.
- **Latest slice:** DATA-003 market discovery and mint-bound history, IMPLEMENTED and uncommitted. Cache search now separates a hidden cache hit from a filtered one, discovery is a separate authenticated bounded call, a selected pool binds both mints, and history with gaps or flags is refused rather than shortened. Both owner-supplied Tesla and SpaceX strings are token mints, not pools. A loopback-blocked browser pass covered six widths and reached review for the SpaceX xStock Orca pool, whose 2,184 verified hourly candles span the exact requested window; no live provider answer and no executed backtest were made.
- **Latest completed slice:** PAPER-001 forward journal (M1), verified locally and committed on this branch. Frozen saved-strategy snapshots, owner-scoped idempotent starts and controls, append-only keyed events, guarded SQLite/PostgreSQL rollback, v4 import including older nullable-column layouts, and a populated forward-session restore rehearsed on disposable PostgreSQL 17. No supported public paper session: processing, API and UI remain M2 to M7.

## Blockers and known checks

- `pnpm check`: formatting and mypy passed on the rerun; the backend run it started predates the final fill-scope and correction-journal fixes, which passed their focused suites (184, then 77 on the affected files) and both PostgreSQL drills separately. A fresh full check on the committed tree is the first follow-up. Web typecheck, focused contract tests and changed-file lint passed separately earlier. Full build unverified by that run.
- DATA-003 is cache and refusal evidence only: a real CoinGecko discovery answer, and any Tesla or SpaceX run, still need an approved provider call. Both markets are illiquid and the Tesla pool covers one month with 188 gaps and 108 flagged candles.
- Prior public-evaluation notes list 12 SQLite browser failures. Re-run in an isolated cache-only sandbox. Hosted access, TLS, restore, ingress and approved feed budget are outstanding. No public cutover.
- Prior work has mixed ownership and is not a reproducible Git snapshot (ENG-002). Keep release and clean-checkout evidence separate from working-tree checks.

## Decisions and defects

Open: forward feed and worker lifetime on immutable hosted history, legacy ownerless records, signal versus fill counting. Additional findings to check: first-bar split drawdown (FIN-06), report histogram denominator (FIN-07) and complete run history (D1). Preserve terminal marks, prior-bar capacity and published paper prefixes. Never substitute catalogue liquidity maxima for historical reserves.

## Exact next action

Run a fresh `pnpm check` on the committed tree and record each gate. Then start PAPER-002 (M2 forward processing) only behind its admission and feed gates; keep the public paper router off.

## References

[Operating instructions](../../AGENTS.md) · [Decisions](../../DECISIONS.md) · [Research rules](../research-framework.md) · [Risk rules](../risk-rulebook.md) · [Roadmap](STRATEGY_LAB_ROADMAP.md) · [Acceptance](ACCEPTANCE_CRITERIA.md). Local handoffs also include `docs/execution-integrity.md`, `docs/audit/REMEDIATION_PLAN.md`, `docs/implementation/PRODUCT_EVOLUTION_ROADMAP.md`, `docs/implementation/PAPER_TRADING_ROADMAP.md` and `docs/deployment/PUBLIC_EVALUATION_RESULTS.md`. These local references were untracked at intake.
