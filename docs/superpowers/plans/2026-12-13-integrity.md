# Historical execution integrity implementation plan

> Execute the requested milestones in order, with offline regressions first.

**Goal:** Make the first cached backtest defensible and inspectable.
**Architecture:** One pure fold and ledger, additive report fields, cache-only discovery.
**Tech stack:** Python, SQLite, Next.js, Zod, pytest, Vitest, Playwright.
**Spec:** Critical Backtesting Integrity Remediation and First-User Validation, 13 Dec.

## Constraints and review focus

Preserve the dirty working tree, saved runs and legacy fixture. No commit, push,
live calls or new dependencies. Review fee insolvency, same-bar capacity reuse,
portfolio gaps, stale cache selection, and an old run with no terminal metadata.

## Steps and ledger

1. `engine/costs.py`, `risk/sizing.py`, `engine/loop.py`, `engine/decisions.py`:
   reproduce negative sale and changed fills in `test_execution_integrity.py`;
   enforce prior capacity and finite prices, reject unavailable exits, rerun pytest.
2. `engine/{loop,types,metrics,splits}.py`: assert no prefix sale, signed marked
   equity, open fee/carry and actual exit reasons. Check replay and paper folds.
3. `engine/{manifest,runner,reproduce}.py`, web contracts and reports: preserve
   legacy reads and explicitly version new runs. Check round trip and refusal.
   Reconcile README, decisions, rulebook, research, product, runbook and site.
4. Lab and strategy builder: restrict execution choices to validated history
   capabilities, select a real window explicitly, revalidate before running.
   Exercise empty, gap, stale and successful selections with Vitest and pytest.
5. `pnpm check`, focused review and local production browser against disposable
   data. Record counts, limits and numerical before/after evidence.
6. `docs/research/first-user-validation.md`: define five uncoached sessions,
   decision and return records. Leave observations empty until collected.
