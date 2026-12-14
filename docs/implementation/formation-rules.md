# Candle-only formation recognition

Independent detector version: `candle-formations/1.0.0`.

This is engineering geometry for research inspection, not a trained classifier,
trade signal, probability or claim of profitable patterns. It does not change
`resistance-trendline/1.0.0`, `resistance-benchmark/1.0.1`, the strategy registry,
synthetic construction labels or benchmark matching.

## Integration

```python
from strategy_lab.price_action.formations import detect_formations

formations = detect_formations(candles, timeframe_seconds)
```

Attach that JSON-safe dictionary as an optional top-level `formations` member.
It has `version`, effective `config` and chronological append-only `events`.
It is separate from the original detector payload and is not benchmark-scored.
The optional third argument accepts a `FormationConfig` or configuration mapping.
Unknown fields, synthetic truth, seed parameters, non-finite tolerances and
inconsistent limits are refused. No dependency, network or persistence is added.
The caller must supply closed bars. There is no wall clock to establish that.

Replay filters snapshots by `candle_index <= cursor`, or by `known_at_ts` against
the reached close. Use the last reached event per `pattern_id`, not its final
event from the entire dataset. `forming` is provisional; `confirmed` is structural
corroboration; neither means that a breakout has occurred. Render only reached
anchors and project them no further than the reached close. A boundary contains
`role` and full `first`/`second` production Pivot dictionaries, including index,
timestamp, price, confirmed index and availability timestamp.

## Evidence and candidate policy

The production `detect_trendline_breakouts` runs once to obtain its strict pivots.
An extremum at index i becomes available only after the configured right span.
An outside candle that is simultaneously a high and low pivot is excluded from
formation evidence: it cannot establish two temporally independent reactions.

Wilder ATR is seeded with a simple mean of true ranges on the first `atr_period`
bars of each contiguous segment. The segment's first true range is high minus low.
There is no zero padding. A time gap resets ATR, pivot history and candidate
identity history, and expires each active candidate before any crossing test.

At a new pivot confirmation, inspect trailing suffixes of each pivot side, never
arbitrary pivot combinations. Each side tries at most five suffix lengths, from
two through six touches. Every consecutive same-side touch must be separated by
at least `max(min_touch_separation_bars, pivot_span + 1)` bars and an opposite
strict pivot whose distance from that boundary is at least `min_reaction_atr`.
This excludes arbitrary consecutive zigzag labelling and repeated nearby peaks.

Each suffix line passes through its first and last pivot. All intermediate
same-side pivots must be within both fit and touch tolerances. Every candle from
its first anchor through the evaluation close must stay inside that boundary,
allowing only `containment_tolerance_atr`. The complete paired range is checked
again from the earliest anchor of either side. Candidates already beyond the
buffered close threshold are refused, not activated retrospectively.

Rank eligible suffixes by touch count descending, residual ascending and earliest
first anchor. Keep at most three per side. Compare at most nine pairs and six
horizontal lines per pivot confirmation. Keep one active candidate per kind and
at most nine active candidates overall. New evidence cannot refit an active
candidate. Consumed anchor identities are retained until their earliest anchor
passes maximum age so the same shape cannot be resurrected every bar.

The default pivot history is 12 per side, capped at 24. Maximum formation age is
160 bars, configurable up to 500. Bounded scans are independent of total dataset
length. The shared pivot result and returned event history remain O(n), as an
append-only history must. This is a batch scan, not an incremental service state.

## Numeric definitions

All prices and slopes below use the ATR frozen at `forming`. Slope units are ATR
per bar, never chart angles. These defaults are engineering hypotheses, not
literature-derived constants. The effective configuration accompanies every event.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `pivot_span` | 2 | Production strict pivot confirmation span |
| `atr_period` | 14 | Wilder ATR seed and smoothing period |
| `min_duration_bars` | 8 | Minimum span of a paired structure or horizontal line |
| `max_age_bars` | 160 | Expire at this age from earliest anchor |
| `min_touch_separation_bars` | 3 | Minimum independent same-side spacing |
| `confirmation_touches` | 3 | Minimum corroborating touches on every required side |
| `touch_tolerance_atr` | 0.2 | Maximum distance of a corroborating pivot |
| `fit_tolerance_atr` | 0.25 | Maximum intermediate pivot residual |
| `containment_tolerance_atr` | 0.25 | Allowed wick penetration of boundary |
| `breakout_buffer_atr` | 0.15 | Buffered directional close crossing |
| `min_reaction_atr` | 0.5 | Opposite-pivot excursion between same-side touches |
| `min_width_atr` | 0.75 | Minimum paired width at start and current close |
| `flat_slope_atr_per_bar` | 0.01 | Absolute horizontal slope ceiling |
| `directional_slope_atr_per_bar` | 0.02 | Strict directional slope floor |
| `parallel_slope_atr_per_bar` | 0.01 | Maximum channel slope difference |
| `min_overlap_fraction` | 0.5 | Shared anchor interval / shorter anchor interval |
| `min_contraction_fraction` | 0.1 | Minimum converging width reduction |
| `max_contraction_fraction` | 0.8 | Maximum converging width reduction |
| `channel_width_change_fraction` | 0.15 | Absolute permitted channel width change |

Let u and l be upper and lower slopes, W0 be width at the earliest anchor and
Wt be projected width at the evaluation close. Contraction is `(W0 - Wt) / W0`.
Width must be positive and at least the configured ATR minimum at both ends.
Since lines are linear, those endpoint checks establish positive width throughout.
The overlapping anchor intervals must meet the overlap fraction and the earlier
second anchor must be at least minimum duration beyond the earliest first anchor.

Supported kinds:

- `symmetrical_triangle`: u strictly negative, l strictly positive; convergence.
- `ascending_triangle`: u horizontal, l strictly positive; convergence.
- `descending_triangle`: u strictly negative, l horizontal; convergence.
- `rising_wedge`: both slopes strictly positive, l exceeds u by more than parallel
  tolerance; convergence.
- `falling_wedge`: both slopes strictly negative, u is below l by more than
  parallel tolerance; convergence.
- `ascending_channel` / `descending_channel`: both slopes strictly directional,
  slope difference within parallel tolerance, bounded absolute width change.
- `horizontal_resistance` / `horizontal_support`: single boundary with horizontal
  slope and independent opposite-side reactions. These are tested levels, not a
  claim that the two independent levels form a rectangle.
- `support_trendline` / `resistance_trendline`: a directional single boundary
  with the same duration, fit, containment and independent reaction rules. Three
  touches are required for default confirmation. These are not arbitrary chains
  joining each successive swing. They use the separate `trendlines` display family.

Strictly directional means exceeding the directional slope floor in magnitude.
There is deliberately an unclassified band between horizontal and directional.

## Lifecycle and snapshots

1. Eligible geometry emits `forming` once. Its identity hashes detector version,
   timeframe, effective configuration, kind and full frozen anchors.
2. Later independent on-line touches accumulate without moving either anchor.
   Once every required side reaches `confirmation_touches`, and paired geometry
   still meets its classification, emit `confirmed` at that later close. Even a
   newly discovered line with three historical touches waits for a later pivot
   confirmation. The `confirmed_at_ts` then never changes.
3. Starting strictly after confirmation, a buffered close crossing either boundary
   emits `breakout`. The previous close must be inside that same projected buffer.
   A contrary-direction breakout remains an observed event, not a hidden failure.
4. A close break before confirmation emits `invalidated` with
   `unconfirmedBoundaryBreak`. A wick beyond the containment allowance without a
   qualifying confirmed close crossing emits `candleOutsideBoundary` invalidation.
   A non-positive projection invalidates.
5. Maximum age, exhausted minimum width or a data gap emits `expired`. Gap expiry
   takes priority; maximum age and exhausted width take priority over a breakout.
   Terminal candidates retire. End of input is not expiry: future bars might
   arrive, and adding a tail must not mutate prefix events.

Each event includes id, pattern_id, kind, family, state, candle_index, candle_ts,
known_at_ts, nullable confirmed_at_ts, reason, quality, score, evidence and
boundaries. Separate JSON dictionaries snapshot each event. No later transition
rewrites a previous snapshot or shares mutable boundary/evidence objects with it.
`candle_ts` is candle open time; `known_at_ts` is its close time.
Families are `triangles`, `wedges`, `channels` and `support_resistance` for
independent rendering filters. `tolerance_price` exports the frozen touch
tolerance in price units for geometric duplicate suppression.

The deterministic score is
`100 * (0.5 * fit + 0.3 * min(touches/4, 1) + 0.2 * overlap)`, rounded to two
decimals. Fit is `max(0, 1 - max_residual_atr / fit_tolerance_atr)`. Touches is the
minimum count across required sides; residual includes all corroborating touches.
High quality requires score >=85 and minimum confirmation touches, medium >=65,
otherwise low. It is explicitly not a likelihood, confidence interval, ML score
or benchmark accuracy. Initial contraction remains labelled as at-formation;
current boundary prices and touch counts are snapshotted at each transition.

## Unsupported and limits

Double tops/bottoms and head and shoulders (including inverse) use the separate
`candle-reversals/1.0.0` morphology adapter, merged in causal deterministic order
by `detect_formations`. See `reversal-rules.md` for the additional rules and limits.
Triple reversals, flags, pennants, rectangles and expanding formations are not implemented here.
In particular, no flag or pennant is emitted without a reliable pole contract.
The specification catalogue is not a claim of runtime coverage.

This conservative suffix policy can miss valid textbook-looking formations.
There is no best subset search, no moving anchors, no volume or prior-trend
confirmation, no multi-timeframe fusion and no calibrated predictive meaning.
Horizontal support and resistance may coexist with a triangle; clients should
choose relevant presentation rather than infer independent statistical signals.
No real-data accuracy or profitability study has run. All acceptance fixtures are
explicitly synthetic and hand-built; planned synthetic generator labels never
enter detection.

Focused checks are in `backend/tests/test_formations.py`: positive and negative
geometry, exact equality at every prefix, delayed corroboration, later and
contrary breakouts, invalidation, frozen anchors and confirmation timestamp, gaps,
age expiry, independent reactions, overlap, fit, JSON safety, process-seed
independence, validation and 40,000-bar flat/pivot-dense bounds.

## Verification of this slice

Executed with the repository `.venv` Python, no network or installation:

- `pytest backend/tests/test_formations.py backend/tests/test_price_action.py
  backend/tests/test_synthetic_evaluation.py -q --durations=5`: 133 passed.
  Includes 58 new formation tests, 52 unchanged production-detector tests and
  23 unchanged benchmark tests.
- Ruff check and strict mypy on the two owned Python files: passed.
- Ruff format and git whitespace check on the owned paths: passed.
- The 40,000-bar flat test took 0.93s and pivot-dense test took 14.82s on the
  current machine under shared workload. These are observed test durations,
  not guaranteed service latency or a benchmark of real-market detection quality.

Pytest reported the existing Starlette/httpx test-client deprecation warning.
The full repository gate, API attachment, frontend contracts, presentation and
browser verification belong to the integrating lane and are not claimed here.
