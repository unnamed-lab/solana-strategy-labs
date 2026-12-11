# Deterministic detection specification

## Layered contract

1. Validate canonical OHLCV and identity, without network access or repair.
2. Extract candle features and confirmed pivots with availability timestamps.
3. Generate bounded candidate geometry from then-known observations.
4. Apply mandatory fit, duration, touch and context rules. Keep failed checks.
5. Record structural confirmation independently of later trigger direction.
6. Optionally request a pinned compatible classifier on causal features.
7. Evaluate explicit strategy rules. Existing risk/execution remains authoritative.

The catalogue stores formulae and explanatory predicates. They are **not executable
code** and must never be `eval`-ed. A future detector implements a definition ID and
version, with tests proving conformance. A schema-valid record is not a registered
indicator and does not imply all catalogue patterns are callable today.

## Causal pivot walk

```text
for each new CLOSED bar i:
    validate bar and interval identity
    if a gap: expire active geometric contexts; reset local pivot window
    q = i - right_span
    if q has complete left/right context in this segment:
        high = H[q] strictly greater than every neighbour
        low  = L[q] strictly less than every neighbour
        publish eligible pivots with anchor_time=ts[q]
        and available_at=ts[i]+timeframe_seconds
```

This is `O(n*s)` for bounded span `s<=20`, `O(s)` local pivot memory plus retained
events. An offline function may see a full sequence, but each published row must
match a prefix-only invocation. A right-looking array shift that backfills pivot
values at q violates the contract even if its chart is attractive.

## Candidate generation and geometry

Use a bounded trailing pivot buffer (starting maximum 100 bars per candidate),
and enumerate only declared anchor counts/orderings. Sort candidates by earliest
formation start, defining anchor timestamps, then stable ID. Deduplicate identical
anchor sets; do not pick the best outcome. Keep overlapping hypotheses with their
shared-evidence relationship instead of treating each as an independent sample.

For triangles/wedges fit high/low boundaries with the universal normalised fitter.
Test slopes, positive width, convergence and interior containment separately.
Flags additionally need a **preceding** impulse and bounded retracement; pennants
need convergence. Head-and-shoulders need alternating extrema, head prominence,
comparable shoulders and a fixed neckline, not three hand-picked adjacent peaks.
Multiple tops/bottoms need distinct reactions and a separately defined neckline.

For zone interactions cluster only confirmed pivot prices inside eps, with the
independent-touch rule. Freeze the source zone version before break/retest checks.
Equal-high/low labels use the stricter total-diameter test `max-min<=eps`; zone
half-width membership alone cannot be reused as an equal/directional classifier.
A wick-through/reclaim is a measurable sweep event, not evidence of hidden orders.
For candles derive B,R,U,D once and share geometry between contextual names.

For order-block-style origin selection, the five-bar search ends immediately
before the displacement sequence starts. The default displacement sequence is
three progressing closes measured against the close/ATR available before that
start. The selected opposite-colour candle must precede the sequence. Reaching
the later structural-break close makes the zone available; the antecedent candle
does not authorise a historical entry. A different displacement window or
body-only/cluster origin is a separate pinned parameter/definition variant.

## Lifecycle and identity

Pattern identity includes definition ID/version, market/quote/timeframe, anchor
identities and parameter fingerprint. Event identity adds transition and ordered
sequence. Revisions retain `effective_at`; consumers never mutate a previous
event. Do not put display colour, label placement or browser clock in identity.

```text
process bar against structures effective before this close
  data/expiry/invalidity -> event with observed/limit/reason
  else trigger test -> event with contemporaneous boundary and source ids
confirm new pivots at this close
construct/revise candidate -> new effective geometry snapshot
evaluate strategy against events whose available_at <= decision_close
```

If an implementation permits same-close structural creation and triggering, it
must use a separately versioned rule with proof that every required input was
already available. The foundation deliberately does not permit this.

## Diagnostics and bounds

For every mandatory predicate record `{code,status,observed,limit,source_ids}`.
Statuses include passed, failed, undefined and not_evaluated. A short-circuited
branch must not invent operand values. Explanations read these rows.

Bound scans by markets, candles, candidates and events; report truncation as
incomplete computation, not no candidates. Index events by candle and pattern so
playback is not an O(frames*events) rescanning loop. Cache by dataset+definition+
parameters+runtime/model identity, not a user's overlay toggle. Cancel obsolete
jobs. No detector runs should be launched by ordinary chart rendering.

## Research provenance

[Lo, Mamaysky and Wang](https://web.mit.edu/wangj/www/pap/LoMamayskyWang00.pdf)
motivate computational specification of traditionally subjective chart patterns.
The abstract was reviewed; this library does not reproduce their algorithm or
transfer their equity-market findings to Solana. All exact fit/timing choices
above are Strategy Labs conventions.
