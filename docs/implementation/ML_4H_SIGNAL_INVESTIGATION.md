# 4-hour signal investigation: ranking without economics

**Date:** 2026-12-25. **Sources:** Stage A `report.json` and hash-verified
artifacts (`.cache/modellab/max-training/`), recomputed locally from stored
bars on 2026-12-25. No provider calls, no retraining, no threshold was
selected on the test segment for this investigation. **Companions:**
[ML_NEGATIVE_RESULTS_REVIEW.md](ML_NEGATIVE_RESULTS_REVIEW.md),
[ML_03E_EXPANSION_DECISION.md](ML_03E_EXPANSION_DECISION.md).

## The puzzle

Hourly horizon-4 target (entry next open, exit 4 bars later, net of 70bps
round-trip cost), pooled over eight coins, 138,650 samples:

- Selected model (HGB by validation Brier): test AUC 0.633, calibrated
  Brier 0.1699 vs prevalence 0.1760.
- Validation-chosen threshold economics: negative on validation itself
  (raw scale: −0.12% mean per trade, 66 trades) and worse on test
  (−1.06% mean per trade, 153 trades, raw scale in the training report).

## Pre-specified diagnostics (all attempted comparisons reported)

Diagnostics used the saved calibrated artifact (hash-verified) on the same
joint-time validation/test partitions as training. Operating points below
are on the calibrated probability scale, chosen on validation by the same
grid rule as training; they are not the training report's raw-scale
operating point, and no threshold was chosen using test outcomes.

### 1. Score buckets: ranking rises, expectancy does not

Calibrated decile buckets, observed favourable rate / mean net return:

| Bucket | Validation obs. rate | Validation mean ret | Test obs. rate | Test mean ret |
|---|---:|---:|---:|---:|
| Lowest (b0) | 0.107 | −0.65% | 0.094 | −0.70% |
| Middle (b4–b5) | 0.180–0.218 | −0.74% to −0.71% | 0.198–0.242 | −0.82% to −0.76% |
| Highest (b9) | 0.285 | −0.70% | 0.365 | −0.62% |

The probability of clearing the 70bps hurdle rises monotonically with
score in both partitions (test: 9.4% → 36.5%), yet mean net return is
approximately −0.7% in *every* bucket — statistically indistinguishable
from minus the cost itself, i.e. gross expectancy ≈ 0 at all scores. The
model ranks hurdle-crossing probability; it does not rank expected
return. Higher scores mostly identify higher-variance outcomes whose
extra upside mass is offset inside the same 4-hour window.

### 2. Cost sensitivity (long, test, validation-chosen calibrated threshold 0.50, 47 trades)

| Round-trip cost | Mean return/trade | Hit rate |
|---:|---:|---:|
| 0 bps | +0.28% | 55.3% |
| 20 bps | +0.08% | 53.2% |
| 35 bps | −0.07% | 53.2% |
| 70 bps (label assumption) | −0.42% | 46.8% |
| 140 bps | −1.12% | 40.4% |

Break-even is about 28bps round trip at this operating point, on only 47
trades — an estimate whose uncertainty dwarfs the edge. At the modelled
70bps (engine reference-price default) and at any spread-inclusive
assumption, economics are negative.

### 3. Threshold stability (validation thirds, calibrated 0.50)

Validation thirds produced 12, 0 and 9 qualifying trades with means
+0.17%, none, +0.19%. The operating point is sparse and unstable: most
calibrated probabilities sit below 0.5 (top-decile mean prediction is
0.355 on test), so threshold economics rest on a handful of trades whose
sign flips between partitions (validation +0.18% on 21 trades at this
operating point; test −0.42% on 47).

### 4. Return distribution and concentration (test, calibrated 0.50, 47 trades)

Median −0.22%, p90 +3.28%, max +4.02%, min −5.69%. Gross wins +0.406,
gross losses −0.603 (sum of per-trade returns). The five largest wins are
44% of all gross wins: a few right-tail outcomes carry the positive
buckets, while the typical selected trade loses a little. Per-asset long
contributions at this operating point are negative for seven of eight
coins (ETH the exception at +1.05% mean on 5 trades — noise-sized), so
the loss is broad-based, not one bad asset.

### 5. Regime and asset ranking

Calibrated test AUC by rule regime: ranging 0.616 (Brier 0.1531 vs
prevalence 0.1570), trending-down 0.642 (0.1900 vs 0.1980), trending-up
0.615 (0.1894 vs 0.1926). Ranking survives in all regimes; mean forward
return is negative in all three (−0.62% to −0.77%). Per-asset pooled
AUCs were 0.56–0.66 with Brier better than prevalence on seven of eight
(training report). Concentration in one regime or asset does not explain
the economics gap.

### 6. Long, short, combined

Long at the validation-chosen calibrated threshold: test mean −0.42%
(47 trades). Short (p_short = 1 − p, synthetic reference-price semantics,
validation-chosen 0.60): test mean −0.72% over 5,431 trades — shorting
predicted-unfavourable bars loses steadily after costs. A combined
policy sums to roughly −39.5 in per-trade return units, dominated by the
short leg. The training report's raw-scale operating points agree in
sign (long −1.06%/trade, short −0.68%/trade). No direction is supported.

### 7. Horizon mismatch check

The same gap appears at 24h and 168h (no ranking edge at 24h; 168h long
economics mildly positive over 76 trades but calibrated Brier worse
than prevalence and short negative) and in the 15m pool track. A
different exit rule might harvest 4h ranking differently, but that is a
new hypothesis requiring its own pre-registered test — it is not
evidence obtainable from this report, and searching exits against this
test segment would spend it further.

## Hypothesis scorecard

| Hypothesis | Verdict | Evidence |
|---|---|---|
| Target (P(clear hurdle)) misaligned with profitability (expectancy) | **Supported** | Buckets: favourable rate 9%→37% while mean return flat ≈ −cost in all deciles, both partitions |
| Signal real but too weak for execution costs | **Supported** | Gross break-even ≈28bps round trip on 47 trades; negative at 35bps and above |
| Concentrated in regimes/assets | **Rejected for ranking; irrelevant for economics** | AUC >0.55 every asset, >0.61 every regime; losses broad-based |
| Horizon/exit mismatch | **Unresolved, secondary** | Other horizons also fail economics; no exit variant was tested (by design) |
| Multiple testing / temporal instability | **Partially supported** | Ranking stable validation→test; operating-point economics unstable (sparse trades, sign flips); correlated samples mean nominal n overstates confidence |
| Features contain no incremental information | **Rejected for ranking, supported for economics** | AUC 0.633 with monotone buckets vs zero gross expectancy at all scores |

## What the 4h signal does and does not establish

It establishes that causal price-pattern features rank the probability of
a favourable 4-hour outcome out of sample, consistently across assets
and regimes. It does not establish a tradable edge at any tested
operating point, direction, or plausible cost assumption at or above
35bps round trip, and the untouched status of this test segment is spent
for future selection (see review risk 4). The no-trade decision remains
the best supported decision on this evidence.

Diagnostics were computed by a local one-off script (not committed) from
`report.json`, the hash-verified calibrated artifact, and stored bars;
headline numbers above are reproduced in the Session Log entry of
2026-12-25. Recomputing them requires rebuilding pooled h4 samples from
the local cache with `modellab/pooled.py` functions and predicting with
the saved artifact after hash verification.
