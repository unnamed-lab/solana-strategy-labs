# Markets reference implementation

Scope: implement the owner's approved desktop and mobile Markets reference.
Expanded strategy results and replay redesign are not part of this slice.

## Work list

- [x] Inspect the incumbent, establish baseline and layout contract.
- [x] Build responsive market selection, candle workspace and collapsed strategy entry.
- [x] Restore the Markets service, verify keyless alternatives via Docs MCP, and populate real BTC history.
- [x] Ingestion regression gates and fresh Playwright MCP Markets pass.
- [x] Closed Markets responsive widths: 1440, 1024, 820, 768, 390 and 320px.
- [ ] Complete accessibility review and expanded-workspace mobile overflow fix.
- [x] Independent ingestion and test-isolation review findings addressed.
- [ ] Import remaining crypto histories; a catalogue entry is not candle coverage.

## Direction contract

THESIS: a trader opens a real historical BTC/USD chart, not an order ticket.
Market discovery and Solana execution research remain separate.

OWN-WORLD: retain Instrument Sans, forest tokens, lime selection and semantic
positive/negative colours. Use existing radii and locally supplied token marks.

STORY: choose a market, search and select an instrument, inspect cached candles,
then deliberately open the Solana strategy workspace. Missing history stays empty.

FIRST VIEWPORT: compact heading and simulation notice; category buttons and search
on one desktop row; bounded catalogue at left, dominant candle workspace at right.
On phones, category buttons and search precede a compact instrument picker and
the chart. A single full-width strategy disclosure follows the workspace.

FORM: seed: none (pinned). Owner supplied “Main Lab – Markets” desktop and mobile
designs and approved implementation. Mode: Operate. Code-led implementation with
the supplied comp as the spatial reference, not a source of financial values.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish
review, the verdict, DESIGN.md, and every shipping raster carrying its provenance.

## Boundaries

- No credential display or synthetic production fallback. Owner subsequently
  authorised keyless and configured-key operator ingestion to populate real data.
  Public browser routes remain cache-only.
- Catalogue prices and 24-hour changes are absent from the current wire contract.
  Do not invent them or make one candle request per catalogue row.
- Coin OHLC volume is unavailable. Do not draw invented volume bars.
- No fake wallet connection or network switch. Existing wallet work is separate.
- Preserve unrelated, extensive uncommitted work in this checkout.
- Earlier browser evidence used installed Playwright. Fresh MCP interaction and
  responsive checks are recorded below; they do not certify full accessibility.

## Verification verdict

- Real cached data: 100 CoinGecko crypto assets imported keylessly and 180 real
  daily Bitcoin candles imported through the configured operator key. Public
  browser routes remained cache-only.
- Root `pnpm check` passed with 1,100 backend tests, lint, formatting, mypy,
  secret/boundary scans, web typecheck/lint, 661 web tests and production build.
  A later web run under concurrent load timed out. Decorative icon imports were
  isolated in cache-selection tests without changing the tested page, client or
  timeout. Latest web tests with two workers: 662 passed, eight skipped. A
  separate build retry encountered another build lock; it was left untouched.
- Playwright MCP verified mobile instrument selection, daily BTC history and the
  honest hourly empty state. Closed Markets has no document overflow at 1440,
  1024, 820, 768, 390 or 320px. Screenshots, inspected locally, are in
  `.playwright-mcp/markets-desktop-verified.png` and
  `.playwright-mcp/markets-mobile-verified.png` and remain gitignored.
- Opening the existing Solana strategy workspace at 390px expands document
  width to 958px. This is a remaining expanded-workspace defect, not a clean
  mobile pass for the entire Lab. Full WCAG review remains outstanding.
- Only BTC daily history is currently seeded. Other crypto catalogue entries
  correctly show missing history; top-100 chart coverage is not complete.
- The existing replay descriptor probe can still return a 404 for an unavailable
  legacy run; it is outside this Markets slice and was excluded from the
  Markets response verdict. Markets responses completed with HTTP 200; request
  cancellations during instrument changes were also observed.
