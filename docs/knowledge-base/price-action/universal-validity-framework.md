# Universal validity, confirmation and lifecycle

## Independent facts, not one confidence boolean

Represent geometry status, lifecycle, trigger direction, strategy eligibility,
model score and eventual trade outcome separately. A bullish conventional bias is
not an observed bullish break. `AMBIGUOUS` and `INSUFFICIENT_DATA` are observation
statuses, not silent conversions to `False` and not proof of an invalid formation.

| State | Minimum meaning | Allowed next states |
| --- | --- | --- |
| UNDETECTED | No eligible structure identified | CANDIDATE, INSUFFICIENT_DATA |
| CANDIDATE | First required observations exist | DEVELOPING, VALIDATED, INVALIDATED, EXPIRED, AMBIGUOUS |
| DEVELOPING | Partial, then-known geometry is plausible | VALIDATED, INVALIDATED, EXPIRED, AMBIGUOUS |
| VALIDATED | Mandatory geometry/data checks passed | CONFIRMED, INVALIDATED, EXPIRED |
| CONFIRMED | Structural evidence and required context are complete | TRIGGERED, INVALIDATED, EXPIRED |
| TRIGGERED | Specified close/retest/rejection event occurred | FAILED_BREAKOUT, EXPIRED, or retained as a historical event |
| INVALIDATED | Defining structure failed before its trigger | Terminal for this pattern instance |
| EXPIRED | Relevance horizon ended | Terminal for this pattern instance |
| FAILED_BREAKOUT | Trigger followed by the specified failure sequence | Terminal event, not deletion of the original trigger |

Insufficient data or ambiguity may suspend an observation. Later evidence may
resume it under a new recorded revision; never rewrite the old observation. A
single-candle classification can go from CANDIDATE to VALIDATED and CONFIRMED at
the same close. A primitive such as HH has no distinct trade trigger unless the
strategy supplies one. Do not fabricate stages to populate every enum.

The experimental resistance detector uses the narrower states `confirmed`,
`breakout`, `invalidated`, `expired`. These map to structural CONFIRMED and a
TRIGGERED event with direction `up`. Candidate/developing publication, failed
breakouts and the complete state machine are specifications, not current claims.

## Data gate

| Observation | Required treatment |
| --- | --- |
| Unordered, duplicate or misaligned timestamps | Reject the affected dataset; never sort away duplicates silently |
| Non-finite/non-positive prices or inconsistent OHLC | Operational failure with candle identity; no pattern claim |
| Forming candle | Not eligible for close-confirmed observations; upstream settled-bar grace remains 15 seconds |
| Missing intervals | Record a gap. Default: end active geometric context and reset pivot warm-up |
| Known covered interval without swaps | Still a gap, not a synthetic flat candle |
| Unknown/unfetched coverage | Insufficient data, distinct from no-swaps evidence |
| Zero volume | Valid price input; optional volume ratio unavailable if its denominator is zero |
| Missing volume | Do not replace with zero. Refuse only a rule requiring volume |
| Outlier flag | Expose it; review, quarantine or refuse under a pinned policy, never silently winsorise |
| Revised provider data | New dataset hash/version; do not rewrite a completed run |

Pool OHLCV represents that pool and selected quote convention. Aggregated token,
exchange and pool series are different instruments. Do not blend them or imply
one exchange's executable liquidity from an aggregated candle. The project uses
USD base-token pool candles, even where the pool pair contains USDC. Preserve
market, provider, network, token side, timeframe and normalisation policy in identity.

## Shared measurement profile

The complete, bounded starting profile is [`parameter-profile.json`](parameter-profile.json).
It is versioned `1.0.0`, not fitted or validated for Solana. Each future run must
pin effective values and a canonical parameter hash. Pattern-specific rules may
override a shared default only with an explicit unit, bound and rationale.

Definitions used throughout:

- `R=H-L`, `B=abs(C-O)`, `U=H-max(O,C)`, `D=min(O,C)-L`.
  Zero-range candles have undefined ratios; do not classify them by dividing by zero.
- `eps = reference_price * level_tolerance_pct / 100`, default 0.1%.
  `reference_price` is the median defining pivot price, fixed at structural creation.
  Candle-only formations instead freeze the median of defining candle midpoints
  `(H+L)/2` at the last defining close, without requiring unrelated pivots. A
  named local override, such as tweezer extrema or FVG's first midpoint, takes
  precedence. Price comparisons never depend on chart pixels or older unrelated pivots.
- ATR is Wilder ATR(14), unavailable until sufficient closed history exists.
  An impulse uses ATR from **before** its start. A changing future denominator
  must not make an earlier impulse retrospectively eligible.
- A strict high/low pivot with span `s=2` exceeds/is below all `s` observations
  on each side. Ties do not qualify. At pivot index `q`, availability is the
  close of `q+s`, not the open or close of `q`.
- Two same-kind pivots form HH/HL or LH/LL only beyond eps. Values within eps
  are equal/ambiguous, not an arbitrarily chosen direction.
  Equal-high/low clusters require total diameter `max-min<=eps`, not merely
  each point being within eps of their median. Zone half-width is a different
  construction rule; it must not create conflicting equal and directional labels.
- `prior_up` means the last two confirmed highs **and** lows both rise beyond eps;
  `prior_down` means both fall. Mixed or insufficient sequences have no trend label.
- Independent touches require 3-bar separation **and** departure of at least 1
  then-known ATR between visits. A run of adjacent wicks is one reaction.
- Multi-boundary formations need at least two independent touches per side and
  six bars unless their entry specifies stricter evidence. Candle formations use
  their explicit candle count, not this geometric duration floor.

## Lines, zones and fit

Measure time in base-candle intervals from the first anchor, not absolute epoch
values in a poorly conditioned regression. The canonical candidate fitter uses
least squares on confirmed high pivots for the upper line and low pivots for the
lower line. Inputs are frozen at candidate revision time, chronological and
deterministically ordered. Two pivots define an exact line; further pivots must
meet the configured residual bound. Do not choose a favourable subset after the break.

Normalised slope is `100*slope/reference_price` percent per candle. Horizontal
means absolute slope <=0.05% per bar; parallel means slope difference <=0.05% per
bar under the starting profile. A wedge also needs width to decrease, positive
width throughout formation and a future intersection. A parallel classification
takes precedence inside the parallel tolerance band; a marginal candidate stays
ambiguous instead of receiving both labels. Beyond that band, a rising wedge has
`0 < upper_slope < lower_slope`; a falling wedge has
`upper_slope < lower_slope < 0`. A line alone is not a triangle.

Maximum residual is 0.5 ATR at each anchor's availability. Median zone centre and
maximum deviation within eps are deterministic clustering choices. Boundaries must
contain the tested interior closes within the configured tolerance. A boundary
revision has a new effective timestamp; prior decisions retain their original lines.

## Structural confirmation versus trigger

CONFIRMED means structure/context complete. The default price trigger is a later
closed candle beyond the contemporaneous boundary by the configured 0.1% buffer:
`C > upper(t)*(1+b/100)` or `C < lower(t)*(1-b/100)`. Equality does not trigger.
Require the preceding close on the non-triggered side of the **same frozen line**.
A line first established at this close cannot trigger retrospectively on that close.

Wick crossing is an observation only, not an intrabar fill. Follow-through, volume,
volatility expansion and higher-timeframe agreement are optional explicit rules.
Default optional relative volume is current volume / prior-20-bar mean >=1.2.
It is deliberately different from a generic `volSma` that includes the current
bar. Integrations must preserve which denominator the user selected.

A retest requires a prior qualifying break, a later return within eps of the
frozen level and a close on the break side within 10 bars. A close through its
opposite buffer fails the thesis. When one OHLC bar appears to provide both
retest and failure but order is unknowable, report ambiguous; do not select the
favourable intrabar sequence.

## Invalidation, expiry and precedence

For a developing formation, a defining geometry violation invalidates the
candidate. For an already structurally confirmed formation, a qualifying buffered
boundary close emits its actual directional TRIGGERED event and ends in-range
eligibility. It is not suppressed as invalid merely because it opposes the
conventional bias. A separately configured directional thesis may be invalidated.
After an upside trigger, failure requires a later close strictly below the
original boundary's opposite buffer, `C<upper(t)*(1-b/100)`; a downside trigger
mirrors with `C>lower(t)*(1+b/100)`. Equality does not fail. Monitor
`1<=elapsed<=failure_window` (default five bars). This **failed-break event**
does not erase detection. An unbuffered return is a weaker interaction only.
Failure of an entered position is separately determined by actual risk and exit rules.

Default geometry age is measured from its earliest defining anchor. Expire when
`current_index-first_anchor_index >= maximum_age`, before testing any breakout.
Candle setups' untriggered horizon starts at their last defining close. Composite
sequences state their own origin. A configuration too short for its pivot/formation
minimum is a validation error, not a long-running scan producing plausible zeros.

Within one close: data failure/gap, expiry, developing-geometry invalidation,
then confirmed-formation directional trigger, then new candidate creation. A
confirmed boundary crossing is not both a suppressed invalidation and a trigger.
Retain all legitimate facts and mark mutually
exclusive unresolved intrabar alternatives ambiguous. Record reason codes,
observed values, limits, source candle IDs and exact effective configuration.
