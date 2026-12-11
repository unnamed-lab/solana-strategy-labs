# Pattern testing and release standard

## Four separate coverage measures

1. **Specified:** the entry contains complete semantics and positive/negative/
   invalidated scenarios. These are not executable tests.
2. **Schema checked:** JSON conforms to Pydantic/JSON Schema and links resolve.
3. **Detector tested:** executable oracle tests pass for a particular implemented
   definition/version. A schema pass cannot establish this.
4. **Integrated:** canonical strategy, recorded events, reproduction, UI and paper
   paths pass their own checks. A detector-only test cannot establish this.

The generated coverage report must keep these counts distinct and list all missing
required IDs, unresolved source gaps and specification-only capabilities.

## Required detector cases

- Positive known-answer OHLCV, explicit parameters and expected event close.
- Near-miss with one failed mandatory inequality, not a completely unrelated chart.
- Exact equality and just-above/just-below every tolerance and duration boundary.
- Too few anchors, tied pivots, adjacent touches, malformed/zero-range bars,
  non-finite values, duplicate/unaligned timestamps and absent volume.
- Gaps before, during and after formation; unknown coverage versus covered no-swaps.
- Pre-trigger invalidation, post-trigger failure, expiry at the exact threshold,
  superseded boundary and overlapping candidate precedence.
- Ambiguous within-bar order, conflicting labels, absent prior trend and exhausted
  warm-up. Undefined is not false and must survive NOT.
- Multiple price scales and shifted epoch origins; relative geometry must remain
  equivalent without changing event order. Irregular gaps must not become candles.

Use labelled synthetic fixtures with source, purpose, candle unit and expected
timeline. These are a mathematical test, not a market performance sample. Real
provider tests are separate, recorded once and replayed offline; no test may spend
CoinGecko quota or read developer secrets. Do not commit proprietary cached data.

## Time and determinism properties

For every prefix k, compare published pivots/geometry/event bytes with the full
walk through k. Mutate future candles and assert identical prior results. Reject
an oracle if the prefix check never reaches a meaningful confirmed/triggered state.
Test every lifecycle transition and ensure events refer only to then-available
sources. Unique IDs must include market/config identity or be explicitly local to
a market and safely namespaced by the caller.

Repeat full runs byte-for-byte. Compare recording on/off to prove observation
does not change execution. Reproduce from frozen inputs and detect changed candle,
definition, parameter, model or event bytes. Keep old runs immutable. Model updates
create new experiments. Cover config change without overwriting prior results.

## Strategy and UI integration

Prove a non-pattern strategy remains identical, JSON/import/AI/visual paths share
canonical semantics, invalid/unavailable model conditions fail closed and an
additional failing volume/indicator rule prevents entry. A valid event may still
be refused by risk or unfilled without a next bar. Costs/stops stay unchanged.

Playback must hide later events before availability and remove them on rewind.
Check keyboard step, scrub, jump-to-entry/exit, empty/error/stale/insufficient
data, drawing cancel/resize/DPR and mobile overflow in actual Playwright MCP.
Toggle every display preference and assert unchanged event/result hashes.
Use existing screen-reader table alternatives, accessible labels/focus and reduced
motion. No browser tests are claimed for this documentation-only change.

## ML evaluation gate

Require chronological/grouped purged folds, negative/ambiguous labels, class-level
metrics and support, reliability where probabilities are claimed, reproducible
feature extraction and pinned artefacts. Measure abstention and false positives,
not winners only. Publish limitations and sample sizes. Without an artefact and
independent evaluation evidence the correct model status is unavailable.

## Mechanical library checks

The assembler/check command validates required IDs, schema, reference IDs,
deterministic generated Markdown/JSON and case categories. Unit tests deliberately
inject duplicate IDs, empty mandatory sections, unknown sources, invalid numeric
defaults and missing case types so the validator itself is tested. Scan local
Markdown links, forbidden product rename, unsupported runtime claims and any
absolute paths or sensitive data. No live links are fetched by CI.

Run the root `pnpm check` before committing. Report existing failures without
weakening them or staging other people's work. Coverage is not permission to claim
the entire runtime roadmap complete.
