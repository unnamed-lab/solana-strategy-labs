# Strategy Lab interface

## Evaluation access

The existing Access page uses the marketing prose layout, secondary action and live account status. Wallet identity is abbreviated, allowances are server-reported and an approved example is labelled as saved. Sign-in requests only a readable message. Guest exploration remains available when wallet access is unavailable.

## Synthetic geometry overlays, 12 December 2026

Operate-mode refinement, no new tokens. Primary detector boundaries use solid
chart-coordinate SVG paths, not per-candle circles. Dashed strokes mean explicit
forming evidence only. Swings, forming patterns and terminal history are hidden
by default; three relevant formations at medium quality or above are the default
budget. One primary label per formation, collision-filtered at the pane edge.
Selected evidence may bypass quality/freshness for deliberate inspection, but
never availability time or category visibility. Historical snapshot selection
also freezes the selected chart boundary at that event, not the current tail.

Native visibility controls sit in a disclosure below transport. Detection
thresholds are separate, require a new run and are included in exported evidence.
Display controls cannot change detector outputs or benchmark aggregates. The
new formation stream is experimental and unscored by the original resistance
benchmark. Flags/pennants remain unsupported. Reversals disclose morphology-only
scope and absence of preceding-trend qualification.

Reference comparison: [Table visibility filter](https://21st.dev/@shadcn/components/table)
for independent visibility controls, compared with disclosure and visualizer
options. Reuse native checkboxes and existing tokens rather than importing the
dropdown, table demo data, icon package or styling.

## Indicator series colours, 12 December 2026

Mode: Operate. Keep the forest/lime interface; chart data uses the semantic
registry in `web/lib/charts/series-style.ts`, not action/candle tokens or list
positions. EMA 20 amber, EMA 50 sky/dashed, RSI pink, stochastic %K lime and
%D rose/dashed. Bollinger upper/middle/lower use a coherent violet family with
a dashed midline. Legends show the exact resolved colours and stroke patterns.
Dark/light surface variants preserve hue, explicit custom styles remain
authoritative, and optional band fill is off by default. No global light theme
or new market-data assumptions. See `docs/implementation/chart-series-styling.md`.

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

## Lab research and completed results, 11 December 2026

Mode: Operate. The Lab opens directly as research setup, not a collapsed market
dashboard or an automatically selected old run. Pool selection and explicit
history evidence occupy the main column; the saved strategy summary and run
readiness sit alongside, stacking on narrow screens. The existing builder owns
rule and cost editing. There is no configuration modal or market-price ribbon.

No price chart before validation; validated market inspection is opt-in. A
completed run has its own bound overview, analytics tabs and optional frozen
execution chart. No current universe counts or mutable cache candles substitute
for historical run evidence. Spot hides funding/liquidation tabs. Modelled borrow
is disclosed in assumptions, never called venue funding.

Reference comparison: [Financial Markets Table](https://21st.dev/@isaiahbjork/components/financial-markets-table)
for aligned scanable market rows only. Keep native semantic controls, own tokens
and actual cached identities; do not adopt sample data, sparklines or motion.

## Visual strategy builder, 11 December 2026

Lab rule review, 12 December continuation: the native **Complete saved rules**
disclosure contains the exact canonical document in a keyboard-focusable,
height-bounded text area. It replaces the misleading flat summary for imported
OR, nested, NOT, lag and between rules. It uses existing surface/ink tokens and
does not introduce a new font, palette, animation or dependency.

Public history recovery, 12 December: a native disclosure-like button exposes
actual cache dates and candle counts without changing the selection. Explicit
range selection reveals labelled UTC start/end fields and exact dates in review.
Retry and empty states keep the strategy intact. No operator commands appear in
the visitor workflow. Existing tokens, 44px controls and reduced-motion skeletons
are reused. Data availability never claims eligibility without validation.

Mode: Operate. `/strategies/new` uses the existing form controls and surface
tokens. Strategy details, registry-backed indicators, rule groups, costs and
pool/history validation precede a review/save panel. Desktop review is sticky;
narrow layouts stack without horizontal overflow. Generated JSON is a read-only
disclosure; the import workspace also offers an explicit editable JSON draft.

Pool search is a labelled native search input plus native select, with a live
status, empty/error recovery and a persistent selected option. Ranking prefers
non-stablecoin base symbols, then historical volume/liquidity maxima. Disclose
the limits rather than suggesting live quality or investment merit. Source,
exact requested/returned dates and fingerprint accompany eligibility. Form
controls are disabled during saves. No new design token or dependency.

Frozen research results have a separate chart/trade route. Charts inspect a
stored dataset, not mutable cache history. CoinGecko attribution and simulation
scope remain visible. Browser and known verification gaps are recorded in
`docs/audit/REMEDIATION_SUMMARY.md`.

## Strategy import and Copilot, 11 December 2026

Mode: Operate. The existing builder stays primary. A workspace section exposes
native disclosures for JSON import/export and optional browser-only Copilot.
Provider destination approval precedes sending; selected context and the exact
specification prompt are inspectable. No chatbot-first navigation or new tokens.
Schema-checked drafts are proposals, not completed research. Current/proposed
field diffs and JSON remain visible until apply or reject. Apply changes only
editor state; save and run remain explicit. Session undo/redo restores proposal
snapshots, not persistent historical versions. Flat ALL/ANY logic is selectable.

JSON application uses one explicit action, not the AI proposal review flow.
Clean JSON follows visual edits; pending text is labelled unapplied and blocks
save/run until applied or discarded with confirmation. Errors retain both the
draft and last valid visual settings. The editor reducer owns changes and
undo/redo for ordinary edits as well as imports. Saved visual metadata must
match the saved rule document before editing is allowed. Registry validation,
JSON export and Copilot review use the same page-supplied catalogue. Unsupported
engine-valid structures are explicitly refused, never flattened. No new tokens.

Reference comparison: [AI Input](https://21st.dev/@edwinvakayil/components/ai-input)
for restrained composer hierarchy, compared with the assistant-interface and
command-bar previews. Code retrieval was quota-locked, so no external component
code, dependencies, assets or visual skin was copied. Native shared controls win.
