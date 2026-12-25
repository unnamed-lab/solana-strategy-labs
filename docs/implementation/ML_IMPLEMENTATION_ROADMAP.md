# ML implementation roadmap

**Date:** 24 December 2026. **Builds on:**
[ML_CURRENT_STATE_AUDIT.md](ML_CURRENT_STATE_AUDIT.md),
[ML_RESEARCH_AND_ARCHITECTURE.md](ML_RESEARCH_AND_ARCHITECTURE.md),
[ML_DATA_AND_EVALUATION.md](ML_DATA_AND_EVALUATION.md),
[ML_TRAINING_AND_BUDGET.md](ML_TRAINING_AND_BUDGET.md).

Reconciliation with the ledger: ML-00 to ML-05 and ML-07 are VERIFIED at
scoped level on this branch; ML-03 (real multi-asset evidence), ML-06 (UI)
and ML-08 (paper feed) remain open (TASK_LEDGER Model Lab rows). This
roadmap therefore **finishes wiring and evidence** before adding modelling.
Phases 0 to 4 below are ordered by dependency. Each phase keeps scoped
`pnpm check` green, updates PROJECT_STATE, TASK_LEDGER and SESSION_LOG in
the same commit, and never bulk-stages the dirty tree (ENG-002).

Reuse / extend / replace key: **R**euse = keep as is; **E**xtend = add
behind existing contracts; **R**eplace = retire after parity proof (nothing
in the engine, DSL or registry is marked replace).

## Phase 0: smallest safe fixes (prerequisites for any ML claim)

| Item | Action (R/E) | Acceptance |
|---|---|---|
| P0-1 Hosted image lacks `ml` extra (`Dockerfile:20`) | E: install `.[ml]` in training-capable image or split image; DECISIONS line | `import sklearn` in image; one small job measured on target host class |
| P0-2 No API router (G1) | E: `api/model_lab.py` router (datasets, experiments, jobs, models, promote/rollback) behind existing auth/CSRF/rate-limit guard (`api/app.py` pattern); owner-scoped reads like runs | API tests: IDOR refused, digest dedupe, cancel/retry, promotion requires reason; boundary + secret scans clean |
| P0-3 Worker tick contention (G10) | E: separate training claim from 10s paper tick (own loop entry point `pnpm worker --train` or time-sliced pass with deadline) | Large synthetic job does not delay paper tick beyond one interval (test) |
| P0-4 Label honesty (G3, G4) | E: meta-labels conditioned on engine trades as primary; keep fixed-horizon labels renamed `forward-direction`; label cost derived from experiment `CostModel` with 1x/2x sensitivity | Experiment document names signal/horizon/costs; label-vs-engine agreement reported; single-class and short-direction tests |
| P0-5 Purge in timestamps (G8) | E: timestamp assertion after alignment; gap/warm-up leakage test | Hand-built leaking alignment refused; suite green |
| P0-6 Artifact load policy (G9) | E (policy now, code when inference lands): hash-verify before any load, allowlisted dir, data-only format preferred | Tampered artifact test when load path lands; no load code ships without it |

Exit gate: a user can queue, cancel, inspect and promote from the API;
hosted training import works; no paper tick starvation in test. **No new
model families in Phase 0.**

## Phase 1: first real-data evidence (ledger ML-03 completion)

Dependencies: Phase 0; credit verification (owner dashboard + hosted
`pnpm budget`); dry-run estimate approval.

| Item | Action | Acceptance |
|---|---|---|
| 1-1 Bounded ingestion from verified caps (evaluation doc table): start with best-covered assets/pools already cached; refresh only missing intervals via existing guarded loaders | R: loaders, ledger, budget guard | Second build zero calls; ledger aggregates recorded; dataset hash reproduces |
| 1-2 Multi-instrument snapshots (pool + `coin:`) with joint-time split discipline and per-asset documents (extends single-instrument executor G5) | E: `build.py`/`executor.py` pooled path | Pooled experiment trains; per-asset dispersion + leave-one-asset-out reported; cross-asset same-bar leakage test green |
| 1-3 Stage A baselines on real datasets (extend plateau + 1x/2x reporting) | R+E: `baselines.py` | Baseline table with neighbours of any tuned winner; low-confidence flags shown |
| 1-4 Logistic meta-label with fitted calibration (Platt small-n; isotonic only ample validation), natural-prevalence correction disclosed | E: `models.py` calibrator + document fields | Holdout Brier vs prevalence + bins; filtered-engine backtest vs unfiltered; verdict published either way |

Exit gate: first honest real-data numbers exist (win or tie or loss vs
baselines). If logistic fails, that finding ships; Phase 2 challengers
must explain why they would differ.

## Phase 2: challenger breadth (only what evidence justifies)

| Item | Action | Acceptance |
|---|---|---|
| 2-1 Gradient-boosted challenger (`HistGradientBoostingClassifier`, capped depth/rate/iterations in config) | E: new family behind executor contract | Head-to-head vs logistic: holdout Brier/log-loss + filtered expectancy with intervals; tie keeps logistic; every trial counted |
| 2-2 Optimiser extension along validated templates (thresholds, stop/target multiples, max hold; plateau + cost stress in selection) | E: `optimise.py` template registry | Validation-only selection preserved; holdout once; full candidate table stored |
| 2-3 Bayesian search (only if engine-eval cost measured high) | E: surrogate behind same contract, seeded | Beats random search under equal evaluation budget or removed |
| 2-4 Sharpe/Sortino + PBO in code with tests; bootstrap over stored trades wired to reports | E: `engine/metrics.py`, research pass | Definitions documented; PBO suppressed below thresholds with reason; determinism preserved |
| 2-5 SMC event features (backlog, gated): causal definitions per evaluation doc, synthetic-labelled tests, ablation vs trend/vol features | E: new registry specs (batch) after probe | Ablation shows incremental holdout value or features deleted; `known_at` tests green; UI-001 overlays only after (separate slice) |

Learned regimes and deep/RL remain deferred per research doc revisit
conditions. Stock datasets remain refused until R10 semantics land (test
refusal retained).

## Phase 3: Model Lab UI (ledger ML-06)

Route `/model-lab` in the existing shell (new surface in shipped product:
lead `impeccable`, craft floor `frontend-design-guidelines`, per global UI
workflow; `web/AGENTS.md` Next.js 16 rules apply to any code). Screens:

1. **Overview:** champion/challenger, running/failed jobs, datasets with
   coverage and gaps, holdout-vs-validation deltas, drift/retraining-due
   warnings, promotion history. Empty/stale states name the missing
   prerequisite and offer one next action. No placeholder data.
2. **New experiment:** assets/dataset version, timeframe/history span,
   direction mode (spot long-only, synthetic margin long/short on pools,
   shorts refused on reference assets visibly), strategy family, objective
   and risk constraints in plain language; features/seeds/budgets/schedules
   behind Advanced. Dry-run estimate (calls, rows, minutes) precedes spend.
3. **Experiment detail:** split diagram (which split discipline), per-asset/
   per-regime/cost tables, calibration bins with counts, champion deltas,
   attempts counter, parameter plateau, and the improvement explanation
   (what changed, evidence, metrics moved, generalisation, residual risk)
   generated from the stored record.
4. **Registry:** candidate/champion/rejected/archived states; promote and
   roll back as explicit confirmed actions with written reason.

Distinctions enforced in copy and layout: training results vs historical
backtest results vs forward paper results vs (absent) live execution.
Simulation badge on every screen. `prefers-reduced-motion`, visible focus,
44px targets, table views for chart data, "Data by CoinGecko" attribution.

Acceptance: Playwright journeys at 1440 and 390 widths (create experiment,
watch job, read holdout, promote, roll back) on the production build;
loading/empty/error/stale states exercised; console/network clean;
detector + checklist gates per global workflow. Route appears only with
working states behind it (Phase 0 API).

## Phase 4: continuous learning and paper feedback (ledger ML-07 hosted, ML-08)

Dependencies: PAPER-003 hosting/feed gates, DEPLOY-001, Phase 1 evidence.

- Hosted trigger loop behind worker-lifetime proof (hosted worker service
  uncommented only with persistent storage + feed budget approved);
  triggers start challengers only (`triggers.py` contract R).
- Drift strengthening: per-feature stability checks, corrupted-data
  quarantine (investigate, do not train), decay windows with minima.
- ML-08 paper calibration feed: replay parity exact required per session;
  paper outcomes compare challengers and adjust calibration assessment;
  training-data entry only via new snapshots. Public paper router stays
  off until its own gates pass.
- Scheduled retraining with dry-run estimates and budget refusals surfaced;
  full audit trail of triggers, jobs, promotions and rollbacks.

Acceptance: restart-safe queue (state, not memory), champion unchanged by
any failed/refused pass, rollback by appended event proven hosted.

## Cross-cutting: stack, storage, security, testing

- **Stack (R):** Python/FastAPI/Pydantic backend, Next.js web, SQLite local
  plus portable PostgreSQL stores (MarketStore DDL rules). ML extra stays
  optional in default installs; training image installs it (P0-1).
  Dependencies: only the recorded `ml` extra (numpy/scipy/scikit-learn)
  unless a later DECISIONS entry justifies more (for example ONNX for
  artifact safety). Every new dependency gets a one-line justification.
- **Storage (E):** `ml_*` tables as built; artifacts hash-referenced under
  cache/models with documented retention; dataset/experiment documents
  carry hashes, seeds, attempts, costs, code provenance. Migrations are
  additive `CREATE TABLE IF NOT EXISTS`; rollback is dropping the feature
  flag/route, never rewriting stored evidence.
- **Security (R+E):** owner scoping, CSRF, rate limits via existing guards;
  artifact policy P0-6; no keys/prompts/artifacts in logs or bundle;
  three-budget separation; simulation-only labelling; attacker-controlled
  pool/token names rendered as text (existing web rules).
- **Testing:** every phase adds focused tests first where behaviour is new
  (leakage, calibration, promotion refusal, IDOR, tampered artifact);
  scoped suites per slice plus full `pnpm check` at phase exits (recorded
  honestly when not rerun); browser verification for Phase 3 routes.
- **Observability:** job state machine already logs transitions; add queue
  depth, tick delay, refusal/budget counters when hosted loop lands.
  No `console.log`; structured logging with redaction (existing rule).

## Risks and rollback

| Risk | Mitigation / rollback |
|---|---|
| Selection bias manufactures a winner | Attempts counting, holdout-once, plateau + 2x costs, PBO when thresholds met; failed challengers stay rejected visibly |
| GBM variance beats logistic by luck | Head-to-head intervals; tie keeps logistic; champion pointer untouched until promotion event |
| Provider credits exhausted mid-ingestion | Dry-run estimates, budget guard refusals, cache-first resume; datasets freeze at last verified snapshot |
| Hosted worker lifetime kills jobs | State-machine queue + deadlines; Phase 4 gated on hosting proof |
| Pickle artifact compromise | P0-6 before any load; data-only format migration path |
| UI overpromises ("AI trading") | Copy gates: simulation badge, four result kinds distinguished, no profitability claims |

Rollback at every phase: disable route/worker hook; registry pointer
returns by appended event; datasets/experiments remain readable evidence.
No data migration is destructive.

## Unverified items carried forward

Remaining credits, Twelve Data validity, hosted training capacity,
out-of-sample improvement existence. Each phase exit names which remain
unverified; none is silently assumed closed.

## Reconciliation addendum, 25 December 2026 (supersedes Phases 0 to 4 above)

Full reasoning in [ML_RECONCILIATION.md](ML_RECONCILIATION.md). The phase
table above is replaced by: **Now** (CoinGecko written enquiry, 31 December
expiry decision, push/review branch); **R0** censoring and pessimistic-fill
profiles at labeller level; **R1** independent event labeller, `t1` purge,
uniqueness weights, parity golden test; **R2** verdict judge (detectable
effect precondition, random veto, block bootstrap, noise nulls, ledgers,
noise/planted-edge pipeline tests, JSON artifacts, no class weights);
**R3** first local-CLI evidence on licence-permitted data only;
**R4** read-only ML page over stored reports; **R5** forward shadow with
pre-registration anchors; **R6** gated breadth (pools, EWMA sizing,
boosting gate). Dropped: hosted ML image, worker split, trigger/hosted
automation, SMC build, pickle, validation calibration. **Single best next
milestone: R1+R2 on synthetic data (ML-NEXT), enquiry in parallel.**
Post-audit commits added API/UI and a pooled trainer; they must rewire
through R1/R2 contracts before R3.
