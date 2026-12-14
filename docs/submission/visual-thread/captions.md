# Strategy Lab visual thread: post captions and alt text

Status: draft copy. The posting X account is not verified, so every post is
kept at 280 characters or fewer (free account limit). Character counts are in
the table at the end and were checked against the fenced blocks below.

Publish order matches the graphics in `assets/01-hook.png` to `08-goodbye.png`.
Attach one image per post, in number order. Alt text under each post is for the
image alt text field, not part of the post.

Verified link used in the closing post only: the public GitHub repository.
No live application URL was found in the repository at export time, so none is
claimed. See `evidence-map.md`, missing inputs.

## Post 1 (opening post, attaches 01-hook.png)

```text
A strategy can look brilliant on a chart. Until you test it.

Our EMA crossover on SOL/USDC lost $317.24 after costs across 44 trades. Real run, real candles. That is why Strategy Lab exists.
```

Alt text: Dark green card. Headline: a strategy can look brilliant on a chart, until you test it. A backtest results screenshot, with net PnL minus $317.24, 44 closed trades and max drawdown minus 3.87 percent. Pip leans in at the corner.

## Post 2 (attaches 02-meet.png)

```text
Strategy Lab is one workspace for rule-based Solana research: choose a pool, write explicit rules, validate the exact history, then run it. Simulation only. No live orders, and no wallet needed for this path.
```

Alt text: Screenshot of the Strategy Lab workspace with four labelled steps underneath: choose market, configure strategy, validate history, review and run.

## Post 3 (attaches 03-data.png)

```text
CoinGecko pool OHLCV powers the research. Candles are cached server-side and validated before any run. Gaps stay gaps, and missing history blocks the run instead of quietly filling it in. Data by CoinGecko.
```

Alt text: Three step flow diagram. CoinGecko onchain pool data, then validated market inputs, then Strategy Lab analysis. Example pool card: SOL USDC Raydium, peak 24h volume 2.3 million dollars, peak liquidity 9.4 million, 4,400 hourly candles.

## Post 4 (attaches 04-strategy.png)

```text
Turn an idea into rules you can actually test: EMA 20 crosses above EMA 50 to enter, crosses below to exit, 2x ATR stop, 0.25% risk per trade. Signals fill at the next open, never on the same close.
```

Alt text: Screenshot of the strategy editor entry rules, above a summary panel listing enter, exit, stop loss, take profit, position sizing and maximum hold for the EMA crossover under test.

## Post 5 (attaches 05-test.png)

```text
Do not just inspect the chart. Test the rules. One persisted run: -3.17% after every cost, 44 closed trades, max drawdown -3.87%. A zero-trade completion and a data-blocked run are results too, not errors to hide.
```

Alt text: Backtest result cards for one real run: total return minus 3.17 percent, ending equity $9,682.76, profit factor 0.52, win rate 25 percent. Below, four labelled run states: completed with trades, completed zero trades, blocked by missing data, failed or incomplete.

## Post 6 (attaches 06-risk.png)

```text
A result without its assumptions is half the story. Fees, slippage, participation limits, daily loss and drawdown limits, and the 60/20/20 split are reviewed before the run, then repeatable at 1x and 2x costs.
```

Alt text: Review panel listing spot long only account, 30 over 5 bps fee and base slippage, $0.02 network fee per fill, 5 percent participation limit, 1.5 and 10 percent daily loss and drawdown limits. Pip with a surprised expression at the top right.

## Post 7 (attaches 07-chain.png)

```text
CoinGecko supplies the market data. Solana is where the pools live. The engine itself runs off-chain. Wallet sign-in and result anchoring are in development, labelled as such. No live orders anywhere in this build.
```

Alt text: Three column diagram. CoinGecko data and the Strategy Lab engine labelled working today, the Solana chain column labelled in development. A note underneath states backtesting happens off-chain in the engine, not on-chain.

## Post 8 (closing post, attaches 08-goodbye.png)

```text
Find the market. Test the strategy. Understand the risk.

Strategy Lab: from market data to tested strategies. Code and local setup: github.com/unnamed-lab/solana-strategy-labs

For @coingecko_api x @superteam Long Tail. Simulation only, not financial advice. #Solana
```

Alt text: Pip, the lime pod mascot, waving goodbye with a raised arm and a smile. Headline: find the market, test the strategy, understand the risk. Strategy Lab logo and repository link below.

## Character counts

Counts are for the fenced post text only (280 limit for an unverified account),
including line breaks as two characters each.

| Post | Characters | Image |
| --- | --- | --- |
| 1 | 191 | 01-hook.png |
| 2 | 208 | 02-meet.png |
| 3 | 206 | 03-data.png |
| 4 | 198 | 04-strategy.png |
| 5 | 213 | 05-test.png |
| 6 | 209 | 06-risk.png |
| 7 | 214 | 07-chain.png |
| 8 | 267 | 08-goodbye.png |

All counts verified by script against the blocks above at export time. If the
link in post 8 is shortened by X to 23 characters, post 8 still fits.
