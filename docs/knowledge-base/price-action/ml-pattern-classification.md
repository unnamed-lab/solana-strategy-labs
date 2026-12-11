# ML classification, labels and uncertainty

## Current capability and separation of targets

No validated model artefact, training dataset or calibration evidence was found
during the repository audit. The knowledge base is not a trained model. Runtime
states must say unavailable/unsupported/disabled/loading/running/failed distinctly.
An ML-required condition cannot pass because the model failed. Deterministic-only
research remains possible, but must never be labelled an ML fallback success.

| Output | Meaning | Not equivalent to |
| --- | --- | --- |
| Geometric fit | Residual/convergence/touch measurements under a named formula | A probability |
| Classification score | Model support for a pattern class | Profitability or confirmation |
| Calibrated class probability | Empirical class frequency under specified validation | Trade-win probability |
| Quality score | Explicit weighted formula with units and missing-data handling | Universal quality |
| Confirmation | Recorded event predicate passed | Model belief |
| Strategy eligibility | Explicit logic, data and account constraints passed | Fill or profitable outcome |
| Trade outcome | Execution-aware realised return under stated costs | Detector correctness |

The proposed **70%** default is a user-facing classification threshold only when
a compatible model supports that score scale and its semantics are disclosed.
Raw margins must say model score, not percent confidence. No synthetic confidence
is attached to a deterministic pattern. An outcome model needs a separate target,
for example a 1 ATR move before a 1 ATR adverse move within 20 bars, with explicit
ambiguity/censoring rules. It does not inherit labels from class identity.

## Causal feature contract

Every feature row includes market/timeframe, candidate and definition versions,
decision close, maximum source availability, feature schema hash and missingness.
Use normalised slopes, residuals, touch count, then-known width/convergence,
duration, ATR-normalised height, B/R/U/R/D/R, trailing returns and optional volume.
Store units and computation windows. Fit scalers/selection only on training data.

Prohibited inference inputs: future returns, eventual breakout direction, final
pattern anchors, realised trade PnL, post-trigger favourable excursion, corrected
labels and future-derived regime labels. Later outcomes may be labels, never
historical features. Visual models must receive cursor-bounded charts with no
future annotations, positions or rendering differences that reveal class labels.

## Label records

Store immutable candle-window fingerprint, source/quote, definition ID/version,
candidate geometry, available_at, label, reviewer/method, review quality,
disagreement, split/group IDs and annotation version. Detector-generated labels
are weak supervision, not unquestionable ground truth. Keep negative near-misses,
invalidated/expired patterns and ambiguous/unclassified windows, not winners only.
Synthetic examples test semantics; do not represent their held-out scores as
real-market validation. Observe provider terms for any retained real dataset.

## Chronological validation and calibration

Use chronological train, validation, calibration and untouched test periods.
Group overlapping formations/windows and related pools of the same token; purge
training rows whose feature or outcome windows overlap validation/test and use an
embargo derived from the longest declared label horizon. Then evaluate walk-forward
folds. Do not tune thresholds or fit calibration on the final holdout.

[scikit-learn time-series validation](https://scikit-learn.org/stable/modules/cross_validation.html#cross-validation-of-time-series-data)
explains why ordinary shuffled folds are unsafe for dependent observations. Its
fixed-interval splitter is not itself a solution to irregular pool bars, duplicate
economic exposures or overlapping outcome windows; define folds in UTC and retain
gaps. Group-aware and time-aware constraints must both hold.

Report per-class precision, recall, F1, confusion matrix, class supports,
false-positive/negative denominators, precision-recall curves and abstention/coverage.
Report by venue, market, timeframe and causal regime. Include uncertainty and low
sample-size warnings, not overall accuracy alone. Account for multiple experiments.

For probabilities, fit a separate sigmoid/isotonic calibrator on disjoint past
data and check reliability plots, bin sample counts, log loss and Brier components.
[The calibration guide](https://scikit-learn.org/stable/modules/calibration.html)
notes that Brier loss mixes reliability, discrimination and outcome uncertainty.
A lower Brier score alone is not proof of improved calibration. No calibration
method is selected or claimed trained by these documents.

## Registry and operational acceptance

A future manifest pins artefact SHA-256, model ID/version/type, class IDs,
feature schema, training/validation/test dates and fingerprints, metrics,
calibration, runtime/size requirements, creation time and lifecycle status.
Reject unknown features, absent classes or mismatched schema. Pin once per run;
updates create a new experiment. Paper events retain the exact same versions.

Start with interpretable tabular baselines and compare against deterministic
accept/reject rules on the same examples. Select a heavier model only if bounded
evaluation justifies it. No browser GPU/runtime or external data transfer is
implied. External inference requires explicit destination disclosure and consent;
credentials, drawings and private strategies must not enter logs or unauthorised
requests. Safe model persistence also excludes arbitrary untrusted pickle loading.
