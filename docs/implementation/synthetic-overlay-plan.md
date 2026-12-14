# Synthetic overlay correction

## Work list

- [x] Inspect detector, event snapshots, playback and SVG coordinate pipeline.
- [x] Add independently versioned candle-only geometry recognition and tests.
- [x] Correct continuous segment rendering, relevance, controls and reached inspection.
- [x] Verify the rendered boundaries, inspector and rewind at the selected closes.
- [ ] In progress: verify the feature-only snapshot and review before local commit.

## Root cause

`ResearchOverlayLayer` sets every boundary to dashed and renders a circle for
every point. `projectResearchOverlays` interpolates each boundary at every candle,
so those sampling points become dense dotted trails. Its point-by-point clipping
can shorten a stroke at pane edges. `reachedSynthetic` retains all historical boundaries,
including superseded ones, and the UI enables every swing by default. The
synthetic cursor is included in `PriceChart.frameKey`, resetting the viewport on
every step. No detector line series is being recreated: this is an additive SVG
layer aligned to Lightweight Charts coordinates.

## Contract

Preserve resistance-trendline/1.0.0 and resistance-benchmark/1.0.1 unchanged.
Add optional top-level `formations` with version, config and append-only events.
Events have id, pattern_id, kind, family, state (forming/confirmed/breakout/
retest/invalidated/expired), candle_index, candle_ts, known_at_ts, confirmed_at_ts
(nullable), reason, quality (low/medium/high), score (deterministic, not a
probability), evidence and boundaries. Boundaries have role (support/resistance/
neckline), first/second production Pivot anchors. Event snapshots are immutable.
This separate detector accepts candles, timeframe and validated configuration,
never synthetic labels. Its output is unscored by the existing benchmark.

Operate-mode refinement for researchers inspecting causal price action. Keep the
existing forest/lime tokens, typography, shell and native controls. Render a
bounded set of relevant boundaries, hide all-swings and terminal history by
default, expose evidence and independent presentation controls. No dependency.

## Reproduce the confirmed frames

Open `/synthetic` on the local app. Use **Run detection** with the defaults:
seed 42, 1 June 2026, six calendar months, native 15m, no gaps. The 17,568
generated candles gave 195 structural confirmations in `candle-formations/1.1.0`.
The manifest's display candle hash was
`d79afd2bd977a33ed10455d61105d58b630c453877edf42dd2487aaad7e74dba`.

Seek to the one-based candle below, choose the named pattern from **Reached
pattern** and leave the snapshot on **Latest reached snapshot**. To isolate it,
set maximum visible formations to one and choose its family. The timeline shows
the candle open. The inspector shows when the evidence became available at close.

| Candle | Selected pattern | State | Close (UTC) | Upper/lower touches |
| ---: | --- | --- | --- | --- |
| 2,257 | Rising wedge | Forming | 24 Jun 12:15 | 2/3 |
| 2,258 | Rising wedge | Confirmed | 24 Jun 12:30 | 3/3 |
| 2,262 | Rising wedge | Invalidated | 24 Jun 13:30 | 3/3 |
| 2,390 | Ascending triangle | Confirmed | 25 Jun 21:30 | 3/3 |
| 16,855 | Descending channel | Confirmed | 23 Nov 13:45 | 3/3 |

At 1600×900 in headless Chromium the wedge changed from dashed to solid. Its
confirmation stayed at 12:30 when a later wick invalidated the shape. Rewinding
to the start cleared the chart overlays and selected pattern. These checks
establish replay behaviour on synthetic data, not predictive accuracy.
