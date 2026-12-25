# ML-03e expansion decision

**Date:** 2026-12-25. **Decision: C — defer expansion until the research
hypothesis is revised. The current probability-of-hurdle-crossing model
family is stopped as a promotable trading model (option D applied to the
family as-is); no 41-asset run is approved.**

Companions: [ML_NEGATIVE_RESULTS_REVIEW.md](ML_NEGATIVE_RESULTS_REVIEW.md),
[ML_4H_SIGNAL_INVESTIGATION.md](ML_4H_SIGNAL_INVESTIGATION.md),
[MODEL_UNIVERSE_50_REPORT.md](MODEL_UNIVERSE_50_REPORT.md).

## Why not the other options

- **A (approve limited expansion to 41 assets): rejected.** The Stage A
  deficit is not sample breadth: ranking already generalises across all
  eight subset assets and all regimes, and expectancy is flat at every
  score on the subset. Adding 33 more assets observed over the same
  market period tests the same hypothesis with more correlated rows; it
  cannot repair a target that ranks hurdle-crossing probability instead
  of expected net return.
- **B (small diagnostic experiment now): not recommended as the next
  step.** A frozen-artifact evaluation on a future window (e.g.
  Jan–Mar 2027 hourly, about 24 calls) could confirm temporal stability
  of the ranking, but ranking was never the binding constraint —
  economics at every operating point were. Spending even a small budget
  to re-confirm a non-tradable ranking does not inform the expansion
  decision. B becomes available latert only as the validation stage of a
  revised hypothesis (below), on data none of the current experiments
  have touched.
- **D (stop the model family outright with no path back): partially
  adopted.** The current family — classifier for P(net 4h/24h/168h return
  > 0 after flat costs) — is stopped: no retraining, threshold search or
  promotion from it. The infrastructure (dataset snapshots, pooled
  features, joint-time splits, registry, executor) is retained because it
  is target-agnostic and already regression-tested.

## The revision required before any further spend (option C conditions)

1. **New target, pre-registered before touching outcomes.** Candidates,
   in order of preference: (i) meta-labels on defined strategy signals
   (the filter use-case: features at signal bars, label = engine-realised
   net PnL of that signal under its own stops/costs), or (ii) direct
   regression/ranking on forward net returns with an expectancy-weighted
   objective. The flat-cost probability target must not be reused.
2. **New untouched evaluation window.** This dataset version's test
   segment is spent for selection (review risk 4). The revised
   experiment must evaluate on data after 2026-12-24 (future bars) or a
   nested walk-forward in which selection never sees the outer fold.
3. **Costs inside the label from the engine cost model**, with 1x/2x
   sensitivity reported alongside every headline number, replacing the
   flat 70bps approximation.
4. **Uncertainty accounting for correlated samples:** block-by-time or
   per-asset-cluster intervals on headline deltas, and a minimum-trades
   floor for any economic operating point sized before looking at
   outcomes (the Stage A h4 operating points rested on 21–153 trades).
5. **Promotion criteria unchanged:** validation selection only, holdout
   reported once, per-asset and per-regime breakdowns, drawdown and
   expectancy alongside ranking metrics, explicit promotion event. No
   criterion is relaxed by this review.

## If a revised experiment is later approved (exact shape)

- **Hypothesis:** meta-label filtering (or return regression) on the
  eight Stage A subset assets improves engine net expectancy after costs
  out of sample, where hurdle-probability classification did not.
- **Data:** existing stored two-year hourly bars (no new calls) for
  development; future hourly bars from 2027-01-01 for the untouched
  evaluation window (8 assets × ~3 monthly chunks ≈ 24 calls per month
  of window, inside the existing client budget guard).
- **Baselines:** the same filters applied to buy-and-hold, EMA trend and
  RSI mean-reversion signals above, plus no-trade, all through the shared
  engine at 1x and 2x costs.
- **Stop conditions:** stop if validation expectancy after costs is not
  positive with block-bootstrap interval excluding zero, if the untouched
  window's beat-prevalence/economics check fails, or if ledger spend
  exceeds the approved monthly-chunk budget. Any stop preserves all
  candidates and reports; nothing is promoted on a stopped run.
- **Artifacts:** versioned dataset snapshot, feature document, split
  document, attempts count, per-asset/per-regime tables, hash-named model
  files and a report JSON in the cache directory, with headline metrics
  recorded in the Session Log and DECISIONS.

## Budget statement

No quota figure is asserted. Local ledger paid attempts stand at 633
(local count only, against guard soft 200,000 / hard 350,000). The next
experiment's paid component is only the future-window monthly chunks
above, estimated from the verified 31-day hourly cap, and would be
re-estimated in a dry run before approval.

## Ledger consequences

ML-03e stays BACKLOG with this decision attached. ML-03 (Stage A scope)
is VERIFIED as an honestly-reported negative result. The eight registered
candidates and all artifacts remain untouched.
