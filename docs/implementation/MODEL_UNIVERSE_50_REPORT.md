# Initial 50-asset volatility research universe: verified report

**Date:** 2026-12-24. **Snapshot:** [MODEL_UNIVERSE_50_SNAPSHOT.json](MODEL_UNIVERSE_50_SNAPSHOT.json)
(`ml-universe50/v1`). **Status:** verification complete; no mass ingestion
launched. The earlier top-10 fetch was paused on your instruction (BTC 1h
two-year coverage and a partial ETH hourly chunk were already stored).

## Method and API constraints

- Identity was resolved against the live `/coins/markets` top-100 snapshot
  (market-cap descending), then by bounded `/search` probes for tickers
  absent from that snapshot. Ticker alone never selected an asset: search
  matches required an exact symbol match, and multiple distinct ids for
  one ticker were flagged ambiguous instead of guessed.
- Coin OHLC (`ingest/client.py` `fetch_coin_ohlc`) offers native hourly
  (31 days per call) and daily (180 days per call) only, Analyst plan and
  above, with no volume. There is no native 15-minute coin candle on this
  endpoint, and this project does not fabricate OHLC from chart points.
  Fifteen-minute training data therefore comes from GeckoTerminal pool
  OHLCV (1/5/15-minute aggregates, 1,000 rows per page, USD volume) for
  pools that actually traded; hourly training data comes from coin OHLC.
- The live docs site was unreachable from this sandbox (DNS failures on
  2026-12-24), so caps above are the repo-verified values already encoded
  and validated in the client, cross-checked against live responses
  received today. Remaining provider credits are still not directly
  observable: the local ledger counts local paid attempts (443 after this
  probe), under the 200k soft / 350k hard guard. That guard is not a
  provider balance.
- Realised volatility: sample standard deviation of log returns over
  consecutive stored bars in the trailing window ending at the latest
  stored bar, annualised by sqrt(periods per year) (8760 hourly, 365
  daily). A window is sufficient only with at least 90% of expected
  observations. Gaps are counted, never filled. Hourly bars are preferred
  when the 365-day window is sufficient, otherwise daily bars.

## Verified universe outcome

Of 50 candidate tickers: **41 resolved and eligible**, **9 unresolved**,
**0 silently substituted**. Eligible here means: uniquely resolved to a
canonical CoinGecko id, and stored coverage spanning at least 90 days
after the bounded daily probe (400 daily bars fetched where missing;
145 paid attempts including search probes and retries, this session).
Liquidity proxies (snapshot 24-hour total volume and market cap from the
catalogue payload) are recorded per asset in the snapshot JSON; they are
a present-day snapshot, not a historical liquidity guarantee.

| Ticker | CoinGecko id | Rank | Vol 30d | Vol 90d | Vol 365d |
|---|---|---:|---:|---:|---:|
| ZEC | zcash | 11 | 1.656 | 1.258 | 1.312 |
| ALGO | algorand | 64 | 1.498 | 1.070 | 0.833 |
| ENA | ethena | 43 | 1.346 | 1.245 | 1.101 |
| ONDO | ondo-finance | 71 | 1.259 | 1.017 | 0.955 |
| TIA | celestia | search | 1.171 | 1.184 | 1.030 |
| WLD | worldcoin-wld | 65 | 1.162 | 1.163 | 1.228 |
| GALA | gala | search | 1.079 | 0.966 | 0.906 |
| JUP | jupiter-exchange-solana | 79 | 1.062 | 1.043 | 0.966 |
| FET | fetch-ai | search | 1.039 | 0.980 | 0.976 |
| LDO | lido-dao | search | 1.029 | 0.969 | 0.892 |
| PEPE | pepe | 48 | 1.006 | 0.943 | 0.965 |
| INJ | injective-protocol | 97 | 0.996 | 1.012 | 0.958 |
| NEAR | near | 27 | 0.978 | 1.165 | 1.037 |
| HBAR | hedera-hashgraph | 38 | 0.983 | 0.956 | 0.721 |
| ICP | internet-computer | 69 | 0.956 | 0.949 | 0.872 |
| BCH | bitcoin-cash | 22 | 0.959 | 0.757 | 0.760 |
| DOT | polkadot | 67 | 0.949 | 0.833 | 0.811 |
| UNI | uniswap | 28 | 0.947 | 0.981 | 0.897 |
| APT | aptos | search | 0.943 | 0.965 | 0.871 |
| DOGE | dogecoin | 13 | 0.923 | 0.700 | 0.671 |
| AAVE | aave | 53 | 0.919 | 0.851 | 0.840 |
| VET | vechain | search | 0.919 | 0.783 | 0.736 |
| ETC | ethereum-classic | 70 | 0.900 | 0.693 | 0.658 |
| AXS | axie-infinity | search | 0.877 | 0.832 | 1.098 |
| BTC | bitcoin | 1 | 0.782 | 0.578 | 0.470 |
| THETA | theta-token | search | 0.870 | 0.802 | 0.798 |
| RENDER | render-token | 88 | 0.872 | 0.828 | 0.845 |
| LTC | litecoin | 24 | 0.861 | 0.678 | 0.570 |
| OP | optimism | search | 0.844 | 1.069 | 0.935 |
| SOL | solana | 7 | 0.844 | 0.651 | 0.642 |
| CHZ | chiliz | search | 0.842 | 0.686 | 0.844 |
| BNB | binancecoin | 5 | 0.828 | 0.599 | 0.494 |
| IMX | immutable-x | search | 0.808 | 0.843 | 0.815 |
| XLM | stellar | 21 | 0.816 | 0.676 | 0.773 |
| ARB | arbitrum | 72 | 0.802 | 0.875 | 0.949 |
| SUI | sui | 34 | 0.789 | 0.846 | 0.813 |
| FLOKI | floki | search | 0.786 | 0.719 | 0.786 |
| SHIB | shiba-inu | 41 | 0.767 | 0.611 | 0.665 |
| GRT | the-graph | search | 0.787 | 0.962 | 0.770 |
| ATOM | cosmos | 95 | 0.788 | 0.799 | 0.679 |
| ETH | ethereum | 2 | 0.770 | 0.613 | 0.619 |

Volatilities are annualised realised volatilities from stored bars only
(BTC from 1h, the rest principally from the 400-bar daily probe; ETH from
daily because its stored hourly span is partial). Highest 365-day values
(ZEC 1.31, WLD 1.23, ENA 1.10, AXS 1.10) are flags for sizing caution and
drawdown expectations, not exclusions: eligibility above is coverage and
identity based, never volatility alone.

### Unresolved tickers (9) and why

Search returned multiple distinct coin ids sharing the ticker, so no
identity was assumed. A follow-up name-based probe (expected project
names in brackets, to be confirmed by the search response name field,
not by assumption) should resolve these before any download:

- STX: `blockstack`, `stoxes-fun` (expected: Stacks)
- RUNE: `rune-2`, `runes-fun`, `thorchain` (expected: THORChain)
- FIL: `binance-peg-filecoin`, `filecoin` (expected: Filecoin, unpegged)
- CRV: `bridged-curve-dao-token-stargate`, `curve-dao-token` (expected: Curve DAO)
- WIF: `dogwifcoin`, `robinwifhat`, `world-is-flat` (expected: dogwifcoin)
- SEI: `layerzero-bridged-sei`, `sei-network` (expected: Sei Network)
- SAND: `the-sandbox`, `the-sandbox-wormhole` (expected: The Sandbox)
- BONK: `based-bonk`, `bonk`, `bonk-on-base`, `bonk-on-eth` (expected: Bonk)
- FLOW: `flow`, `flow-state`, `robinflow` (expected: Flow)

### Stored coverage today

- Coin hourly: BTC 17,532 bars (2024-12-24 to 2026-12-24, from the paused
  fetch), ETH 817 bars (partial, from that same paused fetch).
- Coin daily: 400 bars for each of the 41 eligible assets (365-day
  volatility windows sufficient for all 41; ETH 365-day from daily).
- Pool 15m (existing cache): best pool 17,718 bars spanning about six
  months; next pools about two months each. Two-year 15m depth exists
  only after further pool-history fetches for pools that traded then.

## Recommended initial training subset (Stage A, needs your approval)

Eight assets chosen for behaviour diversity, all resolved and eligible:
**BTC, ETH, SOL, BNB, DOGE, LTC, NEAR, SUI**. Rationale: benchmark (BTC),
large-cap alt (ETH), high-beta L1 (SOL), exchange token (BNB), sentiment
asset (DOGE), long-history era asset (LTC), smart-contract L1 (NEAR),
newer L1 (SUI). Estimated new calls: hourly two years about 167 (BTC
already stored; ETH and the rest at 24 chunks per asset less cache hits),
plus pool 15m for the three best-covered pools to two years about 180
calls. Total Stage A ceiling: **about 350 paid attempts**, drawn from the
development/seeding envelopes, with the estimate recorded per experiment.

## Bounded experiment plan

1. **Stage A ingestion (after approval).** Hourly two years for the eight
   subset assets; 15m two years for the top three pools by stored
   coverage. Cache-first and resumable; per-asset coverage, gap counts
   and ledger deltas reported before training starts. No 15-minute coin
   candles are promised: the coin endpoint does not offer them.
2. **Pipeline verification on the subset.** Baselines first (buy-and-hold,
   EMA trend, RSI mean reversion, no-trade) at 1x and 2x costs on hourly;
   pooled logistic vs gradient-boosted candidates with calibrated
   probabilities; joint-time purge/embargo splits across all assets;
   walk-forward folds; per-asset and per-regime (rule-regime) breakdowns;
   long-only economic evaluation plus short-side evaluation labelled
   synthetic on coin reference prices (never executable-short proof);
   pooled 15m pool training as the separate shorter-timeframe track.
3. **Expansion gate.** Only if Stage A ingestion quality and pipeline
   verification pass: extend hourly two-year coverage to all 41 eligible
   assets (about 24 calls per asset less cache hits; re-estimate at
   approval time), resolve the 9 ambiguous tickers by name probe and
   include any that verify, and freeze a new snapshot version. Assets
   with severe gaps, insufficient samples or unreliable prices stay
   flagged out with reasons recorded.
4. **Stop conditions.** Any stage stops and reports (champion unchanged)
   on: provider budget refusal, snapshot hash mismatch, single-class
   training segments, validation Brier worse than prevalence for every
   candidate, or ledger spend above the approved stage ceiling.

Live execution remains out of scope throughout: discovery, backtesting,
forward paper and any future live capability stay separate, and no asset
above is live-eligible today.
