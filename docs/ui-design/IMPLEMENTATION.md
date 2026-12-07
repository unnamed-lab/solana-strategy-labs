# Implementation summary

What exists, where it lives, and what each route actually does. The design
rationale is in `DESIGN_SPEC.md`; this file is the map.

## Routes

All six routes are real pages, server rendered, and read validated data through
`web/lib/api/client.ts`. None is a placeholder.

| Route | Server file | Screen component | Reads |
| ----- | ----------- | ---------------- | ----- |
| `/lab` | `app/lab/page.tsx` | `components/lab/lab-screen.tsx` | Universe, risk presets, the first stored candle series, and a stored run for first paint |
| `/runs` | `app/runs/page.tsx` | `components/runs/runs-screen.tsx` | Runs list, then each run's equity, trades and risk events |
| `/strategies` | `app/strategies/page.tsx` | `components/strategies/strategies-screen.tsx` | Runs, grouped by strategy hash, with the latest run as the detail |
| `/universe` | `app/universe/page.tsx` | `components/universe/universe-screen.tsx` | Universe document, pool list, the stored candle series |
| `/reports` | `app/reports/page.tsx` | `components/reports/reports-screen.tsx` | All stored runs, aggregated with real arithmetic |
| `/settings` | `app/settings/page.tsx` | `components/settings/settings-screen.tsx` | Environment booleans, the run universe counts, browser preferences |

`sitemap`-style links are in the sidebar (`components/shell/nav-links.tsx`).
The root `/` redirects to `/lab`.

## Server to client seam

Pages load data on the server and pass compact view models to client
components. No new HTTP endpoints were added for the UI:

- `web/lib/api/client.ts` is the only data door. It validates every document it
  reads with the zod schemas in `web/lib/contract/`.
- `web/lib/view/runs.ts` turns a stored run into `RunView`: display code,
  formatted metrics, a downsampled equity series (at most 180 points), at most
  120 trades, the pool pair and the risk summary. This keeps a run payload small
  enough to serialise into the client component.
- `web/lib/view/load.ts` is server-only and loads the runs, a single run, the
  grouped strategies and the universe.
- `web/lib/api/browser.ts` is the typed half of the browser seam. It is used by
  the Lab only, to post a ticket and to switch pool candle series.
- `web/app/api/runs/route.ts` is the Lab's only endpoint. It holds the fixture
  paths and, in live mode, the engine host; the browser never sees either.

## Behaviour by screen

### Lab

- The market strip selects the pool, timeframe, and pins a pool (persisted in
  `sl:pinned-pools`; pinned pools carry a star in the select).
- The chart has two views: candlesticks from the stored series and the run's
  marked equity curve. Candles aggregate locally to 15m, 1h, 4h or 1d, with
  coarser options disabled when the stored base series cannot derive them.
- Trade, exit and liquidation markers are drawn only when the run traded the
  charted pool, and the marker toggle can hide them.
- The expand control promotes the chart to a full-viewport panel, closable with
  Escape.
- A stored run is opened on arrival and labelled as stored. Submitting the
  ticket posts to `/api/runs`; in fixtures mode the closest stored run comes
  back with a notice that says it was loaded, not executed.
- Below 1440px the ticket becomes a bottom sheet opened from the header.

### Runs

- Tabs filter by status. Search matches strategy, pool and run id.
- Page size comes from `sl:page-size` (default 8). Four runs exist, so the
  footer says "Showing 1 to 4 of 4".
- Selecting a row loads that run into the rail: figures, tabs (overview, trades,
  config, notes) and its own equity curve. Notes persist in the browser.
- The comparison tab is a real side-by-side table of every stored run. Equity
  overlays are omitted because runs do not share a universe, and the panel says
  so.
- Default run selection is the newest run that has a stored equity series.
- "Anchor on Solana" is disabled with a stated reason: wallet sign-in is not
  wired in this build.

### Strategies

- Strategies are grouped by strategy hash. The list shows sparkline, timeframe,
  version, status and latest return.
- Active, archived and draft are real: archiving writes the hash to
  `sl:archived-strategies`, so the counts and the filter change. Drafts is zero
  and says why.
- Duplicate copies the canonical strategy JSON to the clipboard. Share copies
  `/strategies?strategy=<hash>`, and the page preselects that hash from the URL.
- The detail tabs read the run: overview, rules (from the stored strategy
  document), parameters, runs, analysis and notes.
- "Run backtest" opens the Lab.

### Universe

- Five KPI cards: pools, alive, total volume, total liquidity, median age.
- Search, DEX, status and liquidity filters, plus criteria pills.
- The table shows real volume, liquidity, status, age and last bar. Price and
  24h change appear only for the pool with a stored candle series; every other
  row says "no series" instead of inventing one.
- The rail shows the pool's stored price, a compact candlestick chart with
  volume, and tabs for overview, quality, pool info and activity.

### Reports

- Seven KPIs aggregated from the stored runs, then equity, return distribution,
  performance by strategy, risk metrics and trade outcomes.
- Ratios the engine does not store (Sharpe, Sortino, Calmar) are named as not
  stored.
- "Export report" builds a CSV in the browser from the stored runs.

### Settings

- Seven tabs. Only controls that change behaviour are offered: theme (dark
  active, light and system named as unavailable), rows per page, reduced motion,
  and workspace name.
- Number, date and currency formats are read-only facts, because the formatters
  are fixed in `lib/format.ts`.
- The local data card exports the `sl:` keys as JSON, imports them back, and
  clears them after a confirmation step.
- Integrations read real environment booleans (CoinGecko key present, engine
  mode, RPC configured). Notifications, billing and team are empty states that
  say what would appear and that the surface is not in this build.

## Files worth knowing

| Path | Purpose |
| ---- | ------- |
| `web/app/globals.css` | Tokens, theme mapping, typography, motion and reduced-motion blocks |
| `web/components/ui/kit.tsx` | Shared primitives used by every screen |
| `web/components/ui/token-icon.tsx` | Web3 Icons wrapper with a two letter fallback |
| `web/components/charts/` | SVG area, donut, histogram and sparkline charts |
| `web/components/lab/price-chart.tsx` | Candlesticks, volume pane, markers, OHLC legend |
| `web/lib/view/runs.ts` | `RunView`, grouping, downsampling, strategy groups |
| `web/lib/prefs.ts` | Browser preference keys, export, import, clear, motion bridge |
| `web/scripts/qa-pages.mjs` | Screenshot and defect harness for all six routes |
| `web/screenshots/qa/` | Latest captures, one per screen and width |

## Verification

`pnpm check` in `web/` runs tsc, eslint, vitest and a production build. The
visual gate is `node scripts/qa-pages.mjs`, documented in `VISUAL_QA.md`. The
last full run covered six screens at 1672x941, 1440, 1024 and 390 with no
console error, no failed request and no horizontal overflow.
