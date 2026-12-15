# Stable indicator series styling

## Scope and cause

The current product is Strategy Lab. This is a presentation-only fix. No engine,
strategy, cost, risk, candle, manifest or backtest implementation changes.

The inspected source did not assign every indicator `--accent`. Lab used three
hard-coded rotating arrays in `web/lib/indicators/build.ts`, indexed by the
current request position. Multi-output lines used `requestIndex + outputIndex`,
so outputs collided with subsequent requests and colours shifted on list edits.
Strategy and study arrays also disagreed about the same configured indicator.

Replay separately sorted the current recorded IDs into six numbered slots, then
resolved scoped `--indicator-1/2` and semantic info/warn/positive/negative tokens.
Adding an earlier-sorting ID shifted later assignments. Visual-only studies used
one info colour. Those paths reused lime/yellow/green channels and did not express
indicator identity. It would be inaccurate to describe this as a universal CSS
inheritance bug: both chart implementations supplied explicit series options.

Lab histogram bars additionally overrode the configured output colour with
positive/negative candle colours while legends showed the configured colour.
Replay price legends and the visual-study branch had separate swatch logic.

## Shared contract

`web/lib/charts/series-style.ts` owns chart data-colour tokens and resolves
indicator name, canonical parameters and output component. Pool, transport ID,
timeframe, source, session and current array position do not select colours.
EMA 20 is amber, EMA 50 sky with a dashed stroke, RSI pink, stochastic %K lime
and %D rose. Bollinger upper/middle/lower use violet/lavender/plum; the middle
line is dashed and boundaries are one pixel. Other families have explicit
component palettes. Additional single-output periods use a deterministic hash,
never the active list length. A finite palette cannot guarantee zero collisions
for an arbitrary number of configured studies.

Both recomputed Lab groups and recorded Replay metadata use this resolver.
No indicator calculation is performed by the styling registry. Replay metadata
references existing sample definitions without rewriting stored evidence.

Dark and light variants retain hue identity. Automated tests measure every token
at 4.5:1 or better against the tested dark chart surfaces and white/light-grey
surfaces. `useSeriesTheme` observes scoped/ancestor theme changes and uses the
actual surface rather than assuming system colour preference overrides the app.
The application itself remains dark-only; no new global light theme is claimed.

Explicit existing `ChartLine.color` overrides win. Optional per-output request
`styles` preserve supplied colour, width and dash. There was no persisted custom
colour editor/store in the inspected app; this fix does not write storage, reset
preferences or change strategy sessions. Stable defaults survive reload because
they are pure functions, not a newly persisted colour-slot allocation.

The shared legend consumes each resolved line's colour, width and dash. MACD
line/signal and stochastic %K/%D have separate text labels as well as swatches.
Price, oscillator, tooltip, recorded and visual-only labels use the same styles.
Candles and volume direction continue to use independent positive/negative tokens.

Optional Lab Bollinger fill is exposed through `PriceChart.bandFill`, off by
default. It pairs exact upper/lower timestamps, splits unavailable intervals and
draws at 6% opacity below series using the chart primitive API. It does not fill
to zero, affect autoscaling or obscure candles. Replay retains unfilled bands.

## Verification and reproduction

Final web suite: 924 passed, eight skipped, using one worker. All 16 new
colour tests pass. A preceding concurrent run timed out on an unchanged candle
route's cold import; its 17 tests then passed alone, followed by the complete
suite passing without deadline changes. Web typecheck, targeted lint and final
production build passed. The root `pnpm check` subsequently passed: 1,550 backend
tests, 937 web tests with eight skipped, lint/typechecks, secret and boundary scans
and production build. Its higher web count reflects the shared tree at gate time.
No isolated commit is claimed: the shared price-chart file includes pre-existing
drawing/research changes that must not be staged as this task's work. Nothing
was pushed.

- Focused tests: `pnpm --dir web exec vitest run tests/lab/series-style.test.ts
  tests/lab/indicators.test.ts tests/lab/chart-reference.test.ts
  tests/replay/chart-data.test.ts --maxWorkers=2`.
- Browser regression: start a local Next dev server with
  `API_MODE=fixtures` and `NEXT_DIST_DIR=.next-e2e/chart-colours`, port 3164.
  Run `node scripts/qa-series-colours.mjs` from `web/`, with `BASE_URL` set
  when using a different local port. Windows PowerShell uses `$env:NAME='value'`.
  It creates a temporary route exclusively, renders both actual chart components
  with explicitly labelled synthetic fixtures and removes the route in `finally`.
  No permanent QA page is shipped. `PW_CHANNEL` overrides the Edge default.
- Automated browser regression passed: distinct swatches, stability on removal
  and reorder, light variants, fill/rewind toggles, chart modes, six viewport
  widths and no console/page/request failures. Screenshots are ignored under
  `.playwright-mcp/series-colours/`.
- Playwright MCP separately exercised both actual chart renderers, inspected
  computed swatches and exact canvas pixels, changed theme and chart frame,
  removed/reordered studies, rewound, hid/restored RSI, added a visual EMA,
  changed chart modes and used keyboard inspection. Widths 1440, 1024, 820,
  768, 390 and 320 had no settled horizontal overflow. HMR during editing
  produced one dependency-array warning; a clean reload and the final regression
  had no application errors. Canvas readback produced browser performance advice
  only, not application failures.
- Browser evidence uses synthetic fixtures, not real market or backtest evidence.
  `/universe` also rendered the actual shared chart in fixture mode. The new Lab
  research route refuses fixture-mode eligibility/session services, so a real
  saved-run workflow was not verified here. No provider calls were made.
- Fresh Vercel guideline review of changed legend/colour paths found no new
  keyboard/label issues. 21st check of the shared legend returned zero findings.
  Impeccable `detect --changed` found no regex findings; its output explicitly
  says element-level contrast/layout checks did not run. This is not a complete
  WCAG audit or a screen-reader conformance claim.

21st candlestick references were compared, but no external component code,
palette or dependency was adopted. Existing lightweight-charts remains:
https://21st.dev/@pacekit/components/tanstack-charts-candlestick
