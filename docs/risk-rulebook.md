# Risk rulebook

The implementation contract for the risk engine. It takes a multi-asset, leverage-capable
risk specification, keeps what this lab can test honestly, and rejects the rest with a
reason code rather than silently omitting it.

A judge who asks "do you handle margin calls" should get a written answer in this file,
not a shrug. A missing rule that nobody wrote down is indistinguishable from a rule the
author never considered.

Read it as a build order for `backend/src/strategy_lab/risk/`. Nothing here is evidence
about performance. Nothing here is a recommendation for a live account.

Companions: `docs/strategy-catalogue.md` (scope tags and reason codes, reused here),
`docs/solana-strategy-lab-build-doc.md` section 5.4 (the risk table this file replaces),
`docs/phase-1-2-groundwork.md` section 6.4 (engine rules).

Last updated 3 Dec 2026.

## 0. How to use this file

### 0.1 Scope tags

Same vocabulary as the catalogue, same meaning. The tag is about this repo.

| Tag | Meaning |
| --- | --- |
| `core` | Ships in v1, has a test in section 12, and the UI shows its effect. |
| `next` | Cheap after v1, still testable with pool OHLCV and no new data source. |
| `later` | Expressible, but needs portfolio plumbing or a second data field. |
| `out` | Cannot be tested honestly here. The reason code says why. |

### 0.2 Reason codes

Codes R1 to R7 are the catalogue's and keep their meaning. Two are added here for
risk-specific gaps and are recorded in the catalogue's table so there is one vocabulary:

| Code | Reason |
| --- | --- |
| R8 | Needs a venue field the data layer does not carry: mark price, margin tier, minimum order value, borrow availability. |
| R9 | Structurally absent by design. Adding a code path for it would break the simulation-only, spot-only boundary. |

### 0.3 The one rule that governs the rest

**A strategy proposes a trade. The risk engine decides whether its size and exposure are
permitted. The execution model determines what actually happens.**

No strategy, preset or demo shortcut may size a position, approve an entry or create a
fill. The strategy DSL produces `Sizing` intent only; `risk/sizing.py` turns intent into a
quantity or a rejection. This is enforced by a boundary check in `scripts/check_boundaries.py`,
not by convention.

### 0.4 What changed against build doc 5.4

Build doc 5.4 listed six controls. The deltas adopted here are section 2 to section 10:
portfolio heat, a weekly window, the drawdown ladder, a six-state machine, the risk-budget
breach metrics, and the rule that exits are never refused by the participation cap.
Everything else in 5.4 stands.

---

## 1. Pipeline and where each stage lives

| Stage | Rule | Module |
| --- | --- | --- |
| Market data | Prices, volume, coverage flags | `ingest/`, `store.candles` |
| Strategy | Proposed entry, exit, stop, target, holding limit | `strategy/schema.py`, `strategy/compile.py` |
| Risk | Sizing, heat, exposure, drawdown, halts, rejection | `risk/` |
| Allocation | Rank the bar's candidates, stop when a portfolio limit binds | `engine/allocate.py`, `risk/portfolio.py` |
| Execution | Spread, slippage, fees, fills, gaps | `engine/costs.py`, `engine/loop.py` |
| Portfolio | Marked equity, realised and unrealised PnL, breach detection, metrics | `engine/loop.py`, `engine/metrics.py` |

The engine calls risk in this fixed order, and the order is part of the contract:

1. `post_bar()` after the bar closes and equity is marked. Updates halt state, drawdown,
   daily and weekly windows. May flatten or halt.
2. Strategy evaluates on the closed bar.
3. `size_entry()` for each proposed entry. Returns an approved quantity or a rejection with
   a reason code.
4. `permit_entry()` per candidate in the allocator's rank order, once the loop carries more
   than one pool. A refusal names the constraint and, when it is portfolio-wide, ends the
   walk.
5. Execution fills approved orders at the next bar's open.

Nothing else calls risk. A test asserts the call sites.

---

## 2. Account equity (Rule 1)

`core`. No reason code.

```
equity = cash + sum(quantity_i * close_i) - accrued_liabilities
```

In this repo `accrued_liabilities` is always zero, because there is no financing, no
borrow, no funding and no margin. The term stays in the formula so the accounting is
explicit rather than accidentally simplified.

### 2.1 No double counting

State this once, in code and in the results screen:

- Entry fee is deducted from cash at the fill and also reported in `Trade.fees_usd`.
  It is **not** subtracted again when equity is marked.
- Slippage is inside the fill price. It is reported in `Trade.slippage_usd` for
  attribution and is **not** a separate cash movement.
- The network fee is part of `CostModel.fee_usd()` and therefore already in cash.
- There is no FX conversion. Candles are requested with `currency=usd`, so a notional is
  a dollar amount by construction.

### 2.2 Which price

| Purpose | Price |
| --- | --- |
| Marking an open position | The bar's close |
| Deciding a stop was touched | The bar's low against the stop |
| Filling a stop | The next bar's open, or the stop level if the open is better |
| Sizing a new entry | The next bar's open, adjusted by the cost model |

There is no venue mark price for a DEX pool. The close is the mark, and README says so.

### 2.3 Stale equity

Sizing uses equity marked on the same bar that produced the signal. A second proposal on
the same bar sees the first proposal's reservation, so two entries cannot both spend the
same cash. Test: `test_two_entries_on_one_bar_cannot_spend_the_same_cash`.

---

## 3. Risk budget (Rule 2)

`core`.

```
budget = equity * (risk_per_trade_pct / 100) * drawdown_multiplier
```

Shipped profile default is 0.25% (see 5.1). The DSL keeps `riskPct` configurable; the
profile decides what a run starts with, and the results screen always names the value used.

The budget is an estimate under the stated stop and cost assumptions. It is not a cap on
the loss. Section 6.2 and test R03 make that concrete.

---

## 4. Position sizing (Rule 3)

`core`, adapted for tokens. `later` for partial and add-on entries.

### 4.1 Unit risk

```
unit_risk = |entry_fill - stop_fill| + costs_per_unit
```

- `entry_fill` is the next open adjusted by `CostModel.buy_price`.
- `stop_fill` is the stop level adjusted by `CostModel.sell_price`, because a stop is an
  exit under the same model. A stop that gaps fills at the open instead (section 6.2).
- `costs_per_unit` covers the fees and network cost not already inside the fill prices.
  Slippage is inside the fill prices and must not be added again.

### 4.2 The circularity, resolved

`costs_per_unit` depends on notional participation, and notional depends on quantity.
Solve it in two passes and stop:

1. Approximate notional as `budget / stop_distance`, compute costs at that notional.
2. Recompute `unit_risk` and quantity once with those costs.

Costs are small relative to stop distance, so the second pass moves the quantity by a few
percent at most. Record the residual on the decision record. A third pass buys nothing and
makes the result harder to explain. Test: `test_sizing_converges_in_two_passes`.

### 4.3 Order of operations

This order is the contract. Tests assert it, because reordering silently changes sizes.

1. Risk budget (section 3).
2. Unit risk (4.1).
3. `quantity = budget / unit_risk`.
4. Round **down** to the token increment.
5. Cap by available cash.
6. Cap by `max_symbol_notional_pct` and by token group exposure.
7. Re-check portfolio heat with the capped quantity (section 5.3).
8. Reject if below `min_notional_usd`, or if any cap is zero. **Never round up.**

Capacity is deliberately not step 7. `docs/research-framework.md` 4.3 moves the
participation cap into the engine's fill, so the plan stays the plan and the haircut is
execution reality: `CostModel.entry_fill_notional` clamps the approved notional to what
the bar could absorb, the fill records `filled_fraction`, and the run reports
`planVsFill`. Sizing still prices its two passes through the same capacity, because an
order larger than the bar would otherwise be costed at a slippage it can never pay.
Tests: `test_capacity_does_not_shrink_the_plan`,
`test_a_thin_entry_bar_clamps_the_fill_and_records_the_fraction`,
`test_a_size_below_the_minimum_notional_records_its_reason`.

### 4.4 Rounding and minimums

There is no venue minimum order value in pool OHLCV, so the field is ours:

- `quantity_increment`, default `1e-9`, the SPL token base unit. Tokens with fewer
  decimals must lower it, never raise it silently.
- `min_notional_usd`, default 1.0, a modelling choice and labelled as one in README.

A quantity below `min_notional_usd` is rejected, not enlarged. Enlarging a size to meet a
minimum is how a 0.25% risk becomes 0.9%.

---

## 5. Portfolio and account limits (Rules 6, 7, 8)

### 5.1 Profile

The shipped profile. Every threshold is configurable and every result screen names the
values that produced it.

| Field | Baseline | Behaviour |
| --- | --- | --- |
| `risk_per_trade_pct` | 0.25 | Caps planned stop-defined loss per trade |
| `max_open_stop_risk_pct` | 2.00 | Portfolio heat across all open positions |
| `daily_loss_limit_pct` | 1.50 | Blocks new entries until 00:00 UTC |
| `weekly_loss_limit_pct` | 4.00 | Blocks new entries until Monday 00:00 UTC |
| `max_drawdown_pct` | 10.00 | Blocks new entries pending explicit rearm |
| `max_gross_exposure_pct` | 100 | Sum of open notional over equity. No leverage exists |
| `max_symbol_notional_pct` | 20.00 | Per base token across pools |
| `min_notional_usd` | 1.00 | Below this, reject |
| `max_positions` | 5 | Concurrent entries |

### 5.2 Leverage and margin (Rule 8)

`core`, two account models, one engine. `market_mode` selects them and is hashed into the
manifest, so a re-run cannot silently change the account it was measured on.

**Spot** is long only. `max_leverage` must be 1 and `allow_short` must be false, cash never
goes negative and `max_gross_exposure_pct` at 100 is a consequence of that rather than a
separately enforced rule. Test: `test_cash_never_negative_under_adverse_sequence`.

**Margin** is a synthetic account marked against the same real pool candles. It is not a
real venue: there is no funding rate, no order book and no mark price other than the pool's
own close. A long borrows the quote it cannot cover and a short borrows the base it sold,
both at `borrow_rate_bps_per_day`, and the account is liquidated when equity at a position's
adverse extreme falls to `maintenance_margin_pct` of gross. Prices and the fill record are
still CoinGecko's; only the accounting is ours, and the result screen says so.

Rules, in order of what changes a result:

- `max_leverage` is the run's ceiling and `leverage_ceiling` (40) is the hard cap. A profile
  above the hard cap is refused at validation, never clamped.
- `max_by_symbol` is a share of **buying power**: `equity * max_leverage *
  max_symbol_notional_pct / 100`. Spot is unchanged because its leverage is 1. Without the
  factor one pool could never use more than its own equity in a leveraged run, which would
  make the leverage control decorative.
- Cash may go negative. Equity is `cash + sum(sign * quantity * mark)`, so a short is a
  liability rather than an asset. A long's borrowing is fixed at entry and only the part
  the free cash did not cover is attributed to it, so a second entry never borrows the first
  entry's deficit twice.
- Carry is charged per bar on the position's own borrowing: quote for a long, base valued at
  each close for a short. A position closed at a bar's open is not charged for that bar.
- Liquidation is cross-margin at the account level. One pool's gain offsets another's loss,
  which is why it cannot be tested per position.
- `shortEntry` is optional. A sell signal exits a long and covers a short; a short has no
  sell exit. Both signals true on one close is `CONFLICTING_SIGNAL`, a refusal, never a
  silent preference.
- Stops invert for a short: the stop sits above the fill, the target below, and a trailing
  stop only tightens downward.

### 5.3 Portfolio heat (Rule 6)

The gap this rulebook closes. Exposure caps do not bound loss, because a tight stop and a
loose stop produce the same notional at very different risk.

```
heat = sum(open_quantity_i * |entry_fill_i - current_stop_i|) / equity
```

- Uses the **current** stop, so a trailing stop reduces heat as it moves.
- A position with a forced exit pending (a dead pool) contributes zero heat.
- A proposed entry is rejected, not resized, when `heat + new_heat > max_open_stop_risk_pct`.
  Rejection is chosen so the reason is legible; a resize hides which rule bound.

### 5.4 Correlation (Rule 6, adapted)

Correlated group means **base token**, across pools and DEXes. Two SOL/USDC pools are one
SOL position with two fee schedules.

`max_correlated_group_risk_pct` defaults to `null`, and `null` is **rejected at boot** with
a message naming the field. It must not read as unlimited and must not read as zero. Set it
to `2.0` to enable the profile, or leave it out and have the engine fall back to
`max_symbol_notional_pct` and say so on the results screen.

### 5.5 Drawdown (Rule 7)

```
drawdown = (high_water_mark - equity) / high_water_mark
```

Measured on marked equity, so an open position that falls counts immediately. High water
mark is per run, from the first bar.

Three windows, three independent controls:

| Window | Anchor | Reset |
| --- | --- | --- |
| Daily | Equity at 00:00 UTC | Next 00:00 UTC, automatic |
| Weekly | Equity at Monday 00:00 UTC | Next Monday, automatic |
| Peak | Run high water mark | Explicit rearm only |

### 5.6 Drawdown ladder

`core`, new. Applied to the risk budget before sizing.

| Drawdown | Multiplier |
| --- | --- |
| below 5% | 1.00 |
| 5% to below 8% | 0.50 |
| 8% to below 10% | 0.25 |
| 10% or more | 0.00, state `DRAWDOWN_HALTED` |

Half-open intervals: 5.000% is in the second band. The ladder is data, not code, and the
results screen shows the band that was active for each trade.

### 5.7 Halt policy

`core`. The default, and the only one the demo uses:

- Block new entries. Manage existing stops normally.
- Cancel pending entries. v1 has no pending order book, so this is a no-op that is asserted
  as a no-op rather than assumed.
- Do not force liquidate. `flatten_on_halt` exists for stress testing and is off by default.
- `require_explicit_rearm` is on for `DRAWDOWN_HALTED` and `KILLED`, off for daily and
  weekly, which reset on their own clock.

Consequence, stated on screen: a drawdown halt does not stop the equity curve falling,
because open positions stay open. That is honest and it is also the reason the ladder
exists.

---

## 6. Execution rules (Rules 5, 6 and section 6 of the source)

### 6.1 No lookahead

`core`. Already the engine rule. Signal at close, fill at next open, coarser operands read
only completed bars. The lookahead truncation test covers it.

### 6.2 Stops

`core`. Three distinct prices, never conflated:

- **Activation**: the stop level.
- **Fill**: the next bar's open adjusted by the cost model, or the stop level when the open
  is better. A gap through the stop fills at the open and can exceed the budget.
- **Mark**: the bar close, for equity only.

Stop-limit orders do not exist in v1, so "never treat a stop-limit as a guaranteed exit" is
satisfied by not offering the type. Recorded, not assumed.

### 6.3 Ambiguous bars

`core`. A bar whose high reaches the target and whose low reaches the stop cannot be
resolved from OHLC. Policy is `stop_first`, the conservative choice, and the count is
reported as `ambiguous_bars` in the result so a reader can see how often it mattered.

Do not add a config flag that pretends intrabar resolution is available. `R2`.

### 6.4 Costs and participation

`core`, and a live defect in the current `engine/costs.py`:

`CostModel.participation()` raises `OrderRejected` above `max_participation`. Applied to an
exit, a stop on a thin bar cannot fill and the position stays open to the end of the
series, which corrupts both the stop logic and the dead-pool logic.

**Rule: entries may be refused by the participation cap. Exits never are.** An exit fills
at the model's slippage for the intended size, and if that size is above the cap the
excess is recorded as `participation_exceeded_usd` on the trade so the assumption is
visible. Test: `test_exit_is_not_refused_by_participation_cap`.

### 6.5 Event order within a bar

`core`. Fixed and documented, because a different order produces different results:

1. Entry fill at the open, for an entry signalled on the previous close.
2. Liquidation check, before any stop, when `liquidation_before_stop` is true: equity at
   each active position's adverse extreme against maintenance on gross at that extreme.
   Liquidation closes every position that has a bar to trade at this timestamp; a pool with
   no bar here is liquidated on its own next bar.
3. Stop check (gap rule first, then intrabar).
4. Target check, only if no stop filled.
5. Trailing stop update from the completed bar.
6. Borrow accrual for the bar, on positions still open.
7. Time exit (`maxHoldBars`).
8. New entry evaluation.
9. Mark to market.

Steps 2 to 6 only differ from spot in margin; in spot the liquidation pass does nothing
because cash cannot be borrowed and no carry exists. The single-pool and portfolio tests pin
that a margin run at 1x long-only produces byte-identical decisions, fills and equity.

---

## 7. Trade management

| Rule | v1 behaviour |
| --- | --- |
| Initial risk recorded | `entry_fill`, `stop`, `quantity`, `risk_usd`, and the strategy hash that produced it |
| Stop modification | Only trailing, only from a completed bar, only in the reducing-risk direction |
| Trailing sequence | Stop moves to `peak_high - atr * mult` at bar close, effective from the next bar. Peak high updates from completed highs only |
| Adding to a position | `later`. When added, it must re-run the full pre-trade path, not just the incremental size |
| Partial exits | `later`. When added, realised PnL and remaining heat must both update |
| Opposite signal | Exit at the next open, then the entry rule is evaluated on the following bar. No same-bar reversal |
| Duplicate entries | One entry per pool per bar. Keyed on `(pool_id, bar_ts, side)` |
| Rejected order | Portfolio unchanged. No phantom cost |
| Restart recovery | Paper: session state reloaded before any tick, catch-up in bar order |

A trailing stop moving to break-even does not make a trade free. Fees, slippage and the
spread are already paid, and `Trade.pnl_usd` shows it.

---

## 8. Halt and recovery states

`core`. Build doc 5.4 had three states. Six are needed, and widening now avoids a rename
in the paper loop and the dashboard banner.

| State | Set by | Cleared by |
| --- | --- | --- |
| `ACTIVE` | start, daily reset, rearm | n/a |
| `DAY_HALTED` | daily loss limit | 00:00 UTC |
| `WEEK_HALTED` | weekly loss limit | Monday 00:00 UTC |
| `DRAWDOWN_HALTED` | peak drawdown, ladder at zero | explicit rearm |
| `STALE_FEED` | no new bar for two base timeframes, or a coverage gap at the decision bar | a fresh bar |
| `KILLED` | emergency stop, or max simulated loss | explicit rearm, terminal for the session |

Rules:

- A state change is written to `risk_events` with the rule, the observed value, the limit
  and the action. The log is the evidence, so it is a table the UI reads, not a log line.
- No state clears because a new bar arrived, except `STALE_FEED`.
- `KILLED` and `DRAWDOWN_HALTED` need an explicit rearm, which is a stored event with an
  actor and a timestamp.

---

## 9. Metrics (section 9 of the source, adapted)

Added to `engine/metrics.Metrics` and shown next to return and drawdown:

| Metric | Definition |
| --- | --- |
| `risk_budget_breach_rate` | Stopped trades whose realised loss exceeded their pre-trade budget, over all stopped trades |
| `worst_budget_excess_usd` | Largest such excess, absolute |
| `stop_slippage_bps` | Mean and worst `(stop_fill - stop) / stop`, in bps |
| `gap_loss_usd` | Loss attributable to a fill worse than the stop level |
| `cost_contribution` | `(fees + slippage) / gross profit before costs` |
| `turnover` | Sum of traded notional over mean equity |
| `expected_shortfall_usd` | Mean PnL of the worst 5% of trades |
| `longest_losing_streak` | Longest run of consecutive losing trades |
| `ambiguous_bars` | Bars that touched both the stop and the target |
| `forced_exit_count` | Positions closed by pool end |

`risk_budget_breach_rate` is the one that answers the track's second question directly. A
number above zero is not a bug in the risk engine: it is the measured gap between the plan
and the fill, and it is the only honest way to show that a stop is not a guarantee.

Dropped: margin utilisation, liquidation frequency, Sharpe and Sortino as headline figures.
The first two have no code path (`R9`). The last two invite a risk-free-rate argument the
demo does not need, and total return, drawdown, expectancy and profit factor already answer
the question.

---

## 10. Stress and data-fault tests

`core` where the input exists in our data, `out` otherwise.

| Test | Tag |
| --- | --- |
| Overnight or inter-bar gap through the stop | core |
| Spread and slippage spike (2x cost repeat) | core |
| Zero-volume bar and a long coverage gap | core |
| A pool that stops trading mid-position | core |
| Several correlated pools losing together | core |
| Duplicate bars, out-of-order timestamps, missing bars | core |
| Quantity not on the token increment | core |
| Stop and target in one bar | core |
| Stale coverage at the decision bar | core |
| Equity halt and price move in the same bar | core |
| FX conversion shocks, equity halts, borrow recalls, funding spikes, exchange outages, depeg | `out` (R3, R5, R8, R9) |

The upshot for the paper loop: a stale feed must be a first-class state, not a warning
banner that the engine ignores.

---

## 11. Configuration

Risk config is a run-level object, not part of the strategy document. That is deliberate:
the manifest hashes them separately, so "the strategy changed" and "the rules changed" are
distinguishable when a result moves.

```json
{
  "risk": {
    "profile": "conservative-v1",
    "risk_per_trade_pct": 0.25,
    "max_open_stop_risk_pct": 2.0,
    "daily_loss_limit_pct": 1.5,
    "weekly_loss_limit_pct": 4.0,
    "max_drawdown_pct": 10.0,
    "max_gross_exposure_pct": 100.0,
    "max_symbol_notional_pct": 20.0,
    "max_correlated_group_risk_pct": null,
    "max_positions": 5,
    "min_notional_usd": 1.0,
    "quantity_increment": 1e-9,
    "market_mode": "SPOT",
    "max_leverage": 1.0,
    "leverage_ceiling": 40.0,
    "allow_short": false,
    "maintenance_margin_pct": 5.0,
    "liquidation_fee_bps": 50.0,
    "borrow_rate_bps_per_day": 10.0,
    "liquidation_before_stop": true,
    "drawdown_ladder": [
      { "min_pct": 0.0, "max_pct": 5.0, "multiplier": 1.0 },
      { "min_pct": 5.0, "max_pct": 8.0, "multiplier": 0.5 },
      { "min_pct": 8.0, "max_pct": 10.0, "multiplier": 0.25 },
      { "min_pct": 10.0, "max_pct": null, "multiplier": 0.0 }
    ],
    "require_defined_risk": true,
    "ambiguous_bar_policy": "stopFirst",
    "halt": {
      "block_new_entries": true,
      "cancel_pending_entries": true,
      "flatten_on_halt": false,
      "require_explicit_rearm": true
    }
  }
}
```

Validation at boot, rejecting rather than coercing:

- `max_correlated_group_risk_pct: null` is accepted only when `max_symbol_notional_pct` is
  set, and the results screen then names which limit applied.
- The ladder must be contiguous, start at 0, end at `null`, and never increase.
- `max_open_stop_risk_pct` below `risk_per_trade_pct` is rejected: nothing could ever pass.
- `max_gross_exposure_pct` above 100 is rejected. There is no leverage path.
- `require_defined_risk: true` rejects a strategy whose entry has no stop, no target and no
  `maxHoldBars`. A missing stop is not zero risk.

---

## 12. Acceptance tests

Nine of the fifteen source tests apply as written, three adapt and three are replaced by a
structural test. These are invariants, not features of one strategy.

| ID | Test | Note |
| --- | --- | --- |
| R01 | `test_risk_budget_is_a_quarter_percent_of_equity` | 10,000 equity gives 25 |
| R02 | adapted: `test_size_rounds_down_to_token_increment` | plus `test_size_below_min_notional_is_rejected` |
| R03 | `test_stop_gap_fills_at_open_and_exceeds_budget` | loss may exceed budget, and is counted |
| R04 | `test_order_that_breaks_portfolio_heat_is_rejected` | |
| R05 | `test_daily_loss_halt_blocks_entries_until_utc_midnight` | |
| R06 | `test_drawdown_ladder_scales_risk_and_halts_at_max` | boundary at exactly 5.0 and 8.0 |
| R07 | `test_costs_are_applied_exactly_once_per_fill` | |
| R08 | `test_bar_touching_stop_and_target_resolves_to_stop_and_is_counted` | |
| R09 | replaced: `test_usd_notional_is_consistent_across_pools` | no FX conversion exists |
| R10 | adapted: `test_short_entry_is_refused_in_spot` and `test_a_short_covers_at_the_cover_price` | shorts exist in margin only |
| R11 | replaced: `test_no_funding_code_path_exists` | a modelled borrow rate, never a funding rate |
| R12 | adapted: `test_cash_never_negative_under_adverse_sequence` plus `test_maintenance_breach_liquidates_at_the_adverse_extreme` | spot keeps the cash bound; margin liquidates |
| R13 | adapted: `test_dead_pool_force_exit_is_deterministic` | replaces corporate actions; pool end is our delisting |
| R14 | `test_stale_or_missing_bar_blocks_entry` | |
| R15 | `test_identical_inputs_reproduce_identical_events` | |

Additional invariants this file adds:

- `test_exit_is_not_refused_by_participation_cap`
- `test_risk_config_hash_is_separate_from_strategy_hash`
- `test_every_approved_and_rejected_order_writes_a_risk_decision`
- `test_null_correlated_limit_is_rejected_at_boot`
- `test_ladder_boundary_at_five_percent_is_half_risk`

---

## 13. Written limits (for README, verbatim)

- Mark price is the bar close. A DEX pool has no venue mark price.
- No leverage, no margin, no liquidation, no shorts. Cash never goes negative.
- The risk budget is an estimate under stated stop and cost assumptions. A gap through a
  stop can lose more, and the results report how often it did.
- Bars are aggregated at 15 minutes by default, so the order of a stop and a target inside
  one bar is unknown. The engine assumes the stop and counts the cases.
- Pool OHLCV is aggregated pool activity, not an order book. The participation cap is a
  model of capacity, not a fill simulation.
- USD candles assume the quote token holds its peg. A stablecoin depeg is not modelled.

---

## 14. Build order

Strict order, because a later step cannot be tested without the earlier one:

1. Equity accounting and sizing, against a fixed synthetic series.
2. Stops, gaps and costs, with R03 and R07 green.
3. Portfolio heat, drawdown windows and the six states, R04, R05, R06.
4. Halt behaviour in the paper loop, replay parity.
5. Stress, metrics and the results panel.

Do not tune a limit to improve a historical result. Set the profile, then measure what it
did, then test a different profile on separate data.
