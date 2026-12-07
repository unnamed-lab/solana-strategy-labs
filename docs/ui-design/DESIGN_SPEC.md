# Design specification

The design system the six screens share. Tokens, type, geometry and component
behaviour live here so a new screen joins the product instead of looking like a
different one.

## 1. Ground and accent

The product is a dark quantitative terminal: one near-black forest ground, one
lime accent, no second brand colour. Purple, blue-purple gradients, glass
panels, wide marketing whitespace and oversized generic cards are out.

All values are CSS custom properties in `web/app/globals.css` and are exposed to
Tailwind through `@theme inline`. A component never writes a raw hex value; it
uses a token name.

| Token | Value | Use |
| ----- | ----- | --- |
| `--bg` | `#04120d` | Page ground, outside the sidebar |
| `--sidebar` | `#051410` | Navigation rail, one step off the ground |
| `--surface` | `#071a12` | Card and panel body |
| `--surface-2` | `#0a2117` | Nested panel, input, control track |
| `--surface-3` | `#0d2a1d` | Selected control, hover on a control |
| `--border` | `#12301f` | 1px hairline on every card and control |
| `--border-strong` | `#1d4530` | Hover and disclosure edges |
| `--text` | `#eaf2ec` | Primary text |
| `--muted` | `#93a89b` | Secondary text, labels |
| `--faint` | `#6d8377` | Tertiary text, axis labels, hints |
| `--accent` | `#a9ef4a` | Active nav, selected control, equity line, primary action |
| `--accent-ink` | `#08150a` | Text on the accent |
| `--pos` | `#45e08c` | Positive return, candle up, long |
| `--neg` | `#ff6172` | Negative return, candle down, short |
| `--warn` | `#f6c453` | Warning, stale data, forced exit |
| `--info` | `#7fa8ff` | Informational state only |
| `--liq` | `#f6c453` | Liquidation, a state of its own |

Soft variants: `--accent-soft` (10% lime) for selected fills,
`--accent-line` (28% lime) for selected borders, `--liq-soft` (12% amber) and
`--liq-hatch` for liquidation bands.

Colour rules:

- Lime is spent in one place per screen. On the Lab that is the equity line and
  the run action. Everywhere else it marks the active navigation item, the
  selected tab and the primary button.
- Green and red never carry meaning alone: a return always has its sign, a
  status always has its word.
- Liquidation is amber, not red, so a liquidated run cannot be mistaken for a
  losing one at a glance.

## 2. Type

Self-hosted Instrument Sans (`web/app/fonts/instrument-sans-latin.woff2`), one
family for the whole product. Numerals are tabular through `.tnum` on every
figure, timestamp, hash and axis label.

| Role | Size / leading | Weight | Tracking |
| ---- | -------------- | ------ | -------- |
| Page title | 30 / 36 | 600 | -0.02em |
| Page subtitle | 13.5 / 20 | 400 | 0 |
| Card title | 14 to 15 / 20 | 500 | -0.01em |
| Card subtitle | 11 to 11.5 / 16 | 400 | 0 |
| Body | 12 / 20 | 400 | 0 |
| Table cell | 12 / 18 | 400 | 0 |
| Table header | 10.5 / 16 | 500 | 0 |
| KPI value | 15 to 22 / 24 | 600 | -0.01em |
| Pill and chip | 10.5 to 11.5 / 16 | 500 | 0 |
| Axis and hint | 10 to 11 | 400 | 0 |

Labels are sentence case. No tracked all-caps eyebrows, no numbered section
markers unless the content is genuinely a sequence (the Lab ticket is). Line
length stays under 80 characters; long prose is capped with `max-w-prose` or a
`ch` limit.

## 3. Geometry

- Cards: 16px radius, `bg-surface`, 1px `border-line`, no shadow on the page
  ground. Elevated popovers may use a shadow because they float over content.
- Inner panels: 12px radius on `surface-2`.
- Controls: 9 to 10px radius for inputs and selects, fully rounded for pills and
  segmented controls.
- Spacing: 16px between sections, 12px between stacked cards, 12 to 16px inside
  cards, 8px between a label and its control.
- Hit targets: 32px minimum for icon buttons, 40px for primary controls, never
  below 40px on touch-first sizes.
- Table rows: 36 to 40px tall, 12px horizontal padding, right aligned numerics.

## 4. Layout

The shell is a fixed 225px rail and one scrolling column. Below 1180px the rail
becomes a bottom bar and the content takes the full width. The content column is
capped at 1800px.

Every screen follows the same vertical order: page header, a control or tab row,
a KPI row, then a main and a rail split. The splits are per screen and are
recorded in `REFERENCE_MANIFEST.md`.

Breakpoints are named. The wide desktop split starts at `2xl`, which this
project redefines as 90rem (1440px) instead of Tailwind's 1536px. Do not use
arbitrary `min-[1440px]:` variants next to a named breakpoint on the same
property: Tailwind emits px-valued variants before the rem-valued named ones, so
`sm:` silently wins. This was the cause of two real layout bugs and is worth
remembering.

## 5. Components

`web/components/ui/kit.tsx` holds the shared set. A screen composes these rather
than restyling primitives.

| Component | Behaviour |
| --------- | --------- |
| `Card`, `CardHeader` | Surface panel with a title row and optional action |
| `Tabs` | Pills, `aria-selected`, optional icon and badge |
| `Select` | Native select styled to the token set, labelled |
| `SearchField` | Input with a leading icon and an `aria-label` |
| `Pill`, `Chip`, `Dot` | Status and semantic labels |
| `StatCard` | Compact KPI: 24px icon tile, 10px label, 15px value |
| `PrimaryButton` | Lime fill, accent ink, 40px tall |
| `GhostButton` | Hairline border on surface, 36px tall |
| `IconButton` | 32 to 36px square, `aria-label` required |
| `Toggle` | Switch with a visible label |
| `Menu` | Popover list, dismisses on Escape and outside click |
| `EmptyState` | Title, one sentence, one action |
| `Toast` | Bottom centre confirmation, auto dismiss |
| `BarList`, `ProgressBar` | Horizontal comparison bars |

Charts are hand-built on `lightweight-charts` (candles, volume, equity) or SVG
(`area-chart`, `donut`, `histogram`, `sparkline`). The TradingView attribution
that `lightweight-charts` renders stays visible.

Crypto marks are `@web3icons/react` components wrapped in
`components/ui/token-icon.tsx`. Verified symbols get their mark; a symbol with
no icon in the package gets a two letter tile, because the package has no mark
for BONK, MEW, SLERF or WIF. `TokenWIFI` is a different token and is never used
for WIF.

## 6. States

Every async surface has five states, and the layout is built so each one keeps
the final size:

- Loading: a skeleton with the same geometry as the result, never a spinner in
  place of a panel.
- Empty: a title, one sentence that says why it is empty, one action.
- Error: what failed, that nothing was stored, and a retry.
- Stale: a banner naming the age of the data and the rule that stopped entries.
- Populated: the result, with the assumptions that produced it.

Halted or killed risk states are a banner, not a colour: the rule, the observed
value and the limit.

## 7. Motion

One orchestrated moment per screen at most. On the Lab the equity line draws in
when a result lands; elsewhere, interaction motion only (hover, press, popover
rise). Durations are 120 to 220ms with a standard ease. `prefers-reduced-motion`
removes every transition, and the Settings page can force the same reduction
through `html.reduce-motion`, which mirrors the media query block in
`globals.css`.

## 8. Honest content

The product is simulation only and says so on every screen: a "Simulation only"
pill sits in the page header at every width, and the sidebar carries a
simulation card.

Data rules, applied everywhere:

- A number on screen comes from a stored run, a stored candle series, or the
  universe document. Nothing is estimated by the UI.
- A field the engine does not produce is named as unavailable, not filled.
- Fixture mode is disclosed: the Lab says it opened a stored run rather than
  executing one, and the Runs page footer says the runs are stored samples.
- Dead pools stay in the universe and in the table, and the count of runs that
  ended while a position was open is shown.
- Wallet, billing, security and scheduling surfaces that do not exist say "Not
  in this build" instead of showing a disabled fake.
