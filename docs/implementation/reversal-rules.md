# Candle-only reversal morphology

Independent version: `candle-reversals/1.0.0`.

This slice implements `double_top`, `double_bottom`, `head_and_shoulders` and
`inverse_head_and_shoulders` from closed candles and already-confirmed production
pivots. It does not redetect pivots, read synthetic truth, use a seed, place orders
or change the production breakout detector or benchmark. No dependency is added.

These are morphological engineering definitions, not a prior-trend-qualified
strategy. The specification catalogue additionally describes preceding up/down
trends and different pattern-specific numeric profiles. Those contextual rules
are **not implemented here**. Each event explicitly reports
`prior_trend_required: false` and the independent version. No catalogue-wide
conformance, calibrated probability or predictive accuracy is claimed.

## Integration and boundary contract

```python
from strategy_lab.price_action.reversals import detect_reversals

events = detect_reversals(candles, timeframe_seconds, production_pivots, config)
```

`config` is the integrating detector's validated `FormationConfig`. Pass the
strict pivot tuple already returned by `detect_trendline_breakouts` with the same
`pivot_span`. This function returns `list[FormationEvent]`, not a second result
envelope. The integrating lane owns combining these with geometric events and
sorting by `(candle_index, deterministic stream order)`. It also owns any shared
display cap: the reversal detector's local active cap is separate from the
geometric detector's cap.

Type-only imports of `FormationConfig`, `FormationEvent`, `FormationBoundary` and
`FormationState` avoid a runtime dependency on `formations.py`, so that module
can import this detector without a circular runtime import. The detector reuses
production candle validation, not a second pivot calculation. Reached supplied
pivots are checked against candle prices, index, timestamp, confirmation span and
availability time. Duplicate or out-of-order reached pivots are refused. It
trusts the production provider's strict-pivot provenance; it is not an API that
accepts arbitrary user-authored Pivot dictionaries. Future supplied pivots are
ignored until their confirmation close is reached.

### Doubles: deliberately no fabricated neckline segment

An H–L–H double top has one intervening low. There are not two real low anchors
with which to draw a neckline. Waiting for a second low changes both definition
and confirmation time; duplicating the low creates a zero-length line.

Instead:

- `boundaries` contains a `resistance` segment between the two actual high
  pivots, or `support` between the actual lows for a double bottom.
- `evidence.neckline_mode` is `singlePivotLevel`.
- `evidence.neckline_pivots` contains the one actual opposing pivot, with all
  production metadata. `evidence.trigger_price` is its constant price.
- The trigger is the buffered close through that scalar level, **not through
  the boundary segment between extremes**.

A renderer that supports a single-pivot horizontal level may display it from
the actual opposing pivot to the reached candle, using this explicit evidence.
A renderer supporting only two-pivot boundaries should show the real extreme
segment and evidence, not invent a `neckline` boundary. Both segment anchors have
distinct timestamps and are unchanged production Pivot dictionaries.

### H&S: real two-pivot neckline

H–L–H–L–H has two actual intervening lows. `boundaries` contains one `neckline`
segment joining those lows; the inverse uses the two real intervening highs.
Projection uses elapsed bar index within a contiguous segment, equivalent to
relative epoch time because the timeframe is fixed. Neither anchor ever moves.
`trigger_price` reports this frozen line's value at the event candle. The line's
anchor prices stay fixed while its projection changes over time.

All four kinds store full `defining_pivots`, `structural_extremes` and
`neckline_pivots` in evidence, including price, index, timestamp, confirmed index
and known-at timestamp. They also report direction, ATR scale, configuration,
residual, reaction depth, temporal balance, extreme invalidation level, buffer
and event close.

## Bounded geometry

Only the trailing three or five available pivots are inspected. There is no
combinatorial subset search, favourable skipping, ZigZag replacement or moving
anchor policy. Every adjacent pivot must alternate kind. A candle that is both
a strict high and strict low clears sequence history because its opposing
reactions cannot be ordered. It does not erase an already-confirmed event.

The history is capped at `min(2 * history_pivots_per_side, 48)` pivots and filtered
by `max_age_bars`. At most one active candidate exists per kind, with the local
total capped by `max_active_candidates` (thus no more than four). A new pattern
of an occupied kind is skipped rather than silently replacing a confirmed one.

Wilder ATR uses only reached bars in the current contiguous segment. Its seed
is the mean of the first `atr_period` true ranges. The first segment bar uses
high minus low; subsequent true ranges include distance from previous close.
No candidate confirms before ATR is seeded. Its ATR is frozen at confirmation
for all later thresholds, so later volatility cannot loosen an old invalidation
level or rewrite its evidence.

Common requirements:

- Duration from first to last defining pivot >= `min_duration_bars`.
- Age from first defining pivot < `max_age_bars` at confirmation.
- Adjacent pivot gaps >= `max(min_touch_separation_bars, pivot_span + 1)`.
- Minimum adjacent price excursion >=
  `max(min_reaction_atr, min_width_atr) * ATR`.
- Every structural high is above every intervening low, mirrored for bottoms.
- First and last extrema differ by no more than
  `min(touch_tolerance_atr, fit_tolerance_atr) * ATR`.
- Temporal balance is shorter leg duration / longer leg duration and must be
  >= `min_overlap_fraction`. Doubles compare the two legs about the opposing
  pivot. H&S compare the left-shoulder-to-head duration with head-to-right-
  shoulder duration. This reuses the configured ratio as an explicit timing
  bound; it is not a claim that three-pivot structures have overlapping lines.

H&S additionally requires the middle high to exceed **both** shoulders by at
least `min_reaction_atr * ATR`, mirrored for inverse H&S. Similar peaks without a
meaningfully distinct head remain unclassified as H&S. Sloped necklines are
allowed; no pixel-angle or final-chart regression is used.

Historical candles from the first extreme through the confirmation candle must
not exceed the outer structural extreme by more than
`containment_tolerance_atr * ATR`. From the first neckline pivot onwards, wicks
must not exceed the frozen neckline by more than that containment allowance, and
no close may already be beyond its breakout buffer. Non-positive neckline
projections reject a candidate. These checks prevent late structural evidence
from being used to label an earlier completed crossing retrospectively.

`confirmation_touches`, channel slope tolerances and contraction parameters
are not additional reversal rules. Three/five defining pivots are the structural
contract; requiring a third double-top extreme would make it a triple top.
The complete configuration is still included in identity and evidence, so a
configuration change is explicit even when that field is inert for reversals.

## Lifecycle

Incomplete H–L and H–L–H–L sequences have no uniquely justified reversal class.
They are ordinary swings or a possible developing head. This detector therefore
publishes no `forming` snapshots. It starts at `confirmed` only when **all**
defining pivots are available and all geometry checks pass at that close.

The final pivot's availability close becomes `confirmed_at_ts`. It never moves.
Identity hashes reversal version, timeframe, complete configuration, kind and
full defining pivots. Snapshots have unique `pattern_id:state` IDs and are
independent JSON dictionaries. Terminal events do not overwrite confirmation.

Every later close evaluates in this order:

1. Data gap: emit `expired`, reason `dataGap`, clear history and reset ATR.
   No evidence joins across a missing interval.
2. Age >= maximum: emit `expired`, reason `maximumAge`.
3. Non-positive projected neckline: `invalidated`, `nonPositiveNeckline`.
4. Close beyond the outer structural extreme by more than the frozen buffer:
   `invalidated`, `closeExceededStructureExtreme`.
5. Close beyond the neckline by more than the frozen buffer, with the previous
   close on its non-triggered side: `breakout`, `closeCrossedNeckline`.
   A wick alone does not trigger. Buffer equality is not a crossing.

The bearish direction is below a top's neckline; bullish is above a bottom's.
Invalidation is a close beyond the highest defining high or lowest defining low
in the opposite direction. A post-confirmation wick beyond an extreme does not
by itself invalidate: this is explicitly a close-based lifecycle. No same-close
confirmation and breakout is permitted. End of input does not expire an active
candidate, preserving exact prefix equality when more candles arrive.

## Deterministic quality, not probability

`fit = max(0, 1 - shoulder_residual_atr / fit_tolerance_atr)`;
`depth = min(1, minimum_reaction_atr / (2 * min_reaction_atr))`.
The score is `100 * (0.5 * fit + 0.3 * depth + 0.2 * temporal_balance)`, rounded
to two decimals. Quality is high at >=85, medium at >=65, otherwise low.
The score is a declared engineering summary, not a calibrated likelihood, ML
confidence or independent benchmark result.

## Scope and verification boundaries

This slice does not implement complex shoulders, triples, rounding reversals,
prior-trend classification, volume validation, post-breakout failure/reclaim,
automatic strategy registration or benchmark scoring. Distinct overlapping
patterns are not independent statistical observations. It is a batch detector,
not a persistence or streaming API.

Per-bar lifecycle work is bounded by four active candidates. At most two trailing
sequences are checked per new pivot and each containment scan is bounded by the
configured age ceiling of 500. Runtime is O(n) for bounded configuration; returned
events and the supplied pivot index are O(n). No real-market accuracy or profit
study has run. Tests use hand-built synthetic candles and the actual production
strict pivot detector, not planned generator labels or mocked detection logic.

## Executed verification

Using the repository `.venv` Python, without network, installs or git writes:

- `pytest backend/tests/test_reversal_formations.py backend/tests/test_price_action.py
  backend/tests/test_synthetic_evaluation.py -q --durations=5`: **125 passed**,
  comprising 50 new reversal tests, 52 production-detector tests and 23 benchmark
  tests. The existing Starlette/httpx test-client deprecation warning remains.
- Ruff check, Ruff format check and strict mypy on the two new Python files:
  passed. No detector or benchmark file was edited.
- The 40,000-bar pivot-dense test took 4.48 seconds in the final combined run on
  this machine under shared workload. It includes production pivot extraction
  performed by the test and reversal detection. It is not a guaranteed latency
  bound or a claim about real-market accuracy.
- Prefix equality was checked at every prefix for all four kinds, including
  breakout tails, with future full-dataset pivots supplied deliberately. Extra
  every-prefix tests cover gap expiry and structural invalidation. Additional
  tests cover negative geometry, timing balance, buffer equality, exact age,
  frozen timestamps/anchors, snapshot isolation, scalar and sloped necklines,
  strict-pivot provenance, JSON safety, seed independence and price rescaling.

The full repository gate, merging this stream into `formations`, API/frontend
contracts, neckline rendering and browser verification are integration work and
are not claimed by this backend-only slice.
