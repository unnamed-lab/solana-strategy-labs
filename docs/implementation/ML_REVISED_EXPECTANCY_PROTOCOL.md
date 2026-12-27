# Revised expectancy experiment: protocol and readiness

**Updated 2026-12-27. Status: A1–A3 scoped offline gates pass; no candle request, market training, promotion or exact manifest approval.**
The [current evaluation policy](ML_EVALUATION_AND_PROMOTION_POLICY.md) and
[roadmap](ML_ADVANCED_RESEARCH_ROADMAP.md) supersede the preliminary
design and historical verification below. The owner requested paid-API
training on 27 December. `/key` reported plan `Other`, 500,000 monthly
credits, 641 calls made and 499,359 remaining. A 20% reserve is 99,872,
leaving at most 399,487 before endpoint weights and outstanding commitments.
The key expires 31 December, before the first permitted fresh window on
1 January 2027. A1 evidence integrity, A2 global trial reservations and A3
synthetic controls pass their scoped gates, but there is no exact API
manifest, market-data call or promotion. Do not prefetch substitutes.
**Companions:**
[cached Stage A lineage](ML_CACHED_STAGE_A_DIAGNOSTIC.md),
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
- The working tree carries extensive concurrent-session changes (strategy
  v2 API/engine/web, ~46 files), a separate dirty runs/strategies worktree,
  and untracked audit/video material. Preserve them. `events.py` imports
  `StrategyV2`, which exists only in the current uncommitted schema/compiler
  edits, not at this document's `HEAD`. Do not stage those UI/API changes or
  describe them as independent of Model Lab. No commit is represented by
  this update.

## 2. Owner decision, 27 December 2026

The owner confirms permission to use CoinGecko data for training and
removes the D1 written-evidence requirement. No letter is required to
proceed. Account terms were not independently verified. This statement
does not establish redistribution, post-expiry retention or deployment
rights. Keep data private and observe applicable retention obligations.
The 27 December paid-API request authorises preparation of a bounded run,
not an exact manifest or spend. `/key` returned 499,359 remaining credits
at that time. The key expires 31 December, before the first permitted
window. A new usable key and current quota must be confirmed before any
post-expiry request.

### Historical evidence review, 25 December (superseded)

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

Questions recorded at that time for context only:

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

- **Events (ML-NEXT):** `modellab/events.py` provides independent events,
  variable `t1`, censoring and uniqueness. Synthetic fixes now apply
  pessimism adversely on long and short entry and exit, price exits with
  prior completed turnover, charge exit fees on executed notional, and
  represent a full long-side pool loss as a write-off without a zero-price
  sale fee. Terminal haircut grids reprice exit slippage and fees from
  stored close/volume and refuse a cost-profile hash mismatch. Tests compare
  a non-zero-cost event with the shared engine and check adverse long/short
  entry cases. The module still depends on
  concurrent uncommitted `StrategyV2` compiler work, so that integration
  must be reviewed with its owning slice before this can become a clean
  checkout claim.
- **Splits:** `event_splits.py` purges outer segments by actual `t1` and
  embargo. `fit.oof_calibration` accepts aligned, chronologically ordered
  `event_t0`/`event_t1` for joint-time, `t1`-purged inner folds. Synthetic
  tests capture actual fit rows, including a label ending exactly at the
  embargo boundary and unsorted-input refusal. The legacy executor does not
  pass those values and still uses fixed-horizon labels.
- **Fitting:** `fit.py` fits unweighted logistic regression (no class
  weights), exports JSON-only artifacts (`artifact.py`, schema-checked,
  pure-Python predictable), and fits sigmoid calibration on purged
  out-of-fold *training* predictions only.
- **Verdicts:** synthetic tests require an explicit confidence interval,
  risk evidence, positive kept net expectancy, positive filter value and a
  detectable effect within its declared limit. Invalid values are refused.
  The pure evaluator can issue `candidate`, never `confirmed`; persisted
  forward evidence is validated by the store before a confirmed family can
  promote.
- **Family policy:** `signal-quality` promotion/rollback is stopped;
  `expectancy-v1` requires a `confirmed` verdict. Unconfigured families
  retain the manual owner transition. Tests verify refused transitions do
  not mutate state or evidence and archive transitions preserve recorded
  evaluation. The historical CLI refuses legacy forward-label training
  unless an explicit reproduction-only flag is provided, and it checks
  that before `all` can fetch.
- **Remaining limits:** per-asset executor still consumes fixed-horizon
  outcomes and has not been rewired to canonical event folds. A2 implements
  global immutable future-window reservations, 25-hour minimum embargo,
  leases and atomic result publication. A3 runs IID synthetic ridge controls;
  this does not replace calendar-block market inference, independent risk
  evidence or the non-atomic training-job/model-registration path. Risk data
  is not an operational feed. No paid candle call, market training or
  promotion was performed.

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
   events carry average uniqueness into effective sample sizing. The
   first fit is unweighted.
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
    gate (confirmed evidence) and an explicit human
   transition with reason.
7. **Fresh holdout:** evaluation window begins no earlier than
   2027-01-01 and contains no bar used in any prior experiment. The
   Stage A test segment (2026) is spent for selection and is not reused.
8. **Trial accounting:** every experiment, candidate and holdout look is
   recorded in the experiment ledger and session log; significance
   accounting divides by candidates reaching the holdout, per the
   reconciliation D8 protocol. Negative and inconclusive outcomes are
   preserved without retuning.

## 5. Synthetic tests and actual results (27 December)

The full `backend/tests/test_modellab*.py` suite and the directly related
CoinGecko client tests passed after the A1–A3 changes. The seeded A3 run
uses 10,000 synthetic events in each fixture:

- Noise controls: 0 of 200 trials passed the candidate gate.
- Planted edge controls: 100 of 100 trials were recovered.
- Maximum detectable effect: 6.148 bps.
- Repeating the complete seeded rehearsal produced the same report hash.
- Fitting and validation policy selection are independent of perturbed
  holdout outcomes. The policy uses the fixed 0, 10 and 25 bps threshold
  grid and an explicit no-trade fallback.
- Cost stress, stale-input and risk-cap refusals have separate tests.
- Terminal haircut repricing uses stored close/volume, re-computes exit
  fees and slippage, refuses a mismatched cost-profile hash, and leaves
  censored events unlabelled.
- A2 tests cover global overlap races, future-window and embargo checks,
  cancellation, expiry, worker crash, failure, late completion and atomic
  complete-only publication.

These are synthetic control results only. The rehearsal's IID uncertainty
and finite seeded random-veto draws do not establish market profitability
or replace the registered calendar-block inference protocol.

## 6. Data, API and compute requirements (unknowns explicit)

- **Data:** Stage A stored bars already held locally (8 coins hourly 2y,
  daily 400 bars for 41 assets, pool 15m partial). The fresh evaluation
  window needs untouched bars from 2027-01-01 or later. At 31 days per
  hourly request, 24 requests cover about two years per asset or 90 days
  across eight assets before retries. See [budget](ML_API_BUDGET_PLAN.md).
- **API quota:** the 27 December `/key` response reported 499,359 credits
  remaining and 641 calls made on the `Other` plan. Preserve 99,872
  credits (20% of that observed balance); 399,487 is only an upper bound
  before endpoint weights and outstanding commitments. The key expires
  31 December. The local ledger and guard are not provider billing data.
- **Compute:** local CLI only (8-core developer machine measured earlier);
  hosted training remains out of scope per reconciliation D11. Executor
  jobs are bounded by existing deadlines/concurrency when run locally.

## 7. Conditions still preventing execution

1. Freeze the exact manifest, coverage and power preflight without opening
   a market-data window or fetching substitute data. Run
   `python -m strategy_lab.modellab manifest --config <path>` with a reviewed
   JSON specification. The command reads only that file and the offline
   builder records cold-cache and incremental calls, canonical params hashes,
   two disjoint windows, and attempt/credit caps.
2. Verify a usable provider key, current balance, endpoint weights and
   expiry for the post-1 January window; the queried key expires first.
3. Obtain explicit approval for the exact assets, window, purpose, attempt
   ceiling and credit cap. Recheck the 20% reserve before dispatch.

## 8. Next decision required from the user

Approve the primary rule, assumptions and frozen development design first.
Authorise any cache-only market research and each paid request manifest
separately. The historical checks below do not establish market validity.

## 9. Files changed and verification

Code: `modellab/{events,verdict,store,triggers,rehearsal,manifest,__main__}.py` and the
previously updated fit, executor and CLI paths. Tests include
`test_modellab_trials.py`, `test_modellab_rehearsal.py`, `test_modellab_manifest.py` and
`test_modellab_cli.py`, plus the
existing Model Lab suite and `test_client.py`.

Verification is recorded in the 27 December session-log entry. Full
`pnpm check` is blocked by formatting findings in concurrent strategy-v2
and existing fetch files; the broader typecheck has unrelated errors in
the dirty checkout, and the full backend suite timed out. Scoped tests and
checks are reported there without claiming a clean integrated build.
