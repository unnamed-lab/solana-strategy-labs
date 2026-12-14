# Evidence map

Every product claim in the eight graphics, its source, and its status.
Status key: VERIFIED (implementation, tests or direct observation), PARTIAL
(implemented with documented limits), EXPERIMENTAL (code exists, no supported
public flow), UNVERIFIED (no evidence, not used as a claim).

## Assets inventoried

| Asset | Source in repo | Use |
| --- | --- | --- |
| Logo mark (three bars at 45 degrees) | `video/production/project/assets/strategy-lab-mark.svg` | Inline SVG copy in `source/index.html`, unchanged coords and colours |
| Pip mascot | `video/production/design/pip-concept.html` (concept 01, 14 Dec 2026) | Same three stadium lobes, colours `#a7f04b` body, `#12c98b` sprout, `#1ff07c` arm. Poses rest, lean, react from the sheet; wave is the arm lobe raised with two motion arcs |
| Fonts | `web/app/fonts/` (Onest, Geist, Geist Mono variable woff2) | Copied to `source/assets/fonts/` |
| Lab screenshot | `video/production/project/assets/screenshots/01-lab-real-playwright.png` | Graphic 02 |
| Validated history screenshot | `.../screenshots/03-validated-history-real-playwright.png` | Provenance for graphic 03 values (not shown) |
| Strategy editor screenshot | `video/production/project/assets/screens/entry.png` | Graphic 04 |
| Backtest results screenshot | `video/production/project/assets/screens/report.png` | Graphics 01 and 05 |
| Costs review screenshot | `video/production/project/assets/screens/costs.png` | Graphic 06 values |
| Pool selection screenshot | `video/production/project/assets/screens/pool.png` | Graphic 03 example pool values |

Copies live in `source/assets/screens/` so the campaign exports standalone.

## Claims

| Claim shown | Status | Evidence |
| --- | --- | --- |
| Spot simulation on cached Solana pool candles, no live orders | VERIFIED | `README.md` feature status, `PRODUCT.md`, engine tests |
| Four-step Lab flow: choose market, configure, validate history, review and run | VERIFIED | Graphic 02 screenshot, `web/components/lab/` |
| CoinGecko pool OHLCV endpoint `/onchain/networks/solana/pools/{pool}/ohlcv/{tf}` | VERIFIED | `backend/src/strategy_lab/ingest/client.py:857`, `ingest/datasets.py:171` |
| Pool list, new pools, trending pools, dexes, pool info endpoints | VERIFIED | `ingest/client.py:319-364` |
| Megafilter discovery (needs Analyst plan) | VERIFIED, bounded | `ingest/pools.py:63`, `api/reference.py:114`. Not drawn as a live public flow |
| USD candles at 15m, 1h, 4h, 1d where supported; gaps stay gaps | VERIFIED | `README.md` How CoinGecko is used, `ingest/datasets.py` |
| SOL/USDC Raydium pool: peak 24h volume $2.3M, peak liquidity $9.4M, 4,400 1h candles, 11 Jun to 11 Dec 2026 | VERIFIED | Graphic 03 screenshot source `pool.png`, labelled historical peaks |
| EMA crossover rule: EMA 20 crosses above/below EMA 50, 2x ATR 14 stop, 2x initial risk take profit, 0.25% risk, max hold 96 | VERIFIED | `entry.png` editor and `costs.png` review screens |
| Signals fill at next bar open; prior completed volume limits participation (5%) | VERIFIED | Engine 0.9.0 notes in `README.md` methodology, `costs.png` text |
| Real run results: -$317.24 net PnL after costs, -3.17%, $9,682.76 ending equity from $10,000, 44 closed trades, profit factor 0.52, max drawdown -3.87%, win rate 25.00% | VERIFIED | `report.png` persisted run `run_39233c0ffa593397`, SOL/USDC Raydium 1h, 4,400 candles, source CoinGecko |
| Four run states: completed with trades, completed zero trades, blocked by missing data, failed or incomplete | VERIFIED | Product behaviour: no figures for unexecuted setup (`lab.png`), ending inventory marked at last close (`README.md`) |
| Fees 30 bps, base slippage 5 bps per side, $0.02 per fill plus modelled impact | VERIFIED as configured assumptions | `costs.png` review rows, `engine/costs.py` |
| Daily loss 1.5% and drawdown 10% limits in the demo run | VERIFIED as configured assumptions | `costs.png` review rows |
| 60/20/20 chronological train, validation, out-of-sample slices of one simulation | VERIFIED | `README.md` methodology, `engine/splits.py` |
| Repeat at 1x and 2x execution costs | VERIFIED | `engine/sensitivity.py`, capabilities matrix |
| Backtesting runs off-chain in the engine, not on-chain | VERIFIED | `README.md` How Solana is used diagram |
| Solana role today: DEX pool identity and market data for Solana pools | VERIFIED | CoinGecko onchain Solana endpoints above |
| Wallet sign-in and memo anchoring of a result hash | PARTIAL (backend only) | `api/auth.py`, `api/anchor.py`, capabilities matrix: in development, no public website flow. Graphic 07 labels it amber |
| Paper sessions | EXPERIMENTAL | `paper/fold.py`, capabilities matrix: no supported public workflow. Graphic 07 labels it experimental |
| Live market integration, live execution, automated stop management | UNVERIFIED as available, shown as planned only | `README.md` roadmap row, `PRODUCT.md` |
| Public GitHub repository `github.com/unnamed-lab/solana-strategy-labs` | VERIFIED | `git remote -v` origin |

## Missing inputs (not invented)

- Live deployed application URL: none found in the repository
  (`docs/deployment/JUDGE_ACCESS_PLAN.md` describes judge access setup but
  records no public URL). Graphics link the GitHub repository and local setup
  instead. Add the live URL to graphics 08 and post 8 when it exists.
- Public demo video URL: a local preview file exists at
  `video/production/strategy-lab-preview.mp4`, but no public hosting URL was
  found in the repo, so no video link is printed.
- Official CoinGecko logo asset: not in the repository. Graphics use the text
  attribution "Data by CoinGecko" only and do not redraw partner branding.
