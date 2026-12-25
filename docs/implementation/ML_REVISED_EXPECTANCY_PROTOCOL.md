# Revised expectancy experiment: protocol, licensing gate and readiness

**Date:** 2026-12-25. **Status: BLOCKED — LICENSING EVIDENCE.** The pipeline
below is implementable and tested on synthetic data only. No market-data
ingestion, paid training or promotion is authorised by this document, and
none was performed for it. **Companions:**
[ML_NEGATIVE_RESULTS_REVIEW.md](ML_NEGATIVE_RESULTS_REVIEW.md),
[ML_4H_SIGNAL_INVESTIGATION.md](ML_4H_SIGNAL_INVESTIGATION.md),
[ML_03E_EXPANSION_DECISION.md](ML_03E_EXPANSION_DECISION.md),
[ML_RECONCILIATION.md](ML_RECONCILIATION.md) (D1–D15 decisions).

## 1. Repository and branch state (verified 2026-12-25)

- Branch `feat/m1-canonical-dataset-basic-claim`. Checkpoints verified in
  history: `7e87096` (reconciliation), `c6a3cc6` (negative-results review),
  then `3e8876c` (**ML-NEXT events, t1 splits, verdict judge, JSON
  artifacts**), which already implements most of this protocol's machinery
  on synthetic data. No later commit supersedes the negative findings;
  the review's conclusions were re-verified against current code.
- The working tree carries extensive unrelated concurrent-session changes
  (strategy v2 API/engine/web, ~46 files) plus untracked audit/video
  material. This slice did not reset, overwrite or stage any of it; ledger
  and session-log updates were staged hunk-precisely (same method as the
  review commit).

## 2. Licensing evidence gate: NOT verified

Searches performed: repository docs (`licence|license|permission|clearance`
across `docs/implementation/`), workspace file names (no licence, letter,
PDF or mail artifacts anywhere outside vendored dependencies), and the
DECISIONS record. Findings:

- The only licensing evidence in the repo is the **D1 blocker record**
  (ML_RECONCILIATION.md §D1, DECISIONS 2026-12-25): CoinGecko's published
  licensing FAQ states current licences do not permit AI model training,
  that caching is tied to an active paid subscription, and that stored
  data must be deleted on termination (dated published reports excepted,
  per the FAQ as recorded). The reconciliation's written enquiry questions
  (D1 a–d) are recorded as **unresolved**.
- The user reports written clearance has been obtained, but **no evidence
  path, issuing party, date, account scope or terms were supplied or found
  in the workspace**. A user report is not evidence this gate can verify.

**Gate status: BLOCKED.** Nothing in this protocol may execute on
CoinGecko-derived data until the evidence below is supplied and filed.

Clarification request to send (exact questions; answers must name the
issuing party and the account/plan they bind):

1. Does the written clearance permit using CoinGecko historical data to
   train, fine-tune, evaluate or otherwise develop ML models, for this
   account and this research use?
2. May derived features, labels, snapshots, trained weights/artifacts and
   evaluation reports be retained, and for how long?
3. What happens on 31 December 2026 (hackathon key expiry) and on any
   termination: must raw bars be deleted, may derived artifacts persist,
   and do dated published reports except them?
4. Is a current paid subscription (which plan) or a separate/custom
   licence required for the above?
5. Any restrictions on commercial use, redistribution, public model
   access or production deployment of models trained under the clearance?
6. Does any hackathon-specific term grant broader rights than the
   published licence, and does it survive its build window?

## 3. Current pipeline findings

Verified against current code (post-`3e8876c`):

- **Events (ML-NEXT):** `modellab/events.py` independently simulates every
  entry-rule firing at fixed notional with shared stop/target/trailing/
  hold logic, `t1` exit timestamps, `died` censoring at a declared
  haircut, `open_at_end` excluded from labelling, and average-uniqueness
  weights. Engine `mark-last-close` semantics are untouched, as required.
- **Splits:** `event_splits.py` purges by actual `t1` with embargo and
  refuses leaking hand-built splits. Legacy fixed-horizon splits remain
  only in the stopped pooled path (now guarded, §5).
- **Fitting:** `fit.py` fits unweighted logistic regression (no class
  weights), exports JSON-only artifacts (`artifact.py`, schema-checked,
  pure-Python predictable), and fits sigmoid calibration on purged
  out-of-fold *training* predictions only.
- **Verdicts:** `verdict.py` implements the inconclusive-default ladder
  with detectable-effect precomputation, block bootstrap, random-veto
  percentile and pessimistic/noise/risk gates.
- **Executor gap (fixed this slice):** the per-asset executor still used
  the legacy balanced/pickle/validation-calibration trainer. It now fits
  through `oof_calibration`, writes hash-verified JSON artifacts and
  registers them; pooled legacy training is behind an explicit
  acknowledgement guard.
- **Promotion enforcement gap (fixed this slice):** `transition_model`
  now refuses promote/rollback when the model's recorded evaluation
  verdict is present and not `candidate`/`confirmed`. Models without a
  recorded verdict keep the manual owner decision (existing behaviour).
- **Remaining known limits:** event fill pricing approximates engine
  participation on the signal bar (exact under the reference-price parity
  test); margin/liquidation paths are out of scope for events; logistic
  `C` emits an sklearn 1.10 deprecation warning (results unaffected).

## 4. Revised expectancy protocol (pre-registered shape)

**Hypothesis:** a model estimating the *expected net economic outcome* of
an independently defined signal event (meta-label regression/ranking, or
probability-of-profit paired with conditional expected magnitude under
engine costs) can improve net expectancy after costs out of sample,
where hurdle-probability classification ranked outcomes without
profitable expectancy (see ML_4H_SIGNAL_INVESTIGATION.md).

1. **Events:** every firing of one predeclared primary strategy, simulated
   independently at fixed notional (`events.label_events`), long and short
   sides labelled and evaluated separately. Short results on spot
   reference prices are synthetic-model labelling only and never imply
   executable shorting.
2. **Labels and costs:** engine-consistent `CostProfile` per run;
   hypotheses tested at base costs and at 2× (CostModel.scaled), plus the
   pessimistic profile (trade-through targets, stated per-side add-on
   grid). Verdicts require the pessimistic profile to pass. Base engine
   terminal semantics unchanged.
3. **Censoring:** events still open at series end are `open_at_end`
   (excluded, counted); declared-dead pools close as `died` at the
   labelling haircut, and every verdict additionally reports the
   haircut grid (0 / 0.25 / 0.5 / 0.75 / 1.0, total loss included) via
   `haircut_grid_returns`. Censored events are never silently ordinary
   wins/losses.
4. **Splits:** joint-time calendar cuts via `split_events` (t1 purge +
   embargo ≥ maximum hold), identical across instruments. Overlapping
   events carry average-uniqueness weights into fitting and effective-n
   counting.
5. **Fitting discipline:** features causal at `t0` (registry outputs);
   scaler/fit on train only; sigmoid calibration on purged out-of-fold
   train predictions only; threshold/policy selected on validation only
   (`select_threshold_by_filter_value`, validation arrays only).
6. **Verdict:** `evaluate_verdict` with predeclared minimum events
   (floor 30, raised per experiment sizing), detectable-effect
   precondition computed before any holdout look, block-bootstrap
   interval, random-veto ≥95th percentile, noise null, pessimistic
   pass, risk caps intact. Inconclusive is the default; missing evidence
   can never be positive. Promotion additionally requires the store
   gate (recorded verdict candidate/confirmed) and an explicit human
   transition with reason.
7. **Fresh holdout:** evaluation window begins no earlier than
   2027-01-01 and contains no bar used in any prior experiment. The
   Stage A test segment (2026) is spent for selection and is not reused.
8. **Trial accounting:** every experiment, candidate and holdout look is
   recorded in the experiment ledger and session log; significance
   accounting divides by candidates reaching the holdout, per the
   reconciliation D8 protocol. Negative and inconclusive outcomes are
   preserved without retuning.

## 5. Synthetic tests and actual results (this slice)

New/updated tests, run 2026-12-25 (focused suites: 37 passed across
expectancy, executor, registry, verdict, events, event-splits, artifact
and ML-NEXT pipeline files; full counts in §9):

- Haircut grid: died long events reprice monotonically to total loss
  (−1.0) at haircut 1.0; `open_at_end` stays censored (`None`) at every
  grid point. Censored grid is approximate repricing from stored fields;
  exact values come from relabelling per haircut (documented).
- Cost-scaled labels: every closed event nets strictly less at 2× costs,
  with distinct cost-profile hashes.
- Verdict minimum events: 10 events with all other gates passing →
  `inconclusive` ("insufficient events"); 30 events → `candidate`.
- Threshold selection: validation-only helper picks the constructed
  optimum and returns explicit `None` value when no threshold keeps the
  minimum trade count.
- Noise false positives: 20 seeded noise worlds through block-bootstrap
  CI + random-veto + verdict ladder → **0/20 candidate verdicts**
  (assertion allows ≤2; deterministic seeds recorded in the test).
- Planted edge: existing ML-NEXT pipeline test (AUC > 0.75, filter value
  positive, random-veto ≥95th percentile) still passes.
- Store gate: recorded `inconclusive` verdict blocks promotion;
  `candidate` promotes. Zero-champion state preserved by the full suite.
- Executor: JSON artifact round-trips and hash-verifies; unknown-feature
  and tampered-cache failures unchanged.
- Legacy guard: pooled trainer refuses without explicit acknowledgement.

Synthetic tests verify machinery correctness only. They establish
nothing about real-market profitability and were run on synthetic data
exclusively.

## 6. Data, API and compute requirements (unknowns explicit)

- **Data:** Stage A stored bars already held locally (8 coins hourly 2y,
  daily 400 bars for 41 assets, pool 15m partial). The fresh evaluation
  window needs post-2026-12-24 hourly bars: about 24 calls per asset per
  month of window at the verified 31-day hourly cap, via the existing
  guarded client. No calls were made for this protocol slice.
- **API quota:** remaining provider credits are **unknown** (local ledger
  counts 633 paid attempts against the 200k/350k local guard; that is not
  a provider balance). No estimate is asserted.
- **Compute:** local CLI only (8-core developer machine measured earlier);
  hosted training remains out of scope per reconciliation D11. Executor
  jobs are bounded by existing deadlines/concurrency when run locally.
- **Licence:** blocked as §2. This dominates every other requirement.

## 7. Conditions still preventing execution

1. Written licensing evidence not supplied/found — **the blocking gate**.
2. Explicit user authorisation for the exact experiment (assets, window,
   call ceiling) — this protocol is preparation, not execution approval.
3. Fresh untouched window data does not begin until 2027-01-01.

## 8. Next decision required from the user

Supply the written clearance evidence (file path in the workspace) answering
§2 questions 1–6, or approve sending the clarification request verbatim.
On satisfactory evidence, approve or amend the §4 experiment shape and its
call ceiling; only then may ingestion of the fresh window and training run.
Status until then: **BLOCKED — LICENSING EVIDENCE**.

## 9. Files changed and verification

Code: `modellab/events.py` (haircut grid), `modellab/verdict.py`
(minimum-events gate, validation threshold selection), `modellab/store.py`
(recorded-verdict promotion gate), `modellab/executor.py` (JSON artifacts,
OOF calibration, unweighted fit), `modellab/pooled.py` (legacy guard),
`modellab/__main__.py` (acknowledgement plumbing). Tests:
`tests/test_modellab_expectancy.py` (new), `test_modellab_executor.py`,
`test_modellab_registry.py`, `test_modellab_verdict.py` (updated).

Commands run (2026-12-25): focused pytest suites above (37 passed);
full Model Lab backend sweep in the Stage A session (80 passed, prior
code state); `ruff check` and `ruff format` on touched files clean;
strict `mypy` clean on modellab modules and suites; boundary and secret
scans clean at Stage A close (rerun recorded in the session log). Full
`pnpm check` was not rerun this slice (concurrent dirty tree); focused
suites above are the evidence claimed.
