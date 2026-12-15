# Runnable price action hypothesis

## Acceptance list

- [ ] In progress: fixed-v1 detector through explicit timeframe-aware registry.
- [ ] Known-answer signal, next-open costed backtest and prefix-integrity tests.
- [ ] Recorded indicator replay and paper batch-refold equality.
- [ ] Isolated cache-only real-history run with reproduction and split/cost reports.
- [ ] New strategy layout, import/save/run and browser verification.
- [ ] Independent review and integrated release gates before committing runtime.

## One executable setup, not154

`pa_resistance_breakout_v1` is the first executable price-action operand. Its
version pins strict span2 swing highs, flat/descending resistance from the latest
two confirmed highs, maximum age100 candles, and a0.1% buffered upward close cross
strictly after structural confirmation. Gaps retire the active structure and
reset pivot warm-up. It emits1 only at the breakout close and0 otherwise after
warm-up. This is not an ascending-triangle detector or an ML prediction.

The first slice accepts native execution candles only. Coarser pattern operands
are refused because incomplete resampled buckets need their own conformance
tests. Existing indicators retain their arithmetic, JSON and canonical hashes.
No new parameter fields are added to old strategy documents.

The hypothesis document lives at
`../knowledge-base/price-action/resistance-breakout-strategy.json`. It combines
the breakout with an RSI>70 exit,3% stop,2R target,96-candle maximum hold and0.25%
risk sizing. These are declared research assumptions, not tuned recommendations.
Costs and portfolio limits remain run assumptions. No real order path exists.

Replay currently records the numeric signal and rule evidence. Full pattern
lifecycle/anchor geometry overlays are a separate gate. Manual chart drawings
are not strategy inputs or replay evidence. The paper worker refolds full stored
history; batch-only is not a claim of incremental state.

## Data and claims

Use source-verified cached candles. Public test/run routes must not fetch history
to satisfy a request. Tests use labelled synthetic OHLCV. Real evaluations run
against an isolated local copy, preserve coverage gaps, and save the exact
strategy, risk/cost assumptions, source fingerprint, result hash and reproduction
outcome. A negative or zero-trade result is a valid outcome. One history, one
hypothesis and low trade counts cannot establish profitability or train a
credible classifier. No thresholds are changed in response to the result.
