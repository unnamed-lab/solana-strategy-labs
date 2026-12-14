# Superteam submission answers: Strategy Lab

Form-ready answers first. Evidence notes follow each answer and are not part
of the form text. Status key: VERIFIED (implementation or direct check),
PARTIAL (implemented with documented limits), IN DEVELOPMENT (backend only).

## Q1. Project name and one-line pitch

**Strategy Lab - Long-Tail DEX Backtester**

Strategy Lab helps traders investigate long-tail Solana DEX pools and backtest
rule-based strategies against cached historical pool data, with execution
costs, risk limits and data quality shown next to every result.

Evidence: builder and Lab implemented (`web/components/strategies/strategy-builder.tsx`,
`api/runs.py`); execution, costs, splits and sensitivity verified offline in
`backend/tests/` (engine 0.9.0). The demo figures in the graphics are one real
persisted run, SOL/USDC Raydium 1h, 4,400 candles, net PnL -$317.24 after
costs across 44 closed trades. Simulation only, no live orders.

## Q2. What role does CoinGecko API play in your project?

CoinGecko's onchain data API powers Strategy Lab's market discovery and
historical data workflow. It helps us discover Solana DEX pools, inspect pool
information, and retrieve historical OHLCV candles where available. Strategy
Lab uses the retrieved data to calculate indicators, simulate strategy
execution, and generate backtest reports. CoinGecko supplies the market data;
Strategy Lab performs the strategy analysis and backtesting.

Evidence (all VERIFIED in `backend/src/strategy_lab/ingest/client.py` unless
noted): pool list, new_pools, trending_pools and search
(`/onchain/networks/solana/pools`, `/trending_pools`, `/new_pools`,
`/onchain/search/pools`, lines 319 to 364); pool info per address (line 340);
dexes (line 364); pool OHLCV
(`/onchain/networks/solana/pools/{pool}/ohlcv/{tf}`, line 857, mapping in
`ingest/datasets.py:171`); Analyst-plan megafilter discovery
(`/onchain/pools/megafilter`, `ingest/pools.py:63`, bounded and creation-window
based, inactive pools retained where indexed). USD candles are validated at
15m, 1h, 4h and 1d where the pool supports them; missing intervals stay
missing and flagged history is refused rather than shortened. Responses are
cached server-side (SQLite locally, PostgreSQL hosted) behind a budget guard
and API ledger, so closed history is replayed without refetching. Limits:
index coverage cannot reconstruct every delisted pool, depth depends on when
CoinGecko began tracking a pool, and megafilter discovery needs an Analyst
plan key held server-side only. CoinGecko does not generate strategies,
guarantee completeness, or validate profitability. Data attributed in the
product, graphics and exports.

## Q3. How does your project use Solana?

Solana is the blockchain ecosystem whose DEX markets Strategy Lab analyses.
We use CoinGecko's onchain data for the Solana network to discover supported
Solana liquidity pools and retrieve their historical market data, then run
trading-strategy backtests against those markets. This lets traders
investigate strategies using historical Solana market data before considering
live trading. The current workflow focuses on research and simulation rather
than claiming that backtests execute trades on-chain.

Evidence: pools are Solana DEX pools (Raydium in the demo run; pool identity
binds both token mints at selection). Rules, risk checks, simulated fills,
accounting and storage run off-chain on the server: CoinGecko REST, ingestion
and cache, historical validation, compiled rules plus risk and execution,
stored run and trace, FastAPI to Next.js (README "How Solana is used"). No
swap or exchange trading account is involved, and no code path places a live
order or manages live-account risk. One Solana-native touchpoint exists in
code but is IN DEVELOPMENT with no public website flow: Sign In With Solana
(`api/auth.py`, single-use nonce, server-verified signature) and anchoring a
result hash in a single SPL Memo instruction built and signed in the browser
(`api/anchor.py`, `MEMO_PROGRAM_ID`), verifiable at the `/verify/{signature}`
route. Paper sessions are EXPERIMENTAL backend code with no supported public
workflow. Live market integration and live execution are planned only.
