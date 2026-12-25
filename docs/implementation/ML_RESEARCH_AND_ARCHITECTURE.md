# ML research and architecture

**Date:** 24 December 2026. **Builds on:**
[ML_CURRENT_STATE_AUDIT.md](ML_CURRENT_STATE_AUDIT.md).
**Companion evaluation protocol:**
[ML_DATA_AND_EVALUATION.md](ML_DATA_AND_EVALUATION.md).

This document evaluates credible model families against the actual
repository (Python engine, registry indicators, CoinGecko pool and coin
data, 8-CPU local machine, no hosted training yet) and recommends one
hybrid architecture. It deliberately recommends **less** modelling than a
generic "AI trading" blueprint: the binding constraints are sample size,
label honesty and selection bias, not model capacity. Every candidate must
beat a deterministic baseline out of sample or be reported as not beating
it. A negative result is a result.

Evidence labels follow the audit: CONFIRMED (in code or measured),
ASSUMPTION (planning judgement), VERIFY (needs the named check).
Canonical references are cited by title and year only where the work is
standard; no benchmark numbers are quoted from memory.

## 1. The six learning responsibilities, mapped to this codebase

The brief asks for six separate responsibilities. They should **not** be
six models. Recommendation: one shared causal feature pipeline, at most
three learned components, with deterministic rules and the risk engine
outside every learned component.

```mermaid
flowchart TB
  subgraph Deterministic core - never learned
    DSL[strategy/v1 rules<br/>signals at close]
    RISK[risk engine<br/>pre-trade + post-bar]
    COST[cost models<br/>fees, slippage, carry]
  end
  subgraph Shared pipeline
    DATA[Dataset snapshots<br/>ml-dataset/v1 hashes]
    FEAT[Registry features<br/>causal batch outputs]
    LAB[Labels<br/>engine fills, net of costs]
  end
  subgraph Learned components - bounded outputs only
    SQ[Signal-quality / meta-label<br/>P favourable given signal]
    RG[Regime conditioning<br/>rules first, learned later]
    OPT[Bounded search<br/>validated documents only]
  end
  DATA --> FEAT --> LAB --> SQ
  FEAT --> RG
  SQ -->|filter or size suggestion<br/>within risk caps| RISK
  RG -->|segment report<br/>never a gate alone| SQ
  OPT -->|candidates via engine| DSL
  DSL --> ENG[Shared engine<br/>fills, metrics, splits]
  ENG --> LAB
  ENG --> DRIFT[Drift + decay monitors]
  DRIFT -->|challenger job| SQ
  SQ -->|candidate model| REG[(Registry<br/>champion pointer)]
  REG -->|explicit promotion event| SQ
```

| Responsibility | Recommended owner | Learned? | Output contract |
|---|---|---|---|
| A. Market understanding | Registry features plus rule regimes (`modellab/regime.py`) | No (initially) | Regime label per bar (`trending_up/down`, `ranging`, `high_volatility`, `unknown`) used for segmented reporting and conditioning features |
| B. Signal-quality estimation | Meta-label model conditioned on defined strategy signals (extends `modellab/models.py`) | Yes | Calibrated probability that a signalled trade, entered and exited as the engine would, is favourable net of costs within a stated horizon. May filter or down-size within risk caps; may never create entries risk refused |
| C. Strategy optimisation | Seeded bounded search (`modellab/optimise.py`, extended) | No (search, not a model) | Validated `strategy/v1` documents scored on validation only, attempts counted, holdout reported once |
| D. Risk modelling | Deterministic risk engine plus measured breach/gap metrics | No | Rejection with rule, observed value and limit. Models may propose tighter sizing inside caps; they may never widen a limit |
| E. Continuous learning | Triggers (`modellab/triggers.py`) plus champion/challenger registry | Partly (triggers are rules over measured state) | Challenger training jobs; promotion only by explicit event with reason |
| F. Paper feedback | Replay-parity-gated calibration feed (ledger ML-08, blocked) | Later | Paper outcomes adjust calibration comparison only after exact replay parity; never silently enter training data |

Why rules for A and D: regime thresholds (ADX 25, realised-vol 0.04 in
`regime.py:40-41`) are inspectable starting points. A learned regime
classifier trained on labels derived from those same rules would learn to
imitate its own teacher and prove nothing. Learned regimes become
interesting only when labels come from forward behaviour (for example,
"trend persisted") and the classifier must beat the rule baseline out of
sample. Risk must stay deterministic for the same reason a calculator must
stay deterministic: judges and users must be able to recompute every halt.

## 2. Candidate approaches, evaluated against this repo

Each row answers the brief's nine questions compactly: problem, fit,
data needs, costs, sample efficiency and overfitting risk, operational
complexity, evaluation, adoption evidence, baseline to beat.

### 2.1 Deterministic rule baselines (Stage A, already built)

- **Problem:** the null hypothesis. Every learned claim is "better than
  this, out of sample, net of costs".
- **Fit:** perfect. `modellab/baselines.py` already runs buy-and-hold,
  EMA 10/30 trend, RSI 14 mean reversion and `noTrade` through the shared
  engine with shared sizing (`baselines.py:65-193`).
- **Data/cost:** one series, seconds of CPU. No training.
- **Risk:** parameter snooping if baselines are tuned on the holdout;
  mitigated by fixing baseline parameters in code before experiments.
- **Evaluation:** engine split report plus cost sensitivity at 1x/2x.
- **Adoption evidence:** none needed; they are the bar.
- **Must beat:** nothing. They are what models must beat.

Verdict: keep and extend with parameter-plateau reporting (neighbouring
parameters of the winner) in every optimisation result.

### 2.2 Regularised linear models (logistic regression, built)

- **Problem:** calibrated P(favourable) from tabular causal features
  (`modellab/models.py:153-165` already fits scaler plus balanced logistic
  on the train segment only).
- **Fit:** good for the current data scale (thousands of bars, tens of
  features). Coefficients are inspectable; failure modes are legible.
- **Data:** hundreds to thousands of labelled samples minimum; below
  roughly 30 trades per segment the engine already flags low confidence.
- **Cost:** seconds on 8 CPUs; artifact is kilobytes.
- **Sample efficiency:** best of the learned family. With strong
  regularisation (tune `C` on validation only) it degrades gracefully.
- **Overfitting risk:** moderate. Main dangers are feature snooping
  (trying many feature sets and reporting the best) and the balanced
  class-weight probability shift (`models.py:160`), which must be
  disclosed whenever probabilities are shown to users.
- **Complexity:** lowest. Already implemented, tested, deterministic
  given seed.
- **Evaluation:** Brier score vs prevalence baseline, calibration bins,
  log loss, AUC as a secondary rank measure; plus **economic** evaluation:
  filtered engine backtest vs unfiltered baseline.
- **Adoption evidence:** beats prevalence Brier on the untouched holdout
  **and** improves filtered-engine expectancy net of costs, with
  calibration bins not grossly misaligned. Accuracy alone never suffices.
- **Must beat:** no-trade reference, raw signal (probability 1 for every
  signalled trade), and buy-and-hold on the same dataset.

Verdict: keep as the first learned model and the sanity floor. Fix the
label conditioning (gap G3) before any user-facing probability claim.

### 2.3 Tree gradient boosting (challenger, not yet built)

- **Problem:** nonlinear interactions (for example, trend signal quality
  depending jointly on volatility regime and distance from mean) that a
  linear model cannot express.
- **Fit:** plausible at tens of thousands of rows and tens of features on
  CPU with scikit-learn's `HistGradientBoostingClassifier` (no new
  dependency beyond the existing `ml` extra). Unsuitable at current local
  scale (about 900 hourly coin bars) without heavy regularisation.
- **Data:** needs materially more samples than logistic to justify its
  variance. Shallow trees, strong shrinkage, subsampling and early
  stopping on validation only.
- **Cost:** minutes on CPU at 10k to 500k rows; still no GPU needed.
- **Sample efficiency:** worse than linear at small n; better asymptotic
  fit if real interactions exist. That conditional is the whole question.
- **Overfitting risk:** high if hyperparameters are searched broadly.
  Cap the search (depth, learning rate, iterations) in experiment config
  and count every trial in the attempts counter.
- **Complexity:** moderate. Same pipeline, same calibration measurement,
  plus a calibrator (isotonic needs more data; Platt/sigmoid is safer
  small).
- **Evaluation:** identical protocol to logistic, head-to-head on the
  same splits and labels, including economic filtered-backtest delta.
- **Adoption evidence:** beats logistic on holdout Brier **and** filtered
  engine expectancy by a margin exceeding sampling noise (bootstrap over
  trades or block bootstrap over time; see evaluation doc). A tie keeps
  logistic.
- **Must beat:** logistic regression and the raw-signal policy.

Verdict: build as challenger family `gradient-boosted-v1` behind the same
executor contract, after multi-asset datasets exist (G2, G5). Do not start
with it.

### 2.4 Probabilistic classification and calibration (required layer)

- **Problem:** a probability users and sizing rules can trust. Uncalibrated
  scores must never size positions.
- **Fit:** `models.py` already reports Brier vs prevalence and binned
  observed rates (`models.py:45-106`). Missing: a fitted calibrator and
  monotonicity checks.
- **Approach:** fit calibration on the validation segment only (Platt for
  small samples, isotonic only with ample validation rows), then report
  holdout calibration untouched. Record calibrator type and data segment
  in the model document. With balanced class weights, either fit without
  weights and rely on calibration, or recalibrate to natural prevalence;
  the current combination (balanced weights, raw probabilities) must not
  be presented as event probabilities without that correction.
- **Evaluation:** Brier, log loss, calibration slope/intercept by segment
  and by regime, reliability bins with counts (empty bins shown, not hidden).
- **Adoption evidence:** holdout Brier beats prevalence baseline and bins
  track the diagonal within sampling noise.
- **Must beat:** prevalence (climatology) forecaster.

Canonical background: Platt scaling and isotonic regression as assessed by
Niculescu-Mizil and Caruana, "Predicting Good Probabilities with
Supervised Learning" (2005). Brier score is standard (Brier, 1950).

### 2.5 Market-regime classification

- **Problem:** segment reporting ("does this signal only work in trends?")
  and conditioning features for signal quality.
- **Fit today:** rule regimes (`regime.py`) are the right Stage B. Learned
  regimes are premature: labels would copy the rules (Section 1).
- **Future learned form:** label bars by **forward behaviour** (for
  example, trend persistence: sign of next-horizon return agreeing with
  current slope beyond a volatility-scaled threshold), train a classifier
  on causal features, and require it to beat the rule labels at predicting
  forward segmented expectancy out of sample. Segmented engine reports
  per regime are the economic test.
- **Cost/risk:** same tabular costs as 2.2/2.3. Overfitting risk is label
  definition snooping; freeze the definition in code before training.
- **Must beat:** rule regimes as a segmenter (interaction effect size in
  engine reports), not classification accuracy against rule labels.

Verdict: ship reporting by rule regime now; revisit learned regimes only
with forward-behaviour labels and multi-regime sample counts.

### 2.6 Time-series forecasting (price/return prediction)

- **Problem:** forecast future returns directly.
- **Fit:** poor as primary signal source here. Point forecasts of near
  random-walk returns are dominated by noise; the product needs
  **decision-conditional** estimates (given this strategy signal, this
  horizon, these costs) rather than unconditional price paths. Volatility
  forecasting is more defensible (realised-vol features already exist) but
  serves risk context, not entries.
- **Data/cost:** simple models (ARIMA-style, exponential smoothing) are
  cheap; deep sequence models are not justified (Section 2.9).
- **Evaluation:** proper scoring rules on the forecast target, plus proof
  that forecasts change engine decisions profitably net of costs.
- **Must beat:** naive persistence (no-change) forecast and the
  conditional meta-label approach on economic value.

Verdict: do not build a price forecaster as a product feature. Volatility
and regime context features already cover the defensible slice.

### 2.7 Meta-labeling and signal-quality filters (recommended core)

- **Problem:** given a defined strategy signal that the engine would
  enter, estimate P(trade favourable net of engine costs) and optionally
  filter or size. This matches the product semantics exactly: rules
  propose, the model estimates quality, risk still decides.
- **Fit:** strong, once labels are conditioned on signals (fix G3).
  Primary label: engine trade outcome (favourable if net PnL over the
  trade horizon, with the strategy's own stops/exits simulated, exceeds
  zero). Secondary label for comparability: fixed-horizon forward label
  (`labels.py` today) clearly named as unconditional.
- **Features:** registry outputs at signal bar close, regime, costs,
  participation context where volume exists, spread proxies where data
  supports them (pool data only; coin reference bars have no volume).
- **Costs/risks:** samples equal signal count, often far fewer than bars;
  overlapping trades need purged splits by signal time. Selection bias is
  the dominant risk; attempts counting and holdout discipline are
  mandatory (evaluation doc).
- **Evaluation:** calibration on holdout signals plus filtered vs
  unfiltered engine backtest (expectancy, drawdown, turnover, cost drag).
  A filter that improves win rate while destroying expectancy fails.
- **Must beat:** unfiltered strategy and logistic forward-direction model
  on the same signals.
- **Long and short:** meta-labels work symmetrically: short signals get
  short-conditioned labels from engine margin fills (pool data) and are
  refused for coin reference data where shorts are refused
  (`api/runs.py` spot-only enforcement for `coin:` runs). Long-only spot,
  synthetic-margin long/short on pools, and refused shorts on reference
  assets must stay visibly distinct in every report.

Background: meta-labeling as primary/secondary model separation is
standardised in López de Prado, *Advances in Financial Machine Learning*
(2018), including purged/embargoed cross-validation for overlapping
labels. Triple-barrier labels are an alternative when stops/targets define
the outcome; here engine fills already define it, which is more honest.

Verdict: **this is the recommended core learned component**, logistic
first, gradient-boosted challenger second.

### 2.8 Reinforcement learning

- **Problem:** sequential decisions (enter, hold, exit, size) optimised
  jointly.
- **Fit:** unjustified now. It requires a credible simulator (the engine
  is a candle-level approximation with stop-first ambiguity, no book, no
  funding), enormous interaction counts, and reward design that encodes
  exactly the costs and risk limits the deterministic core already
  enforces. Sample inefficiency makes evaluation on 10k to 500k bars
  unreliable, and policy behaviour is hard to audit against risk rules.
- **Evaluation that would be required:** off-policy evaluation plus
  walk-forward engine comparison vs meta-label policy, with identical
  costs. No such environment exists.
- **Must beat:** rule plus meta-label policy (2.7) out of sample.

Verdict: **defer indefinitely**; revisit only if a tick/book simulator and
a quantified sequential-decision gap appear. Do not spend budget here.

### 2.9 Deep learning (sequence models)

- **Problem:** learn temporal representations from raw candles.
- **Fit:** poor at this scale. Datasets are small (Section 5 of audit),
  tabular registry features already compress domain knowledge, CPU-only
  inference in the worker is required, and the only local GPU is a
  2 GB Maxwell Quadro M1000M (measured) with poor modern framework support.
  Hosted compute is unmeasured free-tier CPU (VERIFY).
- **Costs/risks:** highest overfitting and reproducibility burden; seeds,
  nondeterministic kernels and long training all fight the project's
  hash-exact reproducibility culture (`reproduce` asserts exact matches).
- **Must beat:** logistic meta-labels on holdout Brier and filtered engine
  expectancy, with deterministic-enough inference for paper replay parity.

Verdict: **defer**. Revisit only with an order-of-magnitude more validated
bars, measured GPU capacity, and a tabular-model plateau that deep models
must explain. DECISIONS (24 December) already record this deferral.

### 2.10 Evolutionary and Bayesian optimisation

- **Problem:** search strategy parameters and bounded rule combinations
  (responsibility C) without exhaustive grids.
- **Fit:** seeded random search is built (`optimise.py`, EMA pairs only).
  Bayesian optimisation (Gaussian-process or TPE surrogate) is the natural
  extension when each engine evaluation is expensive (multi-pool runs) and
  the space grows (periods, thresholds, stop multiples). Evolutionary
  search over rule **structures** is higher risk: combinatorial explosion
  plus selection bias, and every structure must still compile to
  `strategy/v1`.
- **Data/cost:** cost equals engine evaluations times candidates.
  Multi-pool 15m runs dominate. Cap candidates in config (current default
  24, hard cap 200 in `optimise.py:56`) and charge every trial to the
  attempts counter.
- **Evaluation:** validation-only selection with eligibility caps (trades,
  drawdown) already enforced (`optimise.py:136-154`); winner holdout
  reported once; parameter plateau and cost sensitivity (1x/2x) required
  before promotion. Report the full candidate table, not just the winner.
- **Adoption evidence:** winner beats baseline on validation by a margin
  robust to neighbouring parameters and 2x costs, then confirms on the
  untouched holdout against the champion (champion/challenger protocol).
- **Must beat:** fixed baseline parameters and random-restart search under
  the same trial budget (Bayesian must earn its complexity by finding, in
  fewer engine runs, candidates that random search misses; otherwise keep
  random).

Background on selection bias: Bailey and López de Prado, "The Probability
of Backtest Overfitting" (2014); Harvey, Liu and Zhu on backtest
overfitting and multiple testing in asset pricing (2016). The engine's
design contract already reserves PBO reporting for 8+ variants and 8+
folds (DECISIONS entry 51); implementing it in code is roadmap work, not
a reason to avoid counting attempts today.

Verdict: extend random search along validated templates first (periods,
thresholds, stop/target multiples, max hold); add Bayesian search only
behind the same contract when evaluation cost justifies a surrogate.

### 2.11 LLM-assisted research

- **Problem:** language tasks: drafting rules, summarising evaluation
  records, explaining what changed and what remains uncertain.
- **Fit:** the copilot already drafts `strategy/v1` in the browser with
  human review (audit 3.6). LLMs must never supply numbers, select
  parameters by prose, or promote models. Numerical optimisation belongs
  to deterministic search over the engine.
- **Costs:** per-call API spend with no local ledger equivalent today;
  keep it optional, browser-direct, cancellable, and off the training
  path. Explanation drafting from stored evaluation JSON is the only
  sanctioned Model Lab use, with every number verbatim from the record.
- **Evaluation:** explanations are checked against the stored document
  (numbers match, no claim beyond the record); drafts are validated by
  schema and engine, never trusted.
- **Must beat:** templated deterministic explanations (the fallback).
  If templates suffice, spend nothing.

Verdict: keep drafting only. Budget LLM spend separately (budget doc).

### 2.12 Hybrid architecture (recommended)

Deterministic core (rules, costs, risk) as system of record; registry
features as the only feature source; logistic meta-labels as the first
learned component with measured calibration; gradient boosting as a
challenger that must win head-to-head; rule regimes for segmentation;
bounded seeded search over validated documents for optimisation; triggers
that start challengers but never promote; registry promotion events as
the only champion changes; paper feedback gated on replay parity.
Deep learning, RL and price forecasting are explicitly out of the first
build, with revisit conditions stated above.

## 3. Decision table

| Approach | Verdict | First milestone needing it |
|---|---|---|
| Rule baselines (Stage A) | Keep, extend plateau reporting | ML-03 real-data runs |
| Logistic signal quality | Keep, fix conditioning (G3) and calibration | ML-03 fix slice |
| Gradient boosting | Challenger after multi-asset data | ML-03b expansion |
| Calibration layer | Required before user probabilities | ML-03 fix slice |
| Learned regimes | Defer; rule regimes now | Post ML-03 evidence |
| Price forecasting | Do not build as signal source | n/a |
| Meta-labels on signals | **Recommended core** | ML-03 fix slice |
| Reinforcement learning | Defer indefinitely | n/a |
| Deep learning | Defer with revisit conditions | n/a |
| Bayesian optimisation | Later, behind random-search contract | ML-04 expansion |
| LLM assistance | Drafting/explanation only | ML-06 explanations |
| Hybrid (above) | **Adopt** | Roadmap Phase 1 onward |

## 4. Alternatives considered and rejected for the first build

- **Single neural network end-to-end (raw candles to trades):** rejected
  on sample size, reproducibility (hash-exact replay), auditability of
  risk interaction, and compute. It would also duplicate the engine inside
  a model, creating two sources of truth for fills. Revisit conditions in
  2.9.
- **LLM as optimiser:** rejected. Prose search is unauditable, expensive
  per trial, and cannot guarantee holdout discipline. Deterministic search
  over validated documents dominates it on every axis that matters here.
- **Genetic rule-structure evolution as the main loop:** rejected for the
  first build. Structure search multiplies selection bias faster than
  evaluation budget can discipline it. Bounded parameter search over
  human-readable templates first; structure proposals (copilot or human)
  enter as named candidates with attempts counted.
- **External hosted training (managed ML platforms):** rejected until
  local CPU cost is measured on real datasets. The worker-plus-SQLite
  pattern already bounds jobs; hosted training adds credential, egress and
  reproducibility surface for no measured benefit. Revisit with numbers
  from the budget doc's scaling stages.

## 5. Open questions for the reviewer

1. Is meta-label conditioning on **engine trades** (stops and exits
   simulated) too strict, discarding the simpler fixed-horizon label's
   larger sample? The proposal keeps both, named distinctly; is that
   dilution or honesty?
2. Should calibration be fitted on validation (current proposal) or via
   dedicated purged calibration folds, given validation is also the
   selection segment in optimisation?
3. At what sample count does gradient boosting deserve its variance over
   logistic for this feature family? The proposal demands head-to-head
   economic proof but sets no n threshold; the reviewer may propose one.
4. Is deferring learned regimes until forward-behaviour labels exist too
   conservative, given rule regimes already segment reports usefully?

See [ML_EXTERNAL_REVIEW_BRIEF.md](ML_EXTERNAL_REVIEW_BRIEF.md) for the full
challenge list.

## Reconciliation addendum, 25 December 2026 (supersedes conflicting text above)

Full reasoning in [ML_RECONCILIATION.md](ML_RECONCILIATION.md) (D3, D6, D7,
D12, D13). In summary: the learned target is the independent per-signal
event (D3), not executed-engine-trades-only and not the forward-direction
label (kept only as a named research comparator). No class weights:
probabilities stay at natural prevalence (van den Goorbergh et al. 2022
showed resampling corrections badly miscalibrate logistic models without
improving discrimination; weighting was not directly tested there, so the
case rests on mechanism plus the calibration requirement). Calibration is
diagnosed by intercept/slope and, if needed, a sigmoid fitted on purged
out-of-fold training predictions, never on the selection segment; isotonic
only with ample out-of-fold samples. Gradient boosting stays gated
(2,000 uniqueness-weighted training events over 12 months and 10 assets,
500 validation events, paired log-loss win with block-bootstrap interval
above zero) and must disable random early stopping or pass a chronological
validation set to `fit`. Artifacts for linear models are versioned JSON
(coefficients, scaler, calibrator), not pickle. Smart Money Concepts
features are removed from the roadmap; learned regimes stay deferred;
triggers and drift automation are inert until forward evidence exists.
