# Strategy Lab task ledger

[Current state](PROJECT_STATE.md) · [Evidence by session](SESSION_LOG.md) · [Acceptance gates](ACCEPTANCE_CRITERIA.md)

Last reviewed **2026-12-13** for every row unless dated separately. `engine/`, `api/`, `ingest/` and `paper/` below are under `backend/src/strategy_lab/`; `test_*.py` refers to `backend/tests/` unless qualified. A dash in dependencies/blockers means none known. Evidence refers to the working tree unless a commit is named. See ENG-002 before relying on a clean checkout.

Use `BACKLOG`, `READY`, `IN_PROGRESS`, `BLOCKED`, `IMPLEMENTED`, `VERIFIED`, `DEFERRED` or `CANCELLED`. Verification is scoped to the acceptance in the row. Link follow-ups; do not retire IDs by renumbering them. Existing audit IDs and feature plans supply the detailed cases.

## Execution and reporting

| ID and task | Priority / status | Dependencies or blockers | Paths and acceptance check | Evidence or remaining work |
|---|---|---|---|---|
| FIN-04 / P0.4 Correct CPMM stress | P0 IN_PROGRESS | None | `engine/costs.py`, `sensitivity.py`, `runner.py`, `reproduce.py`, `web/lib/contract/manifest.ts`. Test fixed-order 105→210 bps, sale and cover impact, unchanged caps and 1x hash, versioned reproduction. | Direct 2x probe: 110 bps. The volume coefficient scales, but CPMM uses separate reserve arithmetic. |
| FIN-01 / P0.1 Attribute trades by exit time | P0 VERIFIED | Working tree only | `engine/splits.py`, `test_splits.py`, `test_reproduce.py`. Disjoint start times, gaps, reversed order and persisted reports must agree with timestamp partitions. | `test_staggered_portfolio_trade_statistics_follow_exit_timestamps` and reproduction passed in the 233-test baseline. Signal meaning and drawdown tracked separately. |
| FIN-02 / P0.2 Enforce halt on delayed entry | P0 IMPLEMENTED | Working tree only | `engine/loop.py`, `test_replay.py`, `test_risk_states.py`. Refuse delayed entries without debiting cash; preserve exits under each halt. | Gapped halt regression passed. Confirm daily, weekly, drawdown and kill matrix before closure. |
| FIN-03 / P0.3 Retain liquidation obligation | P0 IMPLEMENTED | Working tree only | `engine/loop.py`, `test_execution_integrity.py`, `test_replay.py`. Retry at executable capacity, block new entries and reconcile fees. | Missing-bar and recovery tests passed. Check account-wide pending-entry and fee cases against independent figures. |
| FIN-11 Remove forced window sales | P0 IMPLEMENTED | 0.9.0 integration | `engine/loop.py`, `paper/store.py`, `test_paper_tick.py`. No synthetic terminal sale; reopening, append and retry preserve closed records. | Terminal marking and prior volume present. Repeat paper continuity and legacy inspection checks. |
| FIN-06 Include opening equity in split drawdown | P1 READY | FIN-01 | `engine/splits.py`, `metrics.py`, `test_splits.py`. Test loss on first segment bar against previous close and initial equity, including one-bar segments. | Source concern: `_segment` uses `max_drawdown(points)` starting at first close. Reproduce before editing; preserve old reports. |
| FIN-05 Clarify signal counts | P1 BACKLOG | Decide positive signal vs evaluated decision | `engine/splits.py`, `decisions.py`. Compare close times, refusals and cross-boundary fills with recorded intent timeline. | Currently counts `decision.ts`; check halted and conflicting paths. |
| FIN-07 / P0.8 Reconcile report statistics | P1 READY | FIN-01 | `web/lib/view/runs.ts`, `web/components/reports/reports-screen.tsx`. Compare complete and preview distributions, break-even and wins with >120 stored trades. | Wins now use metrics; inspect histogram still iterating `tradesPreview`. |
| FIN-08 to FIN-10, FIN-12 Correct units and comparisons | P1 BACKLOG | Cost and provenance contracts | `web/components/{lab,universe,reports}`, `web/lib/view/runs.ts`. Check financing vs funding, USD volume, observed maxima and differing dates, account and costs in fixtures and browser exports. | Revalidate older audit findings before changes. |

## Supported workflow and release

| ID and task | Priority / status | Dependencies or blockers | Paths and acceptance check | Evidence or remaining work |
|---|---|---|---|---|
| ENG-001 Persistent handoff | P1 IMPLEMENTED | None | `AGENTS.md`, this ledger, state, log and roadmap. Verify links, staged scope, next action and commit. | Replaces competing status checklists; root `DECISIONS.md` remains canonical. |
| ENG-002 Recover inherited changes | P1 BLOCKED | Ownership and intended scope of historical edits | `git status -uall`, `git diff`, `task_plan.md`. Reconcile each coherent slice with its owner and test a clean export before integration. | 187 modified + 405 untracked at intake, including local media and evidence. Never stage as a batch. |
| P0.5 / P0.6 Confirm private access and limits | P1 IMPLEMENTED | Isolated sessions, hosted checks under DEPLOY-001 | `api/{runs,replay,security,access}.py`, `web/lib/api`, `test_public_access.py`. Verify owner-only reads, exports and replay, explicit demos, oversized-body refusals and quotas. | Local evaluation notes exist; repeat with approved fixtures and check legacy policy. |
| DATA-001 Self-service historical run | P1 IMPLEMENTED | Cache-only sandbox; real cold fetch needs approval | `api/history.py`, `ingest/datasets.py`, `web/components/lab/pool-history-form.tsx`, `test_web_history.py`, `history-recovery.spec.ts`. Test cache reuse, missing intervals, unsupported base, failure/quota, date edits invalidating fingerprints and run/export parity. | Handler and form exist. Previous six-month 15m SOL/USDC run recorded in `task_plan.md`; reuse its 17,568 bars, do not refetch. |
| DATA-002 / P0.7 Frozen universe and provenance | P1 IMPLEMENTED | Authorised provider evidence for live check | `ingest/seed_universe.py`, `test_seed_universe.py`, `backend/integration_tests/test_universe_live.py`. Dry run, immutable membership incl. inactive pools, missing coverage only, zero calls on repeat. | Command exists; verify mocked ledger first. |
| D1–D6 Runs and Strategies API | P1 IMPLEMENTED | Isolated seeded owners | `web/lib/view/load.ts`, `web/app/api/strategies`, `web/tests/api`, `scripts/load-runs-strategies.mjs`. Verify pagination, bounded requests, counts, archives, loading/error and performance against `RUNS_STRATEGIES_LOAD_TEST_PLAN.md`. | Real clients exist; summaries now probe past the 200-row window. Check truncation and archived counts rather than rebuilding clients. |
| QA-001 Restore combined checks | P1 READY | Mixed line endings in prior edits | `engine/runstore.py`, `backend/src/strategy_lab/store.py`, `scripts/run.mjs`. Preserve content, run `pnpm check` through build, record each failure. | Ruff format stopped the baseline before mypy. Standalone web typecheck passed. |
| QA-002 Browser regressions and onboarding | P1 READY | Isolated SQLite sandbox and matching browser | `web/tests/e2e/audit`, `web/scripts/e2e-run.mjs`. Run `pnpm --dir web test:e2e`, verify Universe handoff, intervals, guided edits/save/reopen, guide restart, export, keyboard and narrow screens. | 12 prior failures reported in `docs/deployment/PUBLIC_EVALUATION_RESULTS.md`; fresh count unknown. |
| R7 Progressive historical replay | P1 IMPLEMENTED | Verified cache, owner-bound recording | `web/lib/replay/load.ts`, `web/components/replay`, `web/tests/replay`. Seek across verified chunks with retries, no future data, final equity matches, 50,000 frames / 200,000 events, keyboard and mobile. | Limits present. Prove the six-month recording and maximum-size single timeline in browser. R2–R6 baseline `50d71d5`. |
| DEPLOY-001 Public evaluation | P1 BLOCKED | QA-001/002, approved staging, TLS, grants, ingress and restore | `docs/deployment/`, `backend/integration_tests/test_public_capacity.py`, `RUNBOOK.md`. Rehearse isolated restore, quota, restart and signed judge flow on approved host. | Prior loopback evidence only. Release held. |

## Experimental and later work

| ID and task | Priority / status | Dependencies or blockers | Paths and acceptance check | Evidence or remaining work |
|---|---|---|---|---|
| PAPER-001 Forward journal (paper M1) | P1 IMPLEMENTED | Disposable PostgreSQL for restore | `paper/forward.py`, `paper_schema.py`, `test_paper_forward.py`, `backend/integration_tests/test_paper_forward_migration.py`. Check competing starts, owner, controls, corruption, rollback and populated restore. | Companion tables and forward service present. Earlier unchecked roadmap is behind code. |
| PAPER-002 Forward processing and feed (M2–3) | P1 BACKLOG | PAPER-001, approved fresh-data path | `paper/{fold,tick,sync}.py`, `worker.py`. Warm-up without trades, no stale/paused entries, manage exits, commit evidence with cursor, prove catch-up and retry parity. | Follow `docs/architecture/PAPER_TRADING_DESIGN.md`; immutable hosted history is not a feed. |
| PAPER-003 Private controls, UX and release (M4–7) | P1 BLOCKED | PAPER-002, admission, hosting and approval | `api/paper.py`, `web/components/{lab,runs}`, `PAPER_TRADING_TEST_PLAN.md`. Verify per-owner lifecycle, CSRF, limits, persisted detail, event pages, load, recovery and staging. | Restricted router off. No supported public session. |
| UI-001 Causal research overlays | P2 BACKLOG | R7, registry and closed candles | `backend/src/strategy_lab/price_action/`, `web/components/{charts,replay,synthetic}`. Check reached-only detection, event filters, rewind and chart parity against labelled synthetic evidence. | Prior captures and diagnostics in `PROGRESS.md` and `notes.md`; real-market accuracy unproven. |
| RESEARCH-001 First-user protocol | P2 BACKLOG | DATA-001, R7 | `docs/research/first-user-validation.md` (planned). Prepare five-trader protocol, record actual observations and follow-ups separately. | No participant results claimed. |
| ROADMAP-001 Further product work | P2 BACKLOG | Core gates, explicit approval for external actions | `STRATEGY_LAB_ROADMAP.md`, `ACCEPTANCE_CRITERIA.md`, `docs/audit/REMEDIATION_PLAN.md`, `docs/ai-strategy/VERIFICATION.md`. Check outstanding registry, robustness, risk IDs, safe AI drafts, wallet proof and release package against named milestone checks. | Keep optional analytics, commercial feeds, autonomous trading and promotion outside this checkpoint. |

## Current checkpoint plan

- [x] Recover branch, local changes, legacy handoffs, audit priorities and baseline checks.
- [ ] **In progress:** verify and commit ENG-001 by explicit paths.
- [ ] FIN-04: demonstrate failures with numeric oracles, implement scaling and provenance, check both local and staged versions.
- [ ] Record checks, reviews, commit IDs, outstanding failures and next action.
