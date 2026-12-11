# Historical availability and reproducibility

## Timestamp contract

`Candle.ts` is UTC epoch **open seconds**. The decision close is `ts+tf.seconds`.
Upstream settlement adds the existing 15-second grace before admitting live data;
the grace is retrieval policy, not permission to shift a signal backwards.

The proposed full pattern event stores:

| Field | Meaning |
| --- | --- |
| formation_start_time | Earliest defining source candle open |
| first_observed_time | First close where any candidate evidence existed |
| detected_at | Close where required identification evidence became available |
| confirmed_at | Structural confirmation close, null before confirmed |
| triggered_at | Actual configured break/retest/rejection close, nullable |
| invalidated_at / expired_at | Actual terminal close, nullable |
| evaluation_time | Close being evaluated, never future wall-clock time |
| anchor_times / anchor_available_at | Geometry location and when each anchor became knowable |
| signal_time / submission_time / fill_time | Separate strategy/execution facts, not pattern aliases |
| definition_version / parameter_version / config_fingerprint | Immutable semantics |

These are the **target integration contract**. The current experimental detector
has anchor times, confirmed pivot indices, `known_at_ts`, detection/confirmation
timestamps, versions and hashes; it does not yet expose every field above. Do not
pretend a descriptive specification migrated old replay artefacts.

## Walk the historical information set

With span 2 a pivot at bar 10 becomes available at bar 12's close. It cannot enter
a strategy at bar 10, even if its label is drawn at bar 10 later. A line using that
pivot inherits its availability. The final geometry is not allowed to price an
earlier cross. A retest requires the later revisit to occur; final-chart overlap
does not establish its historical timing.

An authored drawing also has an effective start and immutable revision history.
A line drawn after inspecting a full run is retrospective annotation by default.
Converting it to an executable rule requires explicit availability and construction
policy; it is not an automatically discovered historical signal.

Coarser operands use the existing completed-bucket resampling gate. A missing base
bar does not produce a partly completed coarse candle disguised as a full one.
Do not infer a timeframe from a sparse timestamp difference: the registry's current
batch interface lacks timeframe context, so a future detector bridge must explicitly
supply it or use a dedicated typed causal evaluation context.

## Execution stays outside the detector

After all required patterns and additional conditions pass at a close, the existing
simulator may stage an intent. It fills at the next available pool-local open with
fees, slippage, participation limits and risk rules, not at an ideal breakout level.
An entry may be refused. An eligible pattern is not a trade. Spot never shorts;
synthetic margin is not a perpetual venue and has modelled borrow/maintenance.

If stop and target lie within the same OHLC candle, intrabar ordering is unknown.
The current conservative stop-first model applies. A gap stop uses the adverse
open under existing engine rules. No knowledge-base instruction changes costs,
sizing, halt or liquidation semantics. See [`docs/risk-rulebook.md`](../../risk-rulebook.md)
and the newer decisions where legacy prose differs from shipped margin behaviour.

## Dataset, run and model identity

Pin instrument/network/provider/quote/token-side, timeframe, normalisation/gap
policy, requested and actual range, every source candle hash, detector definition
and implementation version, effective parameters, model artefact hash and feature
schema, canonical strategy and risk/cost/split assumptions. Include dirty code state
honestly. A provider revision creates a new dataset and experiment.

Persist pattern events with the run/replay and export their canonical hash. Run
reproduction must compare event bytes as well as trades/equity; matching profit
alone cannot prove matching explanations. Existing result hashes do not yet cover
this unintegrated library. Do not alter or re-hash legacy runs to make it appear so.

## Required time-integrity oracles

For every prefix k, compare all detector values/events available by close k against
the full walk's prefix. Mutate only future candles and repeat. Verify unchanged
signal decisions up to k. Test both forward and reverse playback; rewinding must
remove later pivots, trigger labels, stops and outcomes. Verify boundary revisions
do not alter previously recorded crosses. Distinguish old detector/model runs
from new experiments rather than overwriting them. These are release blockers.
