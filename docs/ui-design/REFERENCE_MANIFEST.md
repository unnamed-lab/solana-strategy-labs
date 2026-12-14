# Reference manifest

## Extended inventory, inspected 11 December 2026

All ten images below were opened in the product evolution audit. The original
six-page mapping and measurements below remain historical specifications, not
claims of current data or pixel-exact verification.

| Additional file | Role | Authority |
|---|---|---|
| `Neon Solana Historical Replay Dashboard.webp` | Recorded replay, 1672 × 941 | Replay composition; never sample trades or isolated-margin claims |
| `Solana Strategy Lab Dashboard Mockup.webp` | 1536 × 1024 multi-state sheet | Market-first desktop/mobile, separate pool workspace, unavailable/stale/error states |
| `Solana Strategy Lab Dashboard.webp` | Expanded Lab, 1672 × 941 | Pool identity, dates/base, compact ticket, execution/data disclosures |
| `Strategy Lab Chart Architecture.webp` | Chart anatomy, 1672 × 941 | Toolbar/OHLCV/indicators/price/volume/panes; numbered explanations are not shipped UI |

Marketing reference is studied separately in `docs/audit/UI_FIDELITY.md`. Oren
does not supersede the supplied Strategy Lab design, data or simulation limits.

The six screenshots in this directory are the design specification. They were
drawn at 1672 x 941 CSS pixels. Every measurement below was taken from those
files, not estimated, with `web/scripts/measure-references.mjs`,
`probe-references.mjs` and `edges-references.mjs`.

Nothing in the product is invented to fill a reference: where a reference shows
a number the engine does not produce, the screen says so instead (see
`DESIGN_SPEC.md`, "Honest content").

| # | File | Screen | Route | Content of record |
| - | ---- | ------ | ----- | ----------------- |
| 1 | `Neon Green Strategy Lab Dashboard.webp` | Runs | `/runs` | Run list, performance overview, return distribution, run detail rail |
| 2 | `Neon Strategy Lab Dashboard.png` | Strategies | `/strategies` | Strategy list, strategy detail, rules summary, key metrics |
| 3 | `Solana Strategy Lab Backtesting Dashboard.webp` | Lab | `/lab` | Market strip, price chart, seven KPIs, train/validation/out-of-sample, ticket |
| 4 | `Solana DEX Universe Dashboard.png` | Universe | `/universe` | Universe KPIs, filter row, pool table, pool detail rail |
| 5 | `Strategy Lab Performance Dashboard.png` | Reports | `/reports` | Report KPIs, equity curve, return distribution, risk metrics, report rail |
| 6 | `Strategy Lab Settings Dashboard.png` | Settings | `/settings` | Settings tabs, profile card, preference rows, workspace rail |

## Measured geometry

Sidebar `0` to `225`. Content column starts at `251` (24px gap after the rail)
and ends at about `1660`, inside a 1672 viewport. Cards are 16px radius, inner
panels 12px, controls 9 to 10px, pills fully rounded. Hairlines are 1px.

| Screen | Main column | Rail or ticket | Notes |
| ------ | ----------- | -------------- | ----- |
| Lab | 251 to 1243 | 1258 to 1665 | 15px gap; ticket top aligns with the market strip, not the chart |
| Runs | 251 to 1259 | 1274 to 1661 | Rail is 387 wide, full height |
| Strategies | list 253 to 673 | detail 692 to 1648 | Two panes, list is 420 wide |
| Universe | 251 to 1296 | 1313 to 1661 | Rail is 348 wide |
| Reports | 251 to 1334 | 1351 to 1661 | Rail is 310 wide |
| Settings | 251 to 1242 | 1259 to 1660 | Rail is 401 wide |

Vertical rhythm is 16px between the page header and the first block, 12px
between stacked cards, and 16px inside cards. The page header is 30/36
semibold; subtitles are 13.5/20 muted. Table text is 12px, card titles 14 to 15,
KPI values 15 to 22 depending on the row, always tabular.

## What each reference contributes

### 1. Runs

- Eight KPI cards in one row: totals, completed, running, failed, best, worst,
  average, win rate. Small icon tile, 10px label, 15px value.
- Two panels side by side: performance overview (equity with train, validation
  and out-of-sample bands) and return distribution (histogram plus donut).
- One filter row: search, pool, strategy, status, timeframe.
- Run table with checkbox column, star column, run id, strategy, pool, timeframe,
  return, max drawdown, trades, win rate, status, timestamp and a row menu.
- Right rail: run header with status, strategy name, pool and period, four tabs,
  six figures, equity curve and two actions.

### 2. Strategies

- Tabs `My strategies`, `Templates`, `Community` with a count and a "Pro" tag.
- Search, status select, grid and list view toggles, primary "New strategy".
- Eight KPI cards: totals, active, drafts, archived, best, average, win rate,
  profit factor.
- Left list of strategy cards with sparkline, name, timeframe, version, status
  pill and the latest return.
- Right detail: name and star, timeframe, version, updated stamp, tabs
  (`Overview`, `Rules`, `Parameters`, `Runs`, `Analysis`, `Notes`), performance
  chart, key metrics, strategy summary, rules summary, return distribution and
  a primary action.

### 3. Lab

- Full width market strip in one panel: market select, instrument, timeframe,
  price with its change, 24h volume, funding, and a pin at the right.
- Chart panel: `Price action` and `Equity curve` segmented control, timeframe
  pills, a trade-marker toggle, an indicators disclosure and an expand control.
- Chart legend line: pair and timeframe, then O H L C, the bar change, volume and
  the bar timestamp.
- Seven KPI cards: total return, ending equity, max drawdown, profit factor,
  expected payoff, liquidations, net funding.
- Two panels: train, validation and out of sample; equity curve over all periods.
- Trades panel with tabs for trades, liquidations, funding, risk log, cost
  sensitivity and assumptions.
- Ticket: six numbered, collapsible sections (market, direction and leverage,
  entry rules, exit rules, risk and sizing, funding assumptions) and a primary
  run action.

### 4. Universe

- Tabs `DEX pools`, `Markets`, `Watchlist`, `Screeners`.
- Five KPI cards: total pools, alive, volume, liquidity, median age.
- Universe criteria pills above a filter row.
- Pool table: index, pool and market with icons, DEX, price, 24h change, volume,
  liquidity, status, age and a star.
- Detail rail: pair and source, large price with change pill, timeframe pills,
  a compact candlestick chart with volume, tabs, four metrics, status rows and a
  primary "Analyze in Lab" action.

### 5. Reports

- Five tabs: performance, strategy comparison, run analysis, risk and
  robustness, exported reports.
- Seven KPI cards: total return, ending equity, max drawdown, profit factor,
  win rate, trades, net funding.
- Equity curve with a starting-equity reference line and split bands.
- Return distribution with a donut.
- Performance by strategy bars, risk metrics, trade outcomes.
- Right rail: report summary, export action, schedule, share, templates,
  insights and the selected run.

### 6. Settings

- Seven tabs: account, trading and risk, chart and workspace, notifications,
  integrations, billing and plan, team.
- Profile card with avatar, inline name edit, email and plan chip.
- Two column preference rows with a control on the right.
- Right rail: plan usage, three ratios and quick actions.

## Reference-only elements that were not built

These appear in a reference but have no honest counterpart in this build. Each
one is either replaced by a real equivalent or named as unavailable in the UI.

| Reference element | Why it is not reproduced | What ships instead |
| ----------------- | ------------------------ | ------------------ |
| 168 runs, 21 pages | Four fixture runs exist | Table shows four rows and "Showing 1 to 4 of 4" |
| Price, 24h change and volatility for every pool | Candles are stored for one pool only | "no series" in the table; price and change appear in the rail for the pool that has candles |
| Buy and hold comparison line | Run results store no price series | A flat "Starting equity" reference line, labelled as such |
| Sharpe, Sortino, Calmar | The engine does not compute them | Reports states they are not stored instead of inventing values |
| Funding rate per pool | Funding is modelled per run, not per pool | "Modelled" in the market strip until a run returns an accrual |
| Wallet address and plan | No account or billing exists | "Anonymous session" and a "This build" scope card |
| Security card in Settings | No credentials or sessions to manage | A local data card: export, import and clear |
