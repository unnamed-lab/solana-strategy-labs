# Market structure specifications

Generated from the versioned catalogue. Read the [universal framework](universal-validity-framework.md) before individual rules. Structural confirmation, later trigger, strategy eligibility and trade outcome are separate facts. All numeric choices are configurable engineering hypotheses.

- [Break of structure](#break-of-structure)
- [Change of character](#change-of-character)
- [Compression](#compression)
- [Corrective leg](#corrective-leg)
- [Downtrend](#downtrend)
- [Expansion](#expansion)
- [Failed swing](#failed-swing)
- [Failed trend continuation](#failed-trend-continuation)
- [Higher high](#higher-high)
- [Higher low](#higher-low)
- [Impulse leg](#impulse-leg)
- [Lower high](#lower-high)
- [Lower low](#lower-low)
- [Market structure shift](#market-structure-shift)
- [Potential trend reversal](#potential-trend-reversal)
- [Pullback](#pullback)
- [Retracement](#retracement)
- [Reversal leg](#reversal-leg)
- [Sideways market](#sideways-market)
- [Swing failure pattern](#swing-failure-pattern)
- [Swing high](#swing-high)
- [Swing low](#swing-low)
- [Trend continuation](#trend-continuation)
- [Trend exhaustion](#trend-exhaustion)
- [Trend weakening](#trend-weakening)
- [Uptrend](#uptrend)

## Break of structure

### Identity

`break_of_structure@1.0.0` | market_structure/directional_break_event | methodology_dependent | conventional bias: bidirectional | status: **specification_only**. Aliases: BOS.

### What it represents

A trend-direction buffered close crosses a confirmed trend extreme. A wick extension alone is not BOS in Strategy Labs.

### Prerequisites

- Inherit the universal framework and parameter-profile 1.0.0. Before evaluation, require confirmed prior_up/down and an unbroken latest trend-direction pivot P.

### Exact geometry

- Freeze P and context at close a. Uptrend: previous C<=P*(1+b/100), current C>P*(1+b/100); downtrend mirrors below P*(1-b/100). breakout_buffer_pct b defaults to 0.1%.

### Formation stages

- Arm confirmed trend/level at a; emit only on a later settled crossing, once per frozen pivot identity.

### Validity rules

- Mandatory: intact protected counter-pivot, crossing against one frozen level. Relative volume is optional.

### Confirmation and trigger

- Context is structurally CONFIRMED before the break. The qualifying close records TRIGGERED with observed direction; other structural patterns need not break.

### Invalidation

- Pre-cross protected-pivot breach invalidates thesis. After upward BOS require C<P*(1-b/100), after downward BOS require C>P*(1+b/100), strictly, within 1..failure_window subsequent closes (default5 inclusive). Equality or an unbuffered return alone does not fail. Preserve the original BOS.

### Expiry

- Require 0<current_index-a<trigger_window (default 10 bars) and current_index-earliest_regime_anchor<maximum_age (default 100 bars) before crossing; expiry takes precedence.

### Failure modes

- Threshold equality does not trigger. Unknown trend is INSUFFICIENT_DATA; a newly confirmed pivot cannot price an earlier crossing.

### Chart appearance

- Persist frozen context/pivot IDs, threshold, crossing closes and availability; render the event only within cursor.

### AI explanation

[direction] BOS at [event_close]: [previous_close] to [close] crosses [threshold] from pivot [pivot_id].

### Strategy integration

- Explicit close-time event/filter or trigger/exit opt-in only. No automatic trades, exits or sizing; approved intents await next available open.

### ML features

Mandatory: prior trend; frozen pivot; crossing closes.

Optional: relative volume.

Prohibited: wick-only BOS; retroactive boundary.

### Machine-readable definition

The complete entry with ID `break_of_structure` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Prior_up; H110 known34; C35=110,C36=110.2. Expected: Up BOS36 beyond110.11.

- **negative**: H110; high36=111,C36=110.11. Expected: No BOS: equality despite wick.

- **invalidated**: BOS36 above110; close38=109.8<109.89 opposite-buffer threshold. Expected: FAILED_BREAKOUT38; preserve BOS36.

- **ambiguous**: Highs100->110 but second low unavailable. Expected: INSUFFICIENT_DATA trend, no BOS.

- **time_integrity**: H110 becomes known36; crossing occurred35. Expected: No backdated or same-creation-close trigger.

### Limitations

- Pool closes and pivot scale determine this methodology-dependent event; no order-flow inference follows.

### References and provenance

Engineering/research limitation: Strategy Labs close-based BOS engineering convention; competing definitions and empirical value remain unresolved..

## Change of character

### Identity

`change_of_character@1.0.0` | market_structure/opposing_break_event | methodology_dependent | conventional bias: bidirectional | status: **specification_only**. Aliases: CHoCH, CHOCH.

### What it represents

First opposing buffered close breaches an established trend's protected pivot, without proving an opposing regime or MSS.

### Prerequisites

- Inherit universal data/timing/annotation gates and parameter-profile 1.0.0. Prior_up/down and protected counter-pivot must already be known.

### Exact geometry

- Prior_up: freeze protected low L; require previous C>=L*(1-b/100), current C<L*(1-b/100). Prior_down mirrors above protected high H*(1+b/100). b defaults to 0.1%.

### Formation stages

- Arm unbroken trend episode at a; emit its first opposing crossing only. Recrosses require a newly confirmed trend episode.

### Validity rules

- Mandatory: causal completed pivot windows and chronological crossing evidence. Displacement, volume and later opposing pivots are optional here, not CHoCH requirements.

### Confirmation and trigger

- Context is structurally confirmed before testing. The opposing close records CHoCH TRIGGERED; no intrabar wick signal qualifies.

### Invalidation

- Conflicting pivots before crossing end the armed context. After downward CHoCH, later C>P*(1+b/100) strictly reclaims the opposite buffer; after upward CHoCH use C<P*(1-b/100). Require1..failure_window subsequent closes (default5 inclusive); preserve CHoCH.

### Expiry

- Require 0<current_index-a<trigger_window, default 10 bars, and age <maximum_age, default 100 from earliest regime anchor; check expiry first.

### Failure modes

- A neutral/mixed sequence cannot generate CHoCH. Equality at the buffered threshold is not a crossing.

### Chart appearance

- Persist trend/pivot IDs, crossing, availability and first-event identity; render event/failure separately within cursor.

### AI explanation

First opposing [direction] close [close] crossed protected [threshold] from [regime_id] at [event_time].

### Strategy integration

- Explicit close-time warning setup/filter or separate trigger/exit opt-in only; no automatic reversal, exit or sizing.

### ML features

Mandatory: trend episode; protected pivot; first crossing.

Optional: displacement; relative volume.

Prohibited: wick CHoCH; repeated episode events.

### Machine-readable definition

The complete entry with ID `change_of_character` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Prior_up L95 known34; C35=95.2,C36=94.8. Expected: Bearish CHoCH36 below94.905.

- **negative**: L95; low36=94,C36=95. Expected: Wick only; no CHoCH.

- **invalidated**: CHoCH36; C38=95.2>=95. Expected: Failed change thesis; original CHoCH retained.

- **ambiguous**: Highs100->110; lows90->89. Expected: Mixed regime, no eligible CHoCH context.

- **time_integrity**: Protected low34 available36; crossing35. Expected: Cannot use low34 retrospectively at35.

### Limitations

- An opposing close may reverse quickly; CHoCH lacks the selected MSS evidence.

### References and provenance

Engineering/research limitation: Strategy Labs first-opposing-close engineering convention; no universal CHoCH standard or predictive validation is established..

## Compression

### Identity

`compression@1.0.0` | market_structure/volatility_measurement | heuristic | conventional bias: neutral | status: **specification_only**. Aliases: range contraction.

### What it represents

Contraction in both total envelope and mean candle range measures compression, without forecasting expansion direction or labelling a triangle.

### Prerequisites

- Inherit the universal framework and parameter-profile 1.0.0. Require two contiguous nonoverlapping settled windows; no pivots or ATR are necessary.

### Exact geometry

- window_bars=6, bounds 6..100 bars and >=minimum_duration; rationale: comparable observation blocks. For older/newer windows measure W=max(H)-min(L), M=mean(H-L). Require W1/W0<=compression_ratio and M1/M0<=compression_ratio; compression_ratio=0.5, bounds 0.01..0.99 ratio, rationale: material joint contraction.

### Formation stages

- Older window precedes the complete newer window. Confirm at its final close; later rolling windows create new dated measurements.

### Validity rules

- Mandatory: W0,M0>0 and 2*window_bars-1<maximum_age, otherwise unavailable denominator or configuration error respectively. Relative volume is optional.

### Confirmation and trigger

- CONFIRMED on joint contraction, not a later breakout. No direction or intrinsic trade trigger.

### Invalidation

- A later window failing either ratio ends the active compression thesis, not the earlier measurement. A gap ends continuity; never repair it with flat candles.

### Expiry

- Expire active use at current_index-first_older_window_index>=maximum_age, default 100 bars; each stored snapshot retains its original origin.

### Failure modes

- Shrinking envelope with growing candle ranges fails. Zero denominators are INSUFFICIENT_DATA, not perfect compression.

### Chart appearance

- Store window boundaries, W/M, ratios and evaluation close; cursor shows only completed-window measurements, not a future fitted envelope.

### AI explanation

Windows [windows] contracted width [width_ratio] and mean range [range_ratio], below cap [cap] at [evaluation_time].

### Strategy integration

- Explicit close-time compression setup/filter or separate trigger/exit opt-in only; no automatic trades, exits or sizing.

### ML features

Mandatory: nonoverlapping windows; width/range ratios.

Optional: relative volume.

Prohibited: future window; direction prediction.

### Machine-readable definition

The complete entry with ID `compression` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Windows20..25,26..31; W0=10,W1=4,M0=4,M1=1. Expected: Ratios0.4/0.25; compression31.

- **negative**: W0=10,W1=6,M0=4,M1=1. Expected: Width0.6 fails joint cap0.5.

- **invalidated**: Confirmed compression31; next measurement ratios0.8/0.7. Expected: Active thesis ends; record31 remains.

- **ambiguous**: Older window W0=M0=0. Expected: INSUFFICIENT_DATA ratios; no division.

- **time_integrity**: New window ends31; evaluate30; future high31=120. Expected: No31-window classification at30.

### Limitations

- Window alignment matters; this measurement is not a supported two-boundary geometric formation.

### References and provenance

Engineering/research limitation: Bespoke Strategy Labs window-contraction engineering heuristic; specialised defaults and detector conformance remain unvalidated..

## Corrective leg

### Identity

`corrective_leg@1.0.0` | market_structure/countertrend_leg | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: countertrend correction.

### What it represents

A completed counter-direction pivot partially retraces a known impulse within intact trend structure; correction does not prove reversal.

### Prerequisites

- Inherit universal data/timing/annotation gates and parameter-profile 1.0.0. Require prior trend, confirmed frozen impulse A=C[a], B=C[e], D=abs(B-A)>0.

### Exact geometry

- After e, use low pivot q for an upward impulse, high q for downward. With impulse direction d, r=d*(B-X)/D, where X is the most adverse wick since e+1 through confirmation. Require 0<r<1 and X at q.

### Formation stages

- Counter-direction close starts development; opposing q completes at q+pivot_span close. Retain original impulse endpoints.

### Validity rules

- Mandatory: protected pivot intact; no post-endpoint trend-direction close>B+eps upward/<B-eps downward. Inherit impulse eps. Volume optional; shallow maximum_retracement=0.5 is not required.

### Confirmation and trigger

- CONFIRMED at counter-pivot availability; no resumption breakout or intrinsic trading trigger required.

### Invalidation

- Before completion, r>=1 or an opposing buffered close through the protected trend pivot ends corrective eligibility. Later breach ends only the active correction thesis, retaining the snapshot.

### Expiry

- Expire at current_index-earliest_source_regime_or_impulse_anchor>=maximum_age, default 100 bars; correction cannot reset age.

### Failure modes

- Adverse closes alone are incomplete; unknown coverage/zero impulse distance is INSUFFICIENT_DATA.

### Chart appearance

- Persist impulse/counter-pivot IDs, depth and availability; render completed geometry only within cursor.

### AI explanation

Impulse [A,B] corrected to [X], depth [r], with protected [level] intact at [available_at].

### Strategy integration

- Explicit close-time correction setup/filter or separate trigger/exit opt-in only; no automatic trades, exits or sizing.

### ML features

Mandatory: frozen impulse; counter-pivot; depth; protected level.

Optional: volume contraction.

Prohibited: future endpoint; automatic resumption.

### Machine-readable definition

The complete entry with ID `corrective_leg` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Impulse100->110 ends30; low40=106; protected95 intact. Expected: Correction r0.4 confirmed42.

- **negative**: Impulse100->110; opposing low99. Expected: r1.1 is not partial correction.

- **invalidated**: Developing correction; protected95; close94.8. Expected: Trend thesis ends; no completed correction.

- **ambiguous**: 100->110 impulse; bar39 coverage unknown before low40. Expected: INSUFFICIENT_DATA depth/continuity.

- **time_integrity**: Low40 confirmed42; evaluate41. Expected: Developing only; no completed leg41.

### Limitations

- Counter-pivot confirmation lags; a completed correction need not lead to continuation.

### References and provenance

Engineering/research limitation: Strategy Labs partial-leg engineering convention; sensitivity and detector conformance remain unverified..

## Downtrend

### Identity

`downtrend@1.0.0` | market_structure/directional_regime | operational | conventional bias: bearish | status: **specification_only**. Aliases: falling market structure.

### What it represents

A completed sequence of lower highs and lower lows establishes a causal bearish regime, not an executable short or return forecast.

### Prerequisites

- Inherit the universal framework and parameter-profile 1.0.0. Require the latest two highs and lows in four alternating confirmed extrema within uninterrupted coverage.

### Exact geometry

- eps defaults to 0.1% of the frozen four-pivot median. Require H1-H2>eps and L1-L2>eps; anchor span >=minimum_duration, default 6 bars. Protected high=H2.

### Formation stages

- Collect both falling pairs chronologically; publish after final q+pivot_span close. Later sequences create dated revisions.

### Validity rules

- Mandatory: both comparisons and current close <=H2*(1+breakout_buffer_pct/100). Slope and volume are optional separate conditions.

### Confirmation and trigger

- Structure is CONFIRMED when all anchors are available, without a further bearish breakout or intrinsic trading trigger.

### Invalidation

- An opposing buffered close above H2 ends the active bearish thesis. Conflicting subsequent pivots end regime eligibility, not historical LH/LL facts.

### Expiry

- At current_index-first_anchor >=maximum_age, default 100 bars, expire active use of this snapshot, retaining historical evidence.

### Failure modes

- Falling highs with rising lows are mixed, not downtrend. Equal-buffer comparisons are AMBIGUOUS; incomplete context is INSUFFICIENT_DATA.

### Chart appearance

- Persist pivots, protected high, availability and revision effective_at; show only cursor-available evidence.

### AI explanation

Highs [H1,H2] and lows [L1,L2] fall beyond [eps]; bearish structure known at [available_at].

### Strategy integration

- Explicit close-time setup/filter or separate trigger/exit opt-in only. No automatic shorts, exits or sizing; spot restrictions remain authoritative.

### ML features

Mandatory: ordered falling pairs; protected high; availability.

Optional: slope; relative volume.

Prohibited: future regime assignment; implicit short permission.

### Machine-readable definition

The complete entry with ID `downtrend` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: H20=110,L24=100,H28=105,L32=95; known34. Expected: Downtrend at34; eps0.1025.

- **negative**: Highs110->105; lows100->101. Expected: Mixed sequence, not downtrend.

- **invalidated**: Protected105; later close105.3>105.105. Expected: Bearish thesis ends; original LH/LL remain.

- **ambiguous**: Highs110->109.95; lows100->95. Expected: High comparison ambiguous.

- **time_integrity**: Low32 confirmed34; cursor33. Expected: No downtrend label or operand at33.

### Limitations

- Two-sided pivots delay regime changes; pool-specific candles do not describe an exchange-wide trend.

### References and provenance

Engineering/research limitation: Strategy Labs buffered-pivot engineering convention; external verification and empirical regime usefulness remain research gaps..

## Expansion

### Identity

`expansion@1.0.0` | market_structure/volatility_measurement | heuristic | conventional bias: neutral | status: **specification_only**. Aliases: range expansion.

### What it represents

Larger price envelope and mean candle range identify volatility expansion, not directional conviction, executable depth or a prior compression release.

### Prerequisites

- Inherit the universal framework and parameter-profile 1.0.0; require two consecutive nonoverlapping settled windows with uninterrupted coverage.

### Exact geometry

- window_bars=6, bounds 6..100 bars and >=minimum_duration; rationale: comparable blocks. With W=max(H)-min(L), M=mean(H-L), require W1/W0>=expansion_ratio and M1/M0>=expansion_ratio. expansion_ratio=2, bounds 1.01..20 ratio; rationale: joint envelope/range expansion rather than one isolated extreme.

### Formation stages

- Freeze older window, complete newer window, then classify at its final close. Subsequent evaluations have separate effective snapshots.

### Validity rules

- Mandatory: W0,M0>0; require 2*window_bars-1<maximum_age or reject configuration. ATR and relative volume are optional contextual features.

### Confirmation and trigger

- CONFIRMED on both measured ratios; no preceding compression or breakout is mandatory. No intrinsic trading trigger.

### Invalidation

- Failure of either ratio in a later measurement ends active expansion, not the earlier historical classification. Gaps terminate the active window context.

### Expiry

- Expire at current_index-first_older_window_index>=maximum_age, default 100 bars. Do not extend an old measurement's age by overwriting its start.

### Failure modes

- One distant wick can widen W without satisfying M. Missing/zero denominators are INSUFFICIENT_DATA, not infinite expansion.

### Chart appearance

- Persist window endpoints, ratios and availability; render neutral versioned states only within cursor.

### AI explanation

Windows [windows] expanded width [width_ratio] and mean range [range_ratio] above [threshold] at [evaluation_time].

### Strategy integration

- Explicit close-time expansion setup/filter or separate trigger/exit opt-in only; no automatic orders, exits or sizing.

### ML features

Mandatory: closed windows; envelope/range ratios.

Optional: ATR; relative volume.

Prohibited: direction from volatility; future extremes.

### Machine-readable definition

The complete entry with ID `expansion` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Windows20..25,26..31; W0=4,W1=10,M0=0.8,M1=2. Expected: Ratios2.5/2.5; expansion31.

- **negative**: W0=4,W1=10,M0=0.8,M1=1. Expected: Range ratio1.25 fails2 threshold.

- **invalidated**: Expansion31; next snapshot ratios1.25/1.25. Expected: Expansion thesis ends; preserve snapshot31.

- **ambiguous**: W0=4 but M0=0 across flat-price bars. Expected: INSUFFICIENT_DATA mean-range ratio.

- **time_integrity**: Current window26..31; future high32=200. Expected: High32 cannot affect classification31.

### Limitations

- Outliers and window alignment affect ratios; preserve the pinned outlier policy without silent winsorisation.

### References and provenance

Engineering/research limitation: Bespoke Strategy Labs joint-expansion engineering heuristic; thresholds and empirical relevance remain unverified..

## Failed swing

### Identity

`failed_swing@1.0.0` | market_structure/failed_extension | methodology_dependent | conventional bias: bidirectional | status: **specification_only**. Aliases: price failure swing, non-sweep failure swing.

### What it represents

A trend's next pivot fails to extend without sweeping its prior extreme; this is price structure, not RSI.

### Prerequisites

- Inherit the universal framework and parameter-profile 1.0.0; require prior_up/down followed by three alternating confirmed anchors.

### Exact geometry

- After prior_up, H1,L1,H2 must occur in order with H2<H1-eps and no intervening high>H1+eps; mirror L1,H1,L2 for prior_down. Freeze eps from defining pivots' median, default 0.1%.

### Formation stages

- Known extreme -> correction -> failed extension; confirm at final q+pivot_span close.

### Validity rules

- Mandatory: prior protected pivot intact until publication and no sweep. Volume divergence is optional.

### Confirmation and trigger

- Failed extension is structurally CONFIRMED without a break. Optional later trigger crosses the intervening counter-pivot with the shared 0.1% buffered-close rule and prior-side close.

### Invalidation

- A buffered close beyond the original trend extreme ends the reversal thesis. After an optional upward trigger require later C<P*(1-b/100), or after downward trigger C>P*(1+b/100), strictly through the opposite buffer within1..failure_window=5 inclusive closes; retain the original swing facts.

### Expiry

- Optional trigger requires 0<age<trigger_window, default 10 bars from confirmation; maximum_age (default 100 bars) runs from earliest prior-regime anchor.

### Failure modes

- Swept extremes belong to SFP; equal-buffer extremes are AMBIGUOUS, not failed extensions.

### Chart appearance

- Persist three anchor IDs/availability, reference and trigger levels; render only cursor-available states/events.

### AI explanation

Attempt [second_extreme] failed to exceed [first_extreme]; correction [counter_pivot], confirmed [available_at].

### Strategy integration

- Explicit close-time failed-swing setup/filter or separate trigger/exit opt-in only; no automatic trades, exits or sizing.

### ML features

Mandatory: prior regime; three ordered pivots; no-sweep evidence.

Optional: volume divergence.

Prohibited: RSI substitution; future reversal result.

### Machine-readable definition

The complete entry with ID `failed_swing` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Prior_up; H20=100,L24=95,H28=99; protected90 intact. Expected: Bearish failed swing confirmed30, without breakdown.

- **negative**: Prior_up; H1=100,L1=95,H2=101. Expected: No failed extension.

- **invalidated**: Confirmed failed swing; later C100.2>100.1. Expected: Reversal thesis ends; historical LH retained.

- **ambiguous**: H1=100,H2=100.04; eps>=0.095. Expected: Equal-buffer extension ambiguous.

- **time_integrity**: H28 available30; cursor29. Expected: No confirmed failed swing29.

### Limitations

- The nickname varies across methods; the no-sweep rule intentionally narrows this definition.

### References and provenance

Engineering/research limitation: Strategy Labs price-swing engineering convention; terminology corroboration and relevance remain unresolved..

## Failed trend continuation

### Identity

`failed_trend_continuation@1.0.0` | market_structure/continuation_failure_event | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: failed structural resumption.

### What it represents

An opposing close breaches a completed continuation's corrective pivot; observed failure is never backdated.

### Prerequisites

- Inherit the universal framework and parameter-profile 1.0.0. Require a confirmed trend_continuation at a with its new corrective pivot P already known and unbroken.

### Exact geometry

- After bullish continuation, require previous C>=P*(1-b/100), current C<P*(1-b/100); bearish mirrors above P*(1+b/100), b=0.1% default. Failure must occur 1..failure_window closes after a, default 5 inclusive.

### Formation stages

- Freeze continuation/corrective-pivot identity; watch later closes and emit first contradiction. Prior BOS is optional.

### Validity rules

- Mandatory: continuous crossing evidence and source age eligible. Preserve both original continuation and failure timestamps; volume is optional.

### Confirmation and trigger

- Failure is CONFIRMED at the actual opposing close, not at a. No additional breakout or intrinsic trade trigger is required.

### Invalidation

- A gap ends the watch. Afterwards, buffered recovery beyond the original continuation extreme ends opposing follow-through, preserving both events.

### Expiry

- End watch before crossing when current_index-a>failure_window (default 5 closes) or current_index-earliest_source_anchor>=maximum_age (default 100 bars), whichever occurs first.

### Failure modes

- Wick breaches fail. Reversals outside the horizon cannot relabel old continuations as this failure event.

### Chart appearance

- Persist linked continuation/failure IDs, P, crossing closes and availability; cursor before failure shows continuation only.

### AI explanation

Continuation [source_id] from [a] failed [failure_time]: [close] crossed [threshold].

### Strategy integration

- Explicit close-time failure setup/filter or separate trigger/exit opt-in only; no automatic reversal, exit or sizing.

### ML features

Mandatory: continuation identity; corrective pivot; failure age.

Optional: prior BOS; volume.

Prohibited: backdated failure label; automatic stop.

### Machine-readable definition

The complete entry with ID `failed_trend_continuation` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Continuation34: H112,L105; C35=105.4,C36=104.8. Expected: Failure36 below104.895, age2.

- **negative**: L105; low36=104,C36=105.2. Expected: No close breach, no failure.

- **invalidated**: Failure36; recovery C38=112.3>112.112. Expected: Opposing thesis ends; both events retained.

- **ambiguous**: Continuation34; interval35 unfetched before close36=104.8. Expected: INSUFFICIENT_DATA; no bridged crossing.

- **time_integrity**: Continuation34; failure36; evaluate35. Expected: No failure outcome in prefix35.

### Limitations

- This structural failure convention differs from a losing simulated trade or a failed BOS.

### References and provenance

Engineering/research limitation: Strategy Labs early-contradiction engineering convention; horizon sensitivity and detector implementation remain unvalidated..

## Higher high

### Identity

`higher_high@1.0.0` | market_structure/pivot_comparison | operational | conventional bias: bullish | status: **specification_only**. Aliases: HH.

### What it represents

A later confirmed high exceeds the immediately preceding confirmed high. This historical comparison alone establishes neither an uptrend nor continued appreciation.

### Prerequisites

- Inherit the universal framework and parameter-profile 1.0.0. Require consecutive high pivots q1<q2 within one uninterrupted instrument/timeframe segment.

### Exact geometry

- Freeze reference_price=median(H1,H2) and eps=reference_price*0.1/100 under the default level_tolerance_pct. Require H2-H1>eps; use wick highs, not closes.

### Formation stages

- H1 is already confirmed; q2 remains provisional until its right window completes. Then compare the consecutive high pair, without skipping intervening highs.

### Validity rules

- Mandatory: both pivot windows complete, source identity equal, age eligible. Rising lows and volume are optional separate filters.

### Confirmation and trigger

- CONFIRMED at q2+pivot_span close, default q2+2. No additional breakout or intrinsic trade trigger.

### Invalidation

- Provisional q2 may fail its pivot test. Completed HH never becomes invalid retrospectively; a later confirmed LH ends an active HH-progression thesis only.

### Expiry

- Reference eligibility ends at current_index-q1 >= maximum_age, default 100 bars; the HH comparison remains historical evidence.

### Failure modes

- A difference <=eps is equal/AMBIGUOUS, not HH or LH; missing earlier high is INSUFFICIENT_DATA.

### Chart appearance

- Link high anchors, prices, eps, IDs and availability; render HH only from q2+pivot_span close.

### AI explanation

High [H2] exceeds [H1] by [difference], above [eps], known at [available_at].

### Strategy integration

- Explicit close-time opt-in may use HH as setup/filter or define trigger/exit rules. No automatic trades, exits or sizing.

### ML features

Mandatory: consecutive confirmed highs; frozen eps.

Optional: higher-low context.

Prohibited: future highs; rewritten completed HH.

### Machine-readable definition

The complete entry with ID `higher_high` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: H1=100 at20; H2=102 at30, confirmed32. Expected: HH: 2>eps0.101 at32.

- **negative**: Confirmed highs100 then99. Expected: LH, not HH.

- **invalidated**: HH100->102; next confirmed high101. Expected: Progression thesis ends; original HH retained.

- **ambiguous**: Highs100 and100.05; eps0.100025. Expected: Equal/AMBIGUOUS comparison.

- **time_integrity**: q2=30; cursor31; pivot available32. Expected: No HH before32, even on final-chart playback.

### Limitations

- A higher wick high can coexist with falling lows; it is not a close-based BOS.

### References and provenance

Engineering/research limitation: Strategy Labs consecutive-high engineering convention; terminology verification, empirical calibration and detector conformance remain unresolved..

## Higher low

### Identity

`higher_low@1.0.0` | market_structure/pivot_comparison | operational | conventional bias: bullish | status: **specification_only**. Aliases: HL.

### What it represents

A confirmed trough exceeds its preceding confirmed trough: reduced downside extension, not evidence that rising prices will resume.

### Prerequisites

- Inherit universal data/timing/annotation gates and parameter-profile 1.0.0. Use consecutive low pivots q1<q2 from one contiguous settled pool/timeframe series.

### Exact geometry

- Fix reference_price=median(L1,L2); eps defaults to 0.1% of that median. Require L2-L1>eps using pivot lows, irrespective of candle body direction.

### Formation stages

- Confirm L1 first; wait for all q2 right neighbours. Compare only when q2 becomes available, retaining both source windows.

### Validity rules

- Mandatory: strict pivot selection, complete chronological evidence and eligible age. Higher highs may be an explicit optional context condition.

### Confirmation and trigger

- Structural HL is CONFIRMED at q2+pivot_span close, default q2+2, without requiring a break above an intervening high.

### Invalidation

- A provisional low can fail before confirmation. Once completed, HL remains a fact; a subsequent confirmed LL ends the active rising-trough thesis, not the historical HL.

### Expiry

- Active use expires when current_index-q1 >= maximum_age, default 100 bars; no retrospective relabelling or deletion.

### Failure modes

- Equal-buffer lows are AMBIGUOUS; one low only is INSUFFICIENT_DATA. Never bridge a missing interval.

### Chart appearance

- Join L1/L2 anchors with IDs, eps and availability; render HL only from q2+pivot_span close within cursor.

### AI explanation

[L2]-[L1]=[difference]>[eps]; HL first known [available_at].

### Strategy integration

- Explicit close-time opt-in may use HL as setup/filter or define trigger/exit rules. No automatic orders, exits or sizing.

### ML features

Mandatory: consecutive low IDs; pivot availability; eps.

Optional: HH context.

Prohibited: future trough selection; retroactive invalidation.

### Machine-readable definition

The complete entry with ID `higher_low` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: L1=90 at20; L2=95 at30, available32. Expected: HL: 5>eps0.0925 at32.

- **negative**: Confirmed lows90 then88. Expected: LL, not HL.

- **invalidated**: HL90->95; next confirmed low93. Expected: Rising-trough thesis ends; HL persists.

- **ambiguous**: Lows90 then90.04; eps0.09002. Expected: No directional comparison.

- **time_integrity**: Low30=95; cursor31; low32 not yet settled. Expected: HL unavailable until close32 is admitted.

### Limitations

- HL can accompany falling highs; wick troughs are not executable support fills.

### References and provenance

Engineering/research limitation: Strategy Labs rising-trough engineering convention; source verification, timeframe sensitivity and detector conformance remain unresolved..

## Impulse leg

### Identity

`impulse_leg@1.0.0` | market_structure/directional_leg | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: directional displacement leg.

### What it represents

Close displacement exceeds pre-leg volatility: measured movement, not buying pressure, breakout evidence or assured continuation.

### Prerequisites

- Inherit universal data/timing/annotation gates and parameter-profile 1.0.0; require strict origin pivot a and positive Wilder ATR(14) at a-1.

### Exact geometry

- Choose latest confirmed low for d=+1, high for d=-1. Freeze C[a], ATR[a-1]; require d*(C[k]-C[a])>=impulse_atr*ATR[a-1], default 2 ATR, and a+pivot_span<=k.

### Formation stages

- Observe origin, await availability, publish first eligible settled k; freeze endpoint. Extensions create separately dated revisions.

### Validity rules

- Mandatory: continuity, fixed direction and pre-start denominator. Boundary breaks and volume expansion are optional, never requirements.

### Confirmation and trigger

- CONFIRMED at k when displacement and origin availability jointly hold; never backdate to an earlier threshold crossing. No intrinsic trade trigger.

### Invalidation

- Before confirmation, an opposing buffered close beyond the origin wick invalidates the candidate. Afterwards it ends a continuation thesis, never erasing the measured impulse.

### Expiry

- Expire active eligibility at current_index-a>=maximum_age, default 100 bars; an extension does not move that instance's origin.

### Failure modes

- Missing/zero pre-ATR is INSUFFICIENT_DATA. A candle serving as both pivot kinds is AMBIGUOUS direction without an explicit selector.

### Chart appearance

- Persist origin/endpoint closes, wick, ATR source and availability; render only cursor-available revisions.

### AI explanation

[direction] displacement [distance] from [origin] reaches [multiple] of ATR [pre_ATR] at [available_at].

### Strategy integration

- Explicit close-time impulse setup/filter or separate trigger/exit opt-in only; no automatic orders, exits or sizing.

### ML features

Mandatory: origin pivot; pre-start ATR; close displacement.

Optional: relative volume; BOS.

Prohibited: future ATR; retrospective best endpoint.

### Machine-readable definition

The complete entry with ID `impulse_leg` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: a20 low99.5,C100; ATR19=2; first eligible C25=104. Expected: Up impulse25: displacement4=2ATR.

- **negative**: Origin C100; ATR[a-1]=2; maximum C103.9. Expected: 3.9<4; no impulse.

- **invalidated**: Origin low99.5; pre-confirmation C23=99.2<99.4005. Expected: Invalidate upward candidate.

- **ambiguous**: Origin20 is both strict high and low. Expected: AMBIGUOUS direction; do not choose profitable side.

- **time_integrity**: ATR19=2; move3.5; future ATR25=1. Expected: Still ineligible; never replace denominator.

### Limitations

- Displacement ignores path efficiency; two ATR remains uncalibrated.

### References and provenance

Engineering/research limitation: Strategy Labs impulse-scaling engineering convention; empirical calibration and detector conformance remain unresolved..

## Lower high

### Identity

`lower_high@1.0.0` | market_structure/pivot_comparison | operational | conventional bias: bearish | status: **specification_only**. Aliases: LH.

### What it represents

A confirmed high falls below its preceding confirmed high: reduced upward extension, not necessarily downtrend or reversal.

### Prerequisites

- Inherit the universal framework and parameter-profile 1.0.0. Require consecutive confirmed high pivots q1<q2, identical source identity and uninterrupted coverage.

### Exact geometry

- Freeze reference_price=median(H1,H2) and default eps=0.001*reference_price. Require H1-H2>eps. A candle close below H1 alone does not establish LH.

### Formation stages

- Retain the already known first high. Evaluate the next high only after its full strict right-side window completes; do not choose a later favourable pair.

### Validity rules

- Mandatory: causal pivot evidence and maximum_age eligibility. A lower-low condition or volume screen is optional, not implicit.

### Confirmation and trigger

- CONFIRMED at q2+pivot_span close, default q2+2. No neckline break or intrinsic trading trigger is necessary.

### Invalidation

- A right-side high can invalidate a provisional q2. A completed LH is immutable; a subsequent confirmed HH ends only an active falling-high thesis.

### Expiry

- Expire active-reference use at current_index-q1 >= maximum_age, default 100 bars, retaining the completed comparison.

### Failure modes

- Within-eps highs are AMBIGUOUS, not bearish. Missing either complete pivot window is INSUFFICIENT_DATA.

### Chart appearance

- Persist H1/H2, distance, IDs and availability; render LH only from q2+pivot_span close within cursor.

### AI explanation

High [H2] is below [H1] by [difference]>[eps]; evidence completed at [available_at].

### Strategy integration

- Explicit close-time LH setup/filter or separate trigger/exit opt-in only. No automatic shorts, exits or sizing; account restrictions remain authoritative.

### ML features

Mandatory: consecutive high prices; availability; frozen eps.

Optional: LL context.

Prohibited: future pair selection; erasing historical LH.

### Machine-readable definition

The complete entry with ID `lower_high` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: H1=110 at20; H2=105 at30, confirmed32. Expected: LH: 5>eps0.1075 at32.

- **negative**: Confirmed highs110 then112. Expected: HH, not LH.

- **invalidated**: LH110->105; next confirmed high108. Expected: Falling-high thesis ends; LH retained.

- **ambiguous**: Highs110 then109.95; eps0.109975. Expected: Equal/AMBIGUOUS, not LH.

- **time_integrity**: q2=30; low timeframe cursor31; availability32. Expected: Neither overlay nor operand exposes LH at31.

### Limitations

- LH does not establish bearish close acceptance; rising lows can produce compression instead.

### References and provenance

Engineering/research limitation: Strategy Labs falling-high engineering convention; terminology verification, predictive relevance and detector conformance unresolved..

## Lower low

### Identity

`lower_low@1.0.0` | market_structure/pivot_comparison | operational | conventional bias: bearish | status: **specification_only**. Aliases: LL.

### What it represents

A confirmed low extends below its preceding confirmed low: historical geometry, not continued-selling probability or evidence of hidden stops.

### Prerequisites

- Inherit universal data/timing/annotation gates and parameter-profile 1.0.0. Require consecutive confirmed lows q1<q2 in one gap-free segment.

### Exact geometry

- reference_price=median(L1,L2), fixed when both are known; default eps=0.1% of reference_price. LL requires L1-L2>eps, using lows rather than closes.

### Formation stages

- Confirm L1, observe provisional q2, then complete q2's right window. Publish the comparison only when both strict pivots exist.

### Validity rules

- Mandatory: valid complete windows and eligible age. Falling highs and relative volume remain optional explicit filters.

### Confirmation and trigger

- CONFIRMED at q2+pivot_span close, default q2+2; no separate downside close or intrinsic trade trigger is required.

### Invalidation

- A provisional q2 fails on an equal/lower right neighbour. Completed LL is never retrospectively invalidated; a later confirmed HL ends its active falling-trough thesis.

### Expiry

- Expire active use at current_index-q1>=maximum_age, default 100 bars; preserve the LL fact.

### Failure modes

- Within-eps differences are AMBIGUOUS; missing coverage/prior low means INSUFFICIENT_DATA, never zero substitution.

### Chart appearance

- Persist low anchors, IDs, eps and availability; render LL at q2 only from q2+pivot_span close within cursor.

### AI explanation

Low [L2] extends [difference] below [L1], beyond [eps]; first known at [available_at].

### Strategy integration

- Explicit close-time opt-in may use LL as setup/filter or define trigger/exit rules. No automatic shorts, exits or sizing.

### ML features

Mandatory: consecutive low prices and IDs; availability; eps.

Optional: LH context.

Prohibited: unconfirmed troughs; retroactive LL removal.

### Machine-readable definition

The complete entry with ID `lower_low` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: L1=100 at20; L2=95 at30, known32. Expected: LL: 5>eps0.0975 at32.

- **negative**: Confirmed lows100 then102. Expected: HL, not LL.

- **invalidated**: LL100->95; next confirmed low97. Expected: Falling-trough thesis ends; LL fact remains.

- **ambiguous**: Lows100 then99.96; eps0.09998. Expected: Equal/AMBIGUOUS comparison.

- **time_integrity**: q2=30; complete future window confirms32; evaluate31. Expected: LL unavailable at31; later lows cannot rewrite prefix31.

### Limitations

- Higher highs can coexist with LL; expanding structure is not automatically a downtrend.

### References and provenance

Engineering/research limitation: Strategy Labs falling-trough engineering convention; source verification, Solana sensitivity and detector conformance remain unresolved..

## Market structure shift

### Identity

`market_structure_shift@1.0.0` | market_structure/confirmed_opposing_sequence | methodology_dependent | conventional bias: bidirectional | status: **specification_only**. Aliases: MSS.

### What it represents

Selected MSS requires CHoCH, displacement and completed opposing pivots; CHoCH alone cannot establish it.

### Prerequisites

- Inherit universal framework/parameter-profile 1.0.0. Require CHoCH c, latest confirmed original trend-direction pivot p known before c, positive Wilder ATR(14) at p-1.

### Exact geometry

- Freeze C[p], ATR[p-1]; d=-1 after prior_up, +1 after prior_down. First d*(C[j]-C[p])>=impulse_atr*ATR[p-1], j>=c, requires j-c<trigger_window; defaults 2 ATR/10 bars. After j require first four alternating pivots L1,H1,L2,H2 with LL/LH bearish; bullish mirrors HH/HL. eps defaults to 0.1% of their frozen median.

### Formation stages

- Chronology: known trend/p, CHoCH, displacement j, first four opposing pivots, final q+pivot_span availability.

### Validity rules

- Mandatory: positive pre-impulse ATR, opposing sequence and no reclaim inside the CHoCH level. Volume is optional.

### Confirmation and trigger

- CONFIRMED only at final pivot availability; no further breakout is needed and no intrinsic trade trigger follows.

### Invalidation

- Before completion, bearish C>=broken_low/bullish C<=broken_high invalidates development. Afterwards, buffered opposing close through the new protected pivot ends the thesis; preserve historical events.

### Expiry

- Expire at current_index-earliest_original_regime_anchor>=maximum_age (default 100 bars); displacement horizon cannot reset age.

### Failure modes

- Mixed pivots fail; missing ATR/pivots is INSUFFICIENT_DATA, not negative.

### Chart appearance

- Persist p/pre-ATR source, c,j and pivot IDs/availability; reveal only cursor-available stages.

### AI explanation

CHoCH [c], displacement [distance]/[pre_ATR], then [opposing_pivots] establish MSS at [available_at].

### Strategy integration

- Explicit close-time MSS setup/filter or separate trigger/exit opt-in only; no automatic reversal, exit or sizing.

### ML features

Mandatory: CHoCH; pre-impulse ATR; four opposing pivots.

Optional: relative volume.

Prohibited: CHoCH-only MSS; future ATR.

### Machine-readable definition

The complete entry with ID `market_structure_shift` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Prior_up; p30 C109,ATR29=2; CHoCH40 C104.8<L105; L44=100,H48=103,L52=97,H56=101. Expected: Displacement4.2>=4; bearish MSS58.

- **negative**: CHoCH c40; ATR[p-1]=10; maximum opposing displacement12. Expected: No MSS: displacement12 below20.

- **invalidated**: CHoCH40 below105; C42=105.2 before sequence completion. Expected: Candidate invalidated; retain CHoCH.

- **ambiguous**: Post-j low and high both at44. Expected: AMBIGUOUS order; no opposing sequence.

- **time_integrity**: Final pivot56 available58; cursor57; future ATR1. Expected: No MSS57; retain ATR29=2 denominator.

### Limitations

- Delayed first-sequence confirmation can reject visually plausible shifts.

### References and provenance

Engineering/research limitation: Bespoke Strategy Labs MSS engineering convention; competing methods, thresholds and detector conformance remain unvalidated..

## Potential trend reversal

### Identity

`potential_trend_reversal@1.0.0` | market_structure/reversal_hypothesis | heuristic | conventional bias: bidirectional | status: **specification_only**. Aliases: opposing-pivot warning.

### What it represents

An opposing pivot warns that directional progress has stalled while the protected trend pivot still holds. Potential is not an accomplished reversal.

### Prerequisites

- Inherit the universal framework and parameter-profile 1.0.0. Require an earlier confirmed prior_up/down snapshot and its frozen protected pivot.

### Exact geometry

- Prior_up: next confirmed high falls >eps below preceding high while protected low holds. Prior_down mirrors to a higher low. Freeze eps from defining pivots' median, default 0.1%.

### Formation stages

- Observe failed extension; complete its right window, then publish at q+pivot_span close with original regime identity.

### Validity rules

- Mandatory: chronological opposing pivot and no prior opposing buffered close through the protected pivot. Volume or weakening agreement is optional.

### Confirmation and trigger

- The warning is structurally CONFIRMED without CHoCH. A strategy may separately request a later CHoCH trigger within 0<age<trigger_window, default 10 bars after confirmation.

### Invalidation

- Bearish warning fails on C>warning_high*(1+b/100); bullish mirrors C<warning_low*(1-b/100), default b=0.1%. End the thesis, preserving historical pivots.

### Expiry

- Expire at current_index-earliest_regime_anchor>=maximum_age, default 100 bars; optional trigger horizons cannot reset age.

### Failure modes

- Mixed pivots cannot prove reversal; equal-buffer comparisons are AMBIGUOUS, absent regime INSUFFICIENT_DATA.

### Chart appearance

- Show warning pivot, protected level and availability; label potential rather than reversal, clipped to cursor.

### AI explanation

Opposing pivot [pivot] interrupts [regime_id]; protected [level] remains intact at [available_at].

### Strategy integration

- Explicit close-time warning setup/filter or separate trigger/exit opt-in only; no automatic trades, exits or sizing.

### ML features

Mandatory: prior regime; opposing pivot; protected level.

Optional: weakening; volume.

Prohibited: future reversal labels; guaranteed outcome.

### Machine-readable definition

The complete entry with ID `potential_trend_reversal` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Prior up high110, protected95; high40=108 confirmed42. Expected: Bearish potential at42; no CHoCH needed.

- **negative**: Prior_up H110,L95; next confirmed high112. Expected: Continuation, not opposing warning.

- **invalidated**: Warning high108; later close108.3>108.108. Expected: Active reversal thesis ends; LH retained.

- **ambiguous**: High110->109.96; eps>=0.10. Expected: Equal/AMBIGUOUS, no warning.

- **time_integrity**: Warning pivot40; evaluate41; availability42. Expected: No warning before42.

### Limitations

- Warnings can resolve into consolidation or renewed trend instead.

### References and provenance

Engineering/research limitation: Strategy Labs engineering warning; source corroboration and calibration remain unverified..

## Pullback

### Identity

`pullback@1.0.0` | market_structure/bounded_correction | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: shallow trend correction.

### What it represents

A completed shallow correction stays inside the configured impulse retracement cap; no resumption or universal trading rule follows.

### Prerequisites

- Inherit the universal framework and parameter-profile 1.0.0; require the corrective_leg evidence, its prior trend, frozen impulse and protected pivot.

### Exact geometry

- For impulse A->B, D=abs(B-A)>0 and direction d, r=d*(B-X)/D using the worst post-endpoint wick. Require 0<r<=maximum_retracement, default 0.5 ratio, and confirmed opposing pivot at X.

### Formation stages

- Known impulse precedes opposing pivot q; publish after q+pivot_span close, never at the trough.

### Validity rules

- Mandatory: corrective_leg continuity/containment and shallow depth, including right-window wicks. Volume contraction is optional.

### Confirmation and trigger

- CONFIRMED at pivot availability without breakout. Optional later resumption crosses frozen B using shared buffered-close and preceding-side rules.

### Invalidation

- Depth exceeding the cap or a protected-pivot buffered close ends the active shallow-pullback thesis before trigger checks; preserve any earlier completed snapshot.

### Expiry

- Optional resumption: 0<age<trigger_window (default 10 bars after confirmation); current_index-earliest_source_anchor<maximum_age (default 100 bars), including regime/impulse anchors.

### Failure modes

- Deep corrections fail. A candle touching invalidation and resumption gets no favourable intrabar ordering; invalidation takes precedence.

### Chart appearance

- Persist A,B,X, cap, protected level and availability; clip pivots/resumption events independently to cursor.

### AI explanation

Pullback [X] retraced [r] of impulse [A,B], within cap [cap], known [available_at].

### Strategy integration

- Explicit close-time pullback setup/filter or separate trigger/exit opt-in only; no automatic trades, exits or sizing.

### ML features

Mandatory: confirmed correction; worst wick depth; cap.

Optional: volume contraction.

Prohibited: ignored right-window lows; automatic dip buying.

### Machine-readable definition

The complete entry with ID `pullback` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Impulse100->110; low40=105, available42; protected95 intact. Expected: r0.5 qualifies at42.

- **negative**: Impulse100->110; opposing low104.9. Expected: r0.51 exceeds0.5 cap.

- **invalidated**: Confirmed depth0.4 at106; later wick103 before trigger. Expected: Depth0.7 ends shallow thesis; old snapshot retained.

- **ambiguous**: Impulse endpoint30 unfrozen; final chart substitutes high32. Expected: AMBIGUOUS identity; require selected frozen impulse.

- **time_integrity**: Low40=105; evaluate41; availability42. Expected: No completed pullback41.

### Limitations

- Shallow depth need not survive fees, slippage or participation limits.

### References and provenance

Engineering/research limitation: Strategy Labs bounded-correction engineering convention; 0.5 is unvalidated and detector conformance remains outstanding..

## Retracement

### Identity

`retracement@1.0.0` | market_structure/leg_measurement | operational | conventional bias: neutral | status: **specification_only**. Aliases: impulse depth ratio.

### What it represents

Excursion against a frozen impulse measures depth, without requiring corrective completion or predicting Fibonacci responses.

### Prerequisites

- Inherit the universal framework and parameter-profile 1.0.0. Before measuring, require a known impulse A=C[a] to B=C[e], direction d and D=abs(B-A)>0.

### Exact geometry

- For t>e, X[t]=min(L[e+1:t]) upward, max(H[e+1:t]) downward. r[t]=d*(B-X[t])/D; publish when r>0. No mandatory cap; maximum_retracement, default 0.5, is only an explicitly selected shallow filter.

### Formation stages

- Freeze impulse first; record closed post-endpoint depth snapshots. Later adverse extremes create revisions, never rewritten earlier ratios.

### Validity rules

- Mandatory: every measured interval covered/settled. A confirmed opposing pivot is optional completion context, not required arithmetic.

### Confirmation and trigger

- Each positive-depth snapshot is CONFIRMED at its evaluating close. No breakout, pivot completion or intrinsic trade trigger.

### Invalidation

- r>=1 ends an active partial-retracement thesis, not the arithmetic observation. Invalidating source continuity makes further values unavailable; existing versioned snapshots remain.

### Expiry

- Expire at current_index-a>=maximum_age (default 100 bars); revisions retain impulse origin.

### Failure modes

- Zero D makes the ratio undefined. An unfrozen endpoint is AMBIGUOUS identity; a missing interval is INSUFFICIENT_DATA, never zero depth.

### Chart appearance

- Persist endpoint/worst-wick IDs, ratio and availability; render the cursor's snapshot, not final maximum depth.

### AI explanation

As of [evaluation_time], impulse [A,B] has adverse extreme [X] and retracement [r].

### Strategy integration

- Explicit close-time retracement setup/filter or separate trigger/exit opt-in only; no automatic orders, exits or sizing.

### ML features

Mandatory: fixed impulse; worst adverse wick; as-of close.

Optional: corrective pivot.

Prohibited: future worst depth; automatic Fibonacci targets.

### Machine-readable definition

The complete entry with ID `retracement` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Impulse100->110 ends30; worst low31..35=106. Expected: r35=0.4, no pivot required.

- **negative**: A=B=100; adverse low98. Expected: Undefined denominator, no retracement classification.

- **invalidated**: 100->110 snapshot0.4; later worst low99.8. Expected: r1.02 ends partial thesis; prior0.4 persists.

- **ambiguous**: Competing unfrozen endpoints110 and112 at30/32. Expected: AMBIGUOUS source selection; no best-fit endpoint.

- **time_integrity**: Low35=106; future low40=102; cursor35. Expected: Show0.4, never future0.8.

### Limitations

- Wick depth differs from close-to-close drawdown and cannot reveal intrabar order.

### References and provenance

Engineering/research limitation: Strategy Labs engineering ratio convention; naming equivalence and empirical filter usefulness remain unverified..

## Reversal leg

### Identity

`reversal_leg@1.0.0` | market_structure/opposing_directional_leg | methodology_dependent | conventional bias: bidirectional | status: **specification_only**. Aliases: completed opposing structural leg.

### What it represents

Opposing displacement gains completed opposite pivot structure at the chosen scale, not proof every timeframe has reversed.

### Prerequisites

- Inherit universal framework/parameter-profile 1.0.0. Before opposition freeze prior_up/down, latest confirmed directional pivot p, C[p] and positive Wilder ATR(14) at p-1.

### Exact geometry

- After p use first four alternating pivots: bearish L1,H1,L2,H2 with LL/LH, bullish H1,L1,H2,L2 with HH/HL. eps defaults to 0.1% of their frozen median. Let q=L2,d=-1 bearish; q=H2,d=+1 bullish. Require d*(C[q]-C[p])>=impulse_atr*ATR[p-1], default 2 ATR.

### Formation stages

- Known trend precedes opposing movement and four opposing pivots; await every availability, not just terminal q.

### Validity rules

- Before bearish completion, C<=H[p]*(1+b/100); bullish C>=L[p]*(1-b/100), default b=0.1%. BOS and volume expansion remain optional.

### Confirmation and trigger

- CONFIRMED at latest q_i+pivot_span close, not terminal anchor. No additional breakout or intrinsic trade trigger.

### Invalidation

- Original-extreme buffered recovery invalidates development. Afterwards, buffered opposing close through the new protected counter-pivot ends the reversed thesis, preserving the leg.

### Expiry

- Expire at current_index-earliest_prior_regime_anchor>=maximum_age (default 100 bars); delayed confirmation cannot reset age.

### Failure modes

- An impulse without both opposing comparisons is insufficient structure; same-candle opposing extrema are AMBIGUOUS order.

### Chart appearance

- Persist trend, p/pre-ATR, terminal q and pivot availability; render completion only from final availability within cursor.

### AI explanation

Leg [origin,terminal]: [distance]/[pre_ATR]; [pivot_sequence] completes [available_at].

### Strategy integration

- Explicit close-time reversal-leg setup/filter or separate trigger/exit opt-in only; no automatic reversal, exit or sizing.

### ML features

Mandatory: prior regime; pre-start ATR; opposing pivot pairs.

Optional: BOS; volume.

Prohibited: one-wick reversal; terminal-anchor backdating.

### Machine-readable definition

The complete entry with ID `reversal_leg` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Prior_up; p30 C109,ATR29=2; L44=100,H48=103,L52=97(C98),H56=101. Expected: Bearish leg displacement11>=4, confirmed58.

- **negative**: Displacement11,pre-ATR2; opposing highs103->104 and lows100->97. Expected: No LH pair, no completed reversal leg.

- **invalidated**: Completed bearish sequence protected high101; close60=101.3. Expected: Reversed thesis ends; leg evidence preserved.

- **ambiguous**: Required low/high both at44. Expected: AMBIGUOUS chronology; no forced alternation.

- **time_integrity**: Terminal low52 available54; final high56 available58; cursor55. Expected: No completed reversal leg before58.

### Limitations

- Reversal can remain a higher-timeframe correction.

### References and provenance

Engineering/research limitation: Strategy Labs reversal-leg engineering convention; calibration and detector conformance remain unverified..

## Sideways market

### Identity

`sideways_market@1.0.0` | market_structure/non_directional_regime | operational | conventional bias: neutral | status: **specification_only**. Aliases: range-bound regime.

### What it represents

Two supported horizontal boundaries define a neutral regime. Absence of an uptrend is not sufficient evidence of sideways trading.

### Prerequisites

- Inherit the universal framework and parameter-profile 1.0.0; require alternating confirmed highs/lows and Wilder ATR(14) for independent-touch departures.

### Exact geometry

- Use latest min_touches_per_boundary pivots per side, default 2. Freeze upper/lower at side medians, eps at 0.1% of all anchors' median. Require positive width, deviations<=eps, span>=minimum_duration (6 bars), absolute fitted slopes<=horizontal_slope_pct (0.05% per bar).

### Formation stages

- Separation>=touch_separation and departure>=touch_departure_atr*then-known ATR, defaults 3 bars/1 ATR. Confirm after all q+pivot_span closes.

### Validity rules

- Mandatory: all interior closes inside [lower-eps,upper+eps]. Volume is optional, never required for neutrality.

### Confirmation and trigger

- CONFIRMED on complete range evidence, without a breakout. No default directional trigger.

### Invalidation

- Failed pre-publication containment rejects the range. Later C>upper*(1+b/100) or C<lower*(1-b/100), default b=0.1%, ends the sideways thesis, preserving history.

### Expiry

- Expire at current_index-first_touch >=maximum_age, default 100 bars; gaps terminate continuity before further evaluation.

### Failure modes

- Mixed trend pairs alone are insufficient; dual extrema on one candle cannot supply chronological alternation.

### Chart appearance

- Store frozen bounds, touch IDs, departures and state; render only available anchors and effective revisions within cursor.

### AI explanation

Range [lower,upper] has [touches] independent reactions, slopes [slopes], confirmed at [available_at].

### Strategy integration

- Explicit close-time range setup/filter or separate trigger/exit opt-in only; no automatic trades, exits or sizing.

### ML features

Mandatory: bounds; touch availability; departures; slopes.

Optional: relative volume.

Prohibited: no-trend fallback; future fitted boundaries.

### Machine-readable definition

The complete entry with ID `sideways_market` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: L20=90,H24=100,L28=90.04,H32=100.04; ATR2; departures>=9. Expected: Range90.02..100.02 confirmed34.

- **negative**: Highs100->110; lows90->95. Expected: Directional slopes fail sideways rules.

- **invalidated**: Frozen upper100.02; later close101. Expected: Active range thesis ends.

- **ambiguous**: Both required extrema at candle28. Expected: AMBIGUOUS alternation; no invented ordering.

- **time_integrity**: Final touch32; cursor33; available34. Expected: No confirmed range before34.

### Limitations

- Narrow tolerances and sparse pools can leave this regime unclassified.

### References and provenance

Engineering/research limitation: Strategy Labs engineering range convention; thresholds are uncalibrated and detector cases unexecuted..

## Swing failure pattern

### Identity

`swing_failure_pattern@1.0.0` | market_structure/wick_reclaim_event | methodology_dependent | conventional bias: bidirectional | status: **specification_only**. Aliases: SFP, sweep and reclaim.

### What it represents

A wick pierces a swing extreme and closes inside; rejection does not demonstrate hidden stops, manipulation or intent.

### Prerequisites

- Inherit universal data/timing/annotation gates and parameter-profile 1.0.0. Reference q must already be confirmed: sweep k>q+pivot_span.

### Exact geometry

- High SFP: previous C<=P, H[k]>P+eps and C[k]<P-eps. Low SFP mirrors previous C>=P, L[k]<P-eps and C[k]>P+eps. eps defaults to 0.1% of reference pivot P.

### Formation stages

- Freeze P before k; observe wick/reclaim jointly only when k settles, never intrabar.

### Validity rules

- Mandatory: nonzero range and one resolved sweep direction. Volume and prior trend are optional context, not evidence of stop orders.

### Confirmation and trigger

- CONFIRMED at reclaim close k, without another breakout. Optional later trigger crosses k's opposite extreme using the shared buffered-close/previous-side rule.

### Invalidation

- Before an optional trigger, close beyond sweep H*(1+b/100), or L*(1-b/100), ends the reversal setup; b=0.1% default. Preserve the historical sweep/reclaim observation.

### Expiry

- Optional trigger requires 0<current_index-k<trigger_window, default 10 bars. Reference age expires at current_index-q>=maximum_age, default 100, before trigger checks.

### Failure modes

- Simultaneous high- and low-reference sweeps are AMBIGUOUS direction. Missing reference coverage is INSUFFICIENT_DATA.

### Chart appearance

- Persist reference/sweep IDs, extremes, reclaim and availability; render observed direction only from k close within cursor.

### AI explanation

[direction] sweep [extreme] passed [reference], then reclaimed at [close] on [event_time].

### Strategy integration

- Explicit close-time setup/filter or separate trigger/exit opt-in. No automatic trades, exits or sizing; wicks are not fills.

### ML features

Mandatory: prior reference availability; wick; reclaim close.

Optional: relative volume.

Prohibited: hidden-stop claims; forming-candle signals.

### Machine-readable definition

The complete entry with ID `swing_failure_pattern` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: P100 known22; C29=99.9; H30=100.4,L30=98,C30=99.8. Expected: Bearish SFP30; eps0.1.

- **negative**: P100; previous C99.9; H30=100.4,L30=98,C30=100.2. Expected: No reclaim, no SFP.

- **invalidated**: SFP H100.4; later C100.6>100.5004. Expected: Reversal setup invalidated; sweep retained.

- **ambiguous**: Known range90..100; H101,L89,C95. Expected: Both sweeps qualify; AMBIGUOUS direction.

- **time_integrity**: Reference pivot30 available32; proposed sweep31. Expected: Reference unavailable; no retrospective SFP31.

### Limitations

- OHLC cannot establish detailed intrabar order or executable liquidity.

### References and provenance

Engineering/research limitation: Strategy Labs buffered-reclaim engineering convention; source verification, calibration and detector execution remain outstanding..

## Swing high

### Identity

`swing_high@1.0.0` | market_structure/pivot_extremum | operational | conventional bias: neutral | status: **specification_only**. Aliases: pivot high, local high.

### What it represents

A confirmed local maximum records historical geometry, not resistance durability, seller identity or reversal probability.

### Prerequisites

- Inherit universal data/timing/annotation gates and parameter-profile 1.0.0. Require settled contiguous candles q-s..q+s; s=pivot_span, default 2 bars.

### Exact geometry

- H[q] must strictly exceed every neighbouring high within s bars on either side. Ties fail; level_tolerance_pct does not soften strict pivot selection.

### Formation stages

- Candidate at q close if all left highs are lower; publish only after every right neighbour closes lower.

### Validity rules

- Mandatory: complete valid OHLC context. ATR and volume are not required; optional prominence needs its own explicit ATR rule.

### Confirmation and trigger

- CONFIRMED at q+s close, never q close. No breakout or intrinsic trade trigger is required.

### Invalidation

- A right-side high >=H[q] invalidates the provisional candidate. Once confirmed, later higher prices end only an explicitly selected resistance thesis, not the pivot fact.

### Expiry

- Active reference eligibility expires when current_index-q >= maximum_age, default 100 bars. Retain the historical pivot.

### Failure modes

- A flat top is not strict. Missing right context is INSUFFICIENT_DATA, not a negative pivot.

### Chart appearance

- Persist anchor q/H[q], neighbour IDs, availability q+s close and state; render only when available_at<=cursor.

### AI explanation

High [price]/[anchor] exceeds [neighbours], first known [available_at].

### Strategy integration

- Explicit close-time opt-in may select setup/filter or separate trigger/exit rules. No automatic orders, exits or sizing.

### ML features

Mandatory: anchor high; neighbour highs and availability.

Optional: ATR prominence.

Prohibited: backfilled signals at q; future resistance outcomes.

### Machine-readable definition

The complete entry with ID `swing_high` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: q=20; highs[18:23]=[98,99,103,100,101]. Expected: Confirm 103 at close 22.

- **negative**: Highs=[98,99,103,103,101]. Expected: Tie disqualifies q.

- **invalidated**: q=20 high103 candidate; bar22 high104. Expected: Invalidate candidate, not a published pivot.

- **ambiguous**: Bar21 coverage unknown after q20 high103. Expected: INSUFFICIENT_DATA; no interpolated neighbour.

- **time_integrity**: Cursor21; qualifying pivot20 needs bar22. Expected: Hide pivot; future changes cannot affect prefix21.

### Limitations

- Pivot scale changes maxima; outside candles can be dual extrema without known intrabar order.

### References and provenance

Engineering/research limitation: Strategy Labs strict-pivot engineering convention; source verification, relevance and detector conformance remain unverified..

## Swing low

### Identity

`swing_low@1.0.0` | market_structure/pivot_extremum | operational | conventional bias: neutral | status: **specification_only**. Aliases: pivot low, local low.

### What it represents

A confirmed strict trough records historical geometry, not durable support, buyer identity or a profitable bounce.

### Prerequisites

- Inherit universal data/timing/annotation gates and parameter-profile 1.0.0. Require settled contiguous OHLC q-s..q+s; s=pivot_span, default 2 bars.

### Exact geometry

- L[q] must be strictly below every low at distances 1 through s on both sides. No equality buffer applies to selecting the pivot itself.

### Formation stages

- Candidate at q close if all left lows are higher; confirm only after every right neighbour closes higher.

### Validity rules

- Mandatory: valid price and timestamp gates. Neither positive volume nor ATR warm-up is required for this unnormalised extremum.

### Confirmation and trigger

- Publish CONFIRMED only at q+s close. Structural confirmation needs no later break or trade trigger.

### Invalidation

- Before publication, any right low <=L[q] invalidates the candidate. After publication, a later lower low can end a support thesis but cannot erase this historical fact.

### Expiry

- Expire active reference use at current_index-q >= maximum_age, default 100 bars, without deleting the confirmed trough.

### Failure modes

- Equal lows disqualify strict selection. Unknown coverage is unavailable evidence, whereas a known gap resets warm-up.

### Chart appearance

- Persist q/L[q], neighbour IDs and q+s availability; render the confirmed low only when available_at<=cursor.

### AI explanation

Low [price] at [anchor] is below [neighbours]; confirmation first existed at [available_at].

### Strategy integration

- Explicit close-time opt-in may select this setup/filter or separate trigger/exit rules. No automatic entries, exits or sizing.

### ML features

Mandatory: anchor low; complete neighbour window.

Optional: ATR prominence.

Prohibited: right-window leakage; inferred buyer orders.

### Machine-readable definition

The complete entry with ID `swing_low` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: q20; lows[18:23]=[99,98,95,97,96]. Expected: Low95 confirms at close22.

- **negative**: Lows=[99,98,95,95,96]. Expected: Equal neighbour prevents confirmation.

- **invalidated**: q20 low95 candidate; low22=94. Expected: Invalidate provisional trough.

- **ambiguous**: q20 low95; required bar19 unfetched. Expected: INSUFFICIENT_DATA, not a failed low.

- **time_integrity**: q20 low95; cursor21; bar22 later low96. Expected: Unavailable at21; first publish at22.

### Limitations

- Confirmation adds latency; outside-bar high/low order remains unknown.

### References and provenance

Engineering/research limitation: Strategy Labs strict-trough engineering convention; support relevance, source verification and detector conformance remain unverified..

## Trend continuation

### Identity

`trend_continuation@1.0.0` | market_structure/continuation_sequence | operational | conventional bias: bidirectional | status: **specification_only**. Aliases: structural trend resumption.

### What it represents

A correction and fresh trend-direction pivot extend a confirmed regime: observed structure, not guaranteed follow-through.

### Prerequisites

- Inherit universal data/timing/annotation gates and parameter-profile 1.0.0. A confirmed prior_up/down snapshot must precede correction anchors.

### Exact geometry

- For prior_up, require later confirmed low Lc>protected L+eps, then confirmed high Hn>prior H+eps; mirror highs/lows for prior_down. Freeze eps from all defining pivots' median, default 0.1%.

### Formation stages

- Store prior regime, correction, then extension chronologically. Confirm at final q+pivot_span close, never the anchor.

### Validity rules

- Mandatory: protected pivot unbroken by buffered opposing closes; universal age/duration gates hold. Impulse strength and volume are optional.

### Confirmation and trigger

- CONFIRMED once the correction and extension pivots exist. A close-based BOS is not mandatory and remains a distinct optional event.

### Invalidation

- Before completion, prior protected-pivot breach ends the candidate. Afterwards, breach of the new corrective pivot's buffered level ends the continuation thesis; historical extension remains recorded.

### Expiry

- Expire at current_index-earliest_prior_regime_anchor>=maximum_age (default 100 bars); extension Hn never resets origin.

### Failure modes

- A fresh wick high without a confirmed corrective low is incomplete; equal-buffer extensions are AMBIGUOUS.

### Chart appearance

- Link regime/correction/extension IDs and availability; show confirmation from final availability close within cursor.

### AI explanation

Regime [regime_id] resumed through correction [correction] and extension [extension], known at [available_at].

### Strategy integration

- Explicit close-time continuation setup/filter or separate trigger/exit opt-in only; no automatic orders, exits or sizing.

### ML features

Mandatory: prior regime; ordered correction/extension; protected pivot.

Optional: BOS; volume.

Prohibited: unconfirmed resumption; future outcomes.

### Machine-readable definition

The complete entry with ID `trend_continuation` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: Prior up H110,L95; L40=105 then H44=112. Expected: Continuation confirmed46 without BOS.

- **negative**: Prior_up H110,L95; correction105; new high109. Expected: No higher-high extension.

- **invalidated**: Candidate L105; close94.8<95*0.999. Expected: Protected-low breach ends candidate.

- **ambiguous**: Prior high110; new high110.04; eps>=0.10. Expected: Extension ambiguous, not confirmed.

- **time_integrity**: Extension anchor44; evaluate45; available46. Expected: No completed continuation at45.

### Limitations

- Pivot continuation can complete after a substantial move; it does not supply a fill price.

### References and provenance

Engineering/research limitation: Strategy Labs resumption engineering convention; source verification and detector conformance remain unresolved..

## Trend exhaustion

### Identity

`trend_exhaustion@1.0.0` | market_structure/trend_quality | heuristic | conventional bias: bidirectional | status: **specification_only**. Aliases: post-impulse stall.

### What it represents

A contracting stall after an impulse supports an exhaustion hypothesis, not proof that participants are exhausted or reversal is imminent.

### Prerequisites

- Inherit the universal framework and parameter-profile 1.0.0. Require intact prior_up/down and frozen confirmed impulse a..e, terminal close B, direction d and pre-impulse ATR T.

### Exact geometry

- stall_bars=3, bounds 2..20 bars; rationale: multi-close pause. progress_cap_atr=0.1, bounds 0..1 ATR; rationale: tolerate marginal extension. Over e+1..e+stall_bars require max(d*(C-B))<=progress_cap_atr*T, final d*(C-B)<-eps, and Mstall<Mimpulse, M=mean(H-L), impulse window a+1..e. Inherit impulse eps and frozen T.

### Formation stages

- Known impulse precedes stall; await every stall close. Never reselect endpoint after observing the pause.

### Validity rules

- Mandatory: intact protected pivot, positive T/Mimpulse and complete covered window. Relative volume is optional.

### Confirmation and trigger

- CONFIRMED at e+stall_bars close without a reversal breakout. No intrinsic trade trigger.

### Invalidation

- Renewed close progress beyond the frozen cap ends the active exhaustion thesis. A protected-pivot breach changes the regime instead; preserve the earlier stall snapshot.

### Expiry

- Expire at current_index-earliest_source_regime_anchor>=maximum_age, default 100 bars; reject configurations whose evidence cannot complete before expiry.

### Failure modes

- A broad sideways pause fails range contraction. Missing pre-impulse ATR is INSUFFICIENT_DATA, not exhaustion.

### Chart appearance

- Persist impulse ID/endpoint, cap, stall window and availability; show hypothesis only from confirmation within cursor.

### AI explanation

Impulse [impulse_id] stalled with progress [progress] and range [stall_range] versus [impulse_range] at [available_at].

### Strategy integration

- Explicit close-time exhaustion setup/filter or separate trigger/exit opt-in only; no automatic trades, exits or sizing.

### ML features

Mandatory: frozen impulse; stall closes; range contraction.

Optional: relative volume.

Prohibited: participant intent; future stall selection.

### Machine-readable definition

The complete entry with ID `trend_exhaustion` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: B110 at30,T2,eps0.1; C31..33=110.1,109.9,109.7; mean ranges2->0.8. Expected: Progress0.1<=0.2; exhaustion33.

- **negative**: B110,T2,cap0.1ATR; C31=111. Expected: Progress1>0.2; no stall.

- **invalidated**: Exhaustion33; later close111>110.2. Expected: Exhaustion thesis ends; prior stall retained.

- **ambiguous**: T at impulse origin29 unavailable. Expected: INSUFFICIENT_DATA progress cap.

- **time_integrity**: Stall31..33; cursor32; future close33=109.7. Expected: No exhaustion33 label at32.

### Limitations

- Stalling can precede continuation; calibrated probabilities are unavailable.

### References and provenance

Engineering/research limitation: Bespoke Strategy Labs exhaustion engineering hypothesis; specialised defaults and detector conformance remain unvalidated..

## Trend weakening

### Identity

`trend_weakening@1.0.0` | market_structure/trend_quality | heuristic | conventional bias: bidirectional | status: **specification_only**. Aliases: deteriorating trend structure.

### What it represents

Smaller volatility-scaled extensions with deeper corrections describe weakening progress, not a confirmed reversal.

### Prerequisites

- Inherit the universal framework and parameter-profile 1.0.0; require alternating F0,E1,F1,E2,F2,E3 pivots and intact prior_up/down. E is trend-direction extremum, F counter-extremum.

### Exact geometry

- For d=+1(up)/-1(down), A1=ATR[index(F1)-1],A2=ATR[index(F2)-1]; g1=d*(E2-E1)/A1,g2=d*(E3-E2)/A2; require 0<g2<g1. r1=abs(E1-F1)/abs(E1-F0),r2=abs(E2-F2)/abs(E2-F1); require r2>r1 with positive denominators. index(F) is its anchor index.

### Formation stages

- Freeze pre-leg Wilder ATR(14), observe both corrections, then confirm E3 at q+pivot_span close. Never select older favourable extensions.

### Validity rules

- Mandatory: every directional pivot comparison exceeds frozen median-price eps, default 0.1%; protected pivot remains intact. Volume divergence is optional.

### Confirmation and trigger

- CONFIRMED on complete weakening evidence, without requiring CHoCH or a breakout. No intrinsic trading trigger.

### Invalidation

- A subsequent extension restoring g>=g1 ends the weakening thesis; protected-pivot breach ends the original trend instead. Preserve the weakening snapshot.

### Expiry

- Expire at current_index-F0_index >=maximum_age, default 100 bars; gaps reset the comparison context.

### Failure modes

- Unavailable pre-leg ATR or zero leg length is INSUFFICIENT_DATA; decreasing extension alone fails the joint rule.

### Chart appearance

- Store six anchors, ratios and ATR source times; expose only cursor-available measurements and dated state.

### AI explanation

Extension [g1] fell to [g2] ATR while correction [r1] increased to [r2], known [available_at].

### Strategy integration

- Explicit close-time opt-in may use this setup/filter or define trigger/exit rules. No automatic trade, exit or sizing.

### ML features

Mandatory: six pivots; pre-leg ATR; ratios.

Optional: volume divergence.

Prohibited: future denominators; reversal certainty.

### Machine-readable definition

The complete entry with ID `trend_weakening` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: F0=90,E1=100,F1=96,E2=110,F2=100,E3=114; ATRs2. Expected: g5->2; r0.4->0.714; weakening.

- **negative**: Prior_up; extensions10,12; pre-ATRs2; retracements0.4,0.714. Expected: g2=6>5; no weakening.

- **invalidated**: After positive, next extension=12 with pre-ATR2. Expected: g6 ends weakening thesis, preserving prior evidence.

- **ambiguous**: ATR before F2 unavailable. Expected: INSUFFICIENT_DATA, not zero weakening.

- **time_integrity**: E3 at40 available42; cursor41. Expected: No completed weakening at41.

### Limitations

- Small ratio changes can be noisy; this joint heuristic is not calibrated.

### References and provenance

Engineering/research limitation: Bespoke Strategy Labs engineering heuristic; source corroboration, sensitivity research and detector tests remain outstanding..

## Uptrend

### Identity

`uptrend@1.0.0` | market_structure/directional_regime | operational | conventional bias: bullish | status: **specification_only**. Aliases: rising market structure.

### What it represents

A causal pivot regime with higher highs and higher lows, not a forecast or a substitute for account risk controls.

### Prerequisites

- Inherit the universal framework and parameter-profile 1.0.0. Require four alternating confirmed extrema, containing the latest two highs and lows, without gaps.

### Exact geometry

- Freeze eps=0.1% of the four-pivot median. Require H2-H1>eps and L2-L1>eps, with anchor span >=minimum_duration, default 6 bars. Protected low=L2.

### Formation stages

- Partial pairs remain DEVELOPING. Confirm after the final pivot's q+pivot_span close; subsequent pivots create dated revisions.

### Validity rules

- Mandatory: both rising comparisons and no current close below L2*(1-breakout_buffer_pct/100). Volume and slope are optional.

### Confirmation and trigger

- CONFIRMED when all pivot evidence exists. No BOS is required; there is no automatic trade trigger.

### Invalidation

- An opposing buffered close below the protected low ends the active bullish thesis. A later conflicting pivot snapshot ends the regime; completed comparisons remain immutable.

### Expiry

- Expire the snapshot when current_index-first_anchor >=maximum_age, default 100 bars; extensions cannot reset that instance's origin.

### Failure modes

- Mixed comparisons are unclassified, not sideways by default. Ties are AMBIGUOUS; missing pivots are INSUFFICIENT_DATA.

### Chart appearance

- Persist ordered pivots, protected low and availability; render each revision only when effective_at<=cursor.

### AI explanation

Highs [H1,H2] and lows [L1,L2] exceed [eps]; uptrend known at [available_at], protected low [L2].

### Strategy integration

- Explicit close-time regime setup/filter or separate trigger/exit opt-in only; no automatic orders, exits or sizing.

### ML features

Mandatory: four ordered pivots; protected low; eps.

Optional: slope; relative volume.

Prohibited: future trend labels; implicit long entry.

### Machine-readable definition

The complete entry with ID `uptrend` is in [`pattern-catalogue.json`](pattern-catalogue.json), validated against [`pattern-schema.json`](pattern-schema.json). It inherits the pinned shared parameter profile; it is not executable strategy JSON.

### Testing examples (specified, not executed detector tests)

- **positive**: L20=90,H24=100,L28=95,H32=110; known34. Expected: Confirm uptrend at34; eps0.0975.

- **negative**: Highs100->110; lows90->89. Expected: Mixed structure, not uptrend.

- **invalidated**: Protected95; subsequent close94.8<94.905. Expected: Bullish thesis ends; past HH/HL preserved.

- **ambiguous**: Highs100->110; lows90->90.04. Expected: Low comparison ambiguous; no regime.

- **time_integrity**: Last pivot32 available34; evaluate33. Expected: Regime unavailable before34.

### Limitations

- Pivot trends can lag rapid price reversals and differ across completed timeframes.

### References and provenance

Engineering/research limitation: Strategy Labs engineering regime; trend profitability and this buffered definition lack verified research validation..
