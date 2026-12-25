# ML negative results review: validity audit

**Date:** 2026-12-25. **Scope:** Stage A pooled training run
(`.cache/modellab/max-training/report.json`, artifacts hash-verified
2026-12-25) and the per-asset executor candidates registered from it.
**Companions:** [ML_4H_SIGNAL_INVESTIGATION.md](ML_4H_SIGNAL_INVESTIGATION.md),
[ML_03E_EXPANSION_DECISION.md](ML_03E_EXPANSION_DECISION.md). Nothing was
promoted, overwritten or retrained for this review; diagnostics ran
locally on stored bars and hash-verified artifacts only.

## Baseline facts (re-verified 2026-12-25)

- Git: branch `feat/m1-canonical-dataset-basic-claim`, HEAD `e80905e`
  (Stage A) plus a later docs commit `7e87096`; the working tree carries
  unrelated concurrent-session modifications which this review did not
  touch. Stage A code: `backend/src/strategy_lab/modellab/{fetch,pooled,
  executor,models,features,labels,splits,regime,baselines,store}.py`.
- Data: eight subset coins with complete two-year hourly coverage
  (17,532 bars each, 2024-12-24 to 2026-12-24); one qualifying pool at
  15m (22,865 bars total, not two years). Fetch spent 190 paid attempts
  (local ledger 443 to 633; a local count, not a provider balance).
- Registry: 8 executor models, all `candidate`; 0 champions; 8 `registered`
  events and no other transitions. Pooled horizon artifacts exist only as
  hash-named files (h4 HGB calibrator 1,128,875 bytes; logistic artifacts
  2,381 bytes each) and hash-verify against `report.json`.
- The regime breakdown in the current `report.json` is the corrected
  post-hoc version (regimes present, §2.1 below), not the original
  all-unknown output.

## Validity findings

Classification: **confirmed defect** (evidence in code/output),
**potential risk** (plausible, unquantified), **limitation** (known,
bounded, disclosed), **verified behaviour** (checked correct).

### Confirmed defects (fixed; original results preserved)

1. **Regime feature specs lacked required periods.** `regime.py` built
   ADX/realised-vol/EMA-slope features without the mandatory `period`
   parameters, so `classify_series` raised and the regime map was empty:
   the first report's regime breakdown was all `unknown`. Fixed (periods
   14/20/20), pinned by `test_classify_series_produces_real_labels_from_bars`,
   breakdown recomputed post-hoc from hash-verified artifacts. Impact:
   only regime-conditional reporting was wrong; pooled predictive and
   economic metrics never used regime labels. Corrected 24h results:
   ranging AUC 0.476, trending-down 0.420, trending-up 0.500 — worse than
   prevalence in every regime.
2. **sklearn calibration API incompatibility** (`cv="prefit"` removed in
   1.10) crashed the first training attempt before any registration.
   Fixed with `FrozenEstimator` and a raised version floor (1.6). Impact:
   none on recorded results; the rerun is the only artifact set and all
   hashes verify.
3. **Threshold selection could select a losing operating point.**
   `_choose_threshold` maximises validation mean return subject to a
   trade-count floor, falling back to the least-bad grid point. For h4 it
   selected 0.55 (raw scale) whose *validation* economics were already
   negative (mean −0.12% per trade, 66 trades). Impact: "validation-selected
   threshold" must never be read as validation-proven profitable. The
   recorded numbers themselves are correct; the selection rule is weak.

### Potential risks

4. **The test segment is no longer untouched for future selection.**
   `train_candidates` computes test metrics for every candidate, and test
   results were reviewed across horizons and families. Selection within
   the run used validation only (verified in code), but any *next*
   hypothesis tested on this same segment would be test-informed. A new
   untouched window (future data) or a nested walk-forward protocol is
   required before further selection claims.
5. **Effective sample size is far below nominal.** Pooled rows share
   timestamps across eight correlated assets, and 4h-horizon labels from
   consecutive hourly bars overlap. No cluster- or block-robust
   uncertainty intervals were computed, so small Brier/AUC deltas
   (h24: 0.0010; h4 calibrated: 0.0061) must not be read as established
   effects. The h4 ranking gain is corroborated by monotone deciles in
   two partitions and AUC above 0.55 on every asset, which is stronger
   evidence than the delta alone; economics remain negative regardless.
6. **Per-asset executor splits purge by sample index, not bar time**
   (known ML-01 limitation after warm-up alignment). Impact here is
   negligible for continuous hourly coin bars; it would matter for gappy
   pool series.

### Limitations (disclosed, bounded)

7. **Label cost is a flat 70bps round trip**, matching the engine
   reference-price default (30bps fee + 5bps base slippage per side) but
   excluding the per-trade network fee and any spread beyond base
   slippage. Cost sensitivity in the investigation shows the h4 long
   operating point breaks even only below about 28bps round trip, so this
   limitation does not rescue the economics at realistic retail costs,
   and at institutional-like 20bps the edge is within noise (47 trades).
8. **Economic proxy is not an engine backtest.** Fixed-horizon,
   non-overlapping, equal-notional signal returns summed per asset: no
   compounding, sizing, drawdown path or stop logic. It answers "does
   the score rank profitable outcomes" only in expectancy-per-trade
   terms, and is labelled as such wherever used.
9. **Short-side results are synthetic.** Short economics invert the long
   forward return less twice the cost on reference prices. Coin shorts
   are refused by the engine and no borrowable venue is implied.
10. **Multiple testing is counted but not corrected.** Attempts are
    recorded (6 candidates primary horizons, 2 elsewhere, walk-forward
    fits, 8 executor refits), with no PBO/deflated-performance adjustment
    implemented. Headline deltas are small enough that this matters.
11. **Regime thresholds are fixed heuristic config** (ADX 25, realised
    vol 0.04), versioned but uncalibrated. Regime labels are causal
    (registry outputs at bar close); regime *boundaries* are judgement,
    and per-regime samples at h24 (5.7k–14.8k) are nonetheless ample.

### Verified behaviour (checked correct)

12. **Causality:** features are registry batch outputs at bar close
    (probe-tested registry), derived ratios use same-bar values only; a
    future-bar mutation test confirms earlier rows unchanged. Labels use
    next-open to horizon-close. No future bar enters any feature.
13. **Split discipline (pooled):** joint-time boundaries with label purge
    (label end must precede the next boundary) plus 48h embargo, applied
    identically across assets; walk-forward folds expand chronologically
    with the same purge/embargo. Train/validation/test are strictly
    chronological with disjoint timestamp ranges.
14. **Fitting discipline:** scaler and model fit on train only;
    calibrator fit on validation only via a frozen train-fitted estimator;
    threshold chosen on validation only. The test segment influenced none
    of fitting within a run (see risk 4 for across-run human reuse).
15. **Prevalence baselines** are computed from each segment's own targets
    and Brier comparisons use identical sample sets per segment.
16. **Baselines** run through the shared engine (`run_backtest`) with the
    same reference-price costs and shipped risk profile, so baseline
    losses are engine-true, not proxy estimates.
17. **Registry integrity:** digest dedupe, state-guarded transitions and
    appended events behaved as designed; no candidate was overwritten or
    promoted during or after training.

## Bottom line

The negative conclusions are trustworthy: the defects found either were
fixed with regression tests and recomputation (regime specs, calibration
API) or make the recorded results *conservative* readings of an already
negative outcome (threshold rule, spent test segment, correlated
samples). No defect was found that could plausibly convert the Stage A
result into a positive edge; the investigation document shows the
strongest surviving signal (h4 ranking) fails on economics, not on
measurement.
