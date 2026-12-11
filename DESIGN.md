# Strategy Lab interface

Visual authority: existing `web/app/globals.css`, shared shell and owner brief.
This documents the incumbent system, not a replacement brand.

- Instrument Sans, compact fixed-rem typography and tabular financial figures.
- Forest ground `--bg`, emerald surfaces `--surface` through `--surface-3`.
- Lime `--accent` for primary actions and selection. `--pos`, `--neg`, `--warn`
  and `--info` carry semantics, never decoration. Use token names in components.
- Surface radius 16px, inner panel 12px, controls 10px. Hairline borders, no new glow.
- Existing six-page navigation, collapsible sidebar and global simulation notice.
- Native buttons, labelled inputs, visible focus, 44px targets, reduced motion.

## Historical Replay

Mode: Operate. The chart is the primary workspace. A restrained metric strip
precedes a desktop chart/context split of approximately 72/28, stacked on narrow
screens. The context rail collapses without creating a second chart. One replay
transport sits directly below price data. Equity and a bounded event/trade ledger
follow the workspace. Rules, assumptions and raw evidence use progressive disclosure.

Every displayed account figure belongs to the cursor's recorded close. Hover
inspection may show an earlier reached candle; committed selection synchronises
the replay snapshot. Signals, pending proposals and fills have distinct names.
Chart display preferences never rewrite engine inputs or recorded evidence.

### Locked composition, 8 Dec 2026

The owner's `docs/ui-design/Neon Solana Historical Replay Dashboard.webp` is the
spatial authority. At 1672 by 941: 211px rail, 16px content gutter, compact header,
eight 78px-high metric cards, 1114px chart column and 300px context column with a
16px gutter. Price workspace is about 480px high including its single transport.
The equity curve and chronological event table share the next 232px-high row
within the chart column; context panels continue independently down the right.
Use existing Instrument Sans and token palette, with reference-matched compact
controls. Phone layouts retain 44px targets and stack; no fixed screenshot image
substitutes for a functioning chart. Example figures, isolated-margin labels and
unrecorded explanations in the comp are not authoritative financial evidence.

Reference study: [Finance Chart on 21st.dev](https://21st.dev/@airbnb-visx/components/finance-chart)
for restrained crosshair/value hierarchy only. Keep lightweight-charts; do not
adopt the reference's visx dependencies, mock data, palette or random tooltip keys.

## Shared candlestick anatomy, 9 Dec 2026

Mode: Operate. The owner's chart-anatomy reference supplies structure, not its
numbered explanatory overlays, fabricated figures or extra dashboard panels.
Lab, Universe previews and market history use PriceChart. Replay retains its
recorded-evidence renderer and single transport, sharing the OHLCV presentation
and oscillator legend pattern. Volume sits beneath price on an independent
overlay scale; oscillators have distinct labelled panes and scales and are
visible by default when selected. RSI uses 30/70 guides, stochastic 20/80.
Indicator output colours distinguish MACD lines and signal, without changing
values. Hover and keyboard inspection read the same selected candle. Change is
close minus open. Null market volume stays unavailable in all rendered readouts.

Visual market studies are restricted to OHLC-only EMA, SMA, RSI and MACD. They
are labelled study-only and never become run evidence. Price reset changes the
viewport only. Replay arrow keys intentionally step the replay, as its transport
does; End inspects the latest reached candle. Rewinding still removes future data.

Reference study: [Candlestick Chart](https://21st.dev/@isaiahbjork/components/candlestick-chart)
for readout, keyboard inspection and volume hierarchy. No replacement chart
engine, dependencies, attract mode or candle entrance animations were adopted.

## Strategy import and Copilot, 11 December 2026

Mode: Operate. The existing builder stays primary. A workspace section exposes
native disclosures for JSON import/export and optional browser-only Copilot.
Provider destination approval precedes sending; selected context and the exact
specification prompt are inspectable. No chatbot-first navigation or new tokens.
Schema-checked drafts are proposals, not completed research. Current/proposed
field diffs and JSON remain visible until apply or reject. Apply changes only
editor state; save and run remain explicit. Session undo/redo restores proposal
snapshots, not persistent historical versions. Flat ALL/ANY logic is selectable.

Reference comparison: [AI Input](https://21st.dev/@edwinvakayil/components/ai-input)
for restrained composer hierarchy, compared with the assistant-interface and
command-bar previews. Code retrieval was quota-locked, so no external component
code, dependencies, assets or visual skin was copied. Native shared controls win.
