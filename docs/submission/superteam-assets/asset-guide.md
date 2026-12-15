# Asset guide: Superteam submission graphics

Six coordinated 1600x900 landscape graphics, one per X post in
[x-thread.md](x-thread.md). Narrative: problem, product, CoinGecko data,
strategy testing, data quality, closing with Pip waving goodbye.

## Graphics

| File | Post | Purpose | Source assets | Real or illustration |
| --- | --- | --- | --- | --- |
| `graphics/01-problem.png` | 1, the problem | Editorial hook: finding a market vs knowing if a setup holds up | `screens/report.png` (real persisted run, EMA SOL/USDC, -$317.24, 44 trades, -3.87% max drawdown) plus KPI panel repeating the same figures | Real screenshot, uncropped 16:9 |
| `graphics/02-strategy-lab.png` | 2, meet Strategy Lab | Four-step workspace overview | `screens/lab.png` | Real screenshot, uncropped |
| `graphics/03-coingecko-data.png` | 3, CoinGecko data layer | Data flow: CoinGecko data, validated inputs, Strategy Lab engine | Official CoinGecko mark (below), endpoint text from `ingest/client.py`, example pool figures from `screens/pool.png` provenance | Diagram (labelled flow), no screenshot |
| `graphics/04-strategy-testing.png` | 4, strategy testing | Editor plus the exact rule and costs under test | `screens/entry.png`, rule rows from `entry.png`/`costs.png` provenance | Real screenshot, uncropped, plus transcribed rule panel |
| `graphics/05-data-quality.png` | 5, data quality | Why history quality gates the result: gaps, refusal, blocked and zero-trade states | `screens/validated.png`, checks from DATA-003 behaviour and demo-run figures | Real screenshot, uncropped, plus checklist panel |
| `graphics/06-pipp-goodbye.png` | 6, closing | Pip waves goodbye, folds into the mark; strongest verified visual and repository call to action | Pip wave pose from graphic defs below, `screens/report.png` thumbnail, verified GitHub URL | Real screenshot (small) plus mascot pose |

`graphics/contact-sheet.png` shows all six together for review.

## Brand assets and provenance

- Logo mark: three bars at 45 degrees, coords and colours copied unchanged
  from `video/production/project/assets/strategy-lab-mark.svg`.
- Pip (PIPP): canonical spec `video/production/design/pip-concept.html`
  (concept 01, 14 Dec 2026) and `video/production/project/assets/pip.js`.
  Built only from the three stadium lobes: body `#a7f04b`, sprout `#12c98b`,
  arm `#1ff07c`. The wave pose raises the arm lobe with two motion arcs;
  graphic 06 closes with the Pip-becomes-the-mark morph strip. No new
  character was invented.
- Colours: incumbent tokens from `web/app/globals.css` (bg `#04120d`,
  surface `#071a12`, accent `#a9ef4a`, pos `#45e08c`, neg `#ff6172`, warn
  `#f6c453`). No new palette.
- Fonts: Onest, Geist, Geist Mono variable woff2 copied from
  `web/app/fonts/` into `graphics-source/assets/fonts/`.
- CoinGecko mark: official SVG fetched this session from the Superteam
  listing asset (`superteam.fun/assets/hackathon/long-tail/coingecko-mark.svg`,
  HTTP 200) into `graphics-source/assets/coingecko-mark.svg`. Used only in
  the data-flow graphic with text attribution "Data by CoinGecko". Nothing
  implies partnership or endorsement.
- Screenshots: real product captures in
  `video/production/project/assets/screens/` (1920x1080), copied into
  `graphics-source/assets/screens/`. Frames are sized to the 16:9 source
  aspect so nothing is cropped mid-panel.

## Source and export

Editable source: `graphics-source/index.html` (all six cards).
Re-export from the repository root:

```bash
node docs/submission/graphics-source/export.mjs
node docs/submission/graphics-source/check-thread.mjs
```

The exporter uses the Playwright install in `web/node_modules`; set
`PLAYWRIGHT_CHROMIUM_EXE` if the bundled headless shell is missing. The
check script verifies all six posts in x-thread.md fit 280 characters
(157, 203, 237, 219, 189, 252 at audit time).

## Truth labels carried in the graphics

- "Simulation only" badge on graphics 01, 02, 04 and 06; "Data by CoinGecko"
  on 03 and 05.
- Backtesting off-chain in the engine, never on-chain; wallet sign-in and
  memo anchoring in development (backend only); paper sessions experimental;
  live execution planned only. See superteam-answers.md evidence notes and
  `visual-thread/evidence-map.md` for the full claim table.
- Only verified link printed: `github.com/unnamed-lab/solana-strategy-labs`
  (gh-verified PUBLIC). No live app URL exists in the repository; add it to
  graphic 06 and post 6 when deployed (see readiness-audit.md).

## Prior portrait set

An earlier 8-graphic portrait campaign (1080x1350) lives in
`visual-thread/` with its own captions, design system and evidence map. It
is preserved unchanged; the landscape set above is the submission primary
per the master task (5 to 6 posts, 16:9).
