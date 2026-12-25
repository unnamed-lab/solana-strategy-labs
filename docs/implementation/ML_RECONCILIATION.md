# ML reconciliation: proposal vs independent review vs code

**Date:** 25 December 2026. **Inputs:**
[ML_CURRENT_STATE_AUDIT.md](ML_CURRENT_STATE_AUDIT.md) (audit at HEAD
`8520a42`, 24 December), the six ML proposal documents committed as
`f19db0d`, and Claude's independent review dated 24 December 2026
(reviewed public `main` at `98b123d`, 16 December; the `modellab` branch
was unpushed, so its Model Lab statements rest on the audit documents).

**Branch drift warning (CONFIRMED during reconciliation):** concurrent work
landed after the audit at `8520a42`: `bc18454` Model Lab API and
`/model-lab` workspace (ML-06), `303b6e3` canonical dataset v2, `e80905e`
pooled training, `435859c` 50-asset snapshot and pooled trainer
(`modellab/pooled.py`, joint-time splits, scale-free features, still
`pickle` artifacts and `forward_labels`), plus `9e61a2e` real-data smoke
evidence. The branch has no upstream (unpushed) and the tree was dirty
again at reconciliation. Statements below about G1 (no API/UI) and G5
(single-instrument) are therefore **superseded in part**: wiring now exists
(`api/app.py:32,137`, `web/app/model-lab/page.tsx`) but was not deeply
re-audited here. Engine findings were re-verified on this branch.

Verdict vocabulary: **Accept Claude** (change the proposal), **Accept
proposal** (keep, with reasons), **Split** (adopt the sound core, reject
the overreach). Each row names the evidence actually inspected.

## 1. Decision register

### D1. CoinGecko training rights and retention (new blocker)

- **Proposal:** silent. Audit noted cached candles are not committed or
  resold and attribution is required; quota was treated as the binding
  constraint.
- **Claude:** current licences "do not permit using Coingecko data for AI
  model training"; caching only during an active paid subscription with
  deletion on termination (dated published reports excepted). Ask in
  writing before training; do not bulk-pull meanwhile.
- **Evidence inspected:** CoinGecko licensing page FAQ 12 ("Our current
  licenses do not permit using Coingecko data for AI model training or
  public dataset creation") and FAQ 13 (cache while holding an active paid
  subscription, refresh display caches at least every 24 hours, secure
  storage, delete all stored data on termination; dated published reports
  excepted). Verified by direct fetch, 25 December 2026. The hackathon
  Analyst key is recorded valid until 31 December (`AGENTS.md` section 3);
  the 1 to 15 December build window and 22 December winners in
  `AGENTS.md` section 5 have passed, so "hackathon rights" cannot be
  assumed to extend past their terms without reading them.
- **Verdict: Accept Claude, in full.** This is the single largest omission
  in the proposal. Quota headroom is irrelevant without rights. Immediate
  actions (owner, not code): written enquiry covering (a) whether fitting
  a small signal filter counts as AI model training, (b) retention of
  cached bars, snapshots and derived features after 31 December, (c) which
  plan or custom licence covers training, (d) whether dated published
  reports may carry the derived metrics. Until answered: no new bulk
  ingestion **for training**; existing warranted uses (backtest demo under
  hackathon terms) are the owner's call under their advice. If the answer
  is no, training data must come from a source permitting it (own onchain
  indexing of Solana pool swaps, or exchange public archives subject to
  their terms); phases needing no market data proceed in parallel.
  **Unresolved:** whether hackathon-specific terms grant broader rights,
  and whether derived features/artifacts (not raw bars) fall under deletion.
  Neither is decided here; the enquiry must ask both explicitly.
- **Doc change:** blocker sections added to data, budget and roadmap docs;
  counts of "permitted history" below mean licence-permitted, not
  technically fetchable.

### D2. Dead pools: mark-last-close vs censored training outcomes

- **Proposal:** presented `mark-last-close/v1` (no fabricated terminal
  sale, inventory marked at last close) as correct engine semantics.
- **Claude:** `forced_exit_price`/`dead_pool_haircut` exist but only tests
  call them and the engine never emits `POOL_ENDED`; a pool dying at 60%
  of entry leaves zero trades, no win rate or expectancy, equity marked at
  last close with no exit cost. Worst outcomes get no label, so
  survivorship bias returns through the training set.
- **Evidence inspected (this branch, engine 0.9.0):** `poolEnded` enum
  (`engine/types.py:44`) and metric count (`engine/metrics.py:237`) exist;
  `forced_exit_price`/`forced_cover_price` (`engine/costs.py:225-237`) are
  called only from tests (`test_costs.py:117`, `test_margin.py:299`);
  `TERMINAL_POLICY = "mark-last-close/v1"` (`engine/manifest.py:31`);
  open inventory marks at last close (`engine/loop.py:647-651,1820,1842`).
  Claude's mechanism is confirmed on this branch, not only on `main`.
- **Verdict: Split.** Claude is right for **learning**: an event still open
  because its pool died must not vanish or default to a benign mark.
  The proposal is right for the **backtest engine**: window-end on a live
  pool is indistinguishable from death by bars alone, the policy was a
  deliberate versioned decision (FIN-11), and silently rewriting it would
  falsify comparability with stored runs. Reconciled design: keep engine
  semantics and version; the **event labeller** (D3) consumes terminal
  evidence (fetched coverage from `fetch_log`, trailing-gap length against
  a declared death rule, universe alive/dead status) and records
  `died` events at declared haircuts (reporting grid including total loss),
  `open_at_end` events excluded from training. Any promotion claim must
  survive the censoring grid. Changing base engine terminal semantics, if
  ever proposed, needs its own ENGINE_VERSION bump and legacy-reproduction
  plan; it is not part of the ML slice.
- **Doc change:** evaluation doc censoring section; roadmap R0 item defined
  at labeller level, not engine rewrite.

### D3. Label target: engine trades vs independent events for every signal

- **Proposal:** meta-labels conditioned on engine trades (primary) plus
  fixed-horizon forward labels (secondary).
- **Claude:** label **every** entry-rule firing by independently simulating
  it at fixed notional with the strategy's stop/target/trailing/hold/exit
  rules; train only on that; drop the forward-direction label. Rationale:
  the engine evaluates entries only when flat (`loop.py:1634` holding
  guard, `_observe_skipped_rules` at `loop.py:1631`), so vetoing one trade
  makes later signals reachable that executed-trade training never saw
  (train/serve mismatch). Also: purge by each event's actual exit time
  `t1`, not a fixed `horizon` in samples, since engine exits vary in
  length; `splits.py` today purges fixed sample counts and knows no `t1`
  (grep-confirmed: no `t1`/exit-time concept in `modellab/splits.py`).
- **Evidence inspected:** flat-only entry evaluation (`engine/loop.py`
  holding branches); pooled trainer still calls `forward_labels`
  (`modellab/pooled.py:40`); fixed-horizon purge in `splits.py:150-160`.
- **Verdict: Accept Claude on events and `t1`; accept proposal only on
  keeping a renamed forward label as a research comparator, never a
  product claim.** Independent per-signal simulation is strictly more
  faithful to filtering (every signal scored, taken or not, matching
  paper shadow mode) and yields more samples than executed trades.
  `t1` purge with embargo at least the maximum hold replaces fixed-horizon
  purge for event datasets; fixed-horizon splits remain only for the
  legacy forward-label research path. Parity requirement: for signals the
  engine did take at equal notional, event outcomes must match engine
  trades exactly (shared stop/fill function or proven-equivalent code path
  with a golden test). Overlapping events get average-uniqueness weights
  (López de Prado) and block resampling by time. A model is valid only for
  the strategy version, cost profile and timeframe that produced its
  labels; changing a stop relabels and refits.
- **Doc change:** research doc target redefined (events primary); evaluation
  doc purge-by-`t1`; roadmap event labeller as the first modelling build.

### D4. Pessimistic fills: trade-through targets and pool cost stress

- **Proposal:** relied on engine fills plus 1x/2x cost scaling.
- **Claude:** take-profit fills at target on any wick touch (verified:
  `reference = max(bar.o, target)`, `loop.py:1481`, while stops gap-aware
  use `min(o, stop)` at `loop.py:1430`); volume-participation slippage caps
  at 10bps/side (5 + 100 x 5%, `costs.py:140`), CPMM at 5% of liquidity
  charges about 1,005bps (20,000 x share, `costs.py:139`): denominators
  differ, results hinge on the choice, and doubling an optimistic base is
  a weak stress. Require trade-through targets (close beyond, or next-open
  fill) and explicit pool stress (25/50/100bps/side) for any edge claim;
  replace guesses with measured swap quotes when available.
- **Evidence inspected:** `loop.py:1428-1501`, `costs.py:131-199` as above.
  All three mechanical claims confirmed on this branch.
- **Verdict: Accept Claude for ML evidence; Split on engine change.**
  ML verdicts (D9) must clear pessimistic profiles: trade-through target
  rule plus stated per-side add-ons, reported beside base fills. The base
  engine's optimistic target fill is a published, versioned behaviour;
  changing it belongs to an engine-version decision with reproduction
  consequences, not an ML patch. Until measured quotes exist, stress
  add-ons are declared assumptions with sensitivity shown, never silently
  tuned. Optimiser scoring moves to median walk-forward expectancy under
  pessimistic fills (see D10).
- **Doc change:** evaluation pessimistic-fill profile; roadmap R0 trust
  items split engine (no change) vs labeller/verdict (new profiles).

### D5. Gu, Kelly and Xiu (2020) citation (our error)

- **Proposal (data doc):** cited the paper as warning that flexible models
  mostly repackage known signals.
- **Claude:** the paper reports large economic gains from trees and neural
  networks via nonlinear interactions; the fair caution is sample scale.
- **Evidence inspected:** NBER w25398 abstract (fetched): "large economic
  gains... in some cases doubling... best performing methods (trees and
  neural networks)... trace their predictive gains to allowance of
  nonlinear predictor interactions".
- **Verdict: Accept Claude; our sentence was wrong and is corrected.** The
  paper is US equity cross-section with a far larger sample and signal set;
  it neither validates nor refutes crypto bar-level filtering. It stays in
  the docs only with that accurate framing. Related arithmetic error also
  accepted: 10 pools x 1 year x 15m is 360 calls cold (36 per pool:
  35,040 bars / 1,000 rounded up), not 350. Corrected.

### D6. Class weights and calibration

- **Proposal:** balanced logistic (`models.py:160`) with calibration
  *measured* (Brier, bins); calibrator fitted on validation contemplated.
- **Claude:** no class weights; calibrate on purged out-of-fold predictions
  inside training, never the selection window; check intercept/slope first,
  sigmoid before isotonic; sklearn warns against isotonic well below 1,000
  samples.
- **Evidence inspected:** van den Goorbergh et al. (JAMIA 2022, PMC9382395)
  abstract and results: RUS/ROS/SMOTE badly miscalibrated logistic models
  without improving AUROC. **Nuance Claude elides:** that study tested
  resampling, not `class_weight="balanced"` weighting; the conclusion
  transfers by mechanism (both distort effective prevalence) but is
  indirect evidence for weighting specifically. sklearn calibration docs
  position isotonic as data-hungry relative to sigmoid (Claude's 1,000
  threshold is the documented guidance direction; exact threshold wording
  should be re-checked in the installed version at build time).
  Pooled trainer docstring (`pooled.py:12-14`) fits calibration on
  validation and reports it on test: exactly the selection-window reuse
  Claude targets.
- **Verdict: Accept Claude.** Remove balanced weights (prevalence-natural
  probabilities; handle asymmetry via the decision threshold in D3, not by
  distorting fit). Calibration: intercept/slope diagnostic first; sigmoid
  (Platt) fitted on purged out-of-fold training predictions only when
  diagnostics warrant; isotonic only with ample OOF samples. Validation
  remains for selection; test/holdout untouched by fitting of any kind.
  **Unresolved:** exact OOF fold count and sigmoid-vs-none rule at small n;
  default to no calibrator unless OOF diagnostics fail, recorded per model.
- **Doc change:** research calibration section rewritten; pooled.py flagged
  for fix in roadmap.

### D7. Gradient boosting gate and the early-stopping trap

- **Proposal:** GBM as challenger after multi-asset data, head-to-head on
  Brier plus filtered expectancy.
- **Claude:** gate at 2,000 uniqueness-weighted training events over 12
  months and 10 assets plus 500 validation events; must beat logistic on
  paired log loss with block-bootstrap interval above zero without worse
  money value. Trap: `HistGradientBoostingClassifier` enables random
  early stopping above 10,000 samples (verified in sklearn docs:
  `early_stopping="auto"` on when n > 10,000, 10% held out), leaking with
  overlapping time-series labels; disable it or pass chronological
  `X_val`/`y_val`.
- **Verdict: Accept both, labelling the gate a heuristic.** The trap is
  documented behaviour and must be handled in code (explicit
  `early_stopping=False` or chronological validation passed to `fit`).
  The numeric gate is judgement, not evidence; adopted as the declared
  pre-registered gate so it cannot be negotiated after seeing results.
  Until the gate is met, no boosting experiments on real data.

### D8. Verdicts, detectable effect and the holdout ledger

- **Proposal:** promotion when challenger beats champion by an interval-
  exceeds-noise delta with 30-trade floors; holdout once per experiment;
  attempts counter per experiment.
- **Claude:** inconclusive by default (Worse / Inconclusive / Candidate /
  Confirmed ladder); compute detectable effect **before** running (his
  table verified below); project-wide holdout ledger (every look logged;
  a looked-at window becomes development data, per adaptive-reuse results:
  Dwork et al., "The reusable holdout analysis for adaptive data analysis",
  arXiv:1506.02629, 2015); divide significance by candidates reaching
  holdout; random-veto and noise-search baselines; forward shadow with
  onchain pre-registration of frozen candidates.
- **Evidence inspected:** detectable-effect arithmetic re-derived:
  keeping half the signals, kept-minus-overall mean difference has
  SE sigma/sqrt(n) under independence, so minimum detectable effect at
  80% power, one-sided 5% is (1.645+0.842)/sqrt(n): n=30 gives 0.45,
  60 gives 0.32, 200 gives 0.18, 600 gives 0.10, matching his table.
  Correlated/overlapping events shrink effective n, so the table is a
  best case. Adaptive reuse citation is the standard reusable-holdout
  result; the leakage mechanism (adaptive queries degrade holdout validity)
  is established.
- **Verdict: Accept Claude's ladder and pre-computation; Split on
  implementation scope.** Adopt: four-verdict ladder with Inconclusive
  default; detectable-effect computation as a run precondition (stop if
  hopeless); project-wide append-only trial + holdout-look ledger (human
  edits counted when registered; unregistered peeking is mitigated, not
  eliminated, by forward pre-registration anchors); significance divided
  by holdout-reaching candidates (Bonferroni-simple; conservative by
  design, revisit only with recorded justification); random-veto-at-same-
  rate-within-same-months and block-shuffled-noise-search nulls as
  promotion gates; per-asset table with worst asset and leave-one-out.
  Forward "Confirmed" requires a pre-declared forward sample size on data
  postdating the freeze. Anchor-every-candidate is adopted as protocol
  (existing memo anchoring), accepting its cost (one devnet/mainnet tx per
  candidate; batching policy is ops detail, not modelling).
  **Unresolved:** ledger enforcement for purely local CLI experimentation
  remains social/CI discipline, not cryptography; stated plainly.
- **Doc change:** evaluation verdict table replaces promotion checklist;
  roadmap judge milestone (R2) precedes any real-data claim.

### D9. Noise and planted-edge pipeline tests; reviewer's simulation

- **Proposal:** relied on unit tests, causality probes and split tests.
- **Claude:** requires pipeline acceptance tests (candidate rate at or
  below about 5% over 100 noise seeds; planted-edge detection near
  power-table predictions; shuffled-label AUC near 0.5; future-reading
  feature rejected) and reports his own simulation: 200 driftless walks,
  24 EMA pairs, best-on-validation still produced holdout Sharpe above 1
  in 27% (0 bps) and 16% (35 bps/side) of searches.
- **Evidence inspected:** his simulation code and seeds were not provided;
  percentages are **unverified reviewer-reported numbers** and are treated
  here as illustrative only. They are qualitatively consistent with
  Bailey-López de Prado PBO and deflated Sharpe results, which is why the
  tests matter, but no doc may cite 46%/27%/16% as established facts.
  Backtest cheapness premise (his 0.35s for 17,520 bars) is his
  environment measurement; hosted caps (50s, 6,000 candles) differ, local
  CLI runs are the relevant path under D11.
- **Verdict: Accept the test battery; quarantine the percentages.**
  R2 (judge) acceptance includes the four pipeline tests on synthetic
  data with recorded seeds. Block-shuffle and random-veto nulls (D8)
  supply the in-product equivalents of his simulation.

### D10. Optimiser scoring

- **Proposal:** seeded random search, validation return minus drawdown
  penalty with eligibility caps (`optimise.py`).
- **Claude:** declare templates/ranges/budget/score up front (at most three
  free parameters initially); score by median walk-forward fold expectancy
  under pessimistic fills across development folds; prefer plateaus;
  search entries/exits/stops/filters, not size; identical search on
  block-shuffled returns must be beaten at the 95th percentile.
- **Verdict: Accept Claude.** Single-window validation scoring is too
  noisy at available event counts; expanding-fold median under pessimistic
  fills plus noise-null comparison is strictly stronger and still cheap.
  Existing `optimise.py` machinery (seeded candidates, attempts counting,
  validation-only selection) is reused; the score function and null run
  are extended. Bayesian optimisation stays deferred (random search under
  equal budget is the bar it must clear).

### D11. Where training runs: hosted worker vs local CLI; Python versions

- **Proposal:** Phase 0 image fix (`.[ml]` in Docker) plus worker/tick
  split; training in worker by default.
- **Claude:** drop both; train locally from the command line; API reads
  stored JSON reports. Render free tier verified by fetch: 0.1 CPU /
  512 MB, spin-down after 15 idle minutes with filesystem loss, no
  background workers or one-off jobs (`render.com/docs/free`). Hosted
  image is Python 3.12 (`Dockerfile:7`) vs local measurements on 3.13.
- **Evidence inspected:** Render free docs (above); `Dockerfile:7,20`;
  `render.yaml` free plan with worker commented out.
- **Verdict: Accept Claude.** Hosted training on the free tier is
  indefensible on capacity, persistence and (per D1) data-rights grounds.
  Reconciled topology: local CLI training (the pooled trainer direction is
  compatible), artifacts and reports stored as data (JSON per D12), hosted
  API serves read-only Model Lab surfaces from stored documents. The
  worker-hook executor remains for local convenience only and must never
  be the hosted path. Remove P0-1/P0-3 as Phase 0 items; Python version
  for training is the local interpreter pinned in the experiment document
  (sklearn/numpy versions recorded), hosted 3.12 serves JSON only.
  Note: post-audit commits added hosted API/UI surfaces; they survive as
  read surfaces, not as a training mandate. Their training-queuing paths
  should be disabled or locally gated pending D1 advice.

### D12. Artifacts: pickle vs JSON coefficients

- **Proposal:** pickle by content hash with hash-verify-before-load policy.
- **Claude:** JSON coefficients for linear models; remove the pickle writer.
- **Evidence inspected:** `models.py:186` pickles the sklearn pipeline;
  `pooled.py:24` imports pickle likewise. Logistic export (means, scales,
  coefficients, intercept, calibrator) is small, schema-validatable and
  pure-Python predictable; hashing is unchanged.
- **Verdict: Accept Claude for the linear family.** New fits write
  versioned JSON only; pickle writing removed from modelling paths
  (existing test artifacts are disposable). GBM, if its D7 gate is ever
  met, needs its own artifact decision (tree export format) before any
  fit; pickle allowlisting is rejected as the standing answer.
  Pure-Python predict also removes the inference dependency from serving.

### D13. Scope cuts: triggers, drift automation, SMC, EWMA sizing

- **Proposal:** triggers/drift (ML-07) built; SMC events as gated Phase 2;
  hosted loop in Phase 4.
- **Claude:** cut triggers/drift automation/hosted training/boosting/SMC
  from the first build; manual calendar retraining; EWMA volatility sizing
  inside risk caps later (Cederburg et al. 2020: volatility-managed
  portfolios did not systematically beat unmanaged out of sample, so no
  return claim); learned regimes deferred (agree with proposal).
- **Verdict: Accept Claude on scope sequencing.** Existing `triggers.py`
  code stays inert (no hosted loop, no automatic anything); drift reduces
  to data-quality checks plus calibration review until forward shadow
  evidence exists. SMC features are **removed from the roadmap** (may
  return only as a separately justified research note with ablation
  evidence; none exists today). EWMA sizing is a later risk-only option
  inside existing caps. Calendar-manual retraining with one-snapshot
  comparison replaces trigger automation.
- **Doc change:** roadmap restructured (section 2); research SMC section
  marked rejected-for-now.

### D14. History length, universe point-in-time, champion binding

- **Proposal:** top-10 snapshot rule for first ingestion; 2-year samples;
  champion per owner+family.
- **Claude:** use longest permitted history (coin OHLC verified: hourly
  31d/call, daily 180d/call, close-stamped, from 9 February 2018, Analyst+);
  20% holdout of 2 years gives annualised-Sharpe SE near 1.6 vs 0.75 for
  about 1.8 years (verified: SE approx 1/sqrt(T)); today's top-10 is
  selection bias, reconstruct point-in-time lists or label results
  current-constituent biased; bind champions to strategy hash, timeframe,
  cost profile, feature set and universe rule, compared on one snapshot.
- **Evidence inspected:** CoinGecko coin OHLC docs (fetched); local
  universe builder already selects by creation window without today's
  activity filters (megafilter `sort=pool_created_at_desc`, DECISIONS
  entry 71 series), which is point-in-time-capable for pools; no wired
  endpoint gives historical top-10 coin membership, so coin universes
  cannot be made point-in-time from current sources (name the limit).
- **Verdict: Accept Claude, licence-bounded by D1.** "Longest history"
  means longest **permitted and retained** history; post-termination
  deletion duties may cap it regardless of fetchability, which the D1
  enquiry must settle. Report by year (regime change). Pool universes use
  creation-window criteria (existing strength); coin results before any
  point-in-time reconstruction are labelled current-constituent biased.
  Champion key strengthened as Claude specifies; cross-snapshot promotion
  comparisons are refused.

### D15. Minor factual items

- **Attribution wording:** licensing page requires prominent credit
  (example "Data powered by Coingecko"); repo mixes "Data by CoinGecko"
  (`site-footer.tsx:14`, `replay-screen.tsx:148`) and "Data provided by
  CoinGecko, powered by GeckoTerminal" (`universe-screen.tsx:101`).
  **Verdict:** owner to confirm exact required wording against the Brand
  Attribution Guide; unify in one owned commit. Not treated as a current
  violation claim.
- **Hackathon dates:** build window 1 to 15 Dec, winners 22 Dec
  (`AGENTS.md` section 5) have passed at this 25 December reconciliation;
  the 31 December key expiry trust boundary in D1 stands. Product framing
  (research vs demo) is an owner decision recorded as unresolved below.
- **Reviewer simulation percentages:** quarantined per D9 (illustrative,
  unverified).

## 2. Reconciled roadmap (supersedes proposal Phases 0 to 4)

| Phase | Work | Depends on | Acceptance (all recorded) |
|---|---|---|---|
| **Now** | Owner sends CoinGecko rights enquiry (D1 questions verbatim); decide 31 Dec expiry action; push/review the Model Lab branch | Nothing | Enquiry sent and tracked; expiry action written (retain/delete/renew per advice); branch reviewable upstream |
| **R0 Trust the labeller inputs** | Terminal-evidence censoring spec (D2: `died` haircut grid incl. total loss, `open_at_end` excluded); pessimistic fill profiles (D4: trade-through targets, pool +25/50/100bps grid) defined as labeller/verdict profiles, engine untouched | Nothing (no market data) | Spec tests on synthetic dying-pool and wick-target cases pass; profiles versioned by hash |
| **R1 Events and splits** | Independent per-signal event labeller with shared stop/fill logic; `t1` purge + embargo; uniqueness weights; joint-time calendar cuts | R0 | Exact parity vs engine trades at equal notional (golden test); leaking split with gaps refused on timestamps; event counts reported before any fit |
| **R2 Judge** | Verdict ladder with detectable-effect precondition; filter-value vs random veto; block bootstrap; noise-search null; trial + holdout ledgers; calibration diagnostics (D6) | R1 | Pipeline tests pass: noise candidate rate at most about 5% over 100 seeds, planted edge detected near power predictions, shuffled AUC near 0.5, future-feature rejected; no class weights; JSON-only artifacts (D12) |
| **R3 First evidence** | Local CLI experiment on licence-permitted data only (source per D1 answer): one primary strategy, at most 10 scale-free features predeclared, pooled logistic events, pessimistic + base profiles | R2, D1 answer | Dated report with a four-verdict outcome whatever it is; per-asset table, worst asset, leave-one-out; detectable effect stated before the holdout look |
| **R4 Read-only page** | Model Lab page renders stored verdict/report JSON (existing post-audit UI rescoped to read surfaces; training queues locally gated pending D1) | R3 | No placeholder numbers; simulation/research labelling exact; carries verdict, detectable effect, ledgers summary |
| **R5 Forward shadow** | Paper-mode shadow scoring of every signal with p-hat stored at decision time; pre-registration anchors for every candidate | R3, running feed, D1 | Exact replay parity; first anchor predates first scored forward event; forward n predeclared |
| **R6 Breadth (gated)** | Pools with pessimistic fills after R0 proofs; EWMA sizing inside caps (risk-only); boosting only through D7 gate; Bayesian only beating random under equal budget | R3 evidence | Each addition beats the version without it under the same verdict rules, or is dropped |

Dropped from the proposal roadmap: hosted ML image and worker split
(P0-1/P0-3), trigger automation and hosted retraining loop, SMC build,
pickle artifacts, validation-fitted calibration, per-experiment holdout
counting. Retained from the proposal: deterministic core separation,
registry features, snapshot hashing, append-only promotion events (now
strongly bound per D14), attempts counting (now project-wide), cost
sensitivity (now pessimistic profiles), manual promotion default.

## 3. Single best next implementation milestone

**ML-NEXT: R1+R2 on synthetic data (event labeller with `t1` splits, verdict
judge, noise/planted-edge tests, JSON artifacts), with the D1 licensing
enquiry sent in parallel by the owner.** It falsifies the pipeline's
claimed rigour before a single training bar is touched, needs no CoinGecko
data and no spend, and every later phase (including the already-landed
pooled trainer, which currently consumes `forward_labels` and pickles)
must rewire through it. R0 censoring/pessimistic profiles are included as
labeller inputs. If R2's noise tests fail, no real-data experiment is
defensible and that is the correct outcome to publish.

## 4. Unresolved items requiring owner or external evidence

1. CoinGecko written answers (D1): training definition, retention/deletion
   after 31 Dec, derived-data status, hackathon-terms interaction, plan to
   renew or custom licence.
2. Product intent post-window: research product vs demo (drives R5 worth).
3. First primary strategy (fixed in advance for R3; filter cannot rescue
   a signal set with no selective value).
4. Continuous paper feed location for R5.
5. OOF calibration defaults at small n (D6); boosting artifact format if
   D7 gate ever met (D12); measured pool swap-quote slippage to replace
   D4 stress guesses.
6. Post-audit code (pooled trainer, API/UI, canonical v2) needs its own
   scoped re-audit against R1/R2 contracts before R3 builds on it.

## 5. Doc changes made by this reconciliation

- This file created; `ML_DATA_AND_EVALUATION.md` (licensing blocker,
  censoring, pessimistic fills, verdicts, Gu and call-count corrections,
  `t1` purge), `ML_RESEARCH_AND_ARCHITECTURE.md` (events target, no class
  weights, OOF calibration, boosting gate/trap, SMC rejected, JSON
  artifacts), `ML_TRAINING_AND_BUDGET.md` (licensing budget zero until
  answered, local-only training, Render free facts),
  `ML_IMPLEMENTATION_ROADMAP.md` (R0 to R6 replacement), and
  `ML_CURRENT_STATE_AUDIT.md` (post-audit drift addendum) amended.
- `DECISIONS.md` reconciliation entry added. No code changed; no training
  run; no live execution enabled.

## ML-NEXT implementation record, 25 December 2026

Implemented on synthetic data only (no CoinGecko training ingestion, per
D1). New modules, leaving concurrent dirty-tree files untouched:

- `modellab/events.py`: independent per-signal events at fixed notional
  with `CostProfile` (base vs pessimistic trade-through plus per-side
  bps), statuses `closed|died|unfilled|open_at_end`, R multiples, and
  average-uniqueness weights. Dying-pool censoring via declared
  `terminal_haircut`.
- `modellab/event_splits.py`: calendar cuts with `t1` purge and embargo,
  joint-time across instruments, leakage validator refusing crossing
  hand-built splits.
- `modellab/verdict.py`: detectable-effect precondition, filter value,
  grouped random-veto percentile, moving-block bootstrap CI, and the
  inconclusive-default verdict ladder (`worse|candidate|confirmed|
  inconclusive` outcomes via `evaluate_verdict`).
- `modellab/artifact.py` + `modellab/fit.py`: JSON-only logistic artifacts
  (`ml-linear/v1`) with pure-Python prediction, unweighted fitting, and
  sigmoid calibration fitted on purged out-of-fold training predictions.

Tests (21 new): event independence and zero-cost return identity, wick
target base-vs-pessimistic divergence, dying-pool haircut labelling,
engine parity for the taken signal at equal notional, uniqueness weights;
`t1` purge, forged-split refusal, variable-exit purge; detectable-effect
table values, filter value, random-veto percentile, verdict ladder;
JSON round-trip, prevalence preservation without class weights, OOF
calibration, schema refusal; noise pipeline (AUC near 0.5, never candidate
over six seeds) and planted-edge detection beating random veto.
Verified: new suites plus prior `test_modellab_models`/`test_modellab_splits`
pass offline; Ruff and strict mypy clean on the five new modules. Full
`pnpm check` not rerun (concurrent dirty tree owned by other sessions).
Known limits: event fill pricing approximates engine participation on the
signal bar (exact under `referencePrice` parity test); trailing/exit timing
mirrors the documented engine order but complex margin/liquidation paths
are out of scope for events; logistic `C` parameter emits an sklearn 1.10
deprecation warning (results unaffected).
