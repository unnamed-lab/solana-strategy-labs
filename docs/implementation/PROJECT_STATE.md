# Strategy Lab: current state

**Last verified update:** 2026-12-13 · [Ledger](TASK_LEDGER.md) · [Session log](SESSION_LOG.md)

## Status and branch

Simulation-only historical research. **Release on hold.** Local branch `feat/coingecko-universe` started at `970116c` (154-pattern specification library). The working tree is materially ahead of that commit: 187 tracked modifications and 405 untracked files at intake, none staged. This includes engine 0.9.0, history, replay, web, deployment, migration, paper, tests, audit and media work. A clean checkout of the starting commit uses 0.8.0. Preserve the local files. Do not bulk-stage them or assume another worktree contains them.

## Milestone and tasks

- **Current milestone:** historical execution integrity and reproducible cost reporting (roadmap M3/M5). Six workspace pages use the Python simulation and stored evidence. Paper is experimental; the restricted API excludes the router.
- **Last completed:** recovered project records and checked the existing timestamp split, delayed halt and deferred liquidation regressions in the working tree. See FIN-01 to FIN-03 for limits.
- **In progress:** FIN-04. The 2x constant-product pool (CPMM) stress row understates slippage. A fixed $500 order against $100,000 liquidity produced 105 then 110 basis points instead of 105 then 210.

## Blockers and known checks

- `pnpm check` stopped at Ruff formatting of `backend/src/strategy_lab/engine/runstore.py` and `backend/src/strategy_lab/store.py` (mixed line endings in inherited edits). Standalone web typecheck and 233 targeted backend tests passed. No full build result for this checkout yet.
- Prior public-evaluation notes list 12 SQLite browser failures. Re-run in an isolated cache-only sandbox. Hosted access, TLS, restore, ingress and approved feed budget are outstanding. No public cutover.
- Prior work has mixed ownership and is not a reproducible Git snapshot (ENG-002). Keep release and clean-checkout evidence separate from working-tree checks.

## Decisions and defects

Open: forward feed and worker lifetime on immutable hosted history, legacy ownerless records, signal versus fill counting. Additional findings to check: first-bar split drawdown (FIN-06), report histogram denominator (FIN-07) and complete run history (D1). Preserve terminal marks, prior-bar capacity and published paper prefixes. Never substitute catalogue liquidity maxima for historical reserves.

## Exact next action

FIN-04: pin the failed 2x check in `backend/tests/test_sensitivity.py`, then exercise sales, covers and immutable stored runs. Follow `backend/src/strategy_lab/engine/{costs,sensitivity,runner,reproduce}.py` and `web/lib/contract/manifest.ts`.

## References

[Operating instructions](../../AGENTS.md) · [Decisions](../../DECISIONS.md) · [Research rules](../research-framework.md) · [Risk rules](../risk-rulebook.md) · [Roadmap](STRATEGY_LAB_ROADMAP.md) · [Acceptance](ACCEPTANCE_CRITERIA.md). Local handoffs also include `docs/execution-integrity.md`, `docs/audit/REMEDIATION_PLAN.md`, `docs/implementation/PRODUCT_EVOLUTION_ROADMAP.md`, `docs/implementation/PAPER_TRADING_ROADMAP.md` and `docs/deployment/PUBLIC_EVALUATION_RESULTS.md`. These local references were untracked at intake.
