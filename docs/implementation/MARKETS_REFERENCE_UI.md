# Markets reference implementation

Scope: implement the owner's approved desktop and mobile Markets reference.
Expanded strategy results and replay redesign are not part of this slice.

## Work list

- [ ] In progress: inspect the incumbent, establish baseline and layout contract.
- [ ] Build responsive market selection, candle workspace and collapsed strategy entry.
- [ ] Verify offline contracts, browser states, accessibility and responsive widths.
- [ ] Independent review, documentation and a scoped commit after green gates.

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

- No provider calls, credential access or synthetic production fallback.
- Catalogue prices and 24-hour changes are absent from the current wire contract.
  Do not invent them or make one candle request per catalogue row.
- Coin OHLC volume is unavailable. Do not draw invented volume bars.
- No fake wallet connection or network switch. Existing wallet work is separate.
- Preserve unrelated, extensive uncommitted work in this checkout.
- Playwright MCP is unavailable. Installed Playwright can provide browser evidence,
  but this is not the required MCP-specific verification pass.
