# Advanced specifications

Generated from the versioned catalogue. Read the [universal framework](universal-validity-framework.md) before individual rules. Structural confirmation, later trigger, strategy eligibility and trade outcome are separate facts. All numeric choices are configurable engineering hypotheses.

- [Bearish order block](#bearish-order-block)
- [Breaker block](#breaker-block)
- [Bullish order block](#bullish-order-block)
- [Buy-side liquidity reference](#buy-side-liquidity-reference)
- [Dealing range](#dealing-range)
- [Discount zone](#discount-zone)
- [Displacement](#displacement)
- [Equal-high liquidity reference](#equal-high-liquidity-reference)
- [Equal-low liquidity reference](#equal-low-liquidity-reference)
- [Equilibrium](#equilibrium)
- [Fair value gap](#fair-value-gap)
- [Inducement reference (methodology-dependent)](#inducement-reference-methodology-dependent)
- [Inverse fair value gap](#inverse-fair-value-gap)
- [Liquidity raid](#liquidity-raid)
- [Liquidity sweep](#liquidity-sweep)
- [Liquidity void / low-overlap impulse](#liquidity-void--low-overlap-impulse)
- [Mitigation block](#mitigation-block)
- [Order block](#order-block)
- [Premium zone](#premium-zone)
- [Rejection block](#rejection-block)
- [Sell-side liquidity reference](#sell-side-liquidity-reference)
- [Sweep and reclaim](#sweep-and-reclaim)

## Bearish order block

### Identity

`bearish_order_block@1.0.0` | advanced/displacement_origin_zone | methodology_dependent | conventional bias: bearish | status: **specification_only**. Aliases: none.

### What it represents

Bearish order block describes the following observed structure: Downward close displacement>=2 ATR measured before impulse and buffered close below the known low; freeze bullish origin full[L,H]. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Latest bullish candle in five preceding bars and confirmed low reference.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Downward close displacement>=2 ATR measured before impulse and buffered close below the known low; freeze bullish origin full[L,H].

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Confirm only at later downside structural break close with displacement satisfied; a subsequent retest is not assumed.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Confirm only at later downside structural break close with displacement satisfied; a subsequent retest is not assumed.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Close>origin_high+eps invalidates active zone. First touch does not erase it or prove a sale.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- No known low broken at C99 makes an origin candle alone insufficient.
- Overlapping bullish and bearish zones can coexist; do not choose the one that later wins.

### Chart appearance

- Show Bearish order block, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Bearish order block: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: bullish origin; downward displacement/ATR; low break; origin selection bound.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `bearish_order_block` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Bullish origin O100 C101 H101.2 L99.8, known low98, pre-ATR1; later C97.5 confirms zone[99.8,101.2]. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: No known low broken at C99 makes an origin candle alone insufficient. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After confirmation, C101.5 exceeds origin high plus buffer. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Overlapping bullish and bearish zones can coexist; do not choose the one that later wins. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Breaker block

### Identity

`breaker_block@1.0.0` | advanced/failed_zone_role | methodology_dependent | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Breaker block describes the following observed structure: Retain failed zone boundaries; require later revisit from failed side and rejection close away after opposing structural break, all within trigger_window from failure. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A confirmed order-block zone, its recorded invalidation and an opposing known-swing close break.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Retain failed zone boundaries; require later revisit from failed side and rejection close away after opposing structural break, all within trigger_window from failure.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Confirm only at final retest rejection. A generic support flip without the original order-block evidence is not a breaker here.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Confirm only at final retest rejection. A generic support flip without the original order-block evidence is not a breaker here.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- A close through the far opposite zone edge cancels the attempt or later role thesis; record original failure and new role separately.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Failed zone99.7 without opposing structural break or revisit remains a failed block only.
- Some methodologies omit the retest; this version explicitly requires it and claims no institutional causality.

### Chart appearance

- Show Breaker block, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Breaker block: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: original block id; failure and opposing break; retest depth; availability sequence.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `breaker_block` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Bullish block[100,101] fails99.7 and breaks prior low99.9; later H100.5 C99.6 confirms bearish breaker role. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Failed zone99.7 without opposing structural break or revisit remains a failed block only. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Before rejection, close101.4 invalidates bearish breaker attempt. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Some methodologies omit the retest; this version explicitly requires it and claims no institutional causality. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Bullish order block

### Identity

`bullish_order_block@1.0.0` | advanced/displacement_origin_zone | methodology_dependent | conventional bias: bullish | status: **specification_only**. Aliases: none.

### What it represents

Bullish order block describes the following observed structure: Require upward close movement>=2 pre-impulse ATR and close>known_high*(1+b/100). Use latest qualifying bearish origin full[L,H], not its body or retrospectively selected best zone. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A latest bearish candle in five-bar origin lookback and known high awaiting break.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Require upward close movement>=2 pre-impulse ATR and close>known_high*(1+b/100). Use latest qualifying bearish origin full[L,H], not its body or retrospectively selected best zone.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Confirm at later close satisfying displacement and high break. Zone is annotation before that, never an earlier signal.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Confirm at later close satisfying displacement and high break. Zone is annotation before that, never an earlier signal.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Later close<origin_low-eps ends active support-role thesis; touches and full fill are separately retained.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- C102 with known high103 unbroken fails even if move is2ATR.
- If no bearish candle occurs in five-bar origin lookback, return unclassified rather than expand search silently.

### Chart appearance

- Show Bullish order block, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Bullish order block: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: bearish origin OHLC; upward displacement/ATR; high-break evidence; effective time.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `bullish_order_block` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Origin[99.8,101.2], bearish O101 C100, ATR1; break high103 at C103.5 confirms zone at break close. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: C102 with known high103 unbroken fails even if move is2ATR. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: C99.5 below origin99.8 invalidates active zone. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: If no bearish candle occurs in five-bar origin lookback, return unclassified rather than expand search silently. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Buy-side liquidity reference

### Identity

`buy_side_liquidity_reference@1.0.0` | advanced/liquidity_reference | methodology_dependent | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Buy-side liquidity reference describes the following observed structure: Use [high,high+eps] above the latest confirmed high of the selected pivot scale. Record significance algorithm and source availability; no order quantity is assigned. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A confirmed significant high, frozen before the interaction.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Use [high,high+eps] above the latest confirmed high of the selected pivot scale. Record significance algorithm and source availability; no order quantity is assigned.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- The reference is confirmed when its pivot is confirmed; sweep or acceptance above it are separate later events.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- The reference is confirmed when its pivot is confirmed; sweep or acceptance above it are separate later events.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- After buffered acceptance above the reference, end its unswept relevance. Do not erase the original reference.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- High 110 at q cannot be used at q+1 before confirmation.
- No OHLCV observation proves orders rest in the reference band.

### Chart appearance

- Show Buy-side liquidity reference, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Buy-side liquidity reference: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: confirmed high identity; distance/ATR; age; interaction history.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `buy_side_liquidity_reference` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Confirmed high 110 at q with span2 is available at q+2 close; reference [110,110.11]. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: High 110 at q cannot be used at q+1 before confirmation. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Two later closes 110.4 and 110.5 meet accepted-above convention and retire unswept status. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: No OHLCV observation proves orders rest in the reference band. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Dealing range

### Identity

`dealing_range@1.0.0` | advanced/range_selection | methodology_dependent | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Dealing range describes the following observed structure: Select latest confirmed pivot and most recent opposite-kind confirmed pivot before it; low A=min(prices), high B=max(prices), require B>A. Freeze endpoints/IDs at second availability, not eventual highest/lowest chart points. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A latest confirmed opposite-kind pivot pair at the chosen pivot scale.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Select latest confirmed pivot and most recent opposite-kind confirmed pivot before it; low A=min(prices), high B=max(prices), require B>A. Freeze endpoints/IDs at second availability, not eventual highest/lowest chart points.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Range is available when the second pivot is confirmed. New opposite pivot creates a new effective revision, not a mutation.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Range is available when the second pivot is confirmed. New opposite pivot creates a new effective revision, not a mutation.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Data failure/age expiry ends active range; crossing it marks outside, not a retroactive endpoint repair.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Atq9 high110 remains provisional, so final range cannot be used.
- Different pivot scales select different ranges; a user must pin the method/timeframe.

### Chart appearance

- Show Dealing range, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Dealing range: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: selected pivot pair; endpoint prices; availability times; range width/ATR.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `dealing_range` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Low90 at q2 confirmedq4, high110 atq8 confirmedq10: range available only at q10 close. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Atq9 high110 remains provisional, so final range cannot be used. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: At shared maximum_age from first anchor the active range expires before new location decisions. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Different pivot scales select different ranges; a user must pin the method/timeframe. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Discount zone

### Identity

`discount_zone@1.0.0` | advanced/range_location | methodology_dependent | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Discount zone describes the following observed structure: Discount is A<=C<M where M=(A+B)/2. Midpoint equality is equilibrium; C<A is outside, not a valid cheap-price conclusion. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A frozen known dealing range[A,B], B>A.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Discount is A<=C<M where M=(A+B)/2. Midpoint equality is equilibrium; C<A is outside, not a valid cheap-price conclusion.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Classify only after both selected anchors are available and at the current closed price.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Classify only after both selected anchors are available and at the current closed price.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Range expiry/revision ends current location applicability; never use a new final-chart range to rewrite past discount labels.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- C105 is premium and C85 outside range.
- Discount is a location measure, not evidence the token is undervalued or suitable to buy.

### Chart appearance

- Show Discount zone, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Discount zone: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: frozen range identity; normalised location; range version; available-at.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `discount_zone` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Range[90,110] midpoint100; C95 is discount. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: C105 is premium and C85 outside range. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Effective range changes to[80,100]; C95 becomes premium from revision time. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Discount is a location measure, not evidence the token is undervalued or suitable to buy. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Displacement

### Identity

`displacement@1.0.0` | advanced/impulse_measure | methodology_dependent | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Displacement describes the following observed structure: Over impulse_window=3 bars (bounded1..20), abs(Cend-Cbefore_start)>=2*ATRbefore_start and directional closes progress each bar. Freeze the pre-start scale; endpoint body/range quality is optional. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Valid closed start/end observations with ATR available before start.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Over impulse_window=3 bars (bounded1..20), abs(Cend-Cbefore_start)>=2*ATRbefore_start and directional closes progress each bar. Freeze the pre-start scale; endpoint body/range quality is optional.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Confirm at end close; earlier bars may be developing but cannot inherit completed displacement.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Confirm at end close; earlier bars may be developing but cannot inherit completed displacement.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- If direction reverses before end or required scale unavailable, reject current candidate. Later retracement does not erase a completed movement.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Closes100.2,100.5,100.8 total0.8ATR fail2ATR requirement.
- Large movement does not prove aggressive institutional activity or future continuation.

### Chart appearance

- Show Displacement, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Displacement: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: pre-start volatility; close displacement; duration; directional progression.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `displacement` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Pre-start C100 ATR1; closes100.8,101.5,102.2 give upward displacement at third close. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Closes100.2,100.5,100.8 total0.8ATR fail2ATR requirement. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Developing closes100.8,100.5 reverse required progression before third bar, so candidate fails. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Large movement does not prove aggressive institutional activity or future continuation. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Equal-high liquidity reference

### Identity

`equal_high_liquidity_reference@1.0.0` | advanced/liquidity_reference | methodology_dependent | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Equal-high liquidity reference describes the following observed structure: Reference band extends from maximum cluster high to that high+eps; retain all contributing pivots and the frozen cluster version. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A confirmed equal_highs cluster satisfying independent touch rules.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Reference band extends from maximum cluster high to that high+eps; retain all contributing pivots and the frozen cluster version.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Confirmed when the equal-high cluster is available; actual price crossing is not necessary for classification.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Confirmed when the equal-high cluster is available; actual price crossing is not necessary for classification.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Accepted closes above its buffer end the untouched-reference state; cluster observations stay immutable.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Highs 110 and 112 cannot define an equal-high reference at eps=0.11.
- Clustering highs is not evidence of the amount or existence of buy stops.

### Chart appearance

- Show Equal-high liquidity reference, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Equal-high liquidity reference: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: cluster spread; touch independence; maximum high; age.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `equal_high_liquidity_reference` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Confirmed highs 110,110.05, eps=0.11 yield reference [110.05,110.16]. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Highs 110 and 112 cannot define an equal-high reference at eps=0.11. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Later sustained closes 110.5,110.6 retire the original untouched reference. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Clustering highs is not evidence of the amount or existence of buy stops. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Equal-low liquidity reference

### Identity

`equal_low_liquidity_reference@1.0.0` | advanced/liquidity_reference | methodology_dependent | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Equal-low liquidity reference describes the following observed structure: Band [minimum_cluster_low-eps,minimum_cluster_low]; preserve pivot availability and independent reaction evidence. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A confirmed equal_lows cluster.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Band [minimum_cluster_low-eps,minimum_cluster_low]; preserve pivot availability and independent reaction evidence.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Publish only after all required lows are confirmed; later sweep/acceptance is a different observation.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Publish only after all required lows are confirmed; later sweep/acceptance is a different observation.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Buffered acceptance below retires untouched relevance; reusing it requires a separately defined revision.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Adjacent lows at 90 without independent rebound do not establish the cluster.
- The label cannot establish sell-side order inventory from candles.

### Chart appearance

- Show Equal-low liquidity reference, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Equal-low liquidity reference: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: cluster low spread; independent reaction count; source times; distance/ATR.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `equal_low_liquidity_reference` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Lows 90,90.04 with eps=0.09 produce band [89.91,90] once both pivots are available. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Adjacent lows at 90 without independent rebound do not establish the cluster. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Closes 89.5,89.4 accept below the band. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: The label cannot establish sell-side order inventory from candles. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Equilibrium

### Identity

`equilibrium@1.0.0` | advanced/range_location | methodology_dependent | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Equilibrium describes the following observed structure: M=(A+B)/2; exact C=M is equilibrium. Optional proximity reports abs(C-M)<=eps as near_equilibrium, a separate Boolean not a widened premium/discount overlap. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A fixed explicit dealing range with positive width.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- M=(A+B)/2; exact C=M is equilibrium. Optional proximity reports abs(C-M)<=eps as near_equilibrium, a separate Boolean not a widened premium/discount overlap.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Publish midpoint when both range anchors are available; price interaction at a later close is independent.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Publish midpoint when both range anchors are available; price interaction at a later close is independent.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Range replacement/expiry ends active midpoint applicability; midpoint itself is not retrospectively wrong.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Range[100,100] has no width and yields insufficient structure, not an eligible midpoint.
- Arithmetic midpoint is not a market-clearing fair value or proof of balanced orders.

### Chart appearance

- Show Equilibrium, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Equilibrium: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: range endpoints; midpoint; distance/width; range effective time.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `equilibrium` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Range[90,110] yields M100; C100 equals equilibrium, C100.05 is near if eps0.1. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Range[100,100] has no width and yields insufficient structure, not an eligible midpoint. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: New range[100,120] effective later changes midpoint to110 only from that close. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Arithmetic midpoint is not a market-clearing fair value or proof of balanced orders. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Fair value gap

### Identity

`fair_value_gap@1.0.0` | advanced/three_candle_zone | methodology_dependent | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Fair value gap describes the following observed structure: Bullish: Lc>Ha+eps, zone[Ha,Lc]; bearish: Hc<La-eps, zone[Hc,La]. eps uses first-candle midpoint reference. Equality/no buffer separation fails. Middle displacement is optional, explicitly selected. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Three consecutive valid closed bars a,b,c, no omitted interval between them.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Bullish: Lc>Ha+eps, zone[Ha,Lc]; bearish: Hc<La-eps, zone[Hc,La]. eps uses first-candle midpoint reference. Equality/no buffer separation fails. Middle displacement is optional, explicitly selected.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Zone confirms at c close; it cannot exist at a or b. First later overlap marks touched, full far-edge visit marks filled; neither automatically proves reversal.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Zone confirms at c close; it cannot exist at a or b. First later overlap marks touched, full far-edge visit marks filled; neither automatically proves reversal.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Bullish close below Ha-eps or bearish close above La+eps invalidates active zone. Preserve touched/filled and invalidated as distinct recorded states.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Lc100.05 fails buffered non-overlap; missing bar b is a data gap, not FVG evidence.
- Three-candle non-overlap does not prove no trades occurred within that interval across the market.

### Chart appearance

- Show Fair value gap, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Fair value gap: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: outer bar endpoints; zone width/ATR; third-close availability; touch fraction.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `fair_value_gap` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Ha100, Lc101, eps0.1 yields bullish zone[100,101] at third close; later L100.6 touches only. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Lc100.05 fails buffered non-overlap; missing bar b is a data gap, not FVG evidence. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After bullish zone creation, close99.7 crosses its far lower boundary. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Three-candle non-overlap does not prove no trades occurred within that interval across the market. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Inducement reference (methodology-dependent)

### Identity

`inducement@1.0.0` | advanced/internal_swing_reference | methodology_dependent | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Inducement reference (methodology-dependent) describes the following observed structure: Within outer[A,B], choose latest confirmed interior low in prior_up or interior high in prior_down, strictly between endpoints by eps. Label reference only; crossing/reclaim uses normal sweep semantics. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- An established outer dealing range and a confirmed interior countertrend swing.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Within outer[A,B], choose latest confirmed interior low in prior_up or interior high in prior_down, strictly between endpoints by eps. Label reference only; crossing/reclaim uses normal sweep semantics.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Reference confirms at interior pivot availability. A later sweep is a separate event and does not prove any participant was induced.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Reference confirms at interior pivot availability. A later sweep is a separate event and does not prove any participant was induced.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Outer range expiry or accepted price beyond the interior reference ends unswept relevance; do not infer purpose.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- An exterior low88 or unconfirmed low102 is not this interior reference.
- Intent-based inducement is not inferable from OHLCV; this deliberately narrow proxy is not a universal SMC definition.

### Chart appearance

- Show Inducement reference (methodology-dependent), defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Inducement reference (methodology-dependent): [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: outer range identity; interior pivot; prior trend; reference interaction.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `inducement` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Prior_up outer range[90,110], confirmed interior low102 creates reference102 once available. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: An exterior low88 or unconfirmed low102 is not this interior reference. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Accepted closes101.5,101.4 below102 consume the unswept reference episode. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Intent-based inducement is not inferable from OHLCV; this deliberately narrow proxy is not a universal SMC definition. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Inverse fair value gap

### Identity

`inverse_fair_value_gap@1.0.0` | advanced/zone_role_reversal | methodology_dependent | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Inverse fair value gap describes the following observed structure: Keep original zone; after bullish FVG fails below, require later revisit from below and close below lower edge. Failed bearish FVG mirrors from above. Do not create a new fabricated gap. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- An existing FVG and recorded close-through invalidation of its far edge.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Keep original zone; after bullish FVG fails below, require later revisit from below and close below lower edge. Failed bearish FVG mirrors from above. Do not create a new fabricated gap.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Confirm inverse role only on the later rejection/hold close within trigger_window, not on original failure alone.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Confirm inverse role only on the later rejection/hold close within trigger_window, not on original failure alone.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Buffered close through the opposite far edge before retest completes cancels inverse attempt; expiry from FVG failure close.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Failure99.7 without a revisit is invalidated FVG, not confirmed inverse role.
- Inverse terminology varies; original gap and new role have separate event IDs.

### Chart appearance

- Show Inverse fair value gap, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Inverse fair value gap: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: original gap identity; failure event; retest direction; close location.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `inverse_fair_value_gap` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Bullish FVG[100,101] fails at99.7; later H100.5 C99.8 confirms resistance-like inverse role. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Failure99.7 without a revisit is invalidated FVG, not confirmed inverse role. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Before rejection, close101.4 reclaims through opposite zone edge. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Inverse terminology varies; original gap and new role have separate event IDs. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Liquidity raid

### Identity

`liquidity_raid@1.0.0` | advanced/reference_sequence | methodology_dependent | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Liquidity raid describes the following observed structure: Allow crossing and reclaim on different bars within raid_window=3 bars (bounded 1..10, engineering short-duration convention). Reclaim close must cross back beyond opposite buffer. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A known reference and a price excursion beyond its buffered band.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Allow crossing and reclaim on different bars within raid_window=3 bars (bounded 1..10, engineering short-duration convention). Reclaim close must cross back beyond opposite buffer.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Confirm only at reclaim close; the initial excursion is developing. Same-bar sweep qualifies as the one-bar subtype.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Confirm only at reclaim close; the initial excursion is developing. Same-bar sweep qualifies as the one-bar subtype.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- No reclaim by the three-bar horizon expires attempt; two accepted closes beyond the reference cancel reversal eligibility earlier.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Reclaim first occurs at k+5 with raid_window3: expired, not a completed raid.
- Raid describes a short excursion/reclaim, not deliberate targeting of hidden liquidity.

### Chart appearance

- Show Liquidity raid, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Liquidity raid: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: excursion magnitude; reclaim latency; reference identity; acceptance count.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `liquidity_raid` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Reference100, high excursion100.5 at k; k+1 close99.7 reclaims within window. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Reclaim first occurs at k+5 with raid_window3: expired, not a completed raid. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Closes100.4,100.5 accept beyond high reference before reclaim. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Raid describes a short excursion/reclaim, not deliberate targeting of hidden liquidity. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Liquidity sweep

### Identity

`liquidity_sweep@1.0.0` | advanced/reference_interaction | methodology_dependent | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Liquidity sweep describes the following observed structure: High sweep: H>reference+eps and C<reference-eps; low sweep: L<reference-eps and C>reference+eps. Strict crossing and closed reclaim required; equality fails. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A high/low reference fixed before the candle opens, with valid contiguous OHLC.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- High sweep: H>reference+eps and C<reference-eps; low sweep: L<reference-eps and C>reference+eps. Strict crossing and closed reclaim required; equality fails.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Confirm at this candle close. Direction records high-side or low-side interaction, not manipulation or a guaranteed reversal.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Confirm at this candle close. Direction records high-side or low-side interaction, not manipulation or a guaranteed reversal.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- A subsequent accepted close beyond the swept reference opposes a reversal thesis; never erase the observed sweep.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- H100.5 C100.3 accepts above instead of reclaiming; not a sweep under this convention.
- A candle sweeping both high and low references is dual-sided, not assigned an invented intrabar sequence.

### Chart appearance

- Show Liquidity sweep, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Liquidity sweep: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: frozen reference; wick excursion/ATR; reclaim close distance; side.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `liquidity_sweep` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: High reference100, eps0.1; O99.5 H100.5 L99 C99.7 confirms high-side sweep. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: H100.5 C100.3 accepts above instead of reclaiming; not a sweep under this convention. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After high-side sweep, two closes100.5,100.6 accept above and end bearish-thesis eligibility. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: A candle sweeping both high and low references is dual-sided, not assigned an invented intrabar sequence. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Liquidity void / low-overlap impulse

### Identity

`liquidity_void@1.0.0` | advanced/low_overlap_move | methodology_dependent | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Liquidity void / low-overlap impulse describes the following observed structure: Absolute close displacement>=2 pre-sequence ATR, all closes progress same direction, and each adjacent range overlap/min(range1,range2)<=0.2. overlap=max(0,min(H1,H2)-max(L1,L2)); zero denominator unavailable. overlap_cap0.2 ratio is an engineering compactness threshold. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- Three contiguous valid candles and pre-sequence ATR; no missing-data explanation.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Absolute close displacement>=2 pre-sequence ATR, all closes progress same direction, and each adjacent range overlap/min(range1,range2)<=0.2. overlap=max(0,min(H1,H2)-max(L1,L2)); zero denominator unavailable. overlap_cap0.2 ratio is an engineering compactness threshold.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Confirm at third close. Later revisit is separate; no gap filling is predicted.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Confirm at third close. Later revisit is separate; no gap filling is predicted.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Failure of input continuity rejects classification. After confirmation a retracement erases a continuation thesis, not the historical low-overlap observation.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Ranges[100,102],[100.5,102.5],[101,103] overlap>=0.75 and fail0.2 cap.
- Low candle overlap does not establish absent liquidity or transaction volume across prices.

### Chart appearance

- Show Liquidity void / low-overlap impulse, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Liquidity void / low-overlap impulse: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: adjacent overlap ratios; pre-ATR displacement; directional close sequence; coverage continuity.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `liquidity_void` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Ranges[100,101],[100.9,102],[101.9,103], closes100.9,101.9,102.9 with pre-ATR1 yield small overlaps and>=2ATR start-to-end displacement if start close100.0. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Ranges[100,102],[100.5,102.5],[101,103] overlap>=0.75 and fail0.2 cap. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Later close99.7 below start invalidates an optional bullish continuation thesis. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Low candle overlap does not establish absent liquidity or transaction volume across prices. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Mitigation block

### Identity

`mitigation_block@1.0.0` | advanced/zone_retest | methodology_dependent | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Mitigation block describes the following observed structure: First later range overlap with the frozen origin zone plus a close beyond its near edge on displacement side within trigger_window is the mitigation-style retest convention. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- An active confirmed order-block zone, its displacement and no prior invalidation.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- First later range overlap with the frozen origin zone plus a close beyond its near edge on displacement side within trigger_window is the mitigation-style retest convention.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Confirm at the overlap/hold close. The origin is not available before displacement confirms. Do not infer execution of unseen orders.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Confirm at the overlap/hold close. The origin is not available before displacement confirms. Do not infer execution of unseen orders.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Close through far edge plus eps invalidates zone; touch without hold is touched only and does not satisfy this composite.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- L101.5 never overlaps zone; no mitigation-style event.
- Mitigation block has competing definitions; this is explicitly a first origin-zone retest convention.

### Chart appearance

- Show Mitigation block, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Mitigation block: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: zone origin/version; first-overlap identity; hold close; latency.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `mitigation_block` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Bullish block[100,101], later L100.5 C101.3 completes first revisit hold. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: L101.5 never overlaps zone; no mitigation-style event. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Close99.6 below far edge100 cancels support-role thesis. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Mitigation block has competing definitions; this is explicitly a first origin-zone retest convention. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Order block

### Identity

`order_block@1.0.0` | advanced/displacement_origin_zone | methodology_dependent | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Order block describes the following observed structure: Select the latest opposite-colour candle in preceding origin_lookback=5 bars (bounded1..20). Require close displacement >=2 pre-impulse ATR and buffered break of prior confirmed swing. Freeze full origin [L,H]; do not cherry-pick a larger earlier candle. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A known significant swing and later qualifying displacement/structure break.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Select the latest opposite-colour candle in preceding origin_lookback=5 bars (bounded1..20). Require close displacement >=2 pre-impulse ATR and buffered break of prior confirmed swing. Freeze full origin [L,H]; do not cherry-pick a larger earlier candle.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Confirm only when displacement and structural break are both closed facts; origin candle timestamp is not availability. A later retest/rejection is an optional trigger.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Confirm only when displacement and structural break are both closed facts; origin candle timestamp is not availability. A later retest/rejection is an optional trigger.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Bullish zone invalidates on close below origin low-eps; bearish on close above origin high+eps. First overlap is touched, not automatically invalidated.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Origin candle followed by only0.5ATR movement or no known swing break is not confirmed.
- OHLCV cannot identify institutional inventory; body-only and cluster variants require separate definitions.

### Chart appearance

- Show Order block, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Order block: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: origin selection index; pre-impulse ATR; displacement magnitude; prior swing availability.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `order_block` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Known high103; bearish origin O101 C100 H101.2 L99.8; pre-impulse ATR1; later C103.5 breaks high and moves>=2ATR, confirming bullish zone[99.8,101.2]. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Origin candle followed by only0.5ATR movement or no known swing break is not confirmed. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Bullish origin zone later closes99.5 below99.8-eps. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: OHLCV cannot identify institutional inventory; body-only and cluster variants require separate definitions. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Premium zone

### Identity

`premium_zone@1.0.0` | advanced/range_location | methodology_dependent | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Premium zone describes the following observed structure: Midpoint M=(A+B)/2. Premium is M<C<=B; equality at M belongs to equilibrium, not premium. Price above B is outside range, not extra premium. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A valid frozen dealing range with known low A and high B>A.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Midpoint M=(A+B)/2. Premium is M<C<=B; equality at M belongs to equilibrium, not premium. Price above B is outside range, not extra premium.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Location is known at each close after both range anchors are available; no directional trigger follows automatically.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Location is known at each close after both range anchors are available; no directional trigger follows automatically.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- If pinned dealing range expires or is replaced, active location uses new range only from its effective close. Historical classifications remain.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- C95 is discount; C112 is outside, not premium.
- Premium relative to a chosen range is not fundamental overvaluation.

### Chart appearance

- Show Premium zone, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Premium zone: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: range id; normalised position; anchor availability; range age.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `premium_zone` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Frozen range[90,110], M100, C105 is premium. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: C95 is discount; C112 is outside, not premium. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: A later range revision[100,120] becomes effective; C105 is no longer premium under that new range only. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Premium relative to a chosen range is not fundamental overvaluation. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Rejection block

### Identity

`rejection_block@1.0.0` | advanced/wick_zone | methodology_dependent | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Rejection block describes the following observed structure: For high sweep freeze upper wick zone [max(O,C),H]; for low sweep freeze lower wick [L,min(O,C)]. Zone exists as confirmed only after follow-through; zero-width wicks reject. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A recorded sweep and subsequent opposite-extreme close break.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- For high sweep freeze upper wick zone [max(O,C),H]; for low sweep freeze lower wick [L,min(O,C)]. Zone exists as confirmed only after follow-through; zero-width wicks reject.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Confirm zone at subsequent opposing-extreme close break. A later revisit and rejection can trigger a separate strategy.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Confirm zone at subsequent opposing-extreme close break. A later revisit and rejection can trigger a separate strategy.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- A close beyond the far wick edge by eps invalidates active zone; first touch merely marks interaction.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Long wick without prior known reference and follow-through is only candle geometry, not this block.
- Methodologies choose body/wick zones differently; this definition is wick-only and versioned.

### Chart appearance

- Show Rejection block, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Rejection block: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: wick endpoints; sweep evidence; follow-through availability; zone age.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `rejection_block` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: High sweep O99.5 C99.7 H100.5 L99; follow-through C98.8 creates zone[99.7,100.5]. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Long wick without prior known reference and follow-through is only candle geometry, not this block. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Later close100.8 exceeds zone far edge plus buffer. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Methodologies choose body/wick zones differently; this definition is wick-only and versioned. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Sell-side liquidity reference

### Identity

`sell_side_liquidity_reference@1.0.0` | advanced/liquidity_reference | methodology_dependent | conventional bias: neutral | status: **specification_only**. Aliases: none.

### What it represents

Sell-side liquidity reference describes the following observed structure: Band [low-eps,low] below the latest confirmed low, frozen until a recorded consumption/expiry event. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A confirmed low at a pinned pivot significance/timeframe.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- Band [low-eps,low] below the latest confirmed low, frozen until a recorded consumption/expiry event.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Publish at pivot availability; distinguish subsequent wick crossing, reclaim and accepted breakdown.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Publish at pivot availability; distinguish subsequent wick crossing, reclaim and accepted breakdown.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Accepted buffered closes below the band end the unswept-reference thesis; source data failure suspends observation.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- A low from the final chart but not yet confirmed is unavailable.
- The band is not an order-book measurement or proof of stop-loss positions.

### Chart appearance

- Show Sell-side liquidity reference, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Sell-side liquidity reference: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: confirmed low identity; price distance/ATR; reference age; cross/reclaim state.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `sell_side_liquidity_reference` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Low 90, eps=0.09, band [89.91,90] published only at low pivot confirmation. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: A low from the final chart but not yet confirmed is unavailable. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: Consecutive closes 89.6 and 89.5 accept below and retire unswept relevance. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: The band is not an order-book measurement or proof of stop-loss positions. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..

## Sweep and reclaim

### Identity

`sweep_and_reclaim@1.0.0` | advanced/confirmation_sequence | methodology_dependent | conventional bias: bidirectional | status: **specification_only**. Aliases: none.

### What it represents

Sweep and reclaim describes the following observed structure: After high sweep require a later close below sweep-candle low-eps; after low sweep require close above its high+eps, within trigger_window. Freeze the sweep extreme at its close. It is a versioned research classification, not evidence of a profitable direction, participant intent or a filled order.

### Prerequisites

- A recorded sweep and the opposite extreme of its candle.
- Valid, identity-bound closed OHLC candles; optional volume filters require reliable volume. Shared parameter profile and missing-data policy apply; undefined inputs remain unavailable.

### Exact geometry

- After high sweep require a later close below sweep-candle low-eps; after low sweep require close above its high+eps, within trigger_window. Freeze the sweep extreme at its close.

### Formation stages

- CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes.
- Sweep is setup; subsequent opposite-extreme break confirms follow-through under this deliberately stricter composite convention.
- Subsequent failure/expiry is a new reached observation. Never rewrite a previous confirmation, trigger or geometry snapshot.

### Validity rules

- Mandatory: the stated prerequisites and every geometry predicate hold using only sources available at the evaluating close; equality follows the stated rule.
- Optional volume, trend, higher-timeframe or follow-through filters must be explicit strategy predicates. They cannot silently redefine geometry.

### Confirmation and trigger

- Sweep is setup; subsequent opposite-extreme break confirms follow-through under this deliberately stricter composite convention.
- No trading decision follows automatically. A strategy must explicitly select this state/event and pass its other filters.

### Invalidation

- Accepted price beyond the swept reference before follow-through cancels the attempt.
- Distinguish rejection of a developing classification from failure of an active thesis after a historical fact was recorded.

### Expiry

- Shared maximum_age=100 bars from the earliest defining anchor is the default formation relevance limit; expire at age>=limit before testing a trigger. A specialised horizon explicitly stated in geometry overrides only that stage.
- A pending later confirmation/retest expires at elapsed>=trigger_window=10 bars from its prerequisite event. Failed-break monitoring uses its separately declared five-bar inclusive horizon. Expiry never deletes historical evidence.

### Failure modes

- Sweep alone with later C100.5 below101.1 lacks follow-through.
- Some traders use this name for the initial sweep itself; this version requires the second event.

### Chart appearance

- Show Sweep and reclaim, defining source anchors/zone or candle interval, state, effective boundary values and relevant event direction, never a guaranteed outcome arrow.
- Inspector retains definition/parameter/detector versions, observed/limit/reason checks, detected/confirmed/triggered timestamps and nullable model metadata. Cursor t shows only effective records and anchors available by t.

### AI explanation

[pattern_id] Sweep and reclaim: [passed_checks] support the measured structure at [evaluation_time], using [source_ids] available by [latest_available_at]. [failed_or_missing_checks] prevent stronger classification; [invalidation_predicate] would end the active thesis. If any bracketed evidence is absent, say unavailable rather than invent it.

### Strategy integration

- An explicit close-time rule may use the confirmed structure as a setup/filter, the named reached event as an entry/exit/veto, or its boundary as a risk proposal. These uses are not enabled merely by showing an overlay.
- Missing evidence is undefined, not a passed filter. Existing risk sizing, account restrictions, fees and slippage apply; a close signal can fill only at the next available pool-local open. No automatic stop/target or order.

### ML features

Mandatory: sweep event; opposing extreme; follow-through close; sequence time.

Optional: causal prior regime; relative volume if available; ATR-scaled distance with then-available scale, if not already mandatory.

Prohibited: future pivots or final-chart fitted boundaries; future outcomes and realised trade PnL; later trigger/retest values at an earlier classification timestamp.

### Machine-readable definition

The complete entry with ID `sweep_and_reclaim` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Low sweep of100 has H101 L99.5 C100.3; next C101.3 exceeds high+eps and confirms. Expected: Apply the explicit geometry/context predicates at the last required availability close. Publish only the reached structural/event state described above; no order or profitable outcome is inferred.

- **negative**: Sweep alone with later C100.5 below101.1 lacks follow-through. Expected: Reject the stated failed predicate; retain the observed/limit and source identity. Do not round a near miss into a match.

- **invalidated**: After low sweep, consecutive closes99.5,99.4 accept below original reference. Expected: End the named active candidate/thesis at this close. If its defining observation was already confirmed, preserve that historical fact.

- **ambiguous**: Some traders use this name for the initial sweep itself; this version requires the second event. Expected: Return the documented uncertainty/limitation; do not manufacture intrabar order, context, participant intent or model confidence.

- **time_integrity**: Evaluate a prefix ending immediately before the last required confirmation close, then append the confirmation candle. Expected: Before append the missing evidence is unavailable. After append publish at its actual close; every earlier event remains byte-identical.

### Limitations

- Parameter, timeframe, source identity and pivot scale affect classification; defaults are engineering hypotheses, not fitted or universal thresholds.
- OHLCV cannot establish hidden orders or the path between high/low. No empirical profitability, trained model or integrated runtime detector is established.

### References and provenance

Engineering/research limitation: This operational/methodology convention lacks an independently verified pattern-specific literature source. It is explicitly specified for future conformance testing, not universal fact..
