# Strategy Lab: current state

**Last verified update:** 2026-12-14 · [Ledger](TASK_LEDGER.md) · [Session log](SESSION_LOG.md)

## Status and branch

Simulation-only historical research. **Release on hold.** Local branch `feat/coingecko-universe` started at `970116c` (154-pattern specification library). The working tree is materially ahead of that commit: 187 tracked modifications and 405 untracked files at intake, none staged. This includes engine 0.9.0, history, replay, web, deployment, migration, paper, tests, audit and media work. A clean checkout of the starting commit uses 0.8.0. Preserve the local files. Do not bulk-stage them or assume another worktree contains them.

## Milestone and tasks

- **Current milestone:** execution and persistence integrity. Paper is experimental; the restricted API excludes the router.
- **Last completed:** FIN-04 after ENG-001 (`970371e`). New CPMM stress reports scale both base and impact: the fixed $500 example now costs 105 then 210 bps. Legacy reproduction keeps the original method. See the log for Git versus local pricing paths.
- **In progress:** PAPER-001. Two failing SQLite forward-session tests block the combined check.

## Blockers and known checks

- `pnpm check`: formatting and mypy passed, 1,903 Python tests passed and two failed in `test_paper_forward.py`. The rollback preflight admitted a competing writer and a history mutation was accepted. Web typecheck, focused contract tests and changed-file lint passed separately. Full build unverified.
- Prior public-evaluation notes list 12 SQLite browser failures. Re-run in an isolated cache-only sandbox. Hosted access, TLS, restore, ingress and approved feed budget are outstanding. No public cutover.
- Prior work has mixed ownership and is not a reproducible Git snapshot (ENG-002). Keep release and clean-checkout evidence separate from working-tree checks.

## Decisions and defects

Open: forward feed and worker lifetime on immutable hosted history, legacy ownerless records, signal versus fill counting. Additional findings to check: first-bar split drawdown (FIN-06), report histogram denominator (FIN-07) and complete run history (D1). Preserve terminal marks, prior-bar capacity and published paper prefixes. Never substitute catalogue liquidity maxima for historical reserves.

## Exact next action

Run `.venv/Scripts/python.exe -m pytest backend/tests/test_paper_forward.py -k "rollback or duplicate_fill" -o addopts= -q` on temporary SQLite files. Inspect `paper_schema.py` transaction boundaries and `store.py` connection settings, including `initialise=False`. Keep PostgreSQL verification separate.

## References

[Operating instructions](../../AGENTS.md) · [Decisions](../../DECISIONS.md) · [Research rules](../research-framework.md) · [Risk rules](../risk-rulebook.md) · [Roadmap](STRATEGY_LAB_ROADMAP.md) · [Acceptance](ACCEPTANCE_CRITERIA.md). Local handoffs also include `docs/execution-integrity.md`, `docs/audit/REMEDIATION_PLAN.md`, `docs/implementation/PRODUCT_EVOLUTION_ROADMAP.md`, `docs/implementation/PAPER_TRADING_ROADMAP.md` and `docs/deployment/PUBLIC_EVALUATION_RESULTS.md`. These local references were untracked at intake.
