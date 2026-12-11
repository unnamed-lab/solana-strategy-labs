# Candlestick specifications

Generated from the versioned catalogue. Read the [universal framework](universal-validity-framework.md) before individual rules. Structural confirmation, later trigger, strategy eligibility and trade outcome are separate facts. All numeric choices are configurable engineering hypotheses.

- [Abandoned baby](#abandoned-baby)
- [Bearish belt hold](#bearish-belt-hold)
- [Bearish engulfing](#bearish-engulfing)
- [Bearish harami](#bearish-harami)
- [Bearish kicker](#bearish-kicker)
- [Bearish outside bar](#bearish-outside-bar)
- [Bearish three-line strike (continuation convention)](#bearish-three-line-strike-continuation-convention)
- [Bullish belt hold](#bullish-belt-hold)
- [Bullish engulfing](#bullish-engulfing)
- [Bullish harami](#bullish-harami)
- [Bullish kicker](#bullish-kicker)
- [Bullish outside bar](#bullish-outside-bar)
- [Bullish three-line strike (continuation convention)](#bullish-three-line-strike-continuation-convention)
- [Dark cloud cover](#dark-cloud-cover)
- [Doji](#doji)
- [Dragonfly doji](#dragonfly-doji)
- [Evening doji star](#evening-doji-star)
- [Evening star](#evening-star)
- [Falling three methods](#falling-three-methods)
- [Gravestone doji](#gravestone-doji)
- [Hammer](#hammer)
- [Hanging man](#hanging-man)
- [Inside bar](#inside-bar)
- [Inverted hammer](#inverted-hammer)
- [Long-legged doji](#long-legged-doji)
- [Marubozu](#marubozu)
- [Mat hold](#mat-hold)
- [Momentum candle](#momentum-candle)
- [Morning doji star](#morning-doji-star)
- [Morning star](#morning-star)
- [Outside bar](#outside-bar)
- [Piercing line](#piercing-line)
- [Pin bar](#pin-bar)
- [Rising three methods](#rising-three-methods)
- [Shooting star](#shooting-star)
- [Spinning top](#spinning-top)
- [Three black crows](#three-black-crows)
- [Three inside down](#three-inside-down)
- [Three inside up](#three-inside-up)
- [Three outside down](#three-outside-down)
- [Three outside up](#three-outside-up)
- [Three white soldiers](#three-white-soldiers)
- [Tweezer bottom](#tweezer-bottom)
- [Tweezer top](#tweezer-top)

## Abandoned baby

### Identity

`abandoned_baby@1.0.0` | candlestick/sequence_3 | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Abandoned baby describes the following observed structure: Middle doji B2/R2<=0.1,R2>0. Bullish first bearish, H2<L1-eps and L3>H2+eps, third bullish C3>M1+eps. Bearish mirrors L2>H1+eps,H3<L2-eps, third C3<M1-eps. Full shadow separation both sides is mandatory strict variant; missing data cannot create these gaps. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 3 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_down for bullish; prior_up for bearish. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Middle doji B2/R2<=0.1,R2>0. Bullish first bearish, H2<L1-eps and L3>H2+eps, third bullish C3>M1+eps. Bearish mirrors L2>H1+eps,H3<L2-eps, third C3<M1-eps. Full shadow separation both sides is mandatory strict variant; missing data cannot create these gaps.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close beyond final extreme in reversal direction. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close beyond final extreme in reversal direction. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- A completed neutral/body-direction candle classification is a historical fact, not an active directional thesis to invalidate. A separately configured subsequent trigger hypothesis may fail its selected opposite extreme. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Middle H100.1 overlaps first low100 and fails isolation regardless doji.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Abandoned baby, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Abandoned baby: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `abandoned_baby` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Bullish: (104,104.2,100,100.2),(99,99.3,98.7,99),(99.8,103.5,99.6,103.3); H2<99.9 and L3>99.4, C3>102.1 after decline. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Middle H100.1 overlaps first low100 and fails isolation regardless doji. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Bearish belt hold

### Identity

`bearish_belt_hold@1.0.0` | candlestick/single_candle | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Bearish belt hold describes the following observed structure: C<O, B/R>=0.7,U/R<=0.1; open near own high. B>=mean(prior20 bodies), period20 engineering scale. No invented opening gap or prior-extreme constraint. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 1 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_up. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- C<O, B/R>=0.7,U/R<=0.1; open near own high. B>=mean(prior20 bodies), period20 engineering scale. No invented opening gap or prior-extreme constraint.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later buffered close below pattern low. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later buffered close below pattern low. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bearish trigger, close above the full pattern high plus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- O102 H103.1 L100 C100.2 has U1.1/R3.1>0.1.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Bearish belt hold, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Bearish belt hold: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `bearish_belt_hold` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: O103 H103.1 L100 C100.2 with prior mean body1 gives bearish near-high open and B2.8. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: O102 H103.1 L100 C100.2 has U1.1/R3.1>0.1. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Bearish engulfing

### Identity

`bearish_engulfing@1.0.0` | candlestick/sequence_2 | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Bearish engulfing describes the following observed structure: C1>O1,C2<O2; second real-body interval contains first inclusively, at least one edge extends>eps; both non-doji. No full-range or opening gap requirement. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 2 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_up. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- C1>O1,C2<O2; second real-body interval contains first inclusively, at least one edge extends>eps; both non-doji. No full-range or opening gap requirement.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close below min(pattern lows). Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close below min(pattern lows). Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bearish trigger, close above the full pattern high plus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Second O101.5 C99 fails to cover upper body edge102.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Bearish engulfing, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Bearish engulfing: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `bearish_engulfing` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Bar1(O100,H102.2,L99.8,C102), bar2(O102,H102.1,L98.8,C99) covers body[100,102] and extends below. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Second O101.5 C99 fails to cover upper body edge102. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Bearish harami

### Identity

`bearish_harami@1.0.0` | candlestick/sequence_2 | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Bearish harami describes the following observed structure: First bullish, second bearish; second body strictly contained by eps, B2<=0.5B1. Full high-low containment is not required. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 2 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_up. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- First bullish, second bearish; second body strictly contained by eps, B2<=0.5B1. Full high-low containment is not required.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later buffered close below first body low O1. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later buffered close below first body low O1. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bearish trigger, close above the full pattern high plus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Second O103 C100.5 B2=2.5 exceeds half first body.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Bearish harami, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Bearish harami: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `bearish_harami` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: First O100 C104; second O103 C102 has B2=1<=2 and body inside[100,104]. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Second O103 C100.5 B2=2.5 exceeds half first body. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Bearish kicker

### Identity

`bearish_kicker@1.0.0` | candlestick/sequence_2 | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Bearish kicker describes the following observed structure: First bullish second bearish; B/R>=0.7 both; O2<O1-eps, second body below first entirely. This strict-gap convention is rare in continuously traded pools, no fabricated gap variant. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 2 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_up. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- First bullish second bearish; B/R>=0.7 both; O2<O1-eps, second body below first entirely. This strict-gap convention is rare in continuously traded pools, no fabricated gap variant.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close below pattern low. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close below pattern low. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bearish trigger, close above the full pattern high plus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Second O103.8 C95.2 overlaps first body, so not strict kicker.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Bearish kicker, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Bearish kicker: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `bearish_kicker` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: First O100 H104 L99.9 C103.8; second O99 H99.1 L95 C95.2 forms separated downward body. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Second O103.8 C95.2 overlaps first body, so not strict kicker. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Bearish outside bar

### Identity

`bearish_outside_bar@1.0.0` | candlestick/sequence_2 | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Bearish outside bar describes the following observed structure: Outside-bar range condition plus C2<O2 and C2<L1-eps, strict directional-close engineering convention. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 2 contiguous closed candles with valid positive-range OHLC. Context before the first candle: none. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Outside-bar range condition plus C2<O2 and C2<L1-eps, strict directional-close engineering convention.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close below full pattern low. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close below full pattern low. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bearish trigger, close above the full pattern high plus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Same range C99 stays above prior low, so not this directional variant.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Bearish outside bar, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Bearish outside bar: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `bearish_outside_bar` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Prior H102 L98; current O101 H103 L96 C96.5 is bearish and below97.9 threshold. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Same range C99 stays above prior low, so not this directional variant. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Bearish three-line strike (continuation convention)

### Identity

`bearish_three_line_strike@1.0.0` | candlestick/sequence_4 | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Bearish three-line strike (continuation convention) describes the following observed structure: First3 bearish B/R>=0.7, descending closes, opens2/3 inside previous bodies. Fourth bullish O4<L3-eps and C4>O1+eps wipes all3 bodies. Bearish is prior-trend continuation naming; no profitable direction inferred. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 4 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_down. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- First3 bearish B/R>=0.7, descending closes, opens2/3 inside previous bodies. Fourth bullish O4<L3-eps and C4>O1+eps wipes all3 bodies. Bearish is prior-trend continuation naming; no profitable direction inferred.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 4 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: separate later close below strike candle low for explicit bearish continuation confirmation. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 4 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: separate later close below strike candle low for explicit bearish continuation confirmation. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bearish trigger, close above the full pattern high plus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Fourth C103.5 does not exceed first open104.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Bearish three-line strike (continuation convention), defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Bearish three-line strike (continuation convention): [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `bearish_three_line_strike` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: First bodies104->102,103->101,102->100 with L3=99.9; fourth O99.5 C104.5 range[99.4,104.6]. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Fourth C103.5 does not exceed first open104. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [thinkorswim: ThreeLineStrike](https://toslc.thinkorswim.com/center/reference/Patterns/candlestick-patterns-library/bearish-and-bullish/ThreeLineStrike), accessed 2026-12-11. Evidence: Full HTML page retrieved and reviewed. Scope: Four-candle continuation naming convention with the fourth candle reversing the first three bodies. Limit: No profitability inference; a different sign convention must use a separate definition version.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Bullish belt hold

### Identity

`bullish_belt_hold@1.0.0` | candlestick/single_candle | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Bullish belt hold describes the following observed structure: C>O, B/R>=0.7, D/R<=0.1; require opening near own low, not necessarily prior low. Body length>=mean(prior20 bodies), body_mean_period20 bars (engineering long-body filter). No gap mandatory. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 1 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_down. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- C>O, B/R>=0.7, D/R<=0.1; require opening near own low, not necessarily prior low. Body length>=mean(prior20 bodies), body_mean_period20 bars (engineering long-body filter). No gap mandatory.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later buffered close above pattern high. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later buffered close above pattern high. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bullish trigger, close below the full pattern low minus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- O101 H103 L99.9 C102.8 has D1.1/R3.1>0.1 and fails.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Bullish belt hold, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Bullish belt hold: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `bullish_belt_hold` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: O100 H103 L99.9 C102.8, prior body mean1: B2.8>=1,D0.1/R3.1 qualifies after decline. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: O101 H103 L99.9 C102.8 has D1.1/R3.1>0.1 and fails. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Bullish engulfing

### Identity

`bullish_engulfing@1.0.0` | candlestick/sequence_2 | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Bullish engulfing describes the following observed structure: C1<O1, C2>O2; second body lower<=first body lower and upper>=first upper; at least one containment edge extends by>eps. Equality of an opening edge is allowed for continuous candles. Wicks need not engulf; no gap requirement. Both bodies non-doji under B/R>0.1. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 2 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_down. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- C1<O1, C2>O2; second body lower<=first body lower and upper>=first upper; at least one containment edge extends by>eps. Equality of an opening edge is allowed for continuous candles. Wicks need not engulf; no gap requirement. Both bodies non-doji under B/R>0.1.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close above max(pattern highs). Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close above max(pattern highs). Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bullish trigger, close below the full pattern low minus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Bar2 O100.5 C103 does not cover first body's100 lower edge.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Bullish engulfing, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Bullish engulfing: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `bullish_engulfing` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Bar1(O102,H102.2,L99.8,C100), bar2(O100,H103.2,L99.9,C103): shared opening/close edge allowed and upper extends1>eps. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Bar2 O100.5 C103 does not cover first body's100 lower edge. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Bullish harami

### Identity

`bullish_harami@1.0.0` | candlestick/sequence_2 | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Bullish harami describes the following observed structure: First bearish, second bullish; second real body strictly inside first by eps, B2<=0.5B1 (harami_ratio0.5 ratio engineering contraction). High/low wicks can extend outside; record body-only definition explicitly. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 2 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_down. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- First bearish, second bullish; second real body strictly inside first by eps, B2<=0.5B1 (harami_ratio0.5 ratio engineering contraction). High/low wicks can extend outside; record body-only definition explicitly.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later buffered close above first body high O1. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later buffered close above first body high O1. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bullish trigger, close below the full pattern low minus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Second O101 C103.5 has B2=2.5>0.5*4 despite containment.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Bullish harami, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Bullish harami: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `bullish_harami` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: First O104 C100 H104.2 L99.8; second O101 C102 H104.5 L100.8: body[101,102] inside, B1=4,B2=1. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Second O101 C103.5 has B2=2.5>0.5*4 despite containment. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Bullish kicker

### Identity

`bullish_kicker@1.0.0` | candlestick/sequence_2 | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Bullish kicker describes the following observed structure: First bearish and second bullish, both B/R>=0.7; strict body gap O2>O1+eps and entire second body above first body. No continuous-market automatic fallback: absent body gap is no match. A gap-relaxed reversal must have a separate version/name. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 2 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_down. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- First bearish and second bullish, both B/R>=0.7; strict body gap O2>O1+eps and entire second body above first body. No continuous-market automatic fallback: absent body gap is no match. A gap-relaxed reversal must have a separate version/name.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close above pattern high. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close above pattern high. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bullish trigger, close below the full pattern low minus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Second O100.2 C108.8 overlaps first body and is not strict kicker.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Bullish kicker, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Bullish kicker: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `bullish_kicker` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: First O104 H104.2 L100 C100.2; second O105 H109 L104.9 C108.8 has bullish body entirely above104. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Second O100.2 C108.8 overlaps first body and is not strict kicker. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Bullish outside bar

### Identity

`bullish_outside_bar@1.0.0` | candlestick/sequence_2 | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Bullish outside bar describes the following observed structure: Outside-bar full-range condition plus C2>O2 and C2>H1+eps. This is a chosen strict directional-close variant, not all green outside candles. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 2 contiguous closed candles with valid positive-range OHLC. Context before the first candle: none. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Outside-bar full-range condition plus C2>O2 and C2>H1+eps. This is a chosen strict directional-close variant, not all green outside candles.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close above full pattern high. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close above full pattern high. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bullish trigger, close below the full pattern low minus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Same range with C101 is neutral outside shape but fails directional close.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Bullish outside bar, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Bullish outside bar: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `bullish_outside_bar` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Prior H102 L98; current O99 H104 L97 C103.5 is bullish and closes beyond102+eps. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Same range with C101 is neutral outside shape but fails directional close. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Bullish three-line strike (continuation convention)

### Identity

`bullish_three_line_strike@1.0.0` | candlestick/sequence_4 | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Bullish three-line strike (continuation convention) describes the following observed structure: First3 bullish long B/R>=0.7, increasing closes, opens2/3 inside prior bodies. Fourth bearish O4>H3+eps and C4<O1-eps wipes prior3 bodies. Bullish refers to conventional preceding-trend continuation, NOT fourth candle colour or empirical outcome. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 4 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_up. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- First3 bullish long B/R>=0.7, increasing closes, opens2/3 inside prior bodies. Fourth bearish O4>H3+eps and C4<O1-eps wipes prior3 bodies. Bullish refers to conventional preceding-trend continuation, NOT fourth candle colour or empirical outcome.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 4 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: separate later close above strike candle high for explicit bullish continuation confirmation. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 4 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: separate later close above strike candle high for explicit bullish continuation confirmation. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bullish trigger, close below the full pattern low minus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Fourth C100.5 does not wipe first open100 and fails.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Bullish three-line strike (continuation convention), defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Bullish three-line strike (continuation convention): [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `bullish_three_line_strike` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: First bodies100->102,101->103,102->104 with H3=104.1; fourth O104.5 C99.5 valid range[99.3,104.6]. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Fourth C100.5 does not wipe first open100 and fails. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [thinkorswim: ThreeLineStrike](https://toslc.thinkorswim.com/center/reference/Patterns/candlestick-patterns-library/bearish-and-bullish/ThreeLineStrike), accessed 2026-12-11. Evidence: Full HTML page retrieved and reviewed. Scope: Four-candle continuation naming convention with the fourth candle reversing the first three bodies. Limit: No profitability inference; a different sign convention must use a separate definition version.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Dark cloud cover

### Identity

`dark_cloud_cover@1.0.0` | candlestick/sequence_2 | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Dark cloud cover describes the following observed structure: First bullish, second bearish. Continuous O2>=C1-eps; strict_gap O2>H1+eps. O1+eps<C2<M1-eps where M1=(O1+C1)/2. No forced classification into engulfing near the edge. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 2 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_up. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- First bullish, second bearish. Continuous O2>=C1-eps; strict_gap O2>H1+eps. O1+eps<C2<M1-eps where M1=(O1+C1)/2. No forced classification into engulfing near the edge.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close below full pattern low. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close below full pattern low. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bearish trigger, close above the full pattern high plus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- C102.2 remains above102-eps and fails.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Dark cloud cover, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Dark cloud cover: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `dark_cloud_cover` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: First O100 C104 H104.2 L99.8; second O104 H104.3 L100.8 C101 clears midpoint102 downward. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: C102.2 remains above102-eps and fails. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Doji

### Identity

`doji@1.0.0` | candlestick/single_candle | operational | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Doji describes the following observed structure: R>0 and B/R<=doji_body_ratio=0.1 inclusive. Do not require trend or ATR for basic shape. Long-legged/dragonfly/gravestone are additional feature subtypes, not independent trade signals. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 1 contiguous closed candles with valid positive-range OHLC. Context before the first candle: none. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- R>0 and B/R<=doji_body_ratio=0.1 inclusive. Do not require trend or ATR for basic shape. Long-legged/dragonfly/gravestone are additional feature subtypes, not independent trade signals.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: none standalone; a separately configured parent directional condition is required. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: none standalone; a separately configured parent directional condition is required. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- A completed neutral/body-direction candle classification is a historical fact, not an active directional thesis to invalidate. A separately configured subsequent trigger hypothesis may fail its selected opposite extreme. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- O100 H101 L99 C100.5: B/R0.25 fails. R0 is unavailable, not division-by-zero doji.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Doji, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Doji: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `doji` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: O100 H101 L99 C100.1: B/R0.05 qualifies. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: O100 H101 L99 C100.5: B/R0.25 fails. R0 is unavailable, not division-by-zero doji. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Dragonfly doji

### Identity

`dragonfly_doji@1.0.0` | candlestick/single_candle | operational | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Dragonfly doji describes the following observed structure: B/R<=0.1, U/R<=0.1, D/R>=0.6 (dominant_doji_wick0.6 ratio, engineering asymmetry floor); near-high body. Any bullish reversal hypothesis additionally requires prior_down and its own trigger, not geometry alone. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 1 contiguous closed candles with valid positive-range OHLC. Context before the first candle: none. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- B/R<=0.1, U/R<=0.1, D/R>=0.6 (dominant_doji_wick0.6 ratio, engineering asymmetry floor); near-high body. Any bullish reversal hypothesis additionally requires prior_down and its own trigger, not geometry alone.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: none from neutral shape; optionally later high break with explicit bullish context. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: none from neutral shape; optionally later high break with explicit bullish context. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- A completed neutral/body-direction candle classification is a historical fact, not an active directional thesis to invalidate. A separately configured subsequent trigger hypothesis may fail its selected opposite extreme. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- O100 H102 L98 C100 gives equal wicks, not dragonfly.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Dragonfly doji, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Dragonfly doji: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `dragonfly_doji` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: O100 H100.1 L97 C100.05: D/R0.968 and U/R0.016 qualifies geometry regardless trend. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: O100 H102 L98 C100 gives equal wicks, not dragonfly. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Evening doji star

### Identity

`evening_doji_star@1.0.0` | candlestick/sequence_3 | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Evening doji star describes the following observed structure: Evening-star context/first-third tests, middle B2/R2<=0.1 with positive range. Pin gap/continuous variant; no invented gap or independent ATR range floor. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 3 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_up. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Evening-star context/first-third tests, middle B2/R2<=0.1 with positive range. Pin gap/continuous variant; no invented gap or independent ATR range floor.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close below final-candle low. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close below final-candle low. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bearish trigger, close above the full pattern high plus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Middle body0.4 on range1 exceeds doji0.1 cap.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Evening doji star, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Evening doji star: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `evening_doji_star` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: (100,104.2,99.8,104),(104,104.5,103.5,104),(104,104.1,100.5,100.7) recovers below102-buffer. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Middle body0.4 on range1 exceeds doji0.1 cap. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Evening star

### Identity

`evening_star@1.0.0` | candlestick/sequence_3 | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Evening star describes the following observed structure: First bullish B1/R1>=0.7; middle B2<=0.5B1 and B2/R2<=0.3; third bearish B3/R3>=0.7 and C3<M1-eps. Continuous middle-body midpoint>=C1-eps, strict_gap body separations explicitly recorded. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 3 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_up. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- First bullish B1/R1>=0.7; middle B2<=0.5B1 and B2/R2<=0.3; third bearish B3/R3>=0.7 and C3<M1-eps. Continuous middle-body midpoint>=C1-eps, strict_gap body separations explicitly recorded.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close below final-candle low. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close below final-candle low. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bearish trigger, close above the full pattern high plus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Third C102.5 is not below midpoint-buffer.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Evening star, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Evening star: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `evening_star` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: (100,104.2,99.8,104),(104,105,103.8,104.2),(104.2,104.3,100.5,100.7) clears midpoint102 downward. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Third C102.5 is not below midpoint-buffer. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Falling three methods

### Identity

`falling_three_methods@1.0.0` | candlestick/sequence_5 | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Falling three methods describes the following observed structure: First bearish B1/R1>=0.7, middle3 bodies<=0.5B1 and ranges contained in first range; fifth bearish C5<L1-eps. No favourable intrabar ordering inferred. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 5 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_down. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- First bearish B1/R1>=0.7, middle3 bodies<=0.5B1 and ranges contained in first range; fifth bearish C5<L1-eps. No favourable intrabar ordering inferred.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 5 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close below final low. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 5 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close below final low. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bearish trigger, close above the full pattern high plus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Pause H104.5 exceeds104.2 and invalidates defining containment.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Falling three methods, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Falling three methods: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `falling_three_methods` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: First O104 H104.2 L100 C100.2; three pauses inside[100,104.2] bodies0.5; fifth O101 H101.1 L98.8 C99. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Pause H104.5 exceeds104.2 and invalidates defining containment. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Gravestone doji

### Identity

`gravestone_doji@1.0.0` | candlestick/single_candle | operational | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Gravestone doji describes the following observed structure: B/R<=0.1, D/R<=0.1, U/R>=0.6, mirror of dragonfly. Near-low open/close is neutral geometry; bearish context requires explicit prior_up. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 1 contiguous closed candles with valid positive-range OHLC. Context before the first candle: none. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- B/R<=0.1, D/R<=0.1, U/R>=0.6, mirror of dragonfly. Near-low open/close is neutral geometry; bearish context requires explicit prior_up.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: none standalone; optional later low break after explicit bearish context. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: none standalone; optional later low break after explicit bearish context. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- A completed neutral/body-direction candle classification is a historical fact, not an active directional thesis to invalidate. A separately configured subsequent trigger hypothesis may fail its selected opposite extreme. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Equal upper/lower shadows do not meet dominant upper wick floor.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Gravestone doji, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Gravestone doji: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `gravestone_doji` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: O100 H103 L99.9 C99.95 gives U3/R3.1 and D0.05/R. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Equal upper/lower shadows do not meet dominant upper wick floor. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Hammer

### Identity

`hammer@1.0.0` | candlestick/single_candle | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Hammer describes the following observed structure: 0.1<B/R<=0.3, D>=2B, U/R<=0.1, max(O,C)>=H-0.3R. Non-doji small body near high; share geometry with hanging man, context differs. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 1 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_down. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- 0.1<B/R<=0.3, D>=2B, U/R<=0.1, max(O,C)>=H-0.3R. Non-doji small body near high; share geometry with hanging man, context differs.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later close>pattern_high*(1+b/100). Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later close>pattern_high*(1+b/100). Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bullish trigger, close below the full pattern low minus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- O100 H101 L99 C100.5 has U/R0.25>0.1, so reject despite D=2B equality.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Hammer, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Hammer: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `hammer` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: O100 H100.7 L97 C100.6: B0.6/R3.7=0.162, D3>=1.2, U0.1/R=0.027 under prior_down. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: O100 H101 L99 C100.5 has U/R0.25>0.1, so reject despite D=2B equality. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Hanging man

### Identity

`hanging_man@1.0.0` | candlestick/single_candle | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Hanging man describes the following observed structure: Same lower-wick shape as hammer: 0.1<B/R<=0.3, D>=2B, U/R<=0.1, body in upper30% of range. Prior advance is mandatory for this contextual label. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 1 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_up. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Same lower-wick shape as hammer: 0.1<B/R<=0.3, D>=2B, U/R<=0.1, body in upper30% of range. Prior advance is mandatory for this contextual label.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later close<pattern_low*(1-b/100). Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later close<pattern_low*(1-b/100). Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bearish trigger, close above the full pattern high plus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Same shape after prior_down is hammer, not hanging man.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Hanging man, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Hanging man: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `hanging_man` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: O100 H100.7 L97 C100.6 gives lower wick3 and body0.6 after prior_up. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Same shape after prior_down is hammer, not hanging man. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Inside bar

### Identity

`inside_bar@1.0.0` | candlestick/sequence_2 | operational | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Inside bar describes the following observed structure: H2<=H1,L2>=L1 and at least one edge strictly inside by>eps. Mother R1>0,current R2>0. Equal duplicate ranges fail; optional compression-ratio filter must be a separate explicit condition, not hidden default. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 2 contiguous closed candles with valid positive-range OHLC. Context before the first candle: none. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- H2<=H1,L2>=L1 and at least one edge strictly inside by>eps. Mother R1>0,current R2>0. Equal duplicate ranges fail; optional compression-ratio filter must be a separate explicit condition, not hidden default.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later buffered close above mother high or below mother low, direction observed. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later buffered close above mother high or below mother low, direction observed. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- A completed neutral/body-direction candle classification is a historical fact, not an active directional thesis to invalidate. A separately configured subsequent trigger hypothesis may fail its selected opposite extreme. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Current H102.3 L99 exceeds mother high; equal[98,102] is duplicate range not strict-enough inside.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Inside bar, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Inside bar: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `inside_bar` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Mother[98,102], current[99,101] is inside, any body colour. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Current H102.3 L99 exceeds mother high; equal[98,102] is duplicate range not strict-enough inside. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Inverted hammer

### Identity

`inverted_hammer@1.0.0` | candlestick/single_candle | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Inverted hammer describes the following observed structure: 0.1<B/R<=0.3, U>=2B, D/R<=0.1, min(O,C)<=L+0.3R. Upper-wick geometry shared with shooting star, contextual name differs. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 1 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_down. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- 0.1<B/R<=0.3, U>=2B, D/R<=0.1, min(O,C)<=L+0.3R. Upper-wick geometry shared with shooting star, contextual name differs.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later close>pattern_high*(1+b/100). Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later close>pattern_high*(1+b/100). Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bullish trigger, close below the full pattern low minus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Same geometry with prior_up is shooting-star context, not inverted hammer.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Inverted hammer, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Inverted hammer: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `inverted_hammer` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: O100 H103.7 L99.9 C100.6 gives B0.6 R3.8, U3.1 D0.1 under prior_down. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Same geometry with prior_up is shooting-star context, not inverted hammer. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Long-legged doji

### Identity

`long_legged_doji@1.0.0` | candlestick/single_candle | operational | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Long-legged doji describes the following observed structure: Doji B/R<=0.1; U/R>=0.3 and D/R>=0.3 (wick_share0.3 ratio, engineering symmetric-shadow floor); R>=1.5*ATR_before_candle (range_floor1.5ATR, needs prior warm-up). Body midpoint within0.15R of range midpoint (centre_tol0.15 ratio). It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 1 contiguous closed candles with valid positive-range OHLC. Context before the first candle: none. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Doji B/R<=0.1; U/R>=0.3 and D/R>=0.3 (wick_share0.3 ratio, engineering symmetric-shadow floor); R>=1.5*ATR_before_candle (range_floor1.5ATR, needs prior warm-up). Body midpoint within0.15R of range midpoint (centre_tol0.15 ratio).

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: none standalone; optional later boundary cross is separate strategy semantics. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: none standalone; optional later boundary cross is separate strategy semantics. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- A completed neutral/body-direction candle classification is a historical fact, not an active directional thesis to invalidate. A separately configured subsequent trigger hypothesis may fail its selected opposite extreme. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Same OHLC with pre-ATR4 fails R>=6 despite doji shape.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Long-legged doji, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Long-legged doji: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `long_legged_doji` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: O100 H102 L98 C100.1, pre-ATR2: R4>=3, U1.9/R0.475,D2/R0.5, midpoint offset0.05<=0.6. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Same OHLC with pre-ATR4 fails R>=6 despite doji shape. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Marubozu

### Identity

`marubozu@1.0.0` | candlestick/single_candle | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Marubozu describes the following observed structure: B/R>=0.9, U/R<=0.05,D/R<=0.05 (near_shaven_wick0.05 ratio and body_share0.9 engineering noise-tolerant variant). Exact shaven subtype requires U=D=0. Persist exact versus near_shaven variant; R>0. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 1 contiguous closed candles with valid positive-range OHLC. Context before the first candle: none. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- B/R>=0.9, U/R<=0.05,D/R<=0.05 (near_shaven_wick0.05 ratio and body_share0.9 engineering noise-tolerant variant). Exact shaven subtype requires U=D=0. Persist exact versus near_shaven variant; R>0.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later close beyond pattern extreme in body direction; not automatic continuation. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later close beyond pattern extreme in body direction; not automatic continuation. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- A completed neutral/body-direction candle classification is a historical fact, not an active directional thesis to invalidate. A separately configured subsequent trigger hypothesis may fail its selected opposite extreme. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- O100 H103 L99 C102 has U1,D1 and B/R0.5, fails.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Marubozu, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Marubozu: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `marubozu` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: O100 H103 L100 C103 has exact zero shadows and bullish body. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: O100 H103 L99 C102 has U1,D1 and B/R0.5, fails. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Mat hold

### Identity

`mat_hold@1.0.0` | candlestick/sequence_5 | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Mat hold describes the following observed structure: First bullish B1/R1>=0.7; second small bearish B2<=0.5B1 with body gap min(O2,C2)>C1+eps. Next2 small pauses allow lows into upper half first body but never below M1-eps; fifth bullish C5>max(H1..H4)+eps. Strict body-gap convention only; no automatic continuous fallback. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 5 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_up. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- First bullish B1/R1>=0.7; second small bearish B2<=0.5B1 with body gap min(O2,C2)>C1+eps. Next2 small pauses allow lows into upper half first body but never below M1-eps; fifth bullish C5>max(H1..H4)+eps. Strict body-gap convention only; no automatic continuous fallback.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 5 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close above final high. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 5 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close above final high. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bullish trigger, close below the full pattern low minus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- A pause low101 is below first midpoint102-eps, fails shallow pullback.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Mat hold, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Mat hold: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `mat_hold` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: First O100 C104 H104.2 L99.8; second O105 C104.6 H105.2 L104.5; pauses lows103.5,103 bodies0.4; fifth O104 C105.6 H105.7 L103.9 clears105.2+eps. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: A pause low101 is below first midpoint102-eps, fails shallow pullback. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Momentum candle

### Identity

`momentum_candle@1.0.0` | candlestick/single_candle | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Momentum candle describes the following observed structure: B/R>=0.7, B>=1.5*ATR_before_candle (momentum_body1.5ATR engineering displacement floor); close in body-direction extreme20% of range (close_fraction0.8 ratio). Record sign and prior regime, do not force continuation interpretation. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 1 contiguous closed candles with valid positive-range OHLC. Context before the first candle: none. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- B/R>=0.7, B>=1.5*ATR_before_candle (momentum_body1.5ATR engineering displacement floor); close in body-direction extreme20% of range (close_fraction0.8 ratio). Record sign and prior regime, do not force continuation interpretation.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close beyond final extreme in body direction. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close beyond final extreme in body direction. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- A completed neutral/body-direction candle classification is a historical fact, not an active directional thesis to invalidate. A separately configured subsequent trigger hypothesis may fail its selected opposite extreme. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- C101.9 B1.9<3 fails even if candle appears large on chart zoom.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Momentum candle, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Momentum candle: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `momentum_candle` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: O100 H103.4 L99.9 C103.2 with pre-ATR2: B3.2>=3 and close fraction3.3/3.5=0.943. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: C101.9 B1.9<3 fails even if candle appears large on chart zoom. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Morning doji star

### Identity

`morning_doji_star@1.0.0` | candlestick/sequence_3 | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Morning doji star describes the following observed structure: Morning-star rules with middle B2/R2<=0.1 replacing small-body bound; R2>0. No inherited long-legged ATR floor. Continuous or strict body-gap variant pinned as for morning star. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 3 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_down. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Morning-star rules with middle B2/R2<=0.1 replacing small-body bound; R2>0. No inherited long-legged ATR floor. Continuous or strict body-gap variant pinned as for morning star.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close above final-candle high. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close above final-candle high. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bullish trigger, close below the full pattern low minus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Middle O100 C100.4 H100.5 L99.5 gives B/R0.4, not doji.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Morning doji star, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Morning doji star: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `morning_doji_star` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: (104,104.2,99.8,100),(100,100.5,99.5,100),(100,103.5,99.9,103.3) gives true doji and recovery>102+eps. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Middle O100 C100.4 H100.5 L99.5 gives B/R0.4, not doji. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Morning star

### Identity

`morning_star@1.0.0` | candlestick/sequence_3 | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Morning star describes the following observed structure: First bearish B1/R1>=0.7; middle B2<=0.5B1 and B2/R2<=0.3; third bullish B3/R3>=0.7 and C3>M1+eps. Continuous variant middle-body midpoint<=C1+eps; strict gap requires its body below first body and third body above middle byeps. No full-shadow isolation required except abandoned baby. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 3 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_down. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- First bearish B1/R1>=0.7; middle B2<=0.5B1 and B2/R2<=0.3; third bullish B3/R3>=0.7 and C3>M1+eps. Continuous variant middle-body midpoint<=C1+eps; strict gap requires its body below first body and third body above middle byeps. No full-shadow isolation required except abandoned baby.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close above final-candle high. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close above final-candle high. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bullish trigger, close below the full pattern low minus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Third C101.5 fails first midpoint102 even if bullish.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Morning star, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Morning star: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `morning_star` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: (O,H,L,C): (104,104.2,99.8,100),(100,100.2,99,99.8),(99.8,103.5,99.7,103.3); body recovery clears102+eps. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Third C101.5 fails first midpoint102 even if bullish. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Outside bar

### Identity

`outside_bar@1.0.0` | candlestick/sequence_2 | operational | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Outside bar describes the following observed structure: H2>H1+eps and L2<L1-eps, using full ranges. Body colour/close half is reported but does not assign direction. No hidden body-engulfing requirement. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 2 contiguous closed candles with valid positive-range OHLC. Context before the first candle: none. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- H2>H1+eps and L2<L1-eps, using full ranges. Body colour/close half is reported but does not assign direction. No hidden body-engulfing requirement.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: none standalone; an explicit later high/low close-cross can be selected. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: none standalone; an explicit later high/low close-cross can be selected. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- A completed neutral/body-direction candle classification is a historical fact, not an active directional thesis to invalidate. A separately configured subsequent trigger hypothesis may fail its selected opposite extreme. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Current H103 L98.5 does not break the prior low98.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Outside bar, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Outside bar: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `outside_bar` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Prior H102 L98; current H103 L97, O99 C101 covers both extremes. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Current H103 L98.5 does not break the prior low98. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Piercing line

### Identity

`piercing_line@1.0.0` | candlestick/sequence_2 | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Piercing line describes the following observed structure: First bearish, second bullish. Continuous variant O2<=C1+eps; strict_gap variant O2<L1-eps. First body midpoint M1; M1+eps<C2<O1-eps. Record variant, never manufacture gap. Equality at midpoint fails; engulfing classified separately if C2 covers O1. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 2 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_down. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- First bearish, second bullish. Continuous variant O2<=C1+eps; strict_gap variant O2<L1-eps. First body midpoint M1; M1+eps<C2<O1-eps. Record variant, never manufacture gap. Equality at midpoint fails; engulfing classified separately if C2 covers O1.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close above full pattern high. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close above full pattern high. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bullish trigger, close below the full pattern low minus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Second C101.8 does not clear midpoint102+eps.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Piercing line, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Piercing line: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `piercing_line` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: First O104 H104.2 L99.8 C100; second O100 H103.2 L99.7 C103 meets continuous midpoint>102.1 without gap. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Second C101.8 does not clear midpoint102+eps. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Pin bar

### Identity

`pin_bar@1.0.0` | candlestick/single_candle | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Pin bar describes the following observed structure: Dominant wick/R>=2/3, opposite wick/R<=0.1 and B/R<=0.3, R>0. pin_wick_share2/3 ratio is explicit engineering dominance threshold. Lower-wick or upper-wick side reported without automatic trend-specific reversal label. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 1 contiguous closed candles with valid positive-range OHLC. Context before the first candle: none. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Dominant wick/R>=2/3, opposite wick/R<=0.1 and B/R<=0.3, R>0. pin_wick_share2/3 ratio is explicit engineering dominance threshold. Lower-wick or upper-wick side reported without automatic trend-specific reversal label.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later close beyond opposite pattern extreme from dominant wick; context selected separately. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later close beyond opposite pattern extreme from dominant wick; context selected separately. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- A completed neutral/body-direction candle classification is a historical fact, not an active directional thesis to invalidate. A separately configured subsequent trigger hypothesis may fail its selected opposite extreme. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- O100 H102 L98 C100 gives two equal wicks0.5R and no dominant side.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Pin bar, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Pin bar: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `pin_bar` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: O100 H100.5 L97 C100.3 gives D/R0.857, U/R0.057, B/R0.086; lower-wick subtype even though doji-like. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: O100 H102 L98 C100 gives two equal wicks0.5R and no dominant side. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Rising three methods

### Identity

`rising_three_methods@1.0.0` | candlestick/sequence_5 | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Rising three methods describes the following observed structure: First bullish long body B1/R1>=0.7; middle3 each B<=0.5B1 and full ranges inside first range inclusively; fifth bullish C5>H1+eps. Countertrend middle colours optional but recorded. Five-candle convention not variable-length without new parameter version. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 5 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_up. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- First bullish long body B1/R1>=0.7; middle3 each B<=0.5B1 and full ranges inside first range inclusively; fifth bullish C5>H1+eps. Countertrend middle colours optional but recorded. Five-candle convention not variable-length without new parameter version.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 5 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional subsequent buffered close above final high; fifth close is already formation continuation evidence. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 5 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional subsequent buffered close above final high; fifth close is already formation continuation evidence. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bullish trigger, close below the full pattern low minus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Any middle L99.5 falls below first L99.8 and fails containment.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Rising three methods, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Rising three methods: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `rising_three_methods` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: First O100 H104 L99.8 C103.8; middle ranges[101,103.5],[100.5,103],[100.8,103.2] bodies0.5; fifth O103 H105 L102.9 C104.8. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Any middle L99.5 falls below first L99.8 and fails containment. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Shooting star

### Identity

`shooting_star@1.0.0` | candlestick/single_candle | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Shooting star describes the following observed structure: 0.1<B/R<=0.3, U>=2B, D/R<=0.1, body in lower30% of range; share shape with inverted hammer. No additional new10-bar high requirement is imposed. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 1 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_up. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- 0.1<B/R<=0.3, U>=2B, D/R<=0.1, body in lower30% of range; share shape with inverted hammer. No additional new10-bar high requirement is imposed.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later close<pattern_low*(1-b/100). Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later close<pattern_low*(1-b/100). Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bearish trigger, close above the full pattern high plus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Same shape after prior_down is inverted hammer; long lower wick instead of upper fails.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Shooting star, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Shooting star: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `shooting_star` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: O100 H103.7 L99.9 C100.6 after prior_up: U3.1, B0.6, D0.1. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Same shape after prior_down is inverted hammer; long lower wick instead of upper fails. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Spinning top

### Identity

`spinning_top@1.0.0` | candlestick/single_candle | operational | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Spinning top describes the following observed structure: doji_body_ratio<B/R<=small_body_ratio=0.3; U>B and D>B strictly. Exclude doji-shaped candles from this subtype so shape aliases do not double-count evidence. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 1 contiguous closed candles with valid positive-range OHLC. Context before the first candle: none. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- doji_body_ratio<B/R<=small_body_ratio=0.3; U>B and D>B strictly. Exclude doji-shaped candles from this subtype so shape aliases do not double-count evidence.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: none standalone; direction requires a parent rule. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 1 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: none standalone; direction requires a parent rule. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- A completed neutral/body-direction candle classification is a historical fact, not an active directional thesis to invalidate. A separately configured subsequent trigger hypothesis may fail its selected opposite extreme. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- O100 H101.2 L98.8 C100.1 is doji by B/R0.042, not this subtype.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Spinning top, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Spinning top: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `spinning_top` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: O100 H101.2 L98.8 C100.4: B/R0.167, U0.8>B0.4 and D1.2>B. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: O100 H101.2 L98.8 C100.1 is doji by B/R0.042, not this subtype. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Three black crows

### Identity

`three_black_crows@1.0.0` | candlestick/sequence_3 | operational | conventional bias: bearish | status: **specification_only**. Aliases: three declining soldiers.

### What it represents

Three black crows describes the following observed structure: All C<O, B/R>=0.7, D/R<=0.1; closes decrease by>eps. Opens2/3 inclusively within previous bodies. Alias three declining soldiers is descriptive, not separate evidence. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 3 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_up or explicitly recorded neutral base. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- All C<O, B/R>=0.7, D/R<=0.1; closes decrease by>eps. Opens2/3 inclusively within previous bodies. Alias three declining soldiers is descriptive, not separate evidence.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close below final low. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close below final low. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bearish trigger, close above the full pattern high plus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Second O104.5 lies above prior body high104 and fails.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Three black crows, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Three black crows: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `three_black_crows` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: (104,104.1,101.9,102),(103,103.1,100.8,101),(102,102.1,99.8,100) gives falling closes and long bodies. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Second O104.5 lies above prior body high104 and fails. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Three inside down

### Identity

`three_inside_down@1.0.0` | candlestick/sequence_3 | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Three inside down describes the following observed structure: First two satisfy bearish harami; third bearish C3<O1-eps. Body-only containment for initial harami, full pattern extremes for later risk reference. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 3 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_up. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- First two satisfy bearish harami; third bearish C3<O1-eps. Body-only containment for initial harami, full pattern extremes for later risk reference.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close below final low. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close below final low. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bearish trigger, close above the full pattern high plus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- C3=100.2 fails below100-eps.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Three inside down, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Three inside down: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `three_inside_down` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: O1=100 C1=104; O2=103 C2=102; O3=102 C3=99.7 with valid ranges completes. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: C3=100.2 fails below100-eps. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Three inside up

### Identity

`three_inside_up@1.0.0` | candlestick/sequence_3 | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Three inside up describes the following observed structure: First two satisfy bullish harami body containment/contraction; third bullish close>first O1+eps. Third body need not exceed an arbitrary ATR floor; preserve actual continuation evidence. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 3 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_down. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- First two satisfy bullish harami body containment/contraction; third bullish close>first O1+eps. Third body need not exceed an arbitrary ATR floor; preserve actual continuation evidence.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close above final high. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close above final high. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bullish trigger, close below the full pattern low minus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- C3=103.8 does not exceed104+eps.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Three inside up, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Three inside up: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `three_inside_up` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: O1=104 C1=100; O2=101 C2=102; O3=102 C3=104.3 with valid encompassing ranges completes at third close. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: C3=103.8 does not exceed104+eps. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Three outside down

### Identity

`three_outside_down@1.0.0` | candlestick/sequence_3 | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Three outside down describes the following observed structure: First two bearish engulfing; third bearish C3<C2-eps. Do not conflate second body engulfing with full range outside bar. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 3 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_up. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- First two bearish engulfing; third bearish C3<C2-eps. Do not conflate second body engulfing with full range outside bar.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close below full formation low. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close below full formation low. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bearish trigger, close above the full pattern high plus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- C3=99.2 is not below99-eps.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Three outside down, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Three outside down: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `three_outside_down` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: O1=100 C1=104; O2=104 C2=99; O3=99.5 C3=98.5 with valid ranges yields lower third close. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: C3=99.2 is not below99-eps. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Three outside up

### Identity

`three_outside_up@1.0.0` | candlestick/sequence_3 | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Three outside up describes the following observed structure: First two satisfy bullish engulfing body rules; third bullish close>C2+eps. This selected continuation convention uses second close, not a mandatory full high break. Full extreme break is optional strategy confirmation. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 3 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_down. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- First two satisfy bullish engulfing body rules; third bullish close>C2+eps. This selected continuation convention uses second close, not a mandatory full high break. Full extreme break is optional strategy confirmation.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close above full formation high. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close above full formation high. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bullish trigger, close below the full pattern low minus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- C3=104.8 remains below C2+eps despite positive colour.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Three outside up, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Three outside up: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `three_outside_up` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: O1=104 C1=100; O2=100 C2=105; O3=104.5 C3=105.5 with valid ranges yields higher third close. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: C3=104.8 remains below C2+eps despite positive colour. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Three white soldiers

### Identity

`three_white_soldiers@1.0.0` | candlestick/sequence_3 | operational | conventional bias: bullish | status: **specification_only**. Aliases: three advancing soldiers.

### What it represents

Three white soldiers describes the following observed structure: All C>O, B/R>=0.7, U/R<=0.1; closes strictly increase by>eps. Second/third opens inclusively inside previous real body. Neutral base means last two high/low pairs within eps; missing context is not neutral base. Alias three advancing soldiers. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 3 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_down or explicitly recorded neutral base. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- All C>O, B/R>=0.7, U/R<=0.1; closes strictly increase by>eps. Second/third opens inclusively inside previous real body. Neutral base means last two high/low pairs within eps; missing context is not neutral base. Alias three advancing soldiers.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close above final high; sequence alone is momentum evidence not an order. Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 3 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: optional later buffered close above final high; sequence alone is momentum evidence not an order. Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bullish trigger, close below the full pattern low minus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- Third O103.5 exceeds previous body upper103, fails ordered opening constraint.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Three white soldiers, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Three white soldiers: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `three_white_soldiers` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: (100,102.1,99.9,102),(101,103.2,100.9,103),(102,104.2,101.9,104) gives large bodies, short upper wicks and inside opens. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Third O103.5 exceeds previous body upper103, fails ordered opening constraint. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

- [StockCharts ChartSchool: Candlestick Pattern Dictionary](https://chartschool.stockcharts.com/table-of-contents/chart-analysis/candlestick-charts/candlestick-pattern-dictionary.md), accessed 2026-12-11. Evidence: Full Markdown page retrieved and reviewed. Scope: Conventional body-versus-range definitions, contextual hammer/hanging-man distinction, gap-dependent stars and abandoned baby, three-method sequences. Limit: Narrative market psychology and probability assertions are not evidence for this project; numeric thresholds are our conventions.

Engineering/research limitation: Numeric, selection and timing rules are Strategy Labs conventions, not attributed to the cited educational description. No out-of-sample validation or full conformance detector exists for this entry..

## Tweezer bottom

### Identity

`tweezer_bottom@1.0.0` | candlestick/sequence_2 | operational | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Tweezer bottom describes the following observed structure: abs(L2-L1)<=eps from median low, positive ranges. Candle-specific adjacent test is not independent support-zone evidence. Opposite colours are optional quality observations. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 2 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_down. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- abs(L2-L1)<=eps from median low, positive ranges. Candle-specific adjacent test is not independent support-zone evidence. Opposite colours are optional quality observations.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later buffered close above max(pattern highs). Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later buffered close above max(pattern highs). Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bullish trigger, close below the full pattern low minus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- L1=96,L2=95.5 differ0.5>eps.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Tweezer bottom, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Tweezer bottom: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `tweezer_bottom` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: L1=96,L2=96.05 differ0.05<=0.096025 eps with positive ranges. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: L1=96,L2=95.5 differ0.5>eps. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Tweezer top

### Identity

`tweezer_top@1.0.0` | candlestick/sequence_2 | operational | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Tweezer top describes the following observed structure: abs(H2-H1)<=eps with frozen reference median of two highs. Two adjacent candles define a candle-specific repeated extreme, not two independent swing-zone touches. Require meaningful ranges R1,R2>0; body colours optional and recorded, no invented order flow. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- 2 contiguous closed candles with valid positive-range OHLC. Context before the first candle: prior_up. Only specialised ATR/body-history tests stated in geometry require additional warm-up; missing trend is not inferred from later bars.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- abs(H2-H1)<=eps with frozen reference median of two highs. Two adjacent candles define a candle-specific repeated extreme, not two independent swing-zone touches. Require meaningful ranges R1,R2>0; body colours optional and recorded, no invented order flow.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later buffered close below min(pattern lows). Its later timestamp must not be backdated to the first pattern candle.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- At the close of the last of 2 defining candles, validate geometry and required prior context and publish structural CONFIRMED. Distinct optional strategy trigger: later buffered close below min(pattern lows). Its later timestamp must not be backdated to the first pattern candle.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Before a selected bearish trigger, close above the full pattern high plus buffer ends the reversal/continuation thesis. Never reclassify the earlier observed shape as nonexistent because later price disagrees.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- The completed shape is an immutable observation and does not disappear. Its eligibility for a later optional trigger expires at elapsed>=trigger_window (default10 bars) from final defining close, unless the strategy pins another horizon.
- Before all defining candles close, a missing interval or failed mandatory geometry ends that candidate. No partial candle is silently used.

### Failure modes

- H1=104,H2=104.5 exceeds eps and fails.
- A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate.

### Chart appearance

- Show Tweezer top, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Tweezer top: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: source OHLC IDs/close availability; B,R,U,D and declared ratios; prior context if required; gap variant and causal volatility/history when required.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `tweezer_top` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: H1=104,H2=104.05 at reference104.025 gives eps0.104025, both ranges2, qualifies after advance. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: H1=104,H2=104.5 exceeds eps and fails. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After the specified positive case, and before an optional bullish trigger, close at pattern_low-2*eps; for bearish trigger mirror at pattern_high+2*eps. Neutral shape remains historically confirmed. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A missing prior-context pivot, zero-range ratio, equal undecided threshold or unavailable gap variant cannot be resolved using future candles. Return insufficient data or the precise failed predicate. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.
- Body containment and full-range containment differ. Gap-relaxed variants must be named and versioned; actual observed OHLC is never modified.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..
