# Strategy Lab X thread (6 posts)

Status: draft copy, not posted. The posting X account is not verified, so every
post is kept at 280 characters or fewer. Counts are checked by
`graphics-source/check-thread.mjs` against the fenced blocks below.

Attach one graphic per post, in number order (see asset-guide.md). Alt text is
for the image alt field, it is not part of the post. The only link used is the
verified public GitHub repository: no live application URL was found in the
repository, so none is claimed (see readiness-audit.md).

## Post 1: the problem (attaches graphics/01-problem.png)

```text
Finding a market is one thing. Knowing whether a setup holds up against its history is another.

We built Strategy Lab to make that investigation systematic.
```

Alt text: Dark green card. Headline: finding a market is one thing, knowing if a setup holds up is another. Real backtest results screenshot for an EMA crossover on SOL USDC Raydium 1h, net PnL minus $317.24 after costs, 44 closed trades, max drawdown minus 3.87 percent. Simulation only badge.

## Post 2: meet Strategy Lab (attaches graphics/02-strategy-lab.png)

```text
Meet Strategy Lab: a simulation-only workspace for rule-based Solana research. Choose a pool, write explicit rules, validate the exact history, then run the backtest and inspect costs, risk and drawdown.
```

Alt text: Screenshot of the Strategy Lab workspace, with four labelled steps beside it: choose market, configure strategy, validate history, review and run. Headline: one workspace, from market discovery to strategy research.

## Post 3: the CoinGecko data layer (attaches graphics/03-coingecko-data.png)

```text
CoinGecko's onchain API supplies the market data: Solana pool discovery, pool info and historical OHLCV candles, cached server-side.

Strategy Lab does the analysis. CoinGecko does not guarantee completeness or profit. Data by CoinGecko.
```

Alt text: Three step flow. CoinGecko onchain pool data with the official CoinGecko logo, then validated market inputs where gaps stay gaps, then the Strategy Lab engine. Example pool card: SOL USDC Raydium, peak 24h volume $2.3M, peak liquidity $9.4M, 4,400 hourly candles.

## Post 4: strategy testing (attaches graphics/04-strategy-testing.png)

```text
Turn an idea into testable rules: EMA 20 crosses above EMA 50 to enter, below to exit, 2x ATR stop, 0.25% risk per trade.

Signals fill at the next open. Fees, slippage and participation limits are shown before the run.
```

Alt text: Screenshot of the strategy editor entry rules, beside a panel listing enter long, exit signal, stop loss 2x ATR 14, take profit 2x initial risk, sizing 0.25 percent risk per trade, maximum hold 96 candles, 30 bps fee and 5 bps base slippage per side.

## Post 5: data quality (attaches graphics/05-data-quality.png)

```text
A backtest is only as honest as its history.

Missing candles stay missing. If exact dates cannot be validated, the run is blocked, not quietly filled in. Zero trades can be a valid result.
```

Alt text: Screenshot of the validated history screen, beside a panel: missing intervals stay missing, history with gaps refused not shortened, blocked run shows no figures, zero-trade completion is a valid result, 60 20 20 chronological splits, repeat at 1x and 2x costs.

## Post 6: closing, Pip goodbye (attaches graphics/06-pipp-goodbye.png)

```text
Find the market. Test the strategy. Understand the risk.

Strategy Lab: from market data to tested strategies. Code and local setup: github.com/unnamed-lab/solana-strategy-labs

Simulation only, not financial advice. @coingecko_api x @superteam #Solana
```

Alt text: Pip, the lime pod mascot built from the Strategy Lab mark, waving goodbye with a raised arm and a smile, next to the small mark it folds into. Headline: find the market, test the strategy, understand the risk. Repository link pill and a real results screenshot below.

## Character counts

Verified by `graphics-source/check-thread.mjs` after every edit. If X shortens
the repository link to 23 characters, post 6 still fits with room to spare.

| Post | Characters | Graphic |
| --- | --- | --- |
| 1 | 157 | 01-problem.png |
| 2 | 203 | 02-strategy-lab.png |
| 3 | 237 | 03-coingecko-data.png |
| 4 | 219 | 04-strategy-testing.png |
| 5 | 189 | 05-data-quality.png |
| 6 | 252 | 06-pipp-goodbye.png |
