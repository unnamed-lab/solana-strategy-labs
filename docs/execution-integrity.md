# Historical execution contract: 0.9.0

This supersedes older execution assumptions in planning documents. The engine
has no clock. Direct callers must supply closed, ordered, aligned candles. Public
history uses UTC `[start, end)` and a 15-second settlement grace. Candle timestamps
identify the start of the interval; the replay phase distinguishes opening fills,
intrabar events and closing observations. There is no tick-level timing evidence.

## Information and execution

1. At `t + interval`, evaluate the bar starting at `t`. Use only completed
   coarser buckets and warmed-up operands. Stage the rule outcome for the next
   local open. Opposite simultaneous entries conflict. Allocation ranks by
   declared policy using history through the signal, with deterministic ties.
2. At the next open, process pending exits, operator stops, sizing, allocation
   and entries. Use opening price, known cash/positions, prior marks, prior
   indicators and **only the immediately preceding interval's** USD turnover V.
   A gap, absent denominator or zero V gives no capacity. No interpolation.
3. `prior-bar/v1`: default participation budget `0.05 × V` per pool and bar.
   Entry is reduced to affordable approved size and capacity, rounded down.
   Reference value and actual entry cost are bounded. For a same-bar exit,
   subtract used entry capacity. Estimate impact in bps as `base + k × N/V`,
   where N is the capped entry pricing notional or exit quantity × reference.
   Buy above and sell below the reference by that fraction. Reject impact at
   or above 100%, unsupported quantities and non-finite prices. Turnover is a
   conservative participation rule, not evidence of executable reserves. Actual
   fills may be much worse or impossible, including after a liquid prior bar.
4. Optional `cpmmLiquidity` models a **hypothetical** balanced constant-product
   pool at each reference P, with supplied total USD liquidity L and quote
   reserve `R=L/2`. No per-candle reserve history is in the cache. The caller
   must justify that snapshot at decision time. Never substitute catalogue
   maxima or turnover for reserves. Before base slippage, quote-in average buy
   is `P(1+N/R)`, fixed-base sale `P/(1+N/R)`, cover `P/(1-N/R)` (N < R).
   The cap uses L; prior activity is still required. There is no persistent
   pool state, concentrated-liquidity reconstruction or routing.
5. Stops and targets use OHLC touches with the prior capacity budget. Opening
   gaps take precedence over ambiguous intrabar touches. Default ambiguity
   assumes stop first. Trailing changes take effect on subsequent bars.
   Synthetic maintenance uses simultaneous adverse extremes by assumption,
   normally before stops. A failed active liquidation remains due and is
   retried at subsequent adverse checks. Missing pools have no executable price.
   Interest accrues on held observed bars only, not missing intervals.

## Accounting

One fill pays `executed USD × fee_bps / 10000 + network_fee_usd` once. Impact
is inside price. Spot entry cannot borrow. A sale must fund its own fee. No
partial exit: insufficient budget, invalid quote or unaffordable sale yields
`unfilledLiquidity`, zero filled fraction and no cash or inventory change.
Ordinary orders expire after that attempt. A later signal, stop touch, holding
limit or kill can try again. A pending exit without a next open is `unfilledNoBar`.
`riskHalt` identifies an actual operator-requested forced fill. `signal`,
`maxHold`, `stopLoss`, `trailingStop`, `takeProfit` and `liquidation` remain
completed-trade reasons. A kill request alone does not prove a flat account.

`mark-last-close/v1`: cash plus signed quantity × last close is equity. Last
marks may be stale. Realised closed PnL plus gross unrealised change less open
entry fees and accrued open carry equals net PnL, within rounding. Do not deduct
slippage twice. Trade count, win rate and profit factor use closed trades only.
Return and drawdown use marked equity. Charge closed round trips to the exit
segment, outstanding costs to the final segment. No assumed recovery or sale.

`windowEnd` means the supplied series ended. Earlier portfolio tails are
`coverageEnd`. Gap counts and zero-volume observations are separate. Only an
explicit trusted `TerminalEvidence` with source reference can assert
`confirmedTermination`, `sourceFailure` or an explicit coverage cutoff in the
pure engine. No public feed currently certifies termination. Even a confirmed
termination retains the last observation as a mark with no assumed recovery.
A failed public fetch/validation has no result. Legacy `poolEnded` was a forced
valuation that could simply reflect a window boundary.

## Result compatibility

Use the stored engine version and `validation.execution_model` and
`validation.terminal_policy` in the hashed manifest. Versions through 0.8.1
are candidates for review, not automatically invalid. Inspect legacy negative
exit prices, forced exits and all volume-based opening fills. Reports flag the
older assumptions. Preserve the original run ID, manifest, trace and exports.
Rerun the same canonical rules, costs, risk, pool IDs and dates into a new ID;
compare candle hashes before comparing cash, marked return and closed trades.
The original software is required for exact legacy reproduction. No SQL migration.
Stored replay checks the captured account, position and trade evidence. It does
not fetch current prices. Experimental paper refolds its own bar history and
rejects a change to a published prefix. Restart recovery is not certified.
