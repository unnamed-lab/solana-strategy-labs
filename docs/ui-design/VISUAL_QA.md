# Visual QA

How the six screens were checked against the references, what the checks found,
and what is still different.

## 1. Harness

`web/scripts/qa-pages.mjs` drives the running dev server with Playwright and
captures every route at four widths into `web/screenshots/qa/`:

| Label | Viewport | Purpose |
| ----- | -------- | ------- |
| `reference` | 1672 x 941 | Same viewport as the supplied screenshots, for like for like comparison |
| `desktop` | 1440 x 900 | Wide desktop with the rail or ticket column |
| `tablet` | 1024 x 900 | Rail collapsed, bottom navigation |
| `mobile` | 390 x 844 | Single column |

Each capture fails the run on: a non-200 response, a missing level-1 heading, a
console error, a page error, a failed request, more than 1px of horizontal
overflow, or a "Simulation only" badge that is not visible. The harness hides
the Next.js dev indicator (`nextjs-portal`) and waits for a canvas and two
frames after hydration, because a chart captured too early photographs as an
empty panel.

Two tooling notes, both found while running this:

- Playwright's default screenshot option hides the caret by writing an inline
  `caret-color: transparent` style on every input. If that lands before React
  hydrates, React reports a hydration mismatch that belongs to the tool. The
  harness passes `caret: "initial"`, and the mismatch disappeared.
- Tailwind emits px-valued arbitrary variants (`min-[1440px]:`) before the
  rem-valued named breakpoints, so `sm:grid-cols-3` beat
  `min-[1440px]:grid-cols-7` and the KPI rows laid out in three columns at every
  width. The project now defines `2xl` as 90rem and uses named breakpoints.

Reproduce:

```
cd web
pnpm dev            # in another shell
node scripts/qa-pages.mjs
node scripts/qa-pages.mjs --only lab
```

The latest full run: six screens at four widths, no console error, no failed
request, no horizontal overflow, every heading and simulation badge present.

## 2. What the review changed

The first pass was compared image by image with the references. These were the
real deviations, and what fixed them:

| Finding | Where | Fix |
| ------- | ----- | --- |
| Lab used its own header with meta pills the reference does not have | `/lab` | Replaced with the shared `PageHeader`; title is "Strategy Lab" |
| Market strip was seven separate cards in two rows | `/lab` | One panel with six hairline-divided cells and a working pool pin |
| Ticket sat below the market strip instead of beside it | `/lab` | One two column grid: market strip, chart, KPIs and results on the left, ticket on the right |
| KPIs sat inside the chart card footer | `/lab` | Their own seven card row, matching the reference |
| Chart volume axis was printed with a price formatter (`100000.00`) | `/lab`, `/universe` | Removed the global price formatter; volume has its own scale in its own pane |
| Chart legend had no pair, no change and no bar time | `/lab` | Legend now reads pair and timeframe, O H L C, bar change, volume, UTC stamp |
| Universe rail chart overflowed its 196px wrapper and painted over the tabs | `/universe` | `PriceChart` takes a height class; the rail passes 164px |
| Eight KPI labels and values truncated ("Worst ret...", "-63.8...") | `/runs`, `/reports` | `StatCard` is a compact 24px icon tile with 10px label and 15px value |
| Strategies action row overflowed by 3px at 390px | `/strategies` | Row wraps |
| Chart photographed empty | Harness | Wait for a sized canvas and two animation frames |
| Dev indicator covered the sidebar art | Harness | Hidden with a style tag during capture |

## 3. Screen by screen

### Lab

Reference geometry reproduced: market strip at the top, chart panel, seven
KPIs, train/validation/out-of-sample and equity panels below, ticket at the
right starting level with the strip. The chart is a real candlestick chart from
the stored 15m series with volume in its own pane, trade and liquidation
markers, and the TradingView attribution.

Notes:

- A stored run is opened on arrival so the screen is not empty. It is labelled
  as a stored run in the notice under the results, not as an execution.
- The reference shows 68 trades and a +6.74% return. This build shows the stored
  run that trades the charted pool: 9 trades and +1.58%. That is a content
  difference, not a layout one.
- The reference draws EMA overlays. The run response carries trades but no
  indicator series, so the Indicators disclosure states which rules the ticket
  evaluated. Nothing is drawn that the engine did not return.

### Runs

Eight KPI cards, performance overview with train, validation and out-of-sample
bands, return distribution with a donut, one filter row and a run table with
pool icons. Four stored runs exist; the table paginates at eight per page and
says "Showing 1 to 4 of 4".

### Strategies

Two panes: list and detail. The list carries sparkline, timeframe, version,
status and latest return. Detail carries performance, key metrics, strategy
summary, rules summary, return distribution and the primary action. The
reference's "Drafts" is real: the archive set persists in the browser, so
archived strategies move to a real archived count and Drafts stays 0 with an
explanation.

### Universe

Five KPI cards, criteria pills, filter row, pool table with DEX marks and status
pills, detail rail with a compact candlestick chart. Price and 24h change are
shown only for the pool with stored candles; every other row says "no series"
rather than inventing a price. The rail chart fits its panel.

### Reports

Seven KPI cards, equity curve with a starting-equity reference line and split
bands, return distribution, performance by strategy, risk metrics and trade
outcomes. Sharpe, Sortino and Calmar are named as not stored by the engine.
"Export report" generates a real CSV from the stored runs in the browser.

### Settings

Seven tabs, profile and workspace card with inline rename, preference rows that
change real behaviour (theme, rows per page), a read-only facts block, a local
data card that exports, imports and clears the `sl:` keys, and a workspace rail
with usage counts. The reference's plan and security cards have no counterpart
in this build and are replaced by "This build" and "Local data".

## 4. Known differences from the references

These are deliberate and are content or scope decisions, not unfinished layout.

| Reference | This build | Reason |
| --------- | ---------- | ------ |
| 168 runs over 21 pages | 4 stored runs | The fixture set holds four real engine runs |
| Volume, liquidity, price and volatility on every pool row | Volume and liquidity are real; price only for the pool with candles | Only one candle series is stored |
| Buy and hold comparison | Starting equity reference line | No price series in a stored run |
| Funding rate in the market strip | "Modelled" until a run returns an accrual | Funding belongs to a simulated account, not a pool |
| Sharpe, Sortino, Calmar | Named as not stored | The engine does not compute them |
| Wallet address, plan, security and team controls | "Anonymous session", "This build", local data | No auth, billing or team surface exists |

## 5. Not verified

- Live backend mode. The FastAPI service in this repository exposes only
  `/api/health`, so runs, candles and universes are read from the stored
  fixtures. The web app was verified in fixtures mode only.
- Wallet sign-in and anchoring. No wallet is wired in this build, so those
  controls are disabled with a stated reason.
- Real mobile hardware. The mobile pass is a 390 x 844 Chromium viewport, not a
  physical device.
