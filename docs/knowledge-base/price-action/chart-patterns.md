# Geometric specifications

Generated from the versioned catalogue. Read the [universal framework](universal-validity-framework.md) before individual rules. Structural confirmation, later trigger, strategy eligibility and trade outcome are separate facts. All numeric choices are configurable engineering hypotheses.

- [Ascending channel](#ascending-channel)
- [Ascending triangle](#ascending-triangle)
- [Bear flag](#bear-flag)
- [Bear pennant](#bear-pennant)
- [Broadening bottom](#broadening-bottom)
- [Broadening top](#broadening-top)
- [Bull flag](#bull-flag)
- [Bull pennant](#bull-pennant)
- [Bump-and-run reversal](#bump-and-run-reversal)
- [Channel breakout](#channel-breakout)
- [Complex head and shoulders](#complex-head-and-shoulders)
- [Complex inverse head and shoulders](#complex-inverse-head-and-shoulders)
- [Cup and handle](#cup-and-handle)
- [Descending channel](#descending-channel)
- [Descending triangle](#descending-triangle)
- [Diamond bottom](#diamond-bottom)
- [Diamond top](#diamond-top)
- [Double bottom](#double-bottom)
- [Double top](#double-top)
- [Expanding channel](#expanding-channel)
- [Expanding triangle](#expanding-triangle)
- [Failed channel breakout](#failed-channel-breakout)
- [Falling wedge](#falling-wedge)
- [Head and shoulders](#head-and-shoulders)
- [Horizontal channel](#horizontal-channel)
- [Inverse cup and handle](#inverse-cup-and-handle)
- [Inverse head and shoulders](#inverse-head-and-shoulders)
- [Megaphone formation](#megaphone-formation)
- [Parallel channel](#parallel-channel)
- [Range breakdown](#range-breakdown)
- [Range breakout](#range-breakout)
- [Range expansion](#range-expansion)
- [Range sweep and reclaim](#range-sweep-and-reclaim)
- [Rectangle bottom](#rectangle-bottom)
- [Rectangle top](#rectangle-top)
- [Rising wedge](#rising-wedge)
- [Rounding bottom](#rounding-bottom)
- [Rounding top](#rounding-top)
- [Spike-and-channel formation](#spike-and-channel-formation)
- [Symmetrical triangle](#symmetrical-triangle)
- [Trading range](#trading-range)
- [Triple bottom](#triple-bottom)
- [Triple top](#triple-top)
- [V-shaped reversal](#v-shaped-reversal)

## Ascending channel

### Identity

`ascending_channel@1.0.0` | geometric/channel | operational | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Ascending channel describes the following observed structure: Both slopes positive beyond horizontal threshold, absolute normalised slope difference<=parallel_slope_pct, positive stable width and independent alternating touches on each boundary. Six-bar minimum and residual checks apply. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Both slopes positive beyond horizontal threshold, absolute normalised slope difference<=parallel_slope_pct, positive stable width and independent alternating touches on each boundary. Six-bar minimum and residual checks apply.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Loss of fit/parallelism invalidates developing classification. A confirmed outside close triggers actual break direction; does not erase channel history.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Lower slope0.9 versus upper0.2 exceeds parallel tolerance and contracts into wedge.
- A rising trend with only one known boundary is not a channel.

### Chart appearance

- Show Ascending channel, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Ascending channel: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `ascending_channel` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Upper110+0.5t and lower100+0.5t give width10 at t0..10. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Lower slope0.9 versus upper0.2 exceeds parallel tolerance and contracts into wedge. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Loss of fit/parallelism invalidates developing classification. A confirmed outside close triggers actual break direction; does not erase channel history. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A rising trend with only one known boundary is not a channel. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Ascending triangle

### Identity

`ascending_triangle@1.0.0` | geometric/triangle | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Ascending triangle describes the following observed structure: Upper normalised slope within horizontal_slope_pct; lower slope > horizontal_slope_pct and upper-lower width decreases. At least two independent confirmed highs and lows, positive width, six-bar duration and universal residual/containment tests. Prior trend is optional, not part of geometry. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Upper normalised slope within horizontal_slope_pct; lower slope > horizontal_slope_pct and upper-lower width decreases. At least two independent confirmed highs and lows, positive width, six-bar duration and universal residual/containment tests. Prior trend is optional, not part of geometry.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Developing geometry that fails fit/containment is invalid. Once structurally confirmed, either buffered upper or lower close emits TRIGGERED with actual direction and retires in-range state; a downward trigger invalidates a bullish-only thesis but is not suppressed as a structural non-event.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Flat upper100 but lower90 then89 does not rise; one lower pivot is insufficient.
- A rising parallel range or isolated noisy highs is not an ascending triangle.

### Chart appearance

- Show Ascending triangle, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Ascending triangle: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `ascending_triangle` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: At t0/t10 upper touches100/100 and lower touches90/95: upper100, lower90+0.5t, width10 to5. All pivots available by t12; later t13 close100.3 crosses threshold100.1. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Flat upper100 but lower90 then89 does not rise; one lower pivot is insufficient. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Developing geometry that fails fit/containment is invalid. Once structurally confirmed, either buffered upper or lower close emits TRIGGERED with actual direction and retires in-range state; a downward trigger invalidates a bullish-only thesis but is not suppressed as a structural non-event. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A rising parallel range or isolated noisy highs is not an ascending triangle. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Bear flag

### Identity

`bear_flag@1.0.0` | geometric/flag | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Bear flag describes the following observed structure: Downward impulse>=2 pre-impulse ATR, followed by parallel flat/upward consolidation, retracement<=0.5 pole and duration<=2 pole durations under the same explicit flag profile. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Downward impulse>=2 pre-impulse ATR, followed by parallel flat/upward consolidation, retracement<=0.5 pole and duration<=2 pole durations under the same explicit flag profile.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Destroyed pole/pullback proportion rejects setup; upside breakout from a confirmed flag is recorded, not relabelled bearish success.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Recovery to109 retraces0.9 and exceeds the flag cap.
- A true trend reversal can resemble the initial flag candidate.

### Chart appearance

- Show Bear flag, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Bear flag: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `bear_flag` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Pole110 to100, ATR2, six bars; consolidation highs103,104 lows100,101 retraces4/10; later lower break is down trigger. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Recovery to109 retraces0.9 and exceeds the flag cap. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Destroyed pole/pullback proportion rejects setup; upside breakout from a confirmed flag is recorded, not relabelled bearish success. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A true trend reversal can resemble the initial flag candidate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Bear pennant

### Identity

`bear_pennant@1.0.0` | geometric/pennant | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Bear pennant describes the following observed structure: Qualifying downward pole followed by a compact converging triangle; retracement<=0.5 pole, independent confirmed pivots, duration<=2 pole durations and valid containment. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Qualifying downward pole followed by a compact converging triangle; retracement<=0.5 pole, independent confirmed pivots, duration<=2 pole durations and valid containment.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Excess retracement, malformed convergence or expiry invalidates candidate. Actual upside trigger is contrary to bearish bias, still recorded.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- A long triangle lasting30 bars after a6-bar pole violates duration<=12.
- Do not infer the pole from a later downward move.

### Chart appearance

- Show Bear pennant, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Bear pennant: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `bear_pennant` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Pole110 to100, ATR2; upper104-0.2t lower100+0.2t over0..6 converges without exceeding105. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: A long triangle lasting30 bars after a6-bar pole violates duration<=12. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Excess retracement, malformed convergence or expiry invalidates candidate. Actual upside trigger is contrary to bearish bias, still recorded. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Do not infer the pole from a later downward move. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Broadening bottom

### Identity

`broadening_bottom@1.0.0` | geometric/broadening | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Broadening bottom describes the following observed structure: Expanding triangle's three alternating tests per side after prior_down; upper rises, lower falls and width widens while fit remains coherent. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Expanding triangle's three alternating tests per side after prior_down; upper rises, lower falls and width widens while fit remains coherent.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Failure of widening/independence rejects developing shape; downside resolution remains possible.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Without preceding decline the bottom context is unproven.
- A volatile bottoming-looking region need not reverse.

### Chart appearance

- Show Broadening bottom, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Broadening bottom: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `broadening_bottom` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Prior_down followed highs100,103,106 lows90,87,84 gives bottom-context broadening. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Without preceding decline the bottom context is unproven. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Failure of widening/independence rejects developing shape; downside resolution remains possible. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A volatile bottoming-looking region need not reverse. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Broadening top

### Identity

`broadening_top@1.0.0` | geometric/broadening | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Broadening top describes the following observed structure: Expanding triangle with three alternating highs rising and lows falling after prior_up. Positive widening width and residual bounds; preceding context distinguishes top from bottom. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Expanding triangle with three alternating highs rising and lows falling after prior_up. Positive widening width and residual bounds; preceding context distinguishes top from bottom.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Non-widening or outlier-only extrema reject geometry; eventual up/down break observed separately.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Same extremes without established prior_up is generic broadening, not top-context label.
- Conventional bearish context does not predetermine downside resolution.

### Chart appearance

- Show Broadening top, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Broadening top: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `broadening_top` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Prior_up followed highs110,113,116 and lows100,97,94 widens10 to22. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Same extremes without established prior_up is generic broadening, not top-context label. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Non-widening or outlier-only extrema reject geometry; eventual up/down break observed separately. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Conventional bearish context does not predetermine downside resolution. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Bull flag

### Identity

`bull_flag@1.0.0` | geometric/flag | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Bull flag describes the following observed structure: Upward impulse >=impulse_atr*pre-impulse ATR precedes a parallel sideways/downward bounded consolidation. Retracement<=maximum_retracement of pole; flag duration<=pole_duration*2 (flag_duration_ratio2 ratio, research compactness override). Both flag boundaries have independent confirmed pivots. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Upward impulse >=impulse_atr*pre-impulse ATR precedes a parallel sideways/downward bounded consolidation. Retracement<=maximum_retracement of pole; flag duration<=pole_duration*2 (flag_duration_ratio2 ratio, research compactness override). Both flag boundaries have independent confirmed pivots.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Excessive retracement before completion invalidates structure; a confirmed flag can break either direction, with downside opposing continuation thesis.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Pullback to92 retraces0.8>0.5 and is not this flag.
- A rally followed by a full reversal is not a compact flag.

### Chart appearance

- Show Bull flag, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Bull flag: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `bull_flag` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Pole90 to100 with pre-ATR2 over6 bars; consolidation highs100,99 and lows97,96 over6 bars retraces4/10=0.4; later buffered upper close is up trigger. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Pullback to92 retraces0.8>0.5 and is not this flag. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Excessive retracement before completion invalidates structure; a confirmed flag can break either direction, with downside opposing continuation thesis. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A rally followed by a full reversal is not a compact flag. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Bull pennant

### Identity

`bull_pennant@1.0.0` | geometric/pennant | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Bull pennant describes the following observed structure: Qualifying upward impulse followed by a short symmetrical-triangle consolidation. Require narrowing positive width, opposite boundary slopes, retracement<=0.5 pole and duration<=2*pole_duration, each pinned as engineering defaults. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Qualifying upward impulse followed by a short symmetrical-triangle consolidation. Require narrowing positive width, opposite boundary slopes, retracement<=0.5 pole and duration<=2*pole_duration, each pinned as engineering defaults.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Retracement>0.5 pole, non-convergence or expired compactness rejects pennant; observed break can be up or down.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Same triangle without preceding>=2ATR impulse is triangle only.
- An ordinary symmetrical triangle lacks the required prior flagpole.

### Chart appearance

- Show Bull pennant, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Bull pennant: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `bull_pennant` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Pole90 to100, pre-ATR2; upper100-0.2t lower96+0.2t over0..6 contracts4 to1.6 and stays above95. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Same triangle without preceding>=2ATR impulse is triangle only. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Retracement>0.5 pole, non-convergence or expired compactness rejects pennant; observed break can be up or down. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: An ordinary symmetrical triangle lacks the required prior flagpole. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Bump-and-run reversal

### Identity

`bump_and_run_reversal@1.0.0` | geometric/heuristic_composite | heuristic | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Bump-and-run reversal describes the following observed structure: Fit lead-in line from3 available same-kind pivots; lead and bump slopes must have matching nonzero signs, |lead_slope| exceeds horizontal threshold, |bump_slope|>=2*|lead_slope| and excursion>=2 pre-bump ATR (engineering thresholds). Flat lead remains unclassified. Candidate confirms only when price returns to lead line; trigger is later opposite-side buffered close. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Fit lead-in line from3 available same-kind pivots; lead and bump slopes must have matching nonzero signs, |lead_slope| exceeds horizontal threshold, |bump_slope|>=2*|lead_slope| and excursion>=2 pre-bump ATR (engineering thresholds). Flat lead remains unclassified. Candidate confirms only when price returns to lead line; trigger is later opposite-side buffered close.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- New extreme continuing bump before lead return leaves developing; lead fit failure or expiry cancels attempt.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Bump0.3 versus lead0.2 fails2x acceleration; mirror bump-0.3 versus lead-0.2 also fails.
- Angle in screenshot pixels is not a price/time slope; no fixed45-degree rule.

### Chart appearance

- Show Bump-and-run reversal, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Bump-and-run reversal: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `bump_and_run_reversal` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Lead up slope0.2, bump slope0.6 and4-point excursion atATR1 qualify; mirrored lead-0.2 bump-0.6 also qualifies. Return to lead then opposite buffered close supplies actual trigger. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Bump0.3 versus lead0.2 fails2x acceleration; mirror bump-0.3 versus lead-0.2 also fails. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: New extreme continuing bump before lead return leaves developing; lead fit failure or expiry cancels attempt. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Angle in screenshot pixels is not a price/time slope; no fixed45-degree rule. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Channel breakout

### Identity

`channel_breakout@1.0.0` | geometric/channel_event | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Channel breakout describes the following observed structure: Require an already confirmed channel and current close crossing buffered upper or lower projection from previous non-triggered side of the same line; use universal breakout predicate. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Require an already confirmed channel and current close crossing buffered upper or lower projection from previous non-triggered side of the same line; use universal breakout predicate.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Channel expired before cross cancels eligibility; post-trigger return within failure_window creates failed channel breakout.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Wick112.4 with C111.9 does not trigger close breakout.
- Crossing a refitted final boundary is not a historical channel break.

### Chart appearance

- Show Channel breakout, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Channel breakout: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `channel_breakout` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Channel[100+0.2t,110+0.2t] effective beforet10; at10 upper112, prior inside close and current112.3 crosses112.112. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Wick112.4 with C111.9 does not trigger close breakout. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Channel expired before cross cancels eligibility; post-trigger return within failure_window creates failed channel breakout. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Crossing a refitted final boundary is not a historical channel break. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Complex head and shoulders

### Identity

`complex_head_and_shoulders@1.0.0` | geometric/heuristic_reversal | heuristic | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Complex head and shoulders describes the following observed structure: Prior_up with a unique head and two shoulder clusters on each side, each cluster containing1..2 confirmed highs. Every shoulder high within0.5ATR of fixed shoulder median, head>=1ATR higher; intervening troughs form bounded-residual neckline. Cluster count max2 per side is engineering combinatorial bound. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Prior_up with a unique head and two shoulder clusters on each side, each cluster containing1..2 confirmed highs. Every shoulder high within0.5ATR of fixed shoulder median, head>=1ATR higher; intervening troughs form bounded-residual neckline. Cluster count max2 per side is engineering combinatorial bound.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Head exceeded before trigger or shoulder/neckline fit lost invalidates candidate; no favourable subset selection.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Two comparable heads116,116.1 have no unique head and remain ambiguous.
- Heuristic cluster assignment needs review and pinned selection order, not unconstrained visual matching.

### Chart appearance

- Show Complex head and shoulders, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Complex head and shoulders: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `complex_head_and_shoulders` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Left shoulders110,110.4; head116; right110.2,110.5; intervening lows100,100.3,100.5 and ATR2 satisfy clustered prominence if neckline residual<=1. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Two comparable heads116,116.1 have no unique head and remain ambiguous. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Head exceeded before trigger or shoulder/neckline fit lost invalidates candidate; no favourable subset selection. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Heuristic cluster assignment needs review and pinned selection order, not unconstrained visual matching. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Complex inverse head and shoulders

### Identity

`complex_inverse_head_and_shoulders@1.0.0` | geometric/heuristic_reversal | heuristic | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Complex inverse head and shoulders describes the following observed structure: Prior_down; unique low head and1..2 low shoulder pivots per side within0.5ATR of frozen median, head>=1ATR lower. Intervening highs fit neckline within universal residual; enumerate chronological clusters deterministically. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Prior_down; unique low head and1..2 low shoulder pivots per side within0.5ATR of frozen median, head>=1ATR lower. Intervening highs fit neckline within universal residual; enumerate chronological clusters deterministically.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- New close below head before trigger or lost cluster/neckline fit cancels structure.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Two equally deep lows84,84.1 cannot be assigned a unique head without ambiguity.
- More shoulders do not establish greater predictive reliability.

### Chart appearance

- Show Complex inverse head and shoulders, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Complex inverse head and shoulders: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `complex_inverse_head_and_shoulders` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Shoulders90,90.4; head84; shoulders90.2,90.5, intervening highs100,100.2,100.4, ATR2 produce eligible clustered shape. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Two equally deep lows84,84.1 cannot be assigned a unique head without ambiguity. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: New close below head before trigger or lost cluster/neckline fit cancels structure. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: More shoulders do not establish greater predictive reliability. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Cup and handle

### Identity

`cup_and_handle@1.0.0` | geometric/heuristic_rounding | heuristic | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Cup and handle describes the following observed structure: Prior_up; rim highs within eps and confirmed central low>=2ATR below rims. Divide cup into3 equal-duration sections: lows decrease then recover, central low in middle third. Handle retraces<=0.5 cup_depth and lasts<=0.5 cup_duration (engineering proportions); independent handle upper boundary required. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Prior_up; rim highs within eps and confirmed central low>=2ATR below rims. Divide cup into3 equal-duration sections: lows decrease then recover, central low in middle third. Handle retraces<=0.5 cup_depth and lasts<=0.5 cup_duration (engineering proportions); independent handle upper boundary required.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Handle violates0.5 retracement or breaks cup low before trigger; heuristic smoothing cannot use future centred filters.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Centre low occurs only in final tenth or handle falls to101: asymmetric collapse or excessive handle depth.
- A V-bottom with instant recovery lacks the declared rounding sequence.

### Chart appearance

- Show Cup and handle, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Cup and handle: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `cup_and_handle` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Rims110/110.05, centre100 in middle third,ATR2; handle low106 retraces4/10 and later buffered close110.3 triggers. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Centre low occurs only in final tenth or handle falls to101: asymmetric collapse or excessive handle depth. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Handle violates0.5 retracement or breaks cup low before trigger; heuristic smoothing cannot use future centred filters. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A V-bottom with instant recovery lacks the declared rounding sequence. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Descending channel

### Identity

`descending_channel@1.0.0` | geometric/channel | operational | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Descending channel describes the following observed structure: Both slopes negative beyond horizontal threshold and parallel within tolerance. Require two independent confirmed touches per side, positive width and interior containment. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Both slopes negative beyond horizontal threshold and parallel within tolerance. Require two independent confirmed touches per side, positive width and interior containment.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Fit or parallelism failure ends active classification; a recorded buffered upper/lower close is observed breakout direction.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Upper declines0.8 and lower0.1 per bar, substantially contracting width: wedge candidate instead.
- Do not treat every series of falling closes as a channel.

### Chart appearance

- Show Descending channel, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Descending channel: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `descending_channel` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Upper110-0.5t and lower100-0.5t stay width10. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Upper declines0.8 and lower0.1 per bar, substantially contracting width: wedge candidate instead. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Fit or parallelism failure ends active classification; a recorded buffered upper/lower close is observed breakout direction. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Do not treat every series of falling closes as a channel. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Descending triangle

### Identity

`descending_triangle@1.0.0` | geometric/triangle | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Descending triangle describes the following observed structure: Lower near-horizontal within horizontal_slope_pct; upper slope negative beyond horizontal threshold; width decreases and remains positive. Require independent confirmed extrema on each boundary, containment and six-bar minimum. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Lower near-horizontal within horizontal_slope_pct; upper slope negative beyond horizontal threshold; width decreases and remains positive. Require independent confirmed extrema on each boundary, containment and six-bar minimum.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Loss of convergence/containment before structural completion rejects it. After confirmed structure an outside close is directional trigger; upside trigger contradicts only a bearish strategy bias.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Lower90 then92 slopes upward; it is not horizontal support under the selected tolerance.
- Do not classify a broad sideways range from one declining high.

### Chart appearance

- Show Descending triangle, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Descending triangle: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `descending_triangle` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Lower90 at t0/t10, upper100 then95: width10 to5. Once available, later close89.7 breaks below89.91. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Lower90 then92 slopes upward; it is not horizontal support under the selected tolerance. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Loss of convergence/containment before structural completion rejects it. After confirmed structure an outside close is directional trigger; upside trigger contradicts only a bearish strategy bias. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Do not classify a broad sideways range from one declining high. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Diamond bottom

### Identity

`diamond_bottom@1.0.0` | geometric/heuristic_composite | heuristic | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Diamond bottom describes the following observed structure: Prior_down followed available expansion then contraction in alternating extrema, positive width and required independent pivots. Same geometric diamond fitter as top, context alone differs. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Prior_down followed available expansion then contraction in alternating extrema, positive width and required independent pivots. Same geometric diamond fitter as top, context alone differs.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Unresolved phase split is ambiguous; fit failure or age expiry prevents trigger eligibility.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Contraction-only widths20,16,12 is triangle, not diamond.
- No universal diamond fit or profitability is assumed.

### Chart appearance

- Show Diamond bottom, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Diamond bottom: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `diamond_bottom` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: After downtrend widths8,14,20,14,8 with coherent fixed phase lines; later upper break is actual up trigger. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Contraction-only widths20,16,12 is triangle, not diamond. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Unresolved phase split is ambiguous; fit failure or age expiry prevents trigger eligibility. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: No universal diamond fit or profitability is assumed. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Diamond top

### Identity

`diamond_top@1.0.0` | geometric/heuristic_composite | heuristic | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Diamond top describes the following observed structure: Prior_up followed expanding triangle then contracting symmetrical triangle sharing a middle widest pivot region. At least3 alternating touches per side overall, first width grows then shrinks, both phases fit residuals; split at widest available pair, not later best-return fit. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Prior_up followed expanding triangle then contracting symmetrical triangle sharing a middle widest pivot region. At least3 alternating touches per side overall, first width grows then shrinks, both phases fit residuals; split at widest available pair, not later best-return fit.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- No coherent widest region, nonpositive width or invalid contraction fit rejects structure; either observed breakout direction retained.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Widths10,12,14,16,18 only expand and do not form diamond.
- Diamond is heuristic and easily overfit by selecting convenient swings.

### Chart appearance

- Show Diamond top, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Diamond top: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `diamond_top` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Widths10,16,22,16,10 over equal pivot intervals after prior_up; later lower contraction-boundary close triggers actual down. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Widths10,12,14,16,18 only expand and do not form diamond. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: No coherent widest region, nonpositive width or invalid contraction fit rejects structure; either observed breakout direction retained. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Diamond is heuristic and easily overfit by selecting convenient swings. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Double bottom

### Identity

`double_bottom@1.0.0` | geometric/multiple_extremes | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Double bottom describes the following observed structure: Prior_down; two independent low pivots within eps separated by confirmed rebound>=1ATR above both. Neckline at rebound high; second low availability confirms structure. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Prior_down; two independent low pivots within eps separated by confirmed rebound>=1ATR above both. Neckline at rebound high; second low availability confirms structure.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before trigger close below min_low-eps invalidates bullish thesis; later failed neckline hold is separate.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Rebound90.3 atATR2 lacks meaningful reaction depth.
- Two adjacent similar lows are not a reversal without confirmed rebound.

### Chart appearance

- Show Double bottom, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Double bottom: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `double_bottom` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Lows90,90.04 separated8 bars, rebound95 withATR2; later close95.3 triggers above neckline. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Rebound90.3 atATR2 lacks meaningful reaction depth. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Before trigger close below min_low-eps invalidates bullish thesis; later failed neckline hold is separate. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Two adjacent similar lows are not a reversal without confirmed rebound. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Double top

### Identity

`double_top@1.0.0` | geometric/multiple_extremes | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Double top describes the following observed structure: Prior_up; two independent confirmed highs within eps, separated by a confirmed trough at least1ATR below both (reaction_depth1ATR engineering floor). Neckline horizontal at intervening trough; second-high availability confirms structure, not reversal. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Prior_up; two independent confirmed highs within eps, separated by a confirmed trough at least1ATR below both (reaction_depth1ATR engineering floor). Neckline horizontal at intervening trough; second-high availability confirms structure, not reversal.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before neckline trigger close above max_high+eps invalidates top thesis; post-break reclaim is failure.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Trough109.8 is only0.2 below peaks, <2 ATR-scaled price units required.
- Equal highs without meaningful intervening reaction are resistance tests, not double top.

### Chart appearance

- Show Double top, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Double top: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `double_top` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Highs110,110.05 separated8 bars with trough105 andATR2; later close104.7 breaks neckline105. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Trough109.8 is only0.2 below peaks, <2 ATR-scaled price units required. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Before neckline trigger close above max_high+eps invalidates top thesis; post-break reclaim is failure. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Equal highs without meaningful intervening reaction are resistance tests, not double top. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Expanding channel

### Identity

`expanding_channel@1.0.0` | geometric/broadening | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Expanding channel describes the following observed structure: Both boundaries may share slope sign but upper_slope>lower_slope beyond parallel tolerance so width increases. Three independent alternating touches per side, positive width and bounded fit; distinguish from opposite-slope expanding triangle. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Both boundaries may share slope sign but upper_slope>lower_slope beyond parallel tolerance so width increases. Three independent alternating touches per side, positive width and bounded fit; distinguish from opposite-slope expanding triangle.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- No increasing width or lost fit invalidates class; breakout actual direction is separate.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Equal slopes0.5 yield parallel not expanding channel.
- Do not use expanding-channel label to relax channel parallelism silently.

### Chart appearance

- Show Expanding channel, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Expanding channel: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `expanding_channel` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Upper110+0.8t lower100+0.2t gives width10+0.6t, widening rising channel. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Equal slopes0.5 yield parallel not expanding channel. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: No increasing width or lost fit invalidates class; breakout actual direction is separate. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Do not use expanding-channel label to relax channel parallelism silently. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Expanding triangle

### Identity

`expanding_triangle@1.0.0` | geometric/broadening | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: broadening triangle.

### What it represents

Expanding triangle describes the following observed structure: Upper slope positive, lower negative, slopes differ beyond parallel tolerance and width increases. Require three alternating high/low reactions overall per side for this subtype, min_touches=3 count override to distinguish outlier expansion; fixed fit residual bounds still apply. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Upper slope positive, lower negative, slopes differ beyond parallel tolerance and width increases. Require three alternating high/low reactions overall per side for this subtype, min_touches=3 count override to distinguish outlier expansion; fixed fit residual bounds still apply.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Non-increasing width or out-of-tolerance alternating extrema invalidate developing geometry; outside close after confirmation is actual direction, not predicted bias.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Highs100,106,100 with flat lows are an isolated spike, not coherent expansion.
- One extreme candle can widen a range without establishing expanding boundaries.

### Chart appearance

- Show Expanding triangle, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Expanding triangle: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `expanding_triangle` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Highs100,103,106 and lows90,87,84 over equal separated intervals produce expanding width10,16,22. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Highs100,106,100 with flat lows are an isolated spike, not coherent expansion. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Non-increasing width or out-of-tolerance alternating extrema invalidate developing geometry; outside close after confirmation is actual direction, not predicted bias. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: One extreme candle can widen a range without establishing expanding boundaries. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Failed channel breakout

### Identity

`failed_channel_breakout@1.0.0` | geometric/channel_failure | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Failed channel breakout describes the following observed structure: After a genuine channel_breakout, later close returns beyond opposite buffer into the frozen original channel within failure_window. Use original projections at each time, not newly fitted channel. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- After a genuine channel_breakout, later close returns beyond opposite buffer into the frozen original channel within failure_window. Use original projections at each time, not newly fitted channel.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Failure horizon expiry ends candidate. After failure a new outside break can oppose a reversal thesis but cannot delete this failure.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Wick100.3 C99.9 without prior accepted close break is not failed breakout.
- Losing a trade after a valid breakout is not necessarily a defined failed-break event.

### Chart appearance

- Show Failed channel breakout, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Failed channel breakout: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `failed_channel_breakout` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Upper100, break100.3 at k, later99.7 at k+2 returns inside and confirms failure. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Wick100.3 C99.9 without prior accepted close break is not failed breakout. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Failure horizon expiry ends candidate. After failure a new outside break can oppose a reversal thesis but cannot delete this failure. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Losing a trade after a valid breakout is not necessarily a defined failed-break event. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Falling wedge

### Identity

`falling_wedge@1.0.0` | geometric/wedge | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Falling wedge describes the following observed structure: upper_slope<lower_slope<0 and slope difference exceeds parallel tolerance; both descend and positive width contracts. Independent confirmed touches and residual/containment tests required. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- upper_slope<lower_slope<0 and slope difference exceeds parallel tolerance; both descend and positive width contracts. Independent confirmed touches and residual/containment tests required.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Non-convergence, negative width or missing qualifying anchors rejects geometry; downside trigger is allowed and contradicts only bullish thesis.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Upper110-0.4t and lower100-0.4t form parallel descending channel.
- Falling price alone is not a falling wedge.

### Chart appearance

- Show Falling wedge, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Falling wedge: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `falling_wedge` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Upper110-0.6t, lower100-0.2t over0..10 yields width10 to6; later upside buffered close triggers up. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Upper110-0.4t and lower100-0.4t form parallel descending channel. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Non-convergence, negative width or missing qualifying anchors rejects geometry; downside trigger is allowed and contradicts only bullish thesis. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Falling price alone is not a falling wedge. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Head and shoulders

### Identity

`head_and_shoulders@1.0.0` | geometric/reversal | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Head and shoulders describes the following observed structure: Prior_up and ordered confirmed H1,L1,H2,L2,H3. H2>max(H1,H3)+1ATR (head_prominence1 ATR engineering override); |H1-H3|<=0.5ATR (shoulder_tolerance0.5 ATR). Neckline joins L1,L2; all evidence available before trigger; duration and fit constraints explicit. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Prior_up and ordered confirmed H1,L1,H2,L2,H3. H2>max(H1,H3)+1ATR (head_prominence1 ATR engineering override); |H1-H3|<=0.5ATR (shoulder_tolerance0.5 ATR). Neckline joins L1,L2; all evidence available before trigger; duration and fit constraints explicit.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before trigger close>head+eps cancels bearish structure. Neckline return after trigger is separate failure event.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- H110,110.5,110.3 lacks>=2 head prominence atATR2.
- Three unrelated peaks with no intervening troughs/preceding advance are not H&S.

### Chart appearance

- Show Head and shoulders, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Head and shoulders: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `head_and_shoulders` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: H110,L100,H116,L101,H110.3 with ATR2 gives6-point head prominence and shoulder difference0.3<=1. Neckline known after right shoulder confirmation; later close below projected line triggers down. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: H110,110.5,110.3 lacks>=2 head prominence atATR2. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Before trigger close>head+eps cancels bearish structure. Neckline return after trigger is separate failure event. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Three unrelated peaks with no intervening troughs/preceding advance are not H&S. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Horizontal channel

### Identity

`horizontal_channel@1.0.0` | geometric/channel | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Horizontal channel describes the following observed structure: Both slopes within horizontal tolerance and mutually parallel. Positive width between independently supported high/low boundaries; no trend prior required. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Both slopes within horizontal tolerance and mutually parallel. Positive width between independently supported high/low boundaries; no trend prior required.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Unstable boundary residuals reject structure; later outside close ends in-range eligibility and creates directional event.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Upper110+t and lower100+t rise materially and are not horizontal.
- Same price geometry as trading range; classify alias relationship, not independent evidence.

### Chart appearance

- Show Horizontal channel, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Horizontal channel: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `horizontal_channel` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Upper110, lower100 with reactions at0,5,10 and full departures satisfies flat channel. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Upper110+t and lower100+t rise materially and are not horizontal. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Unstable boundary residuals reject structure; later outside close ends in-range eligibility and creates directional event. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Same price geometry as trading range; classify alias relationship, not independent evidence. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Inverse cup and handle

### Identity

`inverse_cup_and_handle@1.0.0` | geometric/heuristic_rounding | heuristic | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Inverse cup and handle describes the following observed structure: Prior_down; comparable trough rims, central high>=2ATR above rims in middle third; handle rebound<=0.5 cup height and duration<=0.5 cup duration. Reverse cup section-slope signs, not future outcomes. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Prior_down; comparable trough rims, central high>=2ATR above rims in middle third; handle rebound<=0.5 cup height and duration<=0.5 cup duration. Reverse cup section-slope signs, not future outcomes.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Excess handle rebound or close above centre high before trigger cancels candidate.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Handle high99 retraces0.9 and fails compact handle rule.
- An inverted cup is heuristic curvature, not any three highs.

### Chart appearance

- Show Inverse cup and handle, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Inverse cup and handle: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `inverse_cup_and_handle` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Trough rims90/90.04, centre100,ATR2, handle high94 then buffered close89.7 triggers down. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Handle high99 retraces0.9 and fails compact handle rule. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Excess handle rebound or close above centre high before trigger cancels candidate. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: An inverted cup is heuristic curvature, not any three highs. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Inverse head and shoulders

### Identity

`inverse_head_and_shoulders@1.0.0` | geometric/reversal | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Inverse head and shoulders describes the following observed structure: Prior_down and ordered L1,H1,L2,H2,L3. L2<min(L1,L3)-1ATR; shoulders within0.5ATR. Neckline joins H1,H2 with time-relative projection; confirmed right shoulder determines availability. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Prior_down and ordered L1,H1,L2,H2,L3. L2<min(L1,L3)-1ATR; shoulders within0.5ATR. Neckline joins H1,H2 with time-relative projection; confirmed right shoulder determines availability.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before trigger close<head_low-eps invalidates bullish structure; failed neckline hold after trigger recorded separately.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Middle low89.5 with shoulders90,90.3 lacks1ATR prominence.
- Random low cluster is not a coherent three-trough reversal.

### Chart appearance

- Show Inverse head and shoulders, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Inverse head and shoulders: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `inverse_head_and_shoulders` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: L90,H100,L84,H99,L90.3 with ATR2 gives prominent head and comparable shoulders; later buffered neckline close triggers up. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Middle low89.5 with shoulders90,90.3 lacks1ATR prominence. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Before trigger close<head_low-eps invalidates bullish structure; failed neckline hold after trigger recorded separately. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Random low cluster is not a coherent three-trough reversal. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Megaphone formation

### Identity

`megaphone@1.0.0` | geometric/broadening | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: megaphone formation.

### What it represents

Megaphone formation describes the following observed structure: Opposite-slope expanding triangle subtype with three ascending highs and three descending lows in strict alternating time order. This alias-like visual classification shares source anchors with expanding_triangle. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Opposite-slope expanding triangle subtype with three ascending highs and three descending lows in strict alternating time order. This alias-like visual classification shares source anchors with expanding_triangle.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Lost widening order or fit rejects candidate; record either eventual boundary trigger without assuming reversal.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- H100 H104 H108 followed by all lows lacks alternating broadening structure.
- Megaphone and expanding triangle are overlapping terminology, not independent evidence.

### Chart appearance

- Show Megaphone formation, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Megaphone formation: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `megaphone` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: H100 L90 H104 L86 H108 L82 at separated confirmed pivots establishes widening oscillation. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: H100 H104 H108 followed by all lows lacks alternating broadening structure. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Lost widening order or fit rejects candidate; record either eventual boundary trigger without assuming reversal. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Megaphone and expanding triangle are overlapping terminology, not independent evidence. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Parallel channel

### Identity

`parallel_channel@1.0.0` | geometric/channel | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Parallel channel describes the following observed structure: Generic family: positive width and |normalised upper_slope-lower_slope|<=parallel tolerance with independent alternating touches. Directional subclasses use slope signs; mixed marginal slopes remain generic/ambiguous. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Generic family: positive width and |normalised upper_slope-lower_slope|<=parallel tolerance with independent alternating touches. Directional subclasses use slope signs; mixed marginal slopes remain generic/ambiguous.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Fit, positive width or parallel tolerance fails; preserve past confirmed snapshots rather than refit them.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Upper slope0.1 lower0.8 clearly converge beyond tolerance.
- Generic parallel-channel and ascending-channel labels are related, not separate independent observations.

### Chart appearance

- Show Parallel channel, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Parallel channel: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `parallel_channel` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Upper110+0.3t lower100+0.3t remain10 apart. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Upper slope0.1 lower0.8 clearly converge beyond tolerance. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Fit, positive width or parallel tolerance fails; preserve past confirmed snapshots rather than refit them. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Generic parallel-channel and ascending-channel labels are related, not separate independent observations. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Range breakdown

### Identity

`range_breakdown@1.0.0` | geometric/range_event | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Range breakdown describes the following observed structure: Confirmed range lower fixed before decision; previous close>=lower*(1-b/100) and current below it strictly. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Confirmed range lower fixed before decision; previous close>=lower*(1-b/100) and current below it strictly.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Source expiry/invalidation blocks trigger; later buffered reclaim produces failed breakdown, not erasure.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- L89.5 C90.1 has no close acceptance below.
- A bearish range event is not authorisation for spot shorts.

### Chart appearance

- Show Range breakdown, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Range breakdown: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `range_breakdown` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Range[90,100], previous90.1, current89.7 falls below89.91. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: L89.5 C90.1 has no close acceptance below. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Source expiry/invalidation blocks trigger; later buffered reclaim produces failed breakdown, not erasure. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A bearish range event is not authorisation for spot shorts. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Range breakout

### Identity

`range_breakout@1.0.0` | geometric/range_event | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Range breakout describes the following observed structure: Confirmed trading range upper fixed before decision; prior close on non-triggered side and current close>upper*(1+b/100). Require full range identity, not arbitrary rolling high. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Confirmed trading range upper fixed before decision; prior close on non-triggered side and current close>upper*(1+b/100). Require full range identity, not arbitrary rolling high.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Range expiry before cross cancels trigger; buffered return inside within5 closes creates failed-break event.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- H100.5 C99.9 is wick-only and not close breakout.
- Generic breakout and range breakout refer to same event with different source type, not independent signals.

### Chart appearance

- Show Range breakout, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Range breakout: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `range_breakout` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Range[90,100], prior99.9, current100.3 exceeds100.1. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: H100.5 C99.9 is wick-only and not close breakout. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Range expiry before cross cancels trigger; buffered return inside within5 closes creates failed-break event. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Generic breakout and range breakout refer to same event with different source type, not independent signals. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Range expansion

### Identity

`range_expansion@1.0.0` | geometric/range_measure | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Range expansion describes the following observed structure: Current R>=expansion_ratio*mean(prior20 ranges), expansion_ratio2 ratio (bounded1..10) as engineering magnitude filter. Prior mean excludes current bar; a known parent range break is optional separate event. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Current closed candle and 20 contiguous preceding closed candles with valid ranges. The comparison mean excludes the current candle. No pivot is required.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Current R>=expansion_ratio*mean(prior20 ranges), expansion_ratio2 ratio (bounded1..10) as engineering magnitude filter. Prior mean excludes current bar; a known parent range break is optional separate event.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED at the current close when the specified range-magnitude test passes. This is a historical volatility observation, not a boundary trigger. A strategy may separately select it as a filter or define a later trigger.

### Invalidation

- Unavailable prior range history rejects measurement; later contraction does not erase this historical expansion.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- A completed range measurement remains a historical fact. Missing comparison history makes the current measurement unavailable; later strategy eligibility has a separately pinned horizon and does not erase the original observation.

### Failure modes

- Current R1.5 with prior mean1 fails2x threshold.
- Expansion is volatility magnitude, not bullish or bearish direction by itself.

### Chart appearance

- Show Range expansion, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Range expansion: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: current closed candle ID, OHLC range and availability; 20 preceding contiguous closed candle IDs and ranges, excluding current; causal prior-window range mean and declared expansion ratio.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `range_expansion` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Prior20 R all1, current H103 L100 gives R3>=2; confirm expansion at current close. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Current R1.5 with prior mean1 fails2x threshold. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Only 19 prior ranges are available, so the measurement is unavailable. A later contraction cannot invalidate a previously confirmed expansion. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Expansion is volatility magnitude, not bullish or bearish direction by itself. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Range sweep and reclaim

### Identity

`range_sweep_reclaim@1.0.0` | geometric/range_sequence | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Range sweep and reclaim describes the following observed structure: Known range boundary is pierced beyond eps by high/low and same or later close within3-bar raid_window reclaims inside past opposite buffer; no accepted two-close outside state before reclaim. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Known range boundary is pierced beyond eps by high/low and same or later close within3-bar raid_window reclaims inside past opposite buffer; no accepted two-close outside state before reclaim.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Two buffered outside closes accept beyond boundary and cancel the reclaim attempt; later reversal cannot backdate it.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- H100.5 C100.4 remains outside and has no reclaim.
- A sweep describes price interaction, not deliberate manipulation.

### Chart appearance

- Show Range sweep and reclaim, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Range sweep and reclaim: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `range_sweep_reclaim` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Range[90,100], H100.5 C99.7 sweeps upper and reclaims at that close. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: H100.5 C100.4 remains outside and has no reclaim. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Two buffered outside closes accept beyond boundary and cancel the reclaim attempt; later reversal cannot backdate it. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A sweep describes price interaction, not deliberate manipulation. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Rectangle bottom

### Identity

`rectangle_bottom@1.0.0` | geometric/contextual_range | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Rectangle bottom describes the following observed structure: Confirmed horizontal range after prior_down. Same boundary rules as trading_range; contextual bottom label stays separate from eventual trigger direction. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Confirmed horizontal range after prior_down. Same boundary rules as trading_range; contextual bottom label stays separate from eventual trigger direction.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Unstable range or absent prior_down rejects label; downward trigger can occur despite bullish bias.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Range after established prior_up lacks required bottom context.
- No candle evidence proves accumulation by a named participant.

### Chart appearance

- Show Rectangle bottom, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Rectangle bottom: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `rectangle_bottom` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Prior highs120,115 lows110,105 fall; repeated range[100,110] confirms bottom-context rectangle. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Range after established prior_up lacks required bottom context. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Unstable range or absent prior_down rejects label; downward trigger can occur despite bullish bias. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: No candle evidence proves accumulation by a named participant. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Rectangle top

### Identity

`rectangle_top@1.0.0` | geometric/contextual_range | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Rectangle top describes the following observed structure: A confirmed horizontal trading range following prior_up. Geometry is identical to trading_range; top is a context label, not proof of distribution or a completed reversal. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- A confirmed horizontal trading range following prior_up. Geometry is identical to trading_range; top is a context label, not proof of distribution or a completed reversal.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Missing prior_up or unstable horizontal boundaries rejects contextual label; upside break is valid contrary-direction event.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Identical range after prior_down is not top-context rectangle under this convention.
- Repeated peaks alone do not prove a bearish reversal.

### Chart appearance

- Show Rectangle top, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Rectangle top: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `rectangle_top` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Prior highs100,105 lows90,95 rise; then repeated range[100,110] confirms top-context rectangle. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Identical range after prior_down is not top-context rectangle under this convention. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Missing prior_up or unstable horizontal boundaries rejects contextual label; upside break is valid contrary-direction event. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Repeated peaks alone do not prove a bearish reversal. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Rising wedge

### Identity

`rising_wedge@1.0.0` | geometric/wedge | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Rising wedge describes the following observed structure: 0<upper_slope<lower_slope, slope difference exceeds parallel tolerance; width decreases yet stays positive. Both boundaries must rise beyond horizontal tolerance with independent available pivots, not final-chart fitting. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- 0<upper_slope<lower_slope, slope difference exceeds parallel tolerance; width decreases yet stays positive. Both boundaries must rise beyond horizontal tolerance with independent available pivots, not final-chart fitting.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Loss of positive convergence invalidates shape. Upside breakout is a valid contrary-direction event, not a hidden successful bearish setup.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Upper100+0.5t and lower90+0.5t are parallel channel, not wedge.
- An ordinary ascending channel is the primary near miss.

### Chart appearance

- Show Rising wedge, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Rising wedge: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `rising_wedge` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Upper100+0.2t and lower90+0.6t over t0..10 yield width10 to6; after confirmation downside close through lower triggers actual down direction. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Upper100+0.5t and lower90+0.5t are parallel channel, not wedge. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Loss of positive convergence invalidates shape. Upside breakout is a valid contrary-direction event, not a hidden successful bearish setup. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: An ordinary ascending channel is the primary near miss. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Rounding bottom

### Identity

`rounding_bottom@1.0.0` | geometric/heuristic_rounding | heuristic | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Rounding bottom describes the following observed structure: Trailing30-bar window split3; slopes first negative, middle near horizontal, last positive beyond shared threshold. Central low in middle third>=2 pre-window ATR below ends; freeze edges at window evaluation. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Trailing30-bar window split3; slopes first negative, middle near horizontal, last positive beyond shared threshold. Central low in middle third>=2 pre-window ATR below ends; freeze edges at window evaluation.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Close below central low before selected neckline/end-rim trigger cancels reversal thesis; historical curvature observation retained.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Still-falling final section cannot be labelled rounded recovery.
- A noisy flat base without curvature and magnitude remains range or ambiguous.

### Chart appearance

- Show Rounding bottom, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Rounding bottom: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `rounding_bottom` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Section slopes-0.4,0,+0.4; ends100 centre96 withATR1 confirms only when final section closes. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Still-falling final section cannot be labelled rounded recovery. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Close below central low before selected neckline/end-rim trigger cancels reversal thesis; historical curvature observation retained. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A noisy flat base without curvature and magnitude remains range or ambiguous. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Rounding top

### Identity

`rounding_top@1.0.0` | geometric/heuristic_rounding | heuristic | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Rounding top describes the following observed structure: Prior_up; fixed trailing formation window30 bars (round_window30 bars, bounded12..100) divided3 sections. Fit section slopes: first>horizontal threshold, middle within it, last<negative threshold; overall central peak in middle third and>=2 pre-window ATR above ends. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Prior_up; fixed trailing formation window30 bars (round_window30 bars, bounded12..100) divided3 sections. Fit section slopes: first>horizontal threshold, middle within it, last<negative threshold; overall central peak in middle third and>=2 pre-window ATR above ends.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Missing final declining section leaves developing; new buffered high beyond central peak cancels reversal thesis.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- All section slopes+0.4 never turn downward.
- Centred smoothing fitted on future prices is prohibited even if it makes the dome clearer.

### Chart appearance

- Show Rounding top, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Rounding top: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `rounding_top` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Three10-bar sections slope+0.4,0,-0.4; endpoints100 and100, centre104 withpre-ATR1 confirms rounding top only at final close. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: All section slopes+0.4 never turn downward. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Missing final declining section leaves developing; new buffered high beyond central peak cancels reversal thesis. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Centred smoothing fitted on future prices is prohibited even if it makes the dome clearer. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Spike-and-channel formation

### Identity

`spike_and_channel@1.0.0` | geometric/heuristic_composite | heuristic | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Spike-and-channel formation describes the following observed structure: A signed impulse>=2 pre-impulse ATR is followed by a same-direction parallel channel with independent pivots. Channel slope magnitude<pole slope magnitude, retracement<=0.5 pole, channel geometry six-bar minimum. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- A signed impulse>=2 pre-impulse ATR is followed by a same-direction parallel channel with independent pivots. Channel slope magnitude<pole slope magnitude, retracement<=0.5 pole, channel geometry six-bar minimum.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Loss of channel fit or retracement>0.5 pole cancels developing class; actual boundary break direction is recorded separately.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- No independent lower channel pivots leaves impulse plus candidate, not complete formation.
- A single large candle plus arbitrary trendline is insufficient.

### Chart appearance

- Show Spike-and-channel formation, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Spike-and-channel formation: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `spike_and_channel` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Pole100 to106 in3 bars,ATR1; later upper107+0.3t lower104+0.3t has slower slope and<=3 retracement, confirms after required pivots. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: No independent lower channel pivots leaves impulse plus candidate, not complete formation. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Loss of channel fit or retracement>0.5 pole cancels developing class; actual boundary break direction is recorded separately. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A single large candle plus arbitrary trendline is insufficient. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Symmetrical triangle

### Identity

`symmetrical_triangle@1.0.0` | geometric/triangle | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Symmetrical triangle describes the following observed structure: Upper slope<negative horizontal threshold and lower slope>positive threshold; width positive and decreasing. Distinct alternating confirmed reactions on both sides and bounded residuals; future intersection lies after current formation. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Upper slope<negative horizontal threshold and lower slope>positive threshold; width positive and decreasing. Distinct alternating confirmed reactions on both sides and bounded residuals; future intersection lies after current formation.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Boundary fit failure or crossing lines before confirmation invalidates shape; expiry before breakout ends eligibility.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Upper110+t and lower90-t diverge, not converge.
- Random tightening candles without independent swings remain unclassified.

### Chart appearance

- Show Symmetrical triangle, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Symmetrical triangle: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `symmetrical_triangle` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Upper110-t, lower90+t, t0..5: width20 to10; all anchors confirmed then later close beyond either frozen boundary triggers observed side. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Upper110+t and lower90-t diverge, not converge. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Boundary fit failure or crossing lines before confirmation invalidates shape; expiry before breakout ends eligibility. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Random tightening candles without independent swings remain unclassified. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Trading range

### Identity

`trading_range@1.0.0` | geometric/range | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Trading range describes the following observed structure: Independent confirmed highs cluster inside upper eps and lows inside lower eps, positive width, both fitted slopes near horizontal and complete interior containment. Minimum two touches per side and six bars. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Independent confirmed highs cluster inside upper eps and lows inside lower eps, positive width, both fitted slopes near horizontal and complete interior containment. Minimum two touches per side and six bars.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Boundary instability before confirmation rejects range; later outside close records break/breakdown and ends inside state.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- One high110 and one low100 without repeated reactions is only a candidate span.
- Flat range does not establish future mean reversion profitability.

### Chart appearance

- Show Trading range, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Trading range: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `trading_range` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Repeated highs110,110.05 lows100,100.04 separated by3+ bars with1ATR departures create bounded range. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: One high110 and one low100 without repeated reactions is only a candidate span. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Boundary instability before confirmation rejects range; later outside close records break/breakdown and ends inside state. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Flat range does not establish future mean reversion profitability. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Triple bottom

### Identity

`triple_bottom@1.0.0` | geometric/multiple_extremes | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Triple bottom describes the following observed structure: Prior_down; three independently confirmed lows within median eps; two rebounds>=1ATR. Neckline=max(two rebound highs), fixed before trigger for conservative upside completion. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Prior_down; three independently confirmed lows within median eps; two rebounds>=1ATR. Neckline=max(two rebound highs), fixed before trigger for conservative upside completion.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Close below lowest defining low minus eps before trigger cancels structure.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Adjacent low candles without independent>=1ATR rebounds do not qualify.
- Triple bottom is not automatically a higher-probability trade than double bottom.

### Chart appearance

- Show Triple bottom, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Triple bottom: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `triple_bottom` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Lows90,90.04,89.98; rebounds95,95.5;ATR2; trigger buffered close>95.5. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Adjacent low candles without independent>=1ATR rebounds do not qualify. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Close below lowest defining low minus eps before trigger cancels structure. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Triple bottom is not automatically a higher-probability trade than double bottom. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Triple top

### Identity

`triple_top@1.0.0` | geometric/multiple_extremes | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Triple top describes the following observed structure: Prior_up; three independent highs within frozen median eps, two troughs each>=1ATR below highs. Neckline is min(two troughs), a conservative fixed support break; separate from line-joining alternative. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Prior_up; three independent highs within frozen median eps, two troughs each>=1ATR below highs. Neckline is min(two troughs), a conservative fixed support break; separate from line-joining alternative.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before trigger buffered close above maximum high cancels top thesis; no claim third test is stronger than second.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Three highs with troughs109.8,109.7 lack required reaction depth.
- A noisy range containing many minor peaks cannot be arbitrarily split into three tops.

### Chart appearance

- Show Triple top, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Triple top: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `triple_top` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Highs110,110.04,109.98; troughs105,104.5;ATR2; structural availability after third high, trigger below104.5-buffer. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Three highs with troughs109.8,109.7 lack required reaction depth. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Before trigger buffered close above maximum high cancels top thesis; no claim third test is stronger than second. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A noisy range containing many minor peaks cannot be arbitrarily split into three tops. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

- [Fidelity: Identifying chart patterns with technical analysis](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/learning-center/Transcript_Chart%20patterns_v2.pdf), accessed 2026-12-11. Evidence: Search result excerpts reviewed; full PDF not yet retrieved. Scope: Classical triangle, wedge and neckline relationships, not Strategy Labs numeric thresholds. Limit: Do not reuse performance assertions or treat conventional breakout confirmation as structural availability.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## V-shaped reversal

### Identity

`v_shaped_reversal@1.0.0` | geometric/heuristic_composite | heuristic | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

V-shaped reversal describes the following observed structure: Two consecutive opposite directional legs each>=2 pre-first-leg ATR, each<=5 bars (leg_max5 bars bounded2..20), second recovers>=0.8 first magnitude (recovery_ratio0.8). Bottom/top variants share signed logic; confirm only after second leg completes. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Confirmed, independent swings on all required boundaries; geometry-specific prior trend/impulse as stated. ATR-based rules require a valid causal ATR scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Two consecutive opposite directional legs each>=2 pre-first-leg ATR, each<=5 bars (leg_max5 bars bounded2..20), second recovers>=0.8 first magnitude (recovery_ratio0.8). Bottom/top variants share signed logic; confirm only after second leg completes.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- CONFIRMED only when the specified structural and contextual evidence is available. For formations a later buffered boundary close is TRIGGERED with the actual observed direction. For event subtypes, the stated sequence completes at its final close. Conventional bias never restricts what direction can be observed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Second leg fails recovery before5-bar limit: expire candidate. Later new low ends bullish thesis, not historical movement facts.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Recovery to97 only0.25 fails0.8 threshold.
- The low candle is not an actionable reversal before recovery evidence arrives.

### Chart appearance

- Show V-shaped reversal, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] V-shaped reversal: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: defining confirmed pivot IDs and availability; normalised boundary slopes/width or declared event sequence; duration and independent touch/residual tests; mandatory prior context when specified.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `v_shaped_reversal` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Pre-ATR1; decline100 to96 in3 bars then rise96 to99.5 in3 bars recovers0.875, completing bottom V at99.5 close. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Recovery to97 only0.25 fails0.8 threshold. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Second leg fails recovery before5-bar limit: expire candidate. Later new low ends bullish thesis, not historical movement facts. Example: the next close violates the stated defining boundary by 2*eps before trigger, or the age reaches maximum_age exactly. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: The low candle is not an actionable reversal before recovery evidence arrives. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..
