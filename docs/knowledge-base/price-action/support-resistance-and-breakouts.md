# Support resistance specifications

Generated from the versioned catalogue. Read the [universal framework](universal-validity-framework.md) before individual rules. Structural confirmation, later trigger, strategy eligibility and trade outcome are separate facts. All numeric choices are configurable engineering hypotheses.

- [Acceptance beyond a level](#acceptance-beyond-a-level)
- [Bear trap](#bear-trap)
- [Break-and-retest](#break-and-retest)
- [Breakdown](#breakdown)
- [Breakout](#breakout)
- [Breakout continuation](#breakout-continuation)
- [Bull trap](#bull-trap)
- [Equal highs](#equal-highs)
- [Equal lows](#equal-lows)
- [Failed breakdown](#failed-breakdown)
- [Failed breakout](#failed-breakout)
- [Reclaim of a lost level](#reclaim-of-a-lost-level)
- [Rejection from a level](#rejection-from-a-level)
- [Repeated level testing](#repeated-level-testing)
- [Resistance becoming support](#resistance-becoming-support)
- [Resistance zone](#resistance-zone)
- [Support becoming resistance](#support-becoming-resistance)
- [Support zone](#support-zone)

## Acceptance beyond a level

### Identity

`acceptance_beyond_level@1.0.0` | support_resistance/level_state | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Acceptance beyond a level describes the following observed structure: Require two successive closed candles beyond the same buffered boundary, parameter acceptance_closes=2 count, minimum 1 maximum 20, engineering persistence filter not a universal law. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A buffered break beyond a frozen valid level.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Require two successive closed candles beyond the same buffered boundary, parameter acceptance_closes=2 count, minimum 1 maximum 20, engineering persistence filter not a universal law.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Confirm at the second close, not at the first break. Price need not retest; acceptance and retest remain distinct.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Confirm at the second close, not at the first break. Price need not retest; acceptance and retest remain distinct.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Any close back inside before the required count resets the attempt; after confirmed acceptance a later return creates a loss-of-acceptance event.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Closes 100.3 then 100.05 reset because second close is not beyond buffer.
- A missing expected interval interrupts consecutive-close evidence, not a free continuation.

### Chart appearance

- Show Acceptance beyond a level, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Acceptance beyond a level: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: consecutive close count; buffer distances; elapsed time; boundary revision.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `acceptance_beyond_level` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Level=100, b=0.1%; closes 100.3 then 100.4 give accepted upside state at second close. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Closes 100.3 then 100.05 reset because second close is not beyond buffer. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After acceptance, close 99.8 ends active accepted-upside eligibility without erasing earlier confirmation. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing expected interval interrupts consecutive-close evidence, not a free continuation. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Bear trap

### Identity

`bear_trap@1.0.0` | support_resistance/failure_sequence | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Bear trap describes the following observed structure: After failed_breakdown require a later buffered close above the frozen interval high within trigger_window; the high is fixed when failure becomes known. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A failed downside breakdown and then-known local high of its break-to-failure interval.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- After failed_breakdown require a later buffered close above the frozen interval high within trigger_window; the high is fixed when failure becomes known.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Confirm at the subsequent high break; the reclaim is not sufficient by itself for this stricter composite.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Confirm at the subsequent high break; the reclaim is not sufficient by itself for this stricter composite.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- A fresh downside breakdown before high break cancels the attempt. Later reversal is thesis failure, not historical relabelling.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Reclaim 100.3 but no later close above 100.6 is failed breakdown only.
- No candle-derived evidence establishes actual short positions or deliberate entrapment.

### Chart appearance

- Show Bear trap, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Bear trap: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: failed-downside identity; frozen interval high; subsequent close distance; elapsed bars.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `bear_trap` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Break below 100, reclaim 100.3, frozen interval high 100.5; later C=100.8 completes sequence. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Reclaim 100.3 but no later close above 100.6 is failed breakdown only. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Before high break C=99.4 returns to a fresh breakdown. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: No candle-derived evidence establishes actual short positions or deliberate entrapment. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Break-and-retest

### Identity

`break_and_retest@1.0.0` | support_resistance/sequence | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Break-and-retest describes the following observed structure: After break bar k, require j>k with j-k<trigger_window, range touching [level-eps,level+eps], and close beyond that zone on the original break side. No same-bar break/retest sequencing inferred. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A recorded qualifying break on one side of a frozen level and no intervening failure.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- After break bar k, require j>k with j-k<trigger_window, range touching [level-eps,level+eps], and close beyond that zone on the original break side. No same-bar break/retest sequencing inferred.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Break event starts the candidate; the later revisit/hold close confirms and triggers the composite sequence.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Break event starts the candidate; the later revisit/hold close confirms and triggers the composite sequence.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- A close buffered through the opposite side of the frozen zone before retest completion cancels this attempt; after trigger record failure separately.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Price returns to 100 only 12 bars after break when trigger_window=10: expired attempt.
- One bar crosses both buffers without known intrabar order; do not infer a favourable hold.

### Chart appearance

- Show Break-and-retest, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Break-and-retest: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: break event identity; elapsed bars; retest penetration; hold close.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `break_and_retest` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Break above 100 at C=100.3; at k+2 L=100.05 C=100.4 and eps=0.1 completes upside retest. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Price returns to 100 only 12 bars after break when trigger_window=10: expired attempt. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: At k+1 C=99.7 fails before any hold; a later visit is not a valid original retest. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: One bar crosses both buffers without known intrabar order; do not infer a favourable hold. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Breakdown

### Identity

`breakdown@1.0.0` | support_resistance/boundary_event | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Breakdown describes the following observed structure: Cprev >= lower(prev)*(1-b/100), Cnow < lower(now)*(1-b/100), b=0.1% by shared profile. The boundary must not be created by the same deciding close. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A support boundary known before this close, with previous valid close on its non-triggered side.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Cprev >= lower(prev)*(1-b/100), Cnow < lower(now)*(1-b/100), b=0.1% by shared profile. The boundary must not be created by the same deciding close.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Record actual downside trigger at close. Volume/acceptance are separate configured predicates; bearish geometry is not permission to short spot.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Record actual downside trigger at close. Volume/acceptance are separate configured predicates; bearish geometry is not permission to short spot.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Source structure invalid/expired before crossing cancels eligibility. Later reclaim inside failure_window is a failed-breakdown event.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- L=99.5 C=100.0 is only a wick pierce; C=99.9 equals the threshold.
- Missing previous interval ends the context rather than assuming the crossing path.

### Chart appearance

- Show Breakdown, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Breakdown: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: support revision; buffered close distance; previous close; known-at time.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `breakdown` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Support=100; prior C=100.0 and current C=99.8 crosses below 99.9. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: L=99.5 C=100.0 is only a wick pierce; C=99.9 equals the threshold. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Support expired at this bar before a 99.8 close, so no eligible trigger. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Missing previous interval ends the context rather than assuming the crossing path. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Breakout

### Identity

`breakout@1.0.0` | support_resistance/boundary_event | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Breakout describes the following observed structure: Use the same frozen upper(t) for prior and current closes: Cprev <= upper(prev)*(1+b/100), Cnow > upper(now)*(1+b/100). Default b=0.1 percent; equality does not trigger. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A valid upper boundary effective before the evaluating close and a previous close on its non-triggered side.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Use the same frozen upper(t) for prior and current closes: Cprev <= upper(prev)*(1+b/100), Cnow > upper(now)*(1+b/100). Default b=0.1 percent; equality does not trigger.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Structure is the previously established boundary. Trigger at the qualifying close; acceptance, relative volume and retest are separate optional conditions.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Structure is the previously established boundary. Trigger at the qualifying close; acceptance, relative volume and retest are separate optional conditions.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before triggering, invalid/expired source geometry cancels eligibility. After triggering a buffered return inside within failure_window records failed breakout.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- H=100.5 but C=99.9 is not a close breakout; C=100.1 equals the threshold and does not trigger.
- No previous valid boundary/close means unavailable, not a fabricated initial cross.

### Chart appearance

- Show Breakout, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Breakout: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: boundary revision; previous and current close distances; buffer; event availability.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `breakout` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Fixed resistance=100, b=0.1%, prior C=100.05 and current C=100.2 yields trigger at current close. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: H=100.5 but C=99.9 is not a close breakout; C=100.1 equals the threshold and does not trigger. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Source boundary expired before C=100.2: no eligible breakout despite crossing. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: No previous valid boundary/close means unavailable, not a fabricated initial cross. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Breakout continuation

### Identity

`breakout_continuation@1.0.0` | support_resistance/sequence | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Breakout continuation describes the following observed structure: Within trigger_window after the break, require a later close beyond the break candle extreme in the same direction by eps, without any buffered return through the original boundary. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A reached breakout/breakdown and its frozen trigger extreme.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Within trigger_window after the break, require a later close beyond the break candle extreme in the same direction by eps, without any buffered return through the original boundary.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Confirm continuation at the later extreme-cross close, never by observing the eventual trend on the complete chart.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Confirm continuation at the later extreme-cross close, never by observing the eventual trend on the complete chart.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Return inside the original boundary before the extreme cross cancels continuation; a subsequent opposite sequence is distinct.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Later H=100.8 but C=100.4 does not close beyond the trigger high plus eps.
- No next candle or missing coverage means no demonstrated continuation, not guaranteed failure.

### Chart appearance

- Show Breakout continuation, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Breakout continuation: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: break extreme; distance beyond extreme; time since break; no intervening failure.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `breakout_continuation` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Upside break C=100.3 H=100.5 of boundary 100; k+2 C=100.7 crosses H+eps=100.6. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Later H=100.8 but C=100.4 does not close beyond the trigger high plus eps. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: C=99.7 through old resistance before continuation ends eligibility. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: No next candle or missing coverage means no demonstrated continuation, not guaranteed failure. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Bull trap

### Identity

`bull_trap@1.0.0` | support_resistance/failure_sequence | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Bull trap describes the following observed structure: Require failed_breakout followed within trigger_window by close below the lowest known low of the breakout-to-failure interval minus eps. Compute that low at failure time, never from later lows. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A failed upside breakout plus a known local low formed before the return close.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Require failed_breakout followed within trigger_window by close below the lowest known low of the breakout-to-failure interval minus eps. Compute that low at failure time, never from later lows.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- The failure is setup only; trap sequence confirms at subsequent low break. The label describes price, not actual trapped accounts.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- The failure is setup only; trap sequence confirms at subsequent low break. The label describes price, not actual trapped accounts.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- A new buffered upside break before the low break cancels this sequence. After confirmation later prices do not erase the event.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Failure then sideways closes at 99.8 with no low break is not the complete trap convention.
- Candle-only data cannot establish the number of traders trapped or their positions.

### Chart appearance

- Show Bull trap, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Bull trap: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: failed-break identity; frozen local low; secondary close break; sequence age.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `bull_trap` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Break above 100, failure at 99.7, frozen interval low 99.4; later C=99.2 completes trap sequence. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Failure then sideways closes at 99.8 with no low break is not the complete trap convention. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After failure but before low break, C=100.5 restores breakout and cancels the trap attempt. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Candle-only data cannot establish the number of traders trapped or their positions. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Equal highs

### Identity

`equal_highs@1.0.0` | support_resistance/pivot_cluster | operational | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Equal highs describes the following observed structure: Let z be median pivot highs; cluster diameter max(high)-min(high)<=eps using frozen z and shared tolerance. This diameter condition excludes simultaneous strict HH/LH; zone half-width is a separate concept. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- At least two independently separated confirmed high pivots.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Let z be median pivot highs; cluster diameter max(high)-min(high)<=eps using frozen z and shared tolerance. This diameter condition excludes simultaneous strict HH/LH; zone half-width is a separate concept.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Confirm cluster when the latest required pivot becomes available; actual upside break or rejection is a separate event.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Confirm cluster when the latest required pivot becomes available; actual upside break or rejection is a separate event.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- A new disjoint pivot cannot join this cluster; a later buffered break ends active reference relevance but cannot undo the observed equal highs.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Highs 100 and 101 are not equal at 0.1% tolerance.
- Equal highs do not prove resting buy stops or guarantee a sweep.

### Chart appearance

- Show Equal highs, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Equal highs: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: pivot dispersion; independent separation; source confirmation times; cluster centre.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `equal_highs` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Highs 100 and 100.08, separated 8 bars and a 2 ATR departure: z=100.04, both within eps. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Highs 100 and 101 are not equal at 0.1% tolerance. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After confirmed equal highs, a buffered close 100.5 consumes the upside reference episode; retain anchors. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Equal highs do not prove resting buy stops or guarantee a sweep. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Equal lows

### Identity

`equal_lows@1.0.0` | support_resistance/pivot_cluster | operational | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Equal lows describes the following observed structure: Freeze median low z and require cluster diameter max(low)-min(low)<=eps. Shared departure and separation gates prevent duplicate reactions; a larger pair difference cannot also be labelled equal and directional. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Two independent low pivots with completed right-side confirmation.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Freeze median low z and require cluster diameter max(low)-min(low)<=eps. Shared departure and separation gates prevent duplicate reactions; a larger pair difference cannot also be labelled equal and directional.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Confirm at the final required low's availability close. No directional entry is implied.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Confirm at the final required low's availability close. No directional entry is implied.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- A later disjoint low cannot be silently included; buffered breakdown ends the reference episode but not its historical existence.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Two adjacent lows at 100 without departure are one reaction, not an equal-low cluster.
- Confirmed equal lows are a price reference, not evidence of actual sell-stop quantity.

### Chart appearance

- Show Equal lows, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Equal lows: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: low-price dispersion; rebound magnitude; independence; available-at times.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `equal_lows` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Lows 100 and 99.92 with an 8-bar, 2 ATR rebound separation are equal under frozen median 99.96 and eps=0.09996. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Two adjacent lows at 100 without departure are one reaction, not an equal-low cluster. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: A later close 99.5 through the reference ends active equal-low eligibility; old evidence is retained. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Confirmed equal lows are a price reference, not evidence of actual sell-stop quantity. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Failed breakdown

### Identity

`failed_breakdown@1.0.0` | support_resistance/failure_event | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Failed breakdown describes the following observed structure: For later j within five configured closes after breakdown k, Cj > original_lower(j)*(1+b/100); use the original boundary revision. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A recorded downside close breakdown with frozen support.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- For later j within five configured closes after breakdown k, Cj > original_lower(j)*(1+b/100); use the original boundary revision.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Confirm failure on the reclaim close, not at the earlier minimum. A long reversal needs its own configured eligibility/risk.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Confirm failure on the reclaim close, not at the earlier minimum. A long reversal needs its own configured eligibility/risk.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- No reclaim within horizon expires the failure candidate. A later new breakdown can oppose a long thesis without erasing the observed failed breakdown.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Wick below 100 with close 100.2 but no earlier close breakdown is a sweep, not this sequence.
- Support refitted to 99 after break cannot retrospectively redefine whether 100 was reclaimed.

### Chart appearance

- Show Failed breakdown, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Failed breakdown: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: original breakdown identity; reclaim distance; elapsed bars; source availability.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `failed_breakdown` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Support 100, breakdown C=99.7, next bar C=100.3 reclaims above 100.1. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Wick below 100 with close 100.2 but no earlier close breakdown is a sweep, not this sequence. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After reclaim, close 99.5 ends an optional long thesis; retain prior failure event. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Support refitted to 99 after break cannot retrospectively redefine whether 100 was reclaimed. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Failed breakout

### Identity

`failed_breakout@1.0.0` | support_resistance/failure_event | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Failed breakout describes the following observed structure: At a later close j with 0<j-k<=failure_window, Cj < original_upper(j)*(1-b/100). Freeze the original line; default failure_window=5 closes. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A genuine recorded upside close breakout, not a wick-only attempt.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- At a later close j with 0<j-k<=failure_window, Cj < original_upper(j)*(1-b/100). Freeze the original line; default failure_window=5 closes.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- The return close establishes the failure event. It does not erase the original valid breakout or automatically create a short signal.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- The return close establishes the failure event. It does not erase the original valid breakout or automatically create a short signal.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before failure the horizon can end without a match. After failure a new breakout may invalidate a bearish thesis but the failure observation remains true historically.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Only H=100.3 C=99.9 at k: no prior close breakout, so this is not failed breakout.
- Missing bars during failure window prevent a statement that no return occurred.

### Chart appearance

- Show Failed breakout, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Failed breakout: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: original breakout event; frozen boundary; return depth; elapsed closes.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `failed_breakout` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Boundary 100, upside break 100.3 at k, return 99.7 at k+3 yields FAILED_BREAKOUT. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Only H=100.3 C=99.9 at k: no prior close breakout, so this is not failed breakout. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After failure close 100.5 creates a fresh upside break; bearish continuation thesis may end, original failure retained. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Missing bars during failure window prevent a statement that no return occurred. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Reclaim of a lost level

### Identity

`reclaim_of_lost_level@1.0.0` | support_resistance/level_event | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Reclaim of a lost level describes the following observed structure: After losing the level, require later buffered close back on its original held side within trigger_window. A wick-only return is insufficient; no retest is implied. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A frozen previously held level and recorded opposing buffered close through it.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- After losing the level, require later buffered close back on its original held side within trigger_window. A wick-only return is insufficient; no retest is implied.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Confirm reclaim at the return close. A support reclaim is upside; a resistance reclaim is downside. Require original side metadata.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Confirm reclaim at the return close. A support reclaim is upside; a resistance reclaim is downside. Require original side metadata.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Expiry before return ends attempt; a fresh loss after reclaim affects the new thesis, not the historical reclaim.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- H=100.5 C=99.8 does not reclaim support on a close basis.
- No recorded original side or loss means a cross cannot be labelled reclaim.

### Chart appearance

- Show Reclaim of a lost level, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Reclaim of a lost level: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: original side and level; loss time; reclaim distance; elapsed bars.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `reclaim_of_lost_level` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Prior support 100 lost at 99.7; k+2 C=100.3 recovers it with b=0.1%. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: H=100.5 C=99.8 does not reclaim support on a close basis. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After reclaim a subsequent 99.6 close loses the level again and ends a hold thesis. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: No recorded original side or loss means a cross cannot be labelled reclaim. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Rejection from a level

### Identity

`rejection_from_level@1.0.0` | support_resistance/level_event | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Rejection from a level describes the following observed structure: Range visits the zone while close returns outside the zone on its approach side. For resistance approached below, H>=lower_edge and C<lower_edge; support is mirrored. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A valid zone known before the interaction and prior price on one side.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Range visits the zone while close returns outside the zone on its approach side. For resistance approached below, H>=lower_edge and C<lower_edge; support is mirrored.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Confirm reaction at the interaction close. Optional next-close follow-through is separate and may delay strategy eligibility.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Confirm reaction at the interaction close. Optional next-close follow-through is separate and may delay strategy eligibility.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- A buffered accepted close through the zone before the chosen follow-through ends rejection eligibility; retain the initial reaction.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- H=99.8 never touches the resistance zone.
- One bar interacts with two overlapping zones; keep both source references rather than selecting the eventual winner.

### Chart appearance

- Show Rejection from a level, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Rejection from a level: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: approach side; zone identity; penetration; close location.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `rejection_from_level` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Resistance [99.9,100.1], prior C=99, H=100.0 C=99.5 is rejection from below. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: H=99.8 never touches the resistance zone. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: A later close 100.4 before required follow-through cancels the bearish thesis. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: One bar interacts with two overlapping zones; keep both source references rather than selecting the eventual winner. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Repeated level testing

### Identity

`repeated_level_testing@1.0.0` | support_resistance/touch_sequence | operational | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Repeated level testing describes the following observed structure: Count only new touches >=touch_separation bars after the last independent touch and following >=touch_departure_atr movement. Freeze zone; do not count each adjacent candle as demand. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A confirmed zone and separated departures/returns.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Count only new touches >=touch_separation bars after the last independent touch and following >=touch_departure_atr movement. Freeze zone; do not count each adjacent candle as demand.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Publish the count at each independent touch close; no default directional trigger exists.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Publish the count at each independent touch close; no default directional trigger exists.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- A buffered break ends the active testing episode; historical touch counts remain true. Expired source zone cannot accumulate new touches.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Visits at bars 0,1,2 with no departure count as one test, not three.
- More tests do not mathematically prove greater strength or depletion of hidden orders.

### Chart appearance

- Show Repeated level testing, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Repeated level testing: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: independent touch count; separation; departure/ATR; zone age.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `repeated_level_testing` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Zone 100+/-0.1, ATR=1; visits at bars 0,5,10 separated by moves to 102 count as three tests. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Visits at bars 0,1,2 with no departure count as one test, not three. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Close 100.5 above resistance buffer ends the testing episode. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: More tests do not mathematically prove greater strength or depletion of hidden orders. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Resistance becoming support

### Identity

`resistance_becoming_support@1.0.0` | support_resistance/role_reversal | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Resistance becoming support describes the following observed structure: A later candle returns from above into the old resistance interval within trigger_window and closes above its upper edge; reference the original zone rather than a refitted low. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A frozen resistance zone and previously recorded buffered upside break.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- A later candle returns from above into the old resistance interval within trigger_window and closes above its upper edge; reference the original zone rather than a refitted low.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Role reversal confirms at that later hold close, not at the breakout. A strategy can separately require follow-through.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Role reversal confirms at that later hold close, not at the breakout. A strategy can separately require follow-through.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Close below the old lower edge minus buffer before the hold cancels the attempt; post-trigger failure remains a new event.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- An upward break with all subsequent lows above 102 never retests the 100 zone.
- A bar touches the zone but closes at 100 inside it: hold is unconfirmed.

### Chart appearance

- Show Resistance becoming support, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Resistance becoming support: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: original resistance identity; break availability; retest low; hold close distance.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `resistance_becoming_support` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Resistance [99.9,100.1], break C=100.4, next bar L=100.0 C=100.3 holds the retest. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: An upward break with all subsequent lows above 102 never retests the 100 zone. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Before retest hold, close 99.6 falls below the old resistance zone. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A bar touches the zone but closes at 100 inside it: hold is unconfirmed. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Getting Started with Technical Analysis](https://www.fidelity.com/bin-public/600_Fidelity_Com_English/documents/atp-classroom/slides/investments-webinar-getting-started-technical-analysis.pdf), accessed 2026-12-11. Evidence: Search excerpts for support/resistance and role reversal reviewed; full PDF not retrieved. Scope: Peaks/troughs as historical resistance/support references and possible role reversal. Limit: Does not establish our clustering, independent-touch, retest or numeric threshold algorithm.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Resistance zone

### Identity

`resistance_zone@1.0.0` | support_resistance/zone | operational | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Resistance zone describes the following observed structure: Freeze z=median(pivot highs), bounds [z-eps,z+eps], requiring all contributors within eps and the shared separation/departure criteria. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Two independent confirmed high-pivot reactions.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Freeze z=median(pivot highs), bounds [z-eps,z+eps], requiring all contributors within eps and the shared separation/departure criteria.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Structure confirms at the final required pivot availability close. A later high touching the zone with close < z-eps is a rejection trigger.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Structure confirms at the final required pivot availability close. A later high touching the zone with close < z-eps is a rejection trigger.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Close > z+eps before the selected rejection trigger ends the resistance thesis. A subsequent test from above is a separate support-role hypothesis.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Highs 110 and 112 are not one zone at 0.1%; neighbouring wick candles without departure are one touch.
- Close 110.08 remains inside the zone and supplies neither accepted breakout nor rejection.

### Chart appearance

- Show Resistance zone, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Resistance zone: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: independent high-pivot count; zone dispersion/ATR; reaction separation; source availability.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `resistance_zone` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: High pivots 110 and 110.1, eight bars apart, price departs to 107 with ATR=1: z=110.05 and eps=0.11005. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Highs 110 and 112 are not one zone at 0.1%; neighbouring wick candles without departure are one touch. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: At z=110.05 a later close of 110.3 exceeds the upper edge and invalidates active resistance. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Close 110.08 remains inside the zone and supplies neither accepted breakout nor rejection. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Getting Started with Technical Analysis](https://www.fidelity.com/bin-public/600_Fidelity_Com_English/documents/atp-classroom/slides/investments-webinar-getting-started-technical-analysis.pdf), accessed 2026-12-11. Evidence: Search excerpts for support/resistance and role reversal reviewed; full PDF not retrieved. Scope: Peaks/troughs as historical resistance/support references and possible role reversal. Limit: Does not establish our clustering, independent-touch, retest or numeric threshold algorithm.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Support becoming resistance

### Identity

`support_becoming_resistance@1.0.0` | support_resistance/role_reversal | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Support becoming resistance describes the following observed structure: After close below old zone lower edge by breakout buffer, a later candle within trigger_window revisits the old zone from below and closes below its lower edge; retain the old boundaries. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A frozen confirmed support zone and a previously recorded buffered breakdown.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- After close below old zone lower edge by breakout buffer, a later candle within trigger_window revisits the old zone from below and closes below its lower edge; retain the old boundaries.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Confirm role reversal only at the later rejection close. The original breakdown alone is not evidence of resistance.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Confirm role reversal only at the later rejection close. The original breakdown alone is not evidence of resistance.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before the rejection completes, a close above the old zone upper edge plus buffer cancels this role-reversal attempt. Post-trigger reclaim is thesis failure, not erasure.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Close 99.6 with no later revisit is breakdown only, not role reversal.
- Retest bar H=100.5 L=99.5 C=100.0 straddles both edges without an accepted side.

### Chart appearance

- Show Support becoming resistance, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Support becoming resistance: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: original zone version; break event time; retest depth; rejection close distance.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `support_becoming_resistance` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Old support [99.9,100.1]; break close 99.6; two bars later H=100.0 C=99.7 establishes a retest from below. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Close 99.6 with no later revisit is breakdown only, not role reversal. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the break, close 100.4 reclaims above the old zone before rejection. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Retest bar H=100.5 L=99.5 C=100.0 straddles both edges without an accepted side. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Getting Started with Technical Analysis](https://www.fidelity.com/bin-public/600_Fidelity_Com_English/documents/atp-classroom/slides/investments-webinar-getting-started-technical-analysis.pdf), accessed 2026-12-11. Evidence: Search excerpts for support/resistance and role reversal reviewed; full PDF not retrieved. Scope: Peaks/troughs as historical resistance/support references and possible role reversal. Limit: Does not establish our clustering, independent-touch, retest or numeric threshold algorithm.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Support zone

### Identity

`support_zone@1.0.0` | support_resistance/zone | operational | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Support zone describes the following observed structure: Freeze z=median(pivot lows), bounds [z-eps,z+eps]; every contributing low must lie inside those bounds. Each additional test requires >=3 bars and >=1 ATR departure, not adjacent wicks. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Two confirmed low-pivot reactions with independent time/departure separation.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Freeze z=median(pivot lows), bounds [z-eps,z+eps]; every contributing low must lie inside those bounds. Each additional test requires >=3 bars and >=1 ATR departure, not adjacent wicks.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Structure confirms when the second independent low is available. A later low touching the zone and close > z+eps is a rejection trigger, not proof the zone held intrabar first.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Structure confirms when the second independent low is available. A later low touching the zone and close > z+eps is a rejection trigger, not proof the zone held intrabar first.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a configured rejection trigger, close < z-eps invalidates support. A later broken-zone retest is a new role-reversal hypothesis, never retroactive deletion.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Lows 100 and 101 with eps=0.1 cannot share one support cluster; three adjacent lows at 100 count as one reaction.
- A wick through the lower edge with close inside the zone is an interaction, neither accepted breakdown nor rejection trigger.

### Chart appearance

- Show Support zone, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Support zone: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: independent low-pivot count; zone dispersion/ATR; departure distances; source availability.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `support_zone` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Confirmed lows 100.00 and 100.08, separated 8 bars with ATR=1 and a high of 102 between: z=100.04, eps=0.10004. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Lows 100 and 101 with eps=0.1 cannot share one support cluster; three adjacent lows at 100 count as one reaction. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: With frozen z=100.04 and eps=0.10004, later close 99.8 ends support eligibility. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A wick through the lower edge with close inside the zone is an interaction, neither accepted breakdown nor rejection trigger. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Getting Started with Technical Analysis](https://www.fidelity.com/bin-public/600_Fidelity_Com_English/documents/atp-classroom/slides/investments-webinar-getting-started-technical-analysis.pdf), accessed 2026-12-11. Evidence: Search excerpts for support/resistance and role reversal reviewed; full PDF not retrieved. Scope: Peaks/troughs as historical resistance/support references and possible role reversal. Limit: Does not establish our clustering, independent-touch, retest or numeric threshold algorithm.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..
