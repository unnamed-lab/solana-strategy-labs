# Chart annotations and historical playback

This is an integration contract, not a claim that manual tools or every overlay
are implemented. Keep the existing lightweight-charts runtime, shared tokens and
cursor-bounded replay. No new chart engine or Argus-branded surface is requested.

## Canonical annotation record

Persist or derive an immutable record containing annotation ID, pattern instance
ID, definition ID/version, detector version, dataset fingerprint, market, quote,
timeframe, source event IDs, effective_at, anchor `{timestamp,price,available_at}`
values, geometry type, lifecycle, boundary equations/zone extents and reason codes.
Keep score metadata nullable and explicit about calibration. Display preferences
such as line colour, label visibility and density live separately from execution.

Store timestamps and prices, never raw pixels. Use the chart's time/logical and
price conversions on pan, zoom, resize and DPR changes. A timestamp absent from a
new timeframe requires an explicit unmappable state, not nearest-bar relocation.
During dragging disable competing chart panning, restore it on pointer cancel,
release, Escape and unmount. Locking prevents geometry edits, not inspection.

## Visual grammar by family

| Geometry/event | Annotation |
| --- | --- |
| Trendline/channel | Fixed effective-time line(s), anchors and normalised slope in inspection |
| Triangle/wedge | Two boundaries and subdued formation extent; never a filled arrow predicting outcome |
| Flag/pennant | Separate preceding pole and consolidation boundaries |
| H&S/multiple tops-bottoms | Label ordered confirmed extrema and contemporaneous neckline |
| Range/support/resistance | Bounded price zone, independent touch count and source window |
| Candle pattern | Compact marker at the final defining candle, not the first candle |
| BOS/CHoCH/MSS | Broken then-known pivot and event close; contextual methodology label |
| Break/retest/failure | Distinct markers with actual event direction and sequence |
| Sweep | Reference line plus wick/reclaim close; no claim of visible stop orders |
| FVG/order-block-related zone | Origin interval, effective start, touch/fill/invalidation state |
| Expiry/invalidation | Dimmed historical geometry and terminal reason, not deletion |

Developing geometry is dashed and muted, structurally confirmed geometry solid,
and triggers have explicit directional labels. Use existing semantic tokens with
labels and line styles; colour is never the sole signal. No model percentage
appears when no model score exists. Bias colours never stand in for realised success.

## Playback rules

At cursor close t render only records with effective_at<=t, and anchors whose
available_at<=t. Geometry can occupy an older candle interval once known, but
its initial appearance is delayed until the required evidence exists. A later
revision replaces the visible current geometry only from its own effective time.
Retrospective educational geometry needs a separate, clearly labelled layer
disabled in historical decision playback by default.

Entry, stop, target and exit levels come from recorded simulator snapshots, never
pattern targets or completed trade outcomes. Rewinding clears future candles,
events, labels and positions. Selecting a future event must explicitly seek the
cursor before exposing its evidence. A label collision algorithm may hide a label
or move it visually but cannot move its event to another candle.

## Interaction and disclosure

Selecting a pattern opens a bounded inspector: name, state, classification type,
anchor positions and availability, equation/zone measurements, mandatory check
results, effective parameters, detector/model versions, detection/confirmation/
trigger timestamps, invalidation and expiry, referenced strategy paths and related
recorded intents/trades. Unknown fields say unavailable, not zero.

Default density shows current confirmed structures and reached triggers, with
developing candidates opt-in and a visible hidden-count indicator. Family/state
filters, label toggles, model overlays and marker visibility cannot change results.
Bound active geometry and event list work; expose truncation instead of silently
dropping execution evidence. Reuse one chart across expanded/fullscreen modes.

Provide keyboard selection and a table view of anchors/events. Controls are real
buttons with labels, visible focus and mobile targets at least 44px. No motion
is necessary for correctness. Reduced motion disables automatic visual animation,
not stepping or evidence inspection. Test 1440/1024/820/768/390 and 320px overflow.

## Manual annotations are not detector predictions

Authored drawings need owner, creation/update time, effective start, immutable
strategy-affecting revision, style, lock and visibility. An annotation never
generates an order by itself. Drawing-to-rule conversion asks for crossing/proximity/
retest semantics, buffer, timing and availability. Copy/delete/save operations
enforce ownership and input limits; annotation text renders as text, not HTML.
Changing colour is display-only; moving an executable boundary changes the rule
version. Undo must not mutate an already-completed run or recorded detector event.
