# Strategy catalogue and indicator inventory

A working reference for this lab. It records the strategy families, named setups, candlestick and chart patterns, indicators, risk methods and evaluation tests that exist in trading literature, and marks what this product can actually express, test and defend.

Read it as a menu, not as evidence. Nothing in this file has been tested on this project's data. A named strategy is a hypothesis. The demo and the README claim only what a run in this repo produced.

Companions: `docs/solana-strategy-lab-build-doc.md` section 4 (rule DSL), section 5 (engine and risk), section 14 (indicator registry, streaming modes, lookahead gate). `docs/phase-1-2-groundwork.md` section 6 (engine rules, rule DSL sketch, risk engine).

Last updated 3 Dec 2026.

## 0. How to use this file

Three different things are often called a "strategy". Keep them apart when adding work:

- **Strategy**: the complete rules for what to trade, when to enter, when to exit and how much to risk. Only this can be backtested.
- **Setup or signal**: a condition that might justify a trade, such as a bullish engulfing candle or an RSI divergence. It is one operand, not a system.
- **Indicator**: a calculation over market data, such as RSI. It has no direction on its own.

A catalogue entry becomes a strategy only after it has an entry tree, an exit tree, a stop, a size and a cost model.

### 0.1 Scope tags

Every entry carries one tag. The tag is about this repo, not about whether the idea is sound.

| Tag | Meaning |
| --- | --- |
| `core` | Shipping in v1, hand-verified, listed in build doc 14.6. |
| `next` | Cheap to add to the registry after v1, testable with pool OHLCV and no new data source. |
| `later` | Expressible, but needs portfolio plumbing, another data field or a second pool. |
| `out` | Cannot be tested honestly here. The reason code says why. |

### 0.2 Reason codes for `out`

| Code | Reason |
| --- | --- |
| R1 | Needs shorting, leverage or margin. This lab is long-only spot. |
| R2 | Needs intrabar, tick or order-book data. The engine decides on closed bars only. |
| R3 | Needs derivatives data: funding, open interest, basis, liquidations or options. Not in the data layer. |
| R4 | Needs macro, news, calendar or company fundamentals. Not in the data layer. |
| R5 | Needs a listed equity or forex universe. Wrong product. |
| R6 | Subjective pattern with no reproducible definition, so it cannot pass the causality and reference gates as stated. |
| R7 | Needs multi-venue execution, low latency or an arbitrage leg. Simulation-only spot cannot demonstrate it. |
| R8 | Needs a venue field the data layer does not carry: mark price, margin tier, minimum order value, borrow availability. |
| R9 | Structurally absent by design. Adding a code path for it would break the simulation-only, spot-only boundary. |
| R10 | Needs an exchange calendar, session, holiday, auction, settlement cycle or rollover model. Every venue here is 24/7, every timestamp is epoch UTC, and there is no settlement. |

### 0.3 Product constraints that filter every entry below

- Long-only, spot, market orders. A "sell" signal is an exit. There is no short leg, so every symmetric pattern must be reduced to its long half.
- Decisions at bar close, fills at next bar open. Nothing reads an in-progress bar.
- One base timeframe per run, coarser timeframes by resample. An operand on 1h only changes after that hour closes.
- Costs always visible: fee bps per side, flat network fee, slippage model by volume participation, and a 1x versus 2x cost repeat.
- Universe includes dead pools. A pattern that only exists on survivors is a survivorship artefact.
- Simulation only. No live order path exists anywhere in the repo.

---

## 1. The twenty strategy families

| # | Family | Main idea | Here |
| --- | --- | --- | --- |
| 1 | Trend following | Trade in the direction of an established trend | core, first demo |
| 2 | Trend pullback | Enter after a retracement inside a trend | core, first demo |
| 3 | Breakout | Trade a move beyond an established boundary | core |
| 4 | Momentum | Buy relative strength, sell relative weakness | `later` (cross-sectional needs a ranked universe) |
| 5 | Mean reversion | Trade an extended price back toward a reference | core |
| 6 | Range trading | Buy support and sell resistance while price stays range-bound | `next` |
| 7 | Reversal | Identify a transition from falling to rising and the reverse | `next`, long half only |
| 8 | Price action | Decide on structure without many indicators | `next`, only the measurable subset |
| 9 | Candlestick | Use single or multi-candle formations as signals | `next`, as bar detectors |
| 10 | Support and resistance | Trade reactions to significant levels | `next` |
| 11 | Volume and order flow | Study activity, liquidity and execution | partial: pool OHLCV volume only, no book (R2) |
| 12 | Relative value | Trade price differences between related instruments | `later`, two-pool pairs |
| 13 | Fundamental | Trade economic or asset-specific valuation | `out` R4 |
| 14 | News and event driven | Trade around scheduled or unexpected events | `out` R4 |
| 15 | Carry and yield | Capture financing, interest or yield differences | `out` R3 |
| 16 | Statistical and quantitative | Apply mathematical relationships and systematic rules | `later` |
| 17 | Arbitrage | Capture price gaps between related markets | `out` R7 |
| 18 | Options and volatility | Trade volatility, convexity, time decay or defined payoffs | `out` R3 |
| 19 | Seasonal and cyclical | Exploit recurring calendar or economic patterns | `later`, with a multiple-testing warning |
| 20 | Algorithmic | Automate any of the above | that is this product |

Families overlap. A realistic system uses a family for direction, a second for timing, a third for risk. Section 17 shows five worked templates.

---

## 2. Candlestick patterns

Candles summarise open, high, low and close. A shape alone does not establish direction: the same candle at a tested support in an uptrend and in the middle of a chop is two different trades.

### 2.1 How to implement them here

Do not hard-code a candle check inside the DSL. Register each pattern as a bar detector with declared parameters, so it is deterministic, testable and versioned:

- Name and version, for example `cdl_hammer@1.0.0`.
- Parameters with bounds: `body_ratio` (body over range), `wick_ratio` (wick over body), `trend_lookback` (bars used to decide "after a decline"), `equality_tolerance` (for doji and matching highs and lows), `min_range_atr` (ignore candles too small to matter).
- Output: 0 or 1 at bar close, so a condition is `{ind: cdl_hammer, tf: 15m, op: '=', value: 1}`.
- Detection reads bars `i` and earlier only. A pattern needing three candles fires on the third bar's close.
- Known-answer test: hand-built candle arrays for the positive case, plus near-misses that must return 0 (a hammer with too long a body, a doji whose open and close differ by more than tolerance).

Why parameters and not textbook definitions: textbook definitions are prose. "Small body" has no numeric meaning until someone chooses a threshold. Declaring it makes the choice visible, testable and part of `strategy_hash`. It also lets the out-of-sample test show whether a pattern only works at one threshold.

Two warnings worth putting in the UI copy. Crypto 15-minute bars have few true gaps, so gap-dependent patterns are rare on this data. And the pattern catalogue is large, which is a data-mining hazard: trying 40 candles and reporting the best one is how a lab produces a fake edge. Cap it, count the evaluations, show the count.

### 2.2 Single-candle patterns

| Pattern | Usual reading | Note here |
| --- | --- | --- |
| Hammer | Potential bullish reversal after a decline | `next`, long half usable |
| Inverted hammer | Potential bullish reversal after a decline | `next` |
| Hanging man | Potential bearish reversal after an advance | exit filter only, R1 for the signal |
| Shooting star | Potential bearish reversal after an advance | exit filter only |
| Doji | Indecision, balance between buyers and sellers | `next`, as a volatility or pause filter |
| Dragonfly doji | Rejection of lower prices | `next`, long half |
| Gravestone doji | Rejection of higher prices | exit filter only |
| Long-legged doji | Wide movement, no net progress | `next`, filter |
| Four-price doji | Open, high, low, close identical or nearly so | `next`, needs a tick-minimum tolerance |
| Spinning top | Small body, wicks both sides | `next`, filter |
| Marubozu | Strong directional candle, little or no wick | `next` |
| Bullish belt hold | Bullish candle opening near its low | `next` |
| Bearish belt hold | Bearish candle opening near its high | exit filter only |
| High-wave candle | Wide range, small body | `next`, volatility filter |

### 2.3 Two-candle patterns

| Pattern | Usual reading |
| --- | --- |
| Bullish engulfing | Possible bullish reversal |
| Bearish engulfing | Possible bearish reversal |
| Bullish harami | Potential bullish reversal or pause |
| Bearish harami | Potential bearish reversal or pause |
| Piercing line | Potential bullish reversal after a decline |
| Dark cloud cover | Potential bearish reversal after an advance |
| Tweezer bottom | Rejection of a similar low |
| Tweezer top | Rejection of a similar high |
| Bullish kicker | Abrupt bullish change in behaviour |
| Bearish kicker | Abrupt bearish change in behaviour |
| Matching lows | Repeated rejection of a low |
| Matching highs | Repeated rejection of a high |
| Bullish counterattack | Buyers recover much of the prior bearish candle's decline |
| Bearish counterattack | Sellers recover much of the prior bullish candle's advance |
| Separating lines | Continuation after an opposing open |
| Inside bar | Consolidation, breakout may follow |
| Outside bar | Expanded range, control may be shifting |
| On-neck | Potential bearish continuation |
| In-neck | Potential bearish continuation |
| Thrusting | Partial recovery inside a bearish context |
| Homing pigeon | Potential bullish reversal |
| Descending hawk | Potential bearish reversal |

Scope: `next` for the long-side reversals and the inside and outside bar setups. The rest are useful as exit or filter operands, not as entries. All are R6 until a numeric definition is written, at which point they become ordinary deterministic detectors.

### 2.4 Three-candle patterns

| Pattern | Usual reading |
| --- | --- |
| Morning star | Potential bullish reversal |
| Morning doji star | Morning star with a doji middle candle |
| Evening star | Potential bearish reversal |
| Evening doji star | Evening star with a doji middle candle |
| Three white soldiers | Sustained bullish pressure |
| Three black crows | Sustained bearish pressure |
| Three inside up | Potential bullish reversal with confirmation |
| Three inside down | Potential bearish reversal with confirmation |
| Three outside up | Bullish engulfing sequence with confirmation |
| Three outside down | Bearish engulfing sequence with confirmation |
| Bullish abandoned baby | Reversal around a gap |
| Bearish abandoned baby | Reversal around a gap |
| Three stars in the south | Potential bullish reversal |
| Identical three crows | Bearish three-candle formation |
| Bullish tri-star | Potential bullish reversal |
| Bearish tri-star | Potential bearish reversal |
| Upside gap two crows | Potential bearish reversal |
| Advance block | Weakening of an advancing move |
| Deliberation | Exhaustion of a rising move |
| Stick sandwich | Potential bullish reversal |
| Unique three-river bottom | Potential bullish reversal |

### 2.5 Four and five candle, and continuation formations

- Rising three methods
- Falling three methods
- Mat hold
- Upside Tasuki gap
- Downside Tasuki gap
- Rising window
- Falling window
- Bullish breakaway
- Bearish breakaway
- Ladder bottom
- Concealing baby swallow
- Three-line strike, bullish and bearish variants
- Flag-pattern consolidation sequences
- Multi-candle compression and expansion patterns

Scope: `later`. These need a window detector (a pattern that spans four to five bars and asserts properties across all of them) rather than the single-bar detector shape. Worth doing only after the three-candle set has earned its place in a demo run.

### 2.6 Candlestick-based methods

These are the ways traders turn formations into rules.

1. Engulfing reversal: trade a confirmed engulfing at a meaningful support or resistance level.
2. Pin-bar rejection: trade a long-wick rejection at a predefined zone.
3. Inside-bar breakout: enter on a break of the mother candle's range.
4. Outside-bar reversal: look for a change of control after an expanded range.
5. Morning-star or evening-star reversal after an extended move.
6. Three-soldiers or three-crows momentum, subject to exhaustion rules.
7. Continuation candle after a pullback.
8. Failed-breakout candle: trade back into the range after a failed break.
9. Liquidity-sweep rejection: price takes a prior high or low and closes back inside.
10. Candlestick plus indicator confirmation: candle signal and a trend, momentum or volume condition together.
11. Multi-timeframe candle confirmation: higher timeframe for context, lower for entry.
12. Candle range expansion: unusually large candles traded for continuation or retracement.

The DSL can express 1 to 12 with `all` and `any` groups once the detectors exist. Method 11 is the natural first demo because it exercises resampling and the no-lookahead gate at the same time.

---

## 3. Chart patterns and price structure

These span several bars. Only the algorithmic ones belong in a testable lab.

### 3.1 Reversal patterns

- Head and shoulders, inverse head and shoulders
- Double top, double bottom, triple top, triple bottom
- Rounding top, rounding bottom
- Diamond top, diamond bottom
- V-top, V-bottom
- Broadening top, broadening bottom
- Island reversal
- Failed breakout reversal, failed breakdown reversal
- Blow-off top
- Selling climax, buying climax

Scope: `later` and only with a declared swing detector. A double top is not a shape until "two swing highs within x percent and y bars, separated by a trough of at least z percent" is written down. Everything here is R6 until then.

### 3.2 Continuation patterns

- Bull flag, bear flag, bull pennant, bear pennant
- Ascending, descending and symmetrical triangle
- Rectangle or trading range
- Rising three methods, falling three methods
- Cup and handle, inverse cup and handle
- Bull and bear channels
- Trendline continuation
- Measured-move continuation

### 3.3 Compression and expansion

- Symmetrical triangle compression
- Volatility squeeze
- Bollinger Band squeeze
- Keltner Channel squeeze
- Narrow-range breakout, inside-day breakout
- Multi-day consolidation breakout
- Range expansion after contraction
- Opening-range breakout
- Gap and go, gap fill
- Breakaway, runaway and exhaustion gaps

Scope: `next` for the squeeze and N-bar range variants, because they reduce to `bollinger_pos`, `atr` percentile and `donchian` width, all cheap and objective. `out` R2 for opening-range work on intraday bars unless the base timeframe is fine enough to define the range honestly.

### 3.4 Structural price analysis

- Horizontal support and resistance
- Dynamic support and resistance
- Trendline breaks and retests
- Channel breakouts
- Previous-day, previous-week and previous-month high and low
- Round-number levels
- Pivot-point trading
- Fibonacci retracement and extension
- Measured moves
- Trend exhaustion and climax analysis
- Multi-timeframe price structure

Scope: previous-period highs and lows, round numbers and pivots are deterministic and `next`. Trendlines are the hard case: two anchor points plus a tolerance policy, and the anchors must be chosen by a rule, not by eye. Fibonacci ratios are deterministic once the swing is chosen; the swing is the honest weak point, so state it.

---

## 4. Moving average and trend following

### 4.1 Moving average strategies

1. Simple moving average crossover
2. Exponential moving average crossover
3. Fast and slow EMA trend following
4. 20 and 50 alignment
5. 50 and 200 alignment
6. Golden cross
7. Death cross
8. Price crossing above or below a moving average
9. Moving average pullback
10. Moving average support or resistance
11. Moving average ribbon expansion
12. Moving average slope
13. Distance or extension from the average
14. Adaptive moving average trend following
15. Multiple average alignment across timeframes

Variants in the literature: SMA, EMA, WMA, VWMA, HMA, DEMA, TEMA, KAMA.

Here: `sma` and `ema` are `core`. Crossover and slope are `core` as `ema_cross` and `ema_slope`. Distance from average is `next` and is one subtraction. WMA and HMA are `next` and cheap; VWMA needs volume and is `next`; DEMA and TEMA are `next`; KAMA is `later` because its efficiency-ratio state machine needs its own known-answer test. Ribbons are a UI concern, not an indicator: three specs with one renderer.

The classic demo build is `ema_cross` on 1h as the trend filter plus a pullback condition on 15m, which is the first strategy in build doc 4.2.

### 4.2 Other trend strategies

- MACD trend following (`core`: `macd`)
- ADX and DMI trend strength filter (`core`: `adx`, outputs `adx`, `plus_di`, `minus_di`)
- Ichimoku cloud (`later`, nine lines and a displacement rule to get right)
- Supertrend (`core`)
- Parabolic SAR trailing stop (`later`, needs the intrabar path in the usual form, so a bar-close version must be declared as an approximation)
- Donchian channel breakout (`core` via `donchian`; the entry rule is a condition, not a new indicator)
- Turtle trading (`core` shape: Donchian entry, ATR size, trailing exit)
- Price channel breakout (`next`)
- Linear regression trend (`later`, `linreg_slope`)
- Aroon trend identification (`next`)
- Higher highs and higher lows (`later`, needs the swing detector)
- Lower highs and lower lows (exit side)
- Trendline break and retest (`later`)
- Pullback to a prior breakout level (`later`)
- Multi-timeframe alignment (`core`, this is the DSL's job)
- Long-term filter with short-term entries (`core`)
- Time-series momentum (`next`: `returns(n)` threshold)
- Volatility-adjusted trend following (`next`)

### 4.3 Turtle style, stated precisely

Enter on a new high over N bars (Donchian upper), exit on a new low over M bars with M shorter than N, size so that one ATR move costs a fixed fraction of equity, and accept many small losses for the rare large trend. The exact N, M and risk fraction vary by version, so they are parameters, not constants.

This is the cleanest full system to test first after the engine works: it needs only `donchian`, `atr` and the sizing model, all already present or nearly so, and it has a famous reference result set to argue with.

---

## 5. Momentum

Momentum and trend following overlap but are not the same. Momentum can be a number over a period without a chart-defined trend.

- Rate of change (`core` shape via `returns`)
- RSI momentum (`core`)
- MACD momentum (`core`)
- Stochastic momentum (`core`)
- Breakout momentum (`next`)
- Volume-confirmed momentum (`next`)
- Relative strength ranking (`later`, needs a ranked universe and a portfolio rule)
- Cross-sectional momentum (`later`, rank and rotate, then the survivorship question becomes sharp)
- Time-series momentum (`next`)
- Multi-timeframe alignment (`core` via DSL)
- Continuation after a pullback (`core` via DSL)
- Momentum after a squeeze (`next`)
- Relative strength versus an index (`out` R5 for equities; `later` against a BTC pool)
- Sector momentum (`out` R5)
- Currency pair momentum (`out` R5)
- Crypto rotation by relative strength (`later`, the strongest long-only idea in this file)
- Momentum after an earnings surprise (`out` R4)
- Gap momentum (`out` R2 for crypto, gaps are rare on 15m)
- Opening range momentum (`out` R2)
- News-driven momentum (`out` R4)
- Acceleration and deceleration (`next`: second difference of a smoothed series)
- Divergence as a warning (`later`, needs a peak detector and a tolerance policy, and it repaints if done naively)

---

## 6. Mean reversion and range trading

### 6.1 Mean reversion methods

- RSI oversold and overbought reversal (`core`)
- Stochastic oversold and overbought reversal (`core`)
- Bollinger Band reversion (`core` via `bollinger_pos`)
- Z-score reversion (`next`, one line over `sma` and a standard deviation)
- Price versus moving average reversion (`next`)
- VWAP reversion (`later`, needs a session or anchor definition)
- Anchored VWAP reversion (`later`, the anchor is a judgement call, so declare it)
- ATR-normalised extension reversion (`next`)
- Distance from mean (`next`)
- Range-bound support and resistance (`next`)
- Failed breakout reversal (`later`, needs the level engine)
- Failed breakdown reversal (`later`)
- Exhaustion move reversal (`next`: extension plus deceleration)
- Gap fill (`out` R2 on this data)
- Intraday overextension reversion (`next`)
- Volatility-adjusted reversion (`next`)
- Statistical mean reversion (`later`)
- Cointegration reversion (`later`, two pools)
- Pairs trading (`later`, two pools, long-only means one leg at a time)
- Basket reversion (`later`)
- Sector-relative reversion (`out` R5)

### 6.2 Range trading methods

- Buy support, sell resistance
- Pivot-point range trading
- Fibonacci range trading
- Asian-session range (`out` for Solana pools; the market is 24/7, so a session range is a choice, not a fact)
- Previous-day range trading (`next`)
- Intraday high and low range trading (`next`)
- Sideways oscillation trading
- Range midpoint reversion
- Failed range breakout (`later`)
- Re-entry into a broken range (`later`)
- Market profile value area reversion (`out` R2, needs tick volume at price)

Primary danger, worth repeating in the UI: a mean-reversion signal becomes a losing trade when the market turns into a trend. Most working versions add a regime or volatility filter, and the filter is often the part that carries the edge.

---

## 7. Indicator catalogue

An indicator is a tool, not a strategy. The useful question for each one is which job it does: direction, entry timing, trade filtering, exit placement or position size. A system with five indicators doing the same job is one indicator with five chances to overfit.

Column key: **Here** gives the registry name for `core` and `next` items, or the scope tag and reason code.

### 7.1 Trend indicators

| Indicator | Use | Here |
| --- | --- | --- |
| SMA | Smoothed trend direction | `core: sma` |
| EMA | Weighted to recent prices | `core: ema` |
| WMA | Weighted moving average | `next: wma` |
| HMA | Reduced lag | `next: hma` |
| DEMA | Double smoothed | `next` |
| TEMA | Triple smoothed | `next` |
| KAMA | Adaptive average | `later` |
| VWMA | Volume weighted | `next: vwma` |
| McGinley Dynamic | Adaptive tracking line | `next`, cheap and unusual |
| MACD | Trend, momentum, crossovers | `core: macd` |
| ADX | Trend strength | `core: adx` |
| +DI and -DI | Directional movement | `core`, outputs of `adx` |
| Ichimoku Cloud | Trend, momentum, levels | `later` |
| Supertrend | Volatility-based trend line | `core: supertrend` |
| Parabolic SAR | Trailing stop reference | `later` |
| Aroon | Recency of highs and lows | `next: aroon` |
| TRIX | Smoothed rate of change | `next` |
| Linear regression | Slope and fit | `later: linreg_slope` |
| MA ribbon | Alignment across averages | UI only |

### 7.2 Momentum oscillators

- RSI (`core`)
- Stochastic (`core`)
- Stochastic RSI (`next`)
- CCI (`core`)
- Williams %R (`core: willr`)
- Rate of change (`core` shape via `returns`)
- Momentum indicator (`next`, one subtraction)
- Ultimate Oscillator (`later`, three timeframes in one formula)
- TSI (`later`)
- PPO (`next`, MACD normalised by price)
- MACD histogram (`core`, output of `macd`)
- Awesome Oscillator (`next`)
- DeMarker (`next`)
- Relative Vigor Index (`later`)
- Connors RSI (`later`, three components)
- Chande Momentum Oscillator (`next`)
- Fisher Transform (`later`, needs care at the bounds)
- Elder-Ray bull and bear power (`next`)
- Elder Impulse System (`later`, a two-condition composite)
- Divergence and hidden divergence (`later`, repaint risk)

### 7.3 Volatility indicators

- ATR (`core`)
- ATR percent (`next`, one division)
- Bollinger Bands (`core`, exposed as `bollinger_pos`)
- Keltner Channels (`next`)
- Donchian Channels (`core`)
- Standard deviation (`next`)
- Historical realised volatility (`next`)
- Implied volatility (`out` R3)
- Chaikin Volatility (`next`)
- Bollinger Bandwidth (`next`, from `bollinger_pos`)
- Volatility percentile or rank (`next`, needs a lookback window and a declared tail)
- VIX and volatility indices (`out` R3)
- Volatility cones (`later`, a reporting shape, not a signal)
- Parkinson estimator (`next`)
- Garman-Klass estimator (`next`)
- Yang-Zhang estimator (`later`)

Used for contraction and expansion detection, changing risk conditions and stop distance. In this lab ATR also drives sizing and stop placement, which is why it is `core`.

### 7.4 Volume and pressure indicators

- Volume bars (`core`, raw input)
- Relative volume (`core: volume_spike`)
- Volume moving average (`core: volume_sma` is implemented; the registry name is `vol_sma`)
- On-Balance Volume (`later`, slope output only: `obv_slope` is `core`, full OBV series is not needed)
- Volume Price Trend (`next`)
- Accumulation and Distribution line (`later`)
- Chaikin Money Flow (`next`)
- Money Flow Index (`next`)
- Force Index (`next`)
- Ease of Movement (`next`)
- Volume oscillator (`next`)
- Volume rate of change (`next`)
- VWAP (`later`)
- Anchored VWAP (`later`)
- Volume profile (`out` R2, needs tick volume at price)
- Fixed-range and visible-range profile (`out` R2)
- Market profile and TPO (`out` R2)
- Point of control, value area high and low (`out` R2)
- Cumulative volume delta (`out` R3)
- Bid and ask volume delta (`out` R2)
- Footprint charts (`out` R2)
- Order-book imbalance (`out` R2)
- Large trade and block analysis (`out` R2)

A caveat from the wider market that happens to apply here in a different way: CoinGecko pool OHLCV volume is the pool's volume, not the whole market's. It is the honest measure for that pool and it is what the strategy can see. Do not describe it as global volume.

### 7.5 Levels and mathematical tools

- Daily, weekly and monthly pivots (`next`, deterministic on UTC boundaries)
- Fibonacci retracement and extension (`later`, swing choice is the weak point)
- Fibonacci projection and time zones (`later`)
- Fibonacci fans and arcs (`out` R6, drawing conventions differ)
- Andrews Pitchfork (`later`)
- Median line analysis (`later`)
- Gann angles and fans (`out` R6)
- Linear regression channels (`later`)
- Standard deviation channels (`next`)
- ATR bands (`next`)
- Donchian high and low levels (`core`)
- DeMark pivots (`later`)
- Camarilla pivots (`next`)
- Floor trader pivots (`next`)
- Previous session highs and lows (`next`)
- Session open prices (`next`)
- Round-number levels (`next`)

Two levels from the same name can differ by formula or anchor. Publish the formula, pin the version, and never compare two runs that used different ones.

### 7.6 Breadth, sentiment and positioning

- Advance-decline line and ratio (`out` R5)
- McClellan Oscillator and Summation Index (`out` R5)
- New highs versus new lows (`out` R5)
- Percentage above a moving average (`out` R5)
- Bullish Percent Index (`out` R5)
- Put/call ratio (`out` R3)
- Implied volatility skew (`out` R3)
- CFTC Commitments of Traders (`out` R4)
- Retail and institutional positioning (`out` R4)
- Short interest, days to cover (`out` R5)
- Perpetual funding rates (`out` R3)
- Futures open interest (`out` R3)
- Liquidation data (`out` R3)
- Long/short ratios (`out` R3)
- Bitcoin dominance (`later`, needs a BTC pool reference and a defined basket)
- Stablecoin supply and flows (`later`, needs a stablecoin pair)
- Sentiment surveys (`out` R4)

This block is where most "crypto sentiment" content lives. None of it is in pool OHLCV, and adding an external feed during the sprint would create a second unvalidated data path. Say so plainly rather than implying the lab covers it.

### 7.7 Intermarket and relative strength

- Stock relative strength versus an index (`out` R5)
- Sector relative strength (`out` R5)
- Currency strength meters (`out` R5)
- Bond yield comparisons, yield curve slope (`out` R4)
- Dollar index relationships (`out` R4)
- Gold and dollar, oil and currency (`out` R4)
- Equity and bond correlation (`out` R5)
- Crypto to Bitcoin relative strength (`later`, two pools)
- Beta (`later`)
- Rolling correlation and covariance (`later`, two pools)
- Cointegration (`later`, two pools)
- Cross-asset volatility comparison (`later`)

### 7.8 Indicator-based systems to build, in order

Each is a DSL strategy, not a new indicator. Listed cheapest and most defensible first.

1. EMA crossover with an ADX filter.
2. Donchian breakout with ATR sizing (Turtle shape).
3. RSI pullback inside an EMA trend.
4. Bollinger squeeze then breakout.
5. Volume-spike breakout with a liquidity gate.
6. Stochastic reversal inside a declared range.
7. Supertrend entry with an ATR stop.
8. Multi-timeframe average alignment.
9. RSI or MACD divergence at a declared level.
10. Relative-strength rotation across pools.
11. Volatility-regime switch between trend and reversion.
12. VWAP reclaim, only after the VWAP definition is pinned.

---

## 8. Market structure and institutional-style methods

### 8.1 Traditional price action

- Dow Theory
- Higher highs and higher lows
- Lower highs and lower lows
- Break of structure (BOS)
- Change of character (CHOCH)
- Market structure shift (MSS)
- Support and resistance retests
- Supply and demand zones
- Trendline liquidity and breakout analysis
- Failed auction analysis
- Acceptance and rejection at a level
- Compression before expansion
- Swing high and swing low trading

Scope: `later`, behind one swing detector (fractal of N bars, or ZigZag with a percent threshold). BOS, CHOCH and MSS then become comparisons of stored swing points and are fully testable. Without the detector they are R6.

### 8.2 Smart Money Concepts and ICT-labelled setups

Popular in retail forex and crypto. The labels describe a way of reading price. They do not establish institutional involvement and they do not confer an edge.

- Liquidity sweep
- Buy-side liquidity, sell-side liquidity
- Equal highs, equal lows
- Order block
- Breaker block
- Mitigation block
- Rejection block
- Fair value gap (FVG), inverse FVG
- Imbalance
- Liquidity void
- Premium and discount zones
- Optimal trade entry (OTE)
- Displacement candle
- Market structure shift
- Break of structure
- Change of character
- Inducement
- Previous-day and previous-week high and low liquidity
- Session windows or kill zones
- Judas swing
- Power of three: accumulation, manipulation, distribution
- Higher-timeframe bias with lower-timeframe entry

Honest treatment for this repo: each term reduces to a measurable rule or it stays out.

- Liquidity sweep: price trades beyond the prior N-bar high, then closes back below it within K bars. Both bounds declared. Testable, and a good candidate because it has a clear invalidation.
- Equal highs: two swing highs within a tolerance over a window.
- Fair value gap: a three-bar pattern where bar one's high is below bar three's low (bullish), with a minimum gap size in ATR. Deterministic once the minimum is declared.
- Order block: the last opposite candle before a displacement move, where displacement is a close beyond a prior swing by more than x ATR. Deterministic, but the definition you choose is one of several, so version it.
- Premium and discount: position of price within a declared range, as a 0 to 1 fraction. Deterministic.
- Kill zones: clock windows in UTC. Expressible, but on a 24/7 market this is a hypothesis about liquidity, not a session fact.

The common pattern for all of them: higher-timeframe bias, mark a level, wait for a sweep, require a structural shift, enter. That is a testable hypothesis with four parameters, and this lab can measure whether it survives costs and out-of-sample data. The label adds nothing to the measurement.

### 8.3 Wyckoff

- Accumulation, markup, distribution, markdown
- Selling climax, automatic rally, secondary test
- Spring, upthrust
- Sign of strength, sign of weakness
- Last point of support, last point of supply
- Effort versus result
- Composite operator interpretation

Scope: `later` for spring and upthrust, which are sweep variants, and `out` R6 for the phase narrative. Phase labelling is an interpretation made after the fact; a backtest that labels phases with hindsight is the exact lookahead the project exists to avoid.

---

## 9. Fundamental strategies

### 9.1 Macro and economic

- Interest rate differentials
- Central bank policy divergence
- Inflation and employment surprises
- GDP growth differentials
- Yield curve trading
- Monetary policy repricing
- Fiscal policy and sovereign debt
- Current account and balance of payments
- Purchasing power parity
- Terms of trade
- Commodity-driven currencies
- Risk-on and risk-off
- Growth cycle, recession and recovery positioning
- Liquidity cycle
- Credit spreads and financial stress
- Geopolitical analysis
- Cross-country relative value

Scope: `out` R4 across the board. No macro series enters the data layer.

### 9.2 Equity fundamentals

Valuation: value investing, deep value, relative value, GARP, asset based, net asset value, sum of the parts, DCF, dividend discount, comparables, EV multiples, P/E, P/B, free cash flow yield, earnings yield, net-net, holding company discount.

Quality: ROIC, ROE, ROA, margins, cash conversion, earnings quality, balance sheet strength, debt coverage, cash flow durability, moat, management, capital allocation, governance, distress and turnaround.

Growth and earnings: growth investing, earnings and revenue acceleration, revisions, surprises, post-earnings drift, guidance changes, analyst revisions, margin expansion, earnings momentum, fundamental GARP.

Income: dividend investing, dividend growth, yield, sustainability, reinvestment, buybacks, total shareholder yield, preferred income.

Special situations: merger arbitrage, spin-offs, restructuring, turnarounds, asset sales, activists, tender offers, buyouts, IPO trading, lock-up expiry, bankruptcy and distressed, index inclusion, regulatory catalysts, litigation, insider transactions, short squeeze.

Scope: `out` R4 and R5. There is no company data here and no equity universe. Keeping the list is useful for the README's honesty section: it shows the boundary was considered, not missed.

---

## 10. Forex-specific strategies

Technical: London session breakout, Asian range breakout, London open reversal, New York session breakout, London and New York overlap, previous-day high and low, daily range expansion, session trend following, session mean reversion, currency strength rotation, multi-timeframe alignment, carry, breakout and retest, news straddle, post-news continuation, post-news reversal, trend and pullback, range fade.

Fundamental: rate differentials and carry, central bank divergence, hawkish and dovish repricing, rate expectations, yield spreads, CPI and payroll surprises, GDP, PMI, retail sales, wages, trade balance, confidence, surprise indices, PPP, real effective exchange rate, current account, fiscal sustainability, commodity currencies, safe havens, risk-on and risk-off, curve divergence, relative outlooks, COT extremes, retail positioning, central bank meeting trades, post-announcement continuation, rebalancing flows, month-end fixing.

Scope: `out` R5 for the currency pairs. Two pieces transfer as ideas: session windows (UTC clock rules on a 24/7 market, `later` and honestly labelled as a hypothesis) and breakout-and-retest (already covered in section 3.4).

One lesson worth carrying over: being right about the economic outlook does not make a trade profitable, because the information may already be priced. The same trap exists in crypto narratives.

---

## 11. Stock-specific strategies

Technical: relative strength breakouts, trend following, MA pullbacks, earnings gap continuation, gap fill, opening range breakout, premarket high and low, high-of-day breakout, low-of-day breakdown, volume confirmed breakout, VWAP reclaim, VWAP rejection, IPO base breakout, sector rotation, index relative strength, short squeeze, momentum continuation, support and resistance reversals, mean reversion after extension, breadth confirmation, trend following with sector and index filters.

Factors: value, momentum, quality, size, low volatility, dividend yield, profitability, earnings quality, investment, revisions, liquidity, defensive, growth, shareholder yield, combinations.

Events: earnings surprise and revision, post-earnings drift, merger arb, spin-offs, buybacks, special dividends, index reconstitution, IPO and lock-up, regulatory and litigation catalysts, activists, insiders, restructuring, distressed recovery, short squeeze, sector news, FDA decisions, guidance changes.

Scope: `out` R5, except the ideas that are really portfolio construction (factor ranking, sector rotation), which map to the Analytics project rather than the trading lab. The instruction in AGENTS.md holds: one product per track, and the Analytics work is a separate repo.

---

## 12. Cryptocurrency-specific strategies

This is the closest section to the product. Pool OHLCV is the input, so anything that needs only price and pool volume is in reach.

### 12.1 Technical and cycle

- Bitcoin trend following (`later`, needs a BTC pool in the universe)
- Bitcoin breakout (`later`, same)
- Altcoin momentum (`core` shape, price based)
- Altcoin rotation (`later`)
- BTC versus altcoin relative strength (`later`)
- Dominance rotation (`later`)
- Sector rotation across categories (`out` R4, needs category mapping)
- Support and resistance (`next`)
- Range-bound spot trading (`next`)
- Breakout after consolidation (`core` shape)
- Volatility squeeze breakout (`next`)
- Post-liquidation rebound (`out` R3, needs liquidation data)
- Liquidation cascade continuation (`out` R3)
- Funding rate extremes (`out` R3)
- Open interest and price divergence (`out` R3)
- Spot volume confirmed breakout (`next`)
- Multi-timeframe trend (`core` via DSL)
- Market cycle positioning (`out` R6 as stated, too vague to test)
- Stablecoin to risk asset rotation (`later`)
- Risk-on and risk-off against wider markets (`out` R4)

### 12.2 On-chain fundamentals

| Category | Metrics or questions | Here |
| --- | --- | --- |
| Network usage | Active addresses, transactions, fees, throughput | `later`, needs another provider |
| Economic activity | Protocol revenue, fees, retained revenue | `out` R4 |
| Security | Hash rate, validator participation | `out` R4 |
| Token supply | Circulating supply, issuance, burns, unlocks | `later`, CoinGecko token metadata only |
| Token distribution | Concentration, insiders, treasury, vesting | `later`, `holder_concentration` stretch |
| Valuation | Market cap, FDV, NVT, MVRV | `later`, market cap and FDV only |
| DeFi activity | TVL, depth, fees, collateral risk | `later`, pool liquidity and volume only |
| Staking | Participation, rewards, lock-ups | `out` R4 |
| Capital flows | Exchange flows, stablecoin supply | `out` R4 |
| Project execution | Delivery, activity, adoption | `out` R4 |

The four context indicators in build doc 14.6 (`pool_age_days`, `liquidity_usd`, `volume_24h_usd`, `holder_concentration`) are the whole reachable fundamental surface, and they are valuable because they gate entries on pool quality rather than pretending to value a token.

### 12.3 Tokenomics and catalysts

- Unlock anticipation and sell pressure
- Emission and inflation
- Supply burn
- Staking dilution
- Airdrop events
- Protocol upgrades
- Mainnet launches
- Exchange listings and delistings
- Governance votes
- Incentive programme changes
- Token migrations
- Vesting schedules
- Treasury and foundation wallets
- Narrative rotation
- Ecosystem growth

Scope: `out` R4 for the calendar-driven ones. Unlock dates are a legitimate feature in principle, but they need a curated dataset with a provenance story, and a half-built calendar is worse than none. A project can succeed while its token falls; product usage and token economics are separate questions.

### 12.4 Derivatives and funding

- Perpetual trend following, funding rate trading, cash and carry, spot versus futures basis, calendar spreads, curve analysis, long spot and short perp, delta neutral, funding arbitrage, cross-exchange price and funding arbitrage, open interest breakout, OI and price divergence, liquidation heatmaps, options implied volatility and skew, volatility around events.

Scope: `out` R1 and R3. All of it needs a derivatives venue, a short leg or funding data. Two lines worth keeping in the README's limits section: funding and basis are not free money, and the risk is exchange failure, liquidation and an imperfect hedge.

### 12.5 Relative value and DeFi

- BTC and ETH relative value (`later`)
- Correlated token pairs (`later`)
- Sector-neutral portfolios (`later`)
- Exchange to exchange arbitrage (`out` R7)
- CEX versus DEX comparison (`out` R7)
- Stablecoin depeg trading (`later`, if a stablecoin pair is in the universe)
- Stablecoin liquidity stress (`later`)
- DEX pool price discrepancy (`later`)
- Funding and basis convergence (`out` R3)
- Cross-chain discrepancies (`out` R7)
- Protocol revenue comparison (`out` R4)
- LP rebalancing and impermanent-loss-aware provision (`out` R1 as a strategy; it is a yield activity, not this lab's trade type)
- Yield and risk-adjusted comparison (`out`)

When a pool pair is involved, remember the long-only rule: a pairs trade becomes "hold the strong leg when the spread is wide, hold cash otherwise". That is honest and testable. Calling it market neutral would be false.

---

## 13. Quantitative, statistical and algorithmic

### 13.1 Statistical

- Pairs trading (`later`, two pools)
- Cointegration (`later`, needs a stationarity test and a declared lookback)
- Z-score mean reversion (`next`)
- Statistical arbitrage (`later`)
- Basket trading (`later`)
- Market neutral (`out` R1 in the usual form)
- Beta neutral (`out` R1)
- Factor neutral (`out` R1)
- Cross-sectional momentum (`later`)
- Time-series momentum (`next`)
- Residual momentum (`later`)
- Dispersion trading (`out` R3)
- Correlation trading (`later`)
- Volatility arbitrage (`out` R3)
- Regime switching (`later`, needs a declared regime model, not a vibe)
- Kalman filter (`later`)
- Machine learning (`out` for the sprint: no time to validate honestly, and a black box weakens the numbers claim)

### 13.2 Arbitrage

- Triangular forex (`out` R7)
- Cross-exchange crypto (`out` R7)
- Cross-market (`out` R7)
- Cash and carry (`out` R3)
- Reverse cash and carry (`out` R3)
- Futures versus spot basis (`out` R3)
- Calendar spread (`out` R3)
- ETF versus basket (`out` R5)
- Options conversion and reversal (`out` R3)
- Merger arbitrage (`out` R5)
- Funding rate arbitrage (`out` R3)
- Statistical relative value (`later`)

Most textbook arbitrage is gone before a retail participant can act, once fees, latency, borrow and financing are counted. Saying that in the README is stronger than implying the lab could capture it.

### 13.3 Algorithmic and high frequency

- Execution algorithms, VWAP and TWAP execution, percentage of volume (`out` R2, needs order placement)
- Order-book imbalance, market making, spread capture, queue position (`out` R2)
- Short horizon momentum and reversion (`out` R2)
- Latency sensitive trading (`out` R2)
- Statistical order placement (`out` R2)
- Automated rebalancing (`later`)
- Rules based scanning (`core`, that is the lab)
- Event driven automated execution (`out` R1)

The distinction worth making explicitly in the docs: a moving average system that submits orders automatically is algorithmic trading, but it is not high frequency and it is not statistical arbitrage. This lab is the first kind, simulated.

---

## 14. Options and volatility

Long call, long put, covered call, cash secured put, bull call spread, bear put spread, bear call spread, bull put spread, long straddle, long strangle, short straddle, short strangle, iron condor, iron butterfly, butterfly, calendar spread, diagonal spread, risk reversal, delta hedging, gamma trading, vega trading, theta trading, skew trading, dispersion trading.

Scope: `out` R3 and R1. No options chain in the data layer, and the payoff structures need a different accounting model. These are position structures, not signals; even with data they would need a thesis, a selection rule and a risk limit before they were testable.

---

## 15. Seasonal, cyclical and calendar

- Day of week and month of year
- Month end and quarter end flows
- Earnings season (`out` R5)
- Holiday liquidity
- Recurring economic releases (`out` R4)
- Central bank cycles (`out` R4)
- Futures rollover and contract expiry (`out` R3)
- Options expiration (`out` R3)
- Index rebalancing (`out` R5)
- Tax related flows (`out` R5)
- Commodity seasonality (`out` R4)
- Business cycle positioning (`out` R4)
- Crypto market cycle (`later`, as a declared regime label with a date rule)
- Bitcoin halving cycle (`later`, but see the warning)
- Funding and expiry effects (`out` R3)

A clock feature such as hour of day or day of week is easy to add and easy to overfit: with 24 hours and 7 days you have 168 buckets and a strong chance of finding noise. The honest approach is to test two or three buckets chosen in advance, count the evaluations, and report the out-of-sample result next to the training result. Halving cycles have four observations. That is not a sample.

---

## 16. Risk management and position sizing

Risk management is not a strategy. It decides what happens when the strategy is wrong. Every item below that is marked `core` already has a home in the risk engine (build doc 5.4, groundwork 6.6).

### 16.1 Position sizing

| Method | Here |
| --- | --- |
| Fixed monetary risk per trade | `core` (`fixed_usd`) |
| Fixed percentage of equity | `core` (`pct_equity`) |
| Volatility based sizing | `core` (`atr_fraction`) |
| ATR based sizing | `core` (same model) |
| Stop distance based sizing | `core`, derives size from the stop |
| Fractional Kelly | `later`, needs a documented fraction and a warning |
| Portfolio volatility targeting | `later` |
| Risk parity | `later` |
| Equal risk allocation | `later` |
| Exposure weighted sizing | `core`, via exposure caps |
| Correlation adjusted sizing | `later` |
| Maximum notional exposure | `core` |
| Maximum leveraged exposure | `out` R1 |

### 16.2 Exits and trade management

| Method | Here |
| --- | --- |
| Fixed stop loss | `core` |
| Technical stop beyond a swing | `later`, needs the swing detector |
| ATR stop | `core` |
| Trailing stop | `core` |
| Chandelier exit | `next`, ATR trailing from the highest high |
| Moving average exit | `core` |
| Time based exit | `core` (`max_hold_bars`) |
| Fixed take profit | `core` |
| Support and resistance target | `later` |
| Multiple targets | `later` |
| Partial profit taking | `later`, changes the trade accounting |
| Break-even stop | `next` |
| Signal reversal exit | `core` |
| Volatility expansion exit | `next` |
| End of session exit | `later` |
| Maximum holding period | `core` |
| Portfolio emergency exit | `core` (kill switch) |

### 16.3 Portfolio controls

Maximum account drawdown, maximum daily loss, maximum open positions, maximum correlated exposure, sector and asset concentration, maximum leverage (`out` R1), liquidity requirement, event risk limits, counterparty limits, funding cost limits, maximum acceptable slippage, circuit breakers. All `core` except the ones needing leverage or an event calendar.

### 16.4 Approaches that need a warning

- Martingale sizing
- Grid trading
- Averaging down without a defined risk limit
- Unbounded short volatility
- High leverage scalping
- Doubling size after losses
- Adding to a loser to improve the average entry

The lab supports the first three only as an explicitly labelled experiment with an exposure cap, or not at all. They can accumulate large exposure in a sustained trend while showing a high win rate, and a high win rate does not compensate for uncontrolled downside. If a user asks for martingale, the honest product answer is a banner, not a toggle.

---

## 17. Templates for complete systems

Templates for testing, not claims of performance. Each one names the family, the market condition, the rules and the failure mode.

### System A: trend following breakout

Market condition: a directional move is forming or established.

Rules: higher timeframe trend filter, consolidation or channel identified by Donchian width, entry on a confirmed break, ATR stop, trailing exit.

Failure mode: false breakouts, sideways markets, late entries after an extended move.

### System B: pullback with candle confirmation

Market condition: an established trend.

Rules: trend by EMA alignment on 1h, retracement to a declared level or into an RSI band on 15m, confirming candle, stop below the invalidation point.

Failure mode: the pullback is the start of a reversal.

### System C: range mean reversion

Market condition: a stable, defined range.

Rules: define the range first (N-bar high and low with a width cap), buy near the lower boundary, avoid the middle, stop beyond the invalidation, exit near the opposite boundary.

Failure mode: a breakout, and price never returns.

### System D: macro plus technical confirmation

Best suited to macro-sensitive markets.

Rules: directional thesis from economic data, assess whether it is priced, technical entry, invalidation, review after new data.

Failure mode: expectations change or the entry is late.

Scope: `out` R4. No macro series in the data layer. Documented here so the README can say it was considered.

### System E: crypto funding and basis

Market condition: a basis or funding rate that looks attractive against its risks.

Rules: measure expected income, count fees and exit costs, hedge as intended, watch liquidation thresholds and venue exposure.

Failure mode: the basis moves, funding flips, the hedge is imperfect, or the venue fails.

Scope: `out` R1 and R3. Same note.

### DSL shape for A, B and C

The exact keys are settled by `strategy/schema.py`; build doc 4.2 is the reference until then. A trend pullback, in the shape the builder produces:

```jsonc
{
  "version": "1.0.0",
  "name": "EMA trend, RSI pullback, volume confirm",
  "universe": {
    "network": "solana",
    "include_dead_pools": true,
    "min_liquidity_usd": 50000,
    "max_pools": 100
  },
  "timeframes": ["15m", "1h"],
  "entry": {
    "groups": [
      { "all": [
        { "ind": "ema_cross", "fast": 20, "slow": 50, "tf": "1h", "direction": "bullish" },
        { "ind": "rsi", "length": 14, "tf": "15m", "op": "<", "value": 35 }
      ]},
      { "any": [
        { "ind": "volume_spike", "tf": "15m", "mult": 2.0 },
        { "ind": "liquidity_usd", "tf": "15m", "op": ">", "value": 100000 }
      ]}
    ]
  },
  "exit": {
    "take_profit_pct": 8.0,
    "stop_loss_pct": 4.0,
    "conditions": [
      { "ind": "ema_cross", "fast": 20, "slow": 50, "tf": "1h", "direction": "bearish" }
    ],
    "max_hold_bars": { "tf": "1h", "n": 72 }
  },
  "sizing": { "model": "atr_fraction", "risk_pct": 1.0 },
  "costs": { "taker_fee_bps": 30, "slippage_model": "liquidity_curve", "slippage_bps": 10 },
  "oos": { "method": "time_split", "train_pct": 60, "validation_pct": 20 },
  "seed": 42
}
```

Note what that strategy does not do: it does not short, it does not read a forming bar, and it does not know anything about the pool except price and volume at bar close.

---

## 18. Deciding whether a strategy actually works

| Test | What to examine | In this lab |
| --- | --- | --- |
| Clear rules | Are entry, exit and size precise? | zod and pydantic schema, field path errors |
| Historical test | Representative sample? | universe includes dead pools, alive and dead counts shown |
| Out of sample | Does it persist on unseen data? | time split 60/20/20, evaluation count shown |
| Transaction costs | Spreads, fees, slippage counted? | fee bps per side, flat fee, participation model, 1x and 2x repeat |
| Risk and drawdown | Losing streaks and tail losses? | max drawdown with duration, worst trade, R multiples |
| Market regimes | Trend and range, or only one? | segment the run by volatility or by year |
| Robustness | Do small parameter changes destroy it? | repeat at neighbouring parameters, show the surface, not the best point |
| Execution realism | Could the order fill at that price? | next bar open fill, 5 percent participation cap |
| Forward test | Does paper match backtest? | replay verification on stored paper bars, exact hash match |
| Operational safety | Data failure, duplicate order, unexpected exposure? | idempotent ticks, stale feed banner, kill switch, risk event log |

The classic backtest failures, all of which this repo has a structural guard against: lookahead (truncation test), survivorship (dead pools), data mining (evaluation count), unrealistic costs (1x and 2x), and overfitting (out of sample plus parameter neighbourhood). A high win rate is not evidence. Small samples (under 30 trades) are marked low confidence.

---

## 19. Adding a strategy: checklist

1. Name the family and the market condition it assumes. If you cannot state the condition, it is not a strategy yet.
2. Write the rules as an entry tree, an exit tree, a stop and a size. Every operand names a registered indicator, a timeframe and a parameter set.
3. Check every operand exists in the registry and that its `min_warmup_bars` fits the requested date range. A 200 period average on a 30 day window is a silent no-trade, not a result.
4. Check the long-only reduction: if the source idea is symmetric, state exactly what the long half is and what happens to the other half.
5. Run train, validation and out of sample, and read the out-of-sample column first.
6. Repeat at 2x costs. If the edge disappears, say so.
7. Check the trade count. Under 30 trades per segment, label it low confidence rather than describing it as a result.
8. Perturb the parameters by one step each way and look at the surface. A single sharp peak is a warning.
9. Add or update the known-answer test for any new indicator, and confirm the causality probe covers it.
10. Record the decision in `DECISIONS.md` and update the scope tag in this file.
11. Never describe a strategy as profitable, working or validated. Describe the run: dates, universe, costs, sample size, result.

---

## 20. Backlog in priority order

Ordered by value per unit of work, all able to pass the gates. Estimates are for spec, implementation, incremental update, known-answer test and registration check; the causality probe comes free.

| Order | Indicator | Why | Cost |
| --- | --- | --- | --- |
| 1 | `ema_cross` | Unblocks the first DSL strategy and the demo | 0.1 day, wraps `ema` |
| 2 | `ema_slope` | Trend direction without a second average | 0.1 day |
| 3 | `adx` with `plus_di` and `minus_di` | The standard trend-strength filter, Wilder smoothing already present | 0.2 day |
| 4 | `bollinger_pos` | Position inside the bands, unlocks squeeze and reversion | 0.1 day, wraps `bollinger` |
| 5 | `volume_spike` | Confirmation without a second volume series | 0.1 day, wraps `volume_sma` |
| 6 | `supertrend` | A trailing trend line that also serves as a stop | 0.2 day |
| 7 | `willr` | Cheap oscillator, bounded, easy known-answer test | 0.1 day |
| 8 | `cci` | Mean-deviation oscillator, different shape from RSI | 0.1 day |
| 9 | `obv_slope` | Volume pressure as a slope, avoids an ever-growing series | 0.2 day |
| 10 | `zscore` | The cleanest reversion operand | 0.1 day |
| 11 | `atr_pct` | Volatility normalised across pools of different price scales | 0.1 day |
| 12 | `donchian_pos` | Breakout and range width in one operand | 0.1 day, wraps `donchian` |
| 13 | `rvol` | Volume relative to its own average, per pool | 0.1 day |
| 14 | `pool_age_days`, `liquidity_usd`, `volume_24h_usd` | Context gates, the only fundamentals within reach | 0.3 day each |
| 15 | `vwap` | Reference price for intraday reversion, needs a session or anchor decision | 0.3 day |
| 16 | `stoch_rsi` | Popular, but only after `rsi` and `stoch` are pinned | 0.2 day |
| 17 | `mfi` | Volume-weighted RSI, needs money flow arithmetic | 0.2 day |
| 18 | `cmf` | Accumulation pressure | 0.2 day |
| 19 | `linreg_slope` | Trend and residual in one pass | 0.3 day |
| 20 | `keltner_pos` | A second squeeze definition to cross-check Bollinger | 0.2 day |

Two rules for this list. No indicator is registered without a known-answer test on a hand-built series and a synthetic series (trend, sine, random walk) for the reference comparison. And no indicator ships in paper mode unless it is `INCREMENTAL` or a bounded `WINDOW`, because the worker runs 24/7 and a full-series recompute per tick is a slow leak.

`bollinger` already returns position-type fields in `indicators.py`, and `donchian`, `stochastic`, `volume_sma` and `returns` exist, so items 4, 5, 12 and the `stoch` and `returns` families are wrappers rather than new maths.

---

## 21. Out of scope, with reasons

| Block | Reason |
| --- | --- |
| Shorting, leverage, margin, perps as a trade | R1, long-only spot |
| Options and volatility structures | R1 and R3 |
| Funding, basis, open interest, liquidations | R3 |
| Order book, footprint, CVD, market profile | R2 |
| Intrabar and tick patterns | R2 |
| Macro, news, earnings, token unlock calendars | R4 |
| Equity and forex universes, factor portfolios | R5 |
| Arbitrage and latency strategies | R7 |
| Subjective pattern narratives (Wyckoff phases, Elliott waves, Gann) | R6 |
| Machine learning models | no time to validate honestly this sprint |
| User supplied indicator code | build doc 14.11, deferred, security and audit cost |

Each row is a candidate README line. A judge reading "we considered funding carry and refused it because it needs derivatives data and a hedge" trusts the rest of the numbers more, not less.

---

## 22. Provenance

This catalogue was assembled from a supplied research summary of trading strategy literature, which drew on Saxo, Babypips, the CFA Institute, the CFTC, tastytrade, FOREX.com and Binance. The lists are kept close to the source; the scope tags, the reason codes, the implementation notes and the test guidance are this project's own judgement and have not been validated by running them.

Definitions vary between references, especially for candlestick and chart patterns. Where a source disagrees with another, the parameter is what settles it: declare the threshold, pin the version, and let the run decide.

None of these strategies has been tested on this project's data yet. When one is, its result goes in a run record with a manifest, not in this file.
