# Indicator and market-structure programme

## Starting point (verified in code)

22 indicators are registered with metadata, warm-up and input requirements
in `strategy/registry/core.py:409` (sma, ema, ema_cross, ema_slope, macd,
adx, rsi, stoch, atr, bbands, bollinger_pos, volSma, vwap, volume_spike,
returns, donchian, wma, roc, obv, mfi, cmf, realised_vol), implemented in
`strategy/indicators.py`, mirrored in web with golden fixtures generated
from the Python registry. Registration requires a causality probe
(DECISIONS entry 22). The 154-pattern price-action library
(`price_action/specification.py`) is specification-only or experimental
runtime; it is not registered as executable strategy operands, and the DSL
validator refuses resampled pattern detection (`schema.py:377`,
`native_timeframe_only`). That separation is correct and stays.

Note on `vwap`: registered as **rolling** VWAP over a period
(`core.py:517`), not session-anchored. For 24/7 crypto a rolling definition
is defensible; the UI must say "rolling", and a session variant needs a
calendar model (reason R10) before stocks/forex.

## Registry spec additions (before new indicators)

Extend `IndicatorSpec` (or a sibling registry for event detectors) with:

- `capability`: `executable` | `visual_only` | `specification`
- `kind`: `series` | `event` (swings, BOS, FVG are events with timestamps)
- `known_at`: event bar close plus confirmation lag; stored outputs carry
  `available_at` so replay and paper cannot use early values
- `requires_volume`, `native_timeframe_only`, `repainting: none | by_design`
  (event detectors that confirm late are causal once `available_at` is
  honoured; anything that rewrites history is `by_design` and visual-only)
- `version`: spec version hashed into run manifests alongside engine version
- `hidden_inputs` honesty: oscillator inputs declared per spec (already
  partially via `InputField`)

## Phased catalogue

Formal rules below are the minimum testable definition each item must carry
in its spec before code: inputs, params and defaults, warm-up, confirmation
timing, chart form, builder/backtest integration, oracle tests.

### Phase A: complete the core series set (executable, low risk)

| Item | Rule sketch | Inputs / defaults | Notes |
|---|---|---|---|
| StochRSI | RSI series fed into stochastic %K/%D smoothing | close; RSI 14, stoch 14/3/3 | Warm-up = rsi + stoch periods; causal; volume not required |
| Supertrend | ATR band direction state with basic bands | H/L/C; ATR 10, mult 3 | State changes known at bar close; good ATR-stop companion (catalogue §7.8 #7) |
| Keltner channel | EMA ± ATR multiple | H/L/C; EMA 20, ATR 10×2 | Squeeze state vs Bollinger overlap is a derived comparison, no new detector |
| Session VWAP (crypto UTC day) | cumulative typical-price VWAP resetting 00:00 UTC | H/L/C/V; reset rule explicit | Volume-required: refused on coin datasets by capability, automatically |
| RSI/MACD divergence | pivot-confirmed swing compared with indicator extreme at same pivot | close (+indicator); pivot params from swing spec | Event kind; only after Phase B swing spec; flagged heuristic |

### Phase B: swing structure (event detector, visual first)

- **Swing high/low (fractal)**: bar `i` is a swing high when high is strict
  maximum over `[i−L, i+R]` with L=R=`pivot_span` (default 2, versioned).
  Confirmation (`known_at`) is close of bar `i+R`. With gaps, indices are
  bar ordinals in the validated dataset, never wall-clock assumptions.
  Data: OHLC only. Warm-up: `pivot_span` bars plus right confirmation.
  Repaint risk: none if consumers use `available_at`; chart may draw at
  pivot bar but must style unconfirmed vs confirmed distinctly.
- **Market structure states**: from confirmed swings only: HH/HL (bullish),
  LH/LL (bearish), undecided. BOS = close beyond last confirmed swing in
  trend direction; CHOCH/MSS = close beyond last swing against trend.
  Parameters: `pivot_span`, close-break buffer in ATR (default 0). Divergence
  of opinion on intrabar wick breaks is excluded by the close rule; version
  the definition.
- Tests: hand-built series with known pivots; truncation invariance (outputs
  to bar t identical on full vs truncated data); gap series; equal-high
  tie handling declared (strict inequality default).

### Phase C: zones and inefficiencies (visual, then executable)

- **Fair value gap**: bullish FVG when `high[i] < low[i+2]` with gap size at
  least `min_gap_atr × ATR` (default 0.1, versioned); known at close of
  `i+2`. Inverse FVG symmetric. Mitigation/expiry: zone ends on close
  through midpoint or after `max_age` bars; both declared.
- **Liquidity sweep**: wick beyond prior swing (or prior N-bar extreme)
  with close back inside within `return_bars` (default 1). Equal highs/lows:
  two confirmed swings within `tolerance_atr` (default 0.1) in window.
- **Order block (versioned definition)**: last opposite-direction candle
  before a displacement close beyond the opposing confirmed swing by at
  least `displacement_atr` (default 1.0 × ATR). One definition, versioned;
  other practitioner variants stay out until measured. Label in UI as
  "order-block rule v1", never as observed institutional flow.
- **Premium/discount**: position of close in declared range (last confirmed
  swing range or Donchian window) as 0..1 fraction; OTE = 0.618–0.65
  retracement slice of the same range. Deterministic derived series.
- Graduation rule: an event/zone detector becomes an executable operand
  only after (1) visual parity tests, (2) truncation invariance, (3) paper
  mode probe (`BATCH_ONLY` refused in paper per DECISIONS entry 22), and
  (4) version bump recorded in run manifests.

### Phase D: multi-timeframe and custom

- HTF bias operands already work via completed-bar reads. Add declared
  "structure at HTF" event operands only on native HTF swing specs derived
  by resampling from base (never fetched finer than native dataset).
- Custom user indicators: still out of scope until sandboxed execution and
  the causality probe exist for user code (DECISIONS entry 24). No eval of
  user text in the compiler, ever.

## Smart Money Concepts: honesty boundary

Order blocks, liquidity sweeps, BOS/CHOCH, FVGs and premium/discount zones
are rule-defined readings of price behaviour. They do not show who traded,
why, or whether any institution was involved; the project catalogue already
states this (`docs/strategy-catalogue.md:612`): "The labels describe a way
of reading price. They do not establish institutional involvement and they
do not confer an edge." UI copy must carry the same boundary at the point
of use: pattern names with rule versions, "interpretation" labelling for
visual-only overlays, and no performance promise. A sweep-plus-shift setup
is a four-parameter hypothesis (bias, level, sweep, shift) to be measured
out-of-sample under costs, exactly as the catalogue frames it.

## Performance constraints

- Event detectors run once per dataset build, O(bars × span), stored as
  compact event arrays; compiler consumes arrays like indicator series.
- Paper mode recomputes from full stored series per DECISIONS entry 22
  rules; `WINDOW` bounded recomputation capped at 2,000 bars if incremental
  form is ever added. No detector runs per tick over unbounded history.
- Chart overlays render confirmed events only up to the replay cursor;
  future zones are structurally absent, not hidden by the UI.
