# Canonical strategy integration

## Current boundary

The authoritative schema is Python `strategy/schema.py` with its zod mirror.
`strategy/v1` currently accepts comparisons of indicator/price operands and nested
ALL/ANY/NOT. The visual builder supports a narrower flat ALL/ANY subset. There is
no general runtime `pattern_detected` leaf today. This library does not silently
add one, change old canonical defaults or advertise unavailable strategies.

The machine-readable catalogue is a knowledge contract, not the strategy schema.
Future strategy operands reference `{pattern_id,definition_version,config_hash}`
and a required state/event predicate. Do not copy full articles into strategies.
Schema evolution must preserve old imports and stored hashes or use an explicit
new version/migration. Manual, AI, templates and JSON must validate the same form.

## Condition semantics to implement

| Predicate | Temporal meaning | Missing behaviour |
| --- | --- | --- |
| formation confirmed | A matching instance is structurally active and within max age | Undefined before sufficient context |
| event triggered | A matching reached event occurs on this close | False when valid data yields no event |
| breakout/breakdown | Direction of actual reached close event, not conventional bias | Undefined for unavailable boundary |
| invalidated | Explicit terminal event on this close or within a declared event window | No synthetic inferred invalidation |
| zone proximity | Distance to a then-known zone <= configured percent/ATR | Undefined without zone/ATR |
| trend structure | Confirmed pivot sequence under the selected timeframe/method | Undefined without enough pivots |
| ML score filter | Compatible pinned model, class target and score semantics meet threshold | Unavailable/failed never passes |

Specify `event_on_close` versus `state_active` explicitly. Persist a maximum event
age when reusing a trigger; otherwise a months-old breakout must not remain true.
Negation preserves undefined, so NOT(insufficient history) is not a valid entry.
Overlap policy identifies which instance matched, with a deterministic tiebreak.

## Eligibility and review

Before execution check pattern/detector support, exact versions, bounded effective
parameters, valid timeframe, data coverage/warm-up, source identity, model/feature
compatibility when required, complete confirmation/invalidation and existing risk
constraints. Refuse unsupported combinations with a field path and next action.
Display switches never add a pattern to an unrelated strategy.

Example **unexecuted hypothesis**: require a structurally confirmed ascending
triangle, a later buffered close above its frozen resistance, optional relative
volume >=1.2 using preceding 20 bars, then the strategy's existing risk approval.
The entry is staged for the next available pool-local open. Stops/targets/sizing
must be explicit existing risk assumptions, not a measured-move promise. The
triangle detector is specification-only, so this is not a currently runnable
strategy JSON example or a claim that a successful backtest exists.

## Evidence and refusal traces

Each evaluated leaf records path, status, observed values, configured limits,
pattern instance/event IDs, anchor/boundary version, source candle IDs, maximum
available_at, detector/model identity and reason. Record undefined and not_evaluated
branches as such. Risk refusal is a later stage: position already open, exposure,
capital, halt, participation and no-next-bar outcomes belong to the existing
intent ledger. Do not generate a plausible story afterwards from the final chart.

A pattern may be used as a context filter, entry trigger, exit, veto or reference
for a risk proposal only if the particular usage has documented semantics. A
pattern does not directly size a position or approve a fill. Spot cannot enter
shorts. A visually bearish formation can still be a long exit/filter without
pretending that the account supports short execution.

## Version and integration sequence

1. Bind an implemented detector to one versioned definition and conformance tests.
2. Supply explicit timeframe context at the registry/compiler seam, not an inferred
   timestamp interval. Preserve legacy indicator execution.
3. Persist causal events atomically with run/replay evidence and include their
   identity in reproduction checks and exports.
4. Add the canonical operand/condition and zod mirror with old-hash fixtures.
5. Expose only actually supported controls in the visual builder. Regenerate the
   engine-derived AI specification and give Copilot scoped library definitions.
6. Review AI/import diffs and apply locally. Save/run remains a separate explicit
   action. Knowledge retrieval never sends drawings/candles to an external provider
   without consent and destination disclosure.
7. Verify cursor-bounded rendering and overlay independence in a real browser.
8. Prove paper fold/backtester parity on stored closed bars before eligibility.

The existing paper fold shares execution code, but the registry's batch-only
metadata and runtime eligibility need reconciliation before incremental claims.
Do not duplicate pattern maths in TypeScript for playback; render recorded facts.
