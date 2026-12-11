# Glossary and formula reference

| Term | Strategy Labs meaning |
| --- | --- |
| Acceptance | Required closed observations on one side of a frozen level, not inferred order demand |
| Anchor | Price/time location defining geometry, with a separate availability close |
| ATR | Wilder-smoothed true range; unavailable during warm-up |
| Bias | Conventional interpretation, separate from observed trigger direction |
| Body | `abs(C-O)`; body interval `[min(O,C),max(O,C)]` |
| Boundary | A then-known line/zone edge, evaluated at the event's own timestamp |
| Breakout / breakdown | Configured upside/downside close event beyond a prior boundary |
| Calibration | Agreement of predicted class probabilities with held-out class frequencies |
| Candidate | Partial evidence, not structural confirmation or entry permission |
| Candle close | `open_timestamp+timeframe_seconds`, not retrieval time |
| CHoCH | First buffered close against the previously established pivot trend |
| Classification | Pattern-label assignment, not a trade outcome prediction |
| Compression | Measured contracting width/volatility under a fixed window definition |
| Confirmation | In this library, completed structural/contextual requirements; some literature instead means the later trigger |
| Convergence | Upper-minus-lower width decreases while staying positive |
| Corrective leg | Countertrend leg within a still-intact pre-existing structure |
| Dataset fingerprint | Canonical hash of identity, normalisation and candle content |
| Dealing range | Frozen selected high/low pair with availability and selection method |
| Departure | Minimum ATR-scaled move away before another touch counts independently |
| Displacement | Directional move exceeding a declared volatility threshold |
| Doji | Body/range below the configured cap; R=0 ratios remain undefined |
| Effective time | First close at which a specific boundary/drawing revision is eligible |
| Engulfing | Real-body containment under the selected equality rule, not necessarily wick containment |
| Equilibrium | Arithmetic midpoint of an explicitly identified dealing range |
| Expired | Relevance time limit ended; not proof the geometry never existed |
| Failed breakout | Trigger followed by a specified return/failure sequence within a pinned horizon |
| False positive | Classifier/detector label contradicts the chosen ground-truth definition, not simply a losing trade |
| FVG | Defined three-candle outer-range non-overlap; not proof of no intervening trades |
| Gap | Missing expected interval or explicitly defined price gap; these are different concepts |
| Geometric fit | Measured residual/shape conformity, not calibrated confidence |
| HH / HL / LH / LL | Higher high/low or lower high/low from confirmed like-kind pivots beyond eps |
| Impulse | Measurable directional leg, scaled by volatility available before its start |
| Independent touch | Separated reaction with both required time and departure evidence |
| Invalidation | Failure of required structure before trigger; distinct from later thesis/trade failure |
| Liquidity reference | Candle-derived high/low proxy, not an observed order-book inventory |
| Lower wick | `min(O,C)-L` |
| Mitigation | A declared zone interaction state; does not prove execution of hidden orders |
| MSS | In this library CHoCH plus qualifying displacement and then-confirmed opposing swing sequence |
| Neckline | Line through explicitly selected intervening extrema, fixed at its effective time |
| Normalised slope | Line price-change per candle / reference price, expressed in percent |
| Outcome | Future event or simulated return, never inference-time historical feature |
| Pivot | Strict local extremum under declared left/right observation counts |
| Provisional swing | A possible extremum before its right-side evidence is complete |
| Range | Positive width between supported horizontal price boundaries |
| Regime | A causal, versioned trend/volatility classification, not a label fitted on future history |
| Rejection | Boundary visit followed by a configured close back on the original side |
| Residual | Distance of an anchor from its fitted boundary, with explicit price/ATR unit |
| Retest | Later revisit of a still-valid broken boundary within a declared window |
| Reversal | Completed opposing structure, not every countertrend wick |
| Score | Named model/quality output with scale and calibration metadata |
| Setup | Conditions worth monitoring, without implying a staged order |
| Signal | Strategy conditions passed at a known close; risk and execution can still refuse |
| Slippage | Adverse execution assumption already inside fill prices, not a second cash subtraction |
| Sweep | Reference pierce and configured reclaim, without attributing intent |
| Trigger | Reached breakout/rejection/retest event, distinct from structural confirmation |
| Upper wick | `H-max(O,C)` |
| Validation | Mandatory geometry/data tests; separate from ML validation sample and structural confirmation |
| Volatility buffer | Price distance scaled by then-available volatility, not an absolute token price |
| Warm-up | Required historical context before an operand has a defined value |
| Zone | Bounded interval with construction/source/effective-time identity |

Other aliases are stored per catalogue entry. A different rule set under the same
trading nickname must retain its own definition version, not silently inherit this
library's interpretation.
