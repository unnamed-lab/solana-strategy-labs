# Trading research and simulation framework

The implementation contract for everything **around** the risk engine: how data is
trusted, how an edge is claimed, how fills happen, how capital is shared between
competing signals, how results are validated and how a run is reproduced.

It takes a multi-asset research framework (data integrity, research validity, execution
microstructure, portfolio construction, regimes and stress, reproducibility), keeps what
this lab can test honestly, and rejects the rest with a reason code rather than silently
omitting it.

Read it as a build order for `backend/src/strategy_lab/{ingest,strategy,engine,research}/`.
Nothing here is evidence about performance. Nothing here is a recommendation for a live
account. Every number this file produces is simulation only.

Companions: `docs/risk-rulebook.md` (the risk contract this file sits around),
`docs/strategy-catalogue.md` (scope tags and reason codes, reused here),
`docs/solana-strategy-lab-build-doc.md` (architecture),
`docs/phase-1-2-groundwork.md` section 6.4 (engine rules).

Last updated 3 Dec 2026.

---

## 0. How to use this file

### 0.1 Scope tags

Same vocabulary as the catalogue and the risk rulebook, same meaning. The tag is about
this repo, not about the merit of the idea.

| Tag | Meaning |
| --- | --- |
| `core` | Ships in v1, has a test in section 12, and the UI shows its effect. |
| `next` | Cheap after v1, still testable with pool OHLCV and no new data source. |
| `later` | Expressible, but needs plumbing that does not exist yet. |
| `out` | Cannot be tested honestly here. The reason code says why. |

### 0.2 Reason codes

Codes R1 to R9 are the catalogue's and the risk rulebook's, and keep their meaning. One
is added here and is also recorded in the catalogue's table, so there is one vocabulary:

| Code | Reason |
| --- | --- |
| R10 | Needs an exchange calendar, session, holiday, auction, settlement cycle or rollover model. Every venue here is 24/7, every timestamp is epoch UTC, and there is no settlement. |

Codes this file leans on most: R2 (no intrabar or order-book data), R3 (no derivatives),
R4 (no fundamentals or news), R5 (wrong asset class), R8 (a venue field we do not carry),
R9 (structurally absent by design), R10 (no calendar).

### 0.3 The one rule that governs the rest

**The engine must be able to answer, for every trade, what the strategy knew, why it
entered, how much it risked, what actually filled, what it paid, and how equity moved.**

If any of those six answers is missing from a run record, the run is not a result. It is
a number. This file exists to make the six answers structural rather than aspirational.

The ordering rule that follows from it: data integrity before strategy work, execution
before metrics, allocation before multi-pool results, validation before any claim of edge.

### 0.4 What changed against the supplied framework

The supplied framework describes ten modules for a multi-asset, leverage-capable research
platform covering forex, equities and crypto. Deltas adopted here:

- **Adopted as first-class**: point-in-time universe gating, the fill ledger, partial
  fills as a haircut, the portfolio allocator, rolling walk-forward, parameter
  sensitivity, the evaluation count, bootstrap uncertainty, regime segmentation,
  per-pool attribution, the manifest and `reproduce`.
- **Narrowed**: the eight-state order lifecycle becomes a three-state fill ledger,
  because this product has no resting orders and no cancels. A state machine with states
  that can never be reached is worse than a short one that is complete.
- **Replaced**: point-in-time fundamentals, corporate actions, calendars, margin,
  settlement and futures rolls are replaced by their single honest analogue here, the
  pool lifecycle (listed, migrated, drained, dead).
- **Refused**: hypothetical shock injection into price series, factor attribution,
  multi-venue depth. Reasons in section 15.

Everything else in the supplied framework stands as design intent for a later, wider
product. It is not this sprint.

---

## 1. The ten modules and where they live

| # | Module | Tag | Lives in | State |
| --- | --- | --- | --- | --- |
| 01 | Data ingestion and quality | `core` | `ingest/`, `store.py` | Built, M1 |
| 02 | Instrument registry and lifecycle | `core` | `ingest/pools.py` (new), `store.pools` | Partial, no lifecycle events |
| 03 | Strategy engine | `core` | `strategy/` | Built, M2 |
| 04 | Portfolio allocation | `core` | `engine/allocate.py`, `risk/portfolio.py` | Built, not yet in the loop |
| 05 | Risk engine | `core` | `risk/` | Built, M3 |
| 06 | Execution simulator | `core` | `engine/costs.py`, `engine/loop.py` | Built, entry clamp |
| 07 | Accounting and portfolio state | `core` | `engine/loop.py`, `engine/metrics.py` | Built, single pool |
| 08 | Research validation | `core` | `research/` (new) | Missing |
| 09 | Analytics and attribution | `next` | `research/attribution.py`, `engine/metrics.py` | Missing |
| 10 | Experiment registry and audit | `core` | `store.runs`, `engine/manifest.py` | Built, no experiments table |

The four `core` gaps named when this file was written were the portfolio allocator, the
fill ledger, the manifest with `reproduce`, and the research validation layer. The first
three have landed. The validation layer is what remains, and wiring the allocator into the
multi-pool loop is the step before it.

---

## 2. Data integrity and point-in-time

### 2.1 What the data layer already guarantees

Restated here because the rest of this file depends on it, and because a judge should be
able to check the claims in one place.

| Guarantee | Where | Note |
| --- | --- | --- |
| Closed candles are immutable | DECISIONS 11 | `ON CONFLICT DO NOTHING`, so a reseed cannot rewrite history |
| Only settled bars are stored | DECISIONS 141 | The bar still forming is never requested and never cached, so a reseed cannot freeze a partial bar |
| A gap is a gap | DECISIONS 13 | Counted and flagged, never forward filled, `include_empty_intervals` stays off |
| Coverage is tracked from `fetch_log`, not rows | DECISIONS 12 | A quiet pool is covered and empty, not missing |
| Coverage stops at the last settled bar | DECISIONS 142 | So a bar dropped while forming is still asked for once it closes, and a repeat run costs nothing inside the same bar |
| A creation window is an age band | DECISIONS 140 | Sent server-side, which is the only way to reach a three-month-old window at 43,000 pools a day |
| Every attempt is ledgered | DECISIONS 15 | Including each retry |
| Raw responses are kept | DECISIONS 14 | Gzipped, content addressed, replayable offline |
| Candles are USD quote | DECISIONS 18, costs.py | So a notional is a dollar amount by construction |
| Validation flags rather than repairs | `ingest/validate.py` | Sorted unique timestamps, OHLC consistency, range and reversal spikes, zero volume |

The important property is the last one. A data layer that repairs silently makes a bad
backtest look clean. This one hands the run a flag and lets the results screen say so.

### 2.2 The point-in-time gate

`core`. This is the part the supplied framework is right to call critical, and the part
this product's version of it is genuinely different from an equity product.

An equity lab worries about earnings revisions. This lab worries about **pool existence**.
A strategy tested over 2021 to 2024 must not be able to trade a pool that was created in
2024. Today that is prevented only by the candle series happening to start late, which is
accidental, not structural.

The contract:

1. `store.pools` carries `first_seen_ts` and `last_trade_ts` per pool, both nullable until
   known. `first_seen_ts` is the pool creation time from discovery, not the first candle
   we happen to hold.
2. The universe document freezes, per pool: address, network, dex, base and quote token,
   fee tier, `first_seen_ts`, `last_trade_ts`, and the criteria that produced membership.
   `universe_hash` covers all of it.
3. The engine refuses to evaluate a pool on any bar earlier than `first_seen_ts`. The
   refusal is counted as `pre_listing_bars_skipped` and shown in the run summary. It is
   not silently clipped.
4. A pool with `last_trade_ts` before the run end is dead. It stays in the universe, and
   the dead-pool exit path in rulebook 6.4 handles any position still open.
5. Discovery uses `include_inactive_source=true` so dead pools are found rather than
   inferred from a quiet tail (DECISIONS 34).

Test: `test_pool_is_not_tradeable_before_its_creation_timestamp`, and its pair,
`test_universe_without_creation_times_is_rejected_at_boot`. A universe that cannot gate is
not a universe; refusing it at boot is better than trading it.

### 2.3 The two price series question

The supplied framework says to separate the accounting series from the executable series.
For equities that is adjusted versus unadjusted. Here the split is different and worth
stating plainly, because it is the honest limit of the whole product:

- **There is one series.** Pool OHLCV is a record of trades that happened in that pool. It
  is therefore already an executable-price series, not a synthetic or adjusted one.
- **There is no depth.** Volume is the only liquidity evidence available. The
  participation model in `engine/costs.py` is a proxy for impact, not a measurement of it.
  README says so.
- **USD versus token quote is a real choice**, not a formatting detail. v1 is USD only
  (DECISIONS: USD candles). A token-quote run is `later` and needs the token side param,
  not a rescale of the USD series.
- **There is no adjusted series** and no need for one: no splits, no dividends, no
  restatements. A token migration is a lifecycle event, handled in section 3, not a price
  adjustment.

### 2.4 Refused here

| Concept | Reason |
| --- | --- |
| Point-in-time fundamentals, earnings revisions, analyst estimates | R4 |
| Macro release timestamps, economic calendars | R4 |
| Index membership history, historical equity constituents | R5 |
| Adjusted versus unadjusted equity prices | R5 |
| Exchange sessions, holidays, DST, reopening auctions | R10 |

Each row is a candidate README line, and the honest phrasing is "we do not carry this
data, so we do not claim to test it".

---

## 3. Instrument registry and lifecycle

### 3.1 The pool is the instrument

`core`. An instrument record here is a pool, and it needs more than an address:

```json
{
  "pool_id": "solana:9n4nbM75f5Ui33ZbPYXn59EwSgE8CGsHtAeTH5YFeJ9E",
  "network": "solana",
  "dex": "raydium",
  "base_token": "SOL",
  "quote_token": "USDC",
  "fee_tier_bps": 25,
  "first_seen_ts": 1690000000,
  "last_trade_ts": null,
  "spec_version": 1,
  "spec_effective_from": 1690000000
}
```

`spec_version` and `spec_effective_from` exist because a pool's fee tier and its DEX
metadata can change. Today's specification is not evidence about 2021. That is the
single-instance version of the framework's "version contract specifications
historically", and it costs two columns rather than a versioning subsystem.

### 3.2 Lifecycle events

`core`. Four events, each a row, each with a timestamp and a source:

| Event | Meaning | Effect on a run |
| --- | --- | --- |
| `listed` | Pool creation observed | Becomes tradeable from this bar |
| `migrated` | DEX or pool address changed for the same token pair | Treated as a new instrument; the old one ends |
| `drained` | Liquidity below the floor, still trading | Excluded from new entries, existing position still managed |
| `dead` | No trades since `last_trade_ts` | Forced exit, reason `poolEnded` |

`drained` matters more than it looks. A pool with almost no liquidity still prints
candles, and a strategy that keeps buying into it is exactly the failure mode this
project claims to expose. The liquidity floor is `risk.min_pool_liquidity_usd`.

### 3.3 Calendars

`out`, R10. Every venue here trades continuously. All anchors are UTC: the day window
resets at 00:00 UTC, the week at Monday 00:00 UTC (DECISIONS 40). There is no DST because
there is no local session. No code path for sessions, holidays or auctions exists, and
none should be added without a venue that has them.

---

## 4. Execution and fills

### 4.1 The lifecycle this product actually has

`core`. The supplied framework proposes eight states plus cancel races. Four of those
states cannot occur here: there are no resting orders, no amend path, no cancel path and
no partial-fill remainder to cancel. Signals are evaluated at a closed bar's close and
filled at the next bar's open. That is the whole of the model, and it is the reason the
lab is honest: there is nothing in flight to race.

The contract is a three-state fill ledger:

| State | Written when | Carries |
| --- | --- | --- |
| `proposed` | Strategy emits an entry or exit intent | `ts`, `index`, `kind`, `pool_id`, `desired_notional_usd`, strategy hash |
| `approved` or `rejected` | Risk answers `pre_trade()`, or the allocator answers | `approved_notional_usd`, `reason_code`, risk decision reference |
| `filled` or `unfilled` | The next bar's open is available | `fill_price`, `fill_notional_usd`, `filled_fraction`, fees, slippage |

Terminal reasons, one per record: `filled`, `rejectedRisk`, `rejectedCapital`,
`rejectedNotional`, `rejectedNoVolume`, `unfilledNoBar`, `skippedHalted`.

An exit never passes through `pre_trade()`. It is proposed, approved by construction
(DECISIONS 42), and filled. The ledger records that too, so "exits are never refused" is
visible in the data rather than only in the rulebook.

Test: `test_every_fill_has_exactly_one_proposal_and_one_decision`. A fill without a
proposal means something bypassed the ledger, and the boundary check should have caught it
first.

### 4.2 Why not the full state machine

Because a state that can never be reached is a claim that the system handles something it
does not. `partiallyFilled`, `cancelled` and `expired` would all sit in the enum, unused,
and a reader would reasonably infer that cancel and fill races are handled. They are not,
because cancels do not exist. R9.

The version of partial fill that *does* exist here is different and real, and it is next.

### 4.3 Partial fills as a haircut

`core`. This is the most consequential change in this file, and it is a correction to
existing behaviour.

Until this slice, `CostModel.entry_slippage_bps` raised `OrderRejected` when an order
exceeded `max_participation` of bar volume. That was binary: fill the whole size or none of
it. On a thin bar the truthful model is that part of the order would have filled and the
rest would not, so a hard reject understates achievable size on quiet bars and a hard fill
overstates it. Both are wrong in the same direction as the strategy's best trades. The
ceiling stays in `entry_slippage_bps` as a guard for a caller that skipped the clamp.

The contract:

- **Entries clamp.** `CostModel.entry_fill_notional(desired_usd, bar_volume_usd)` returns
  `min(desired, max_participation * capacity)`, where capacity is bar volume, or pool
  liquidity under `cpmmLiquidity`. The fill records `filled_fraction = filled / desired`.
  Capacity is measured against the same depth the slippage model prices against, or an
  order could pass the cap and then be priced as though it were many times larger
  (DECISIONS 96).
- **A clamped entry below `risk.min_notional_usd` is rejected**, reason
  `rejectedNotional`. Below the floor the trade is not worth its network fee, and a
  dust position is a rounding artefact, not a decision.
- **An entry on a bar with zero volume is rejected**, reason `rejectedNoVolume`. There is
  nothing to measure against, and the existing code already refuses this.
- **Exits never clamp.** DECISIONS 42 stands, unchanged. An exit fills at the model's
  slippage, records `participation_exceeded_usd`, and does not shrink. A stop that fills
  only 40% is a lie about the risk.
- **The clamp applies after risk, not before.** Risk sizes against intended notional, so
  the approved risk is the plan; the haircut is execution reality. `Trade` carries both
  and the results screen shows `planVsFill` for the run.

Test: `test_entry_is_clamped_to_participation_cap_and_records_fraction`, and
`test_clamped_entry_below_min_notional_is_rejected`.

### 4.4 Event order within a bar

`core`. This extends rulebook 6.5 with the allocator and the ledger, and the order is part
of the contract:

1. `risk.post_bar()` on the closed bar. Halts, drawdown, daily and weekly windows.
2. Equity marked on the closed bar.
3. Strategy evaluates on the closed bar. Emits exit intents, then entry intents.
4. Exit intents are recorded and filled at the next open. They are not ranked.
5. Entry intents are ranked and allocated (section 5). Rejections are recorded.
6. `risk.pre_trade()` for each surviving entry. Approved quantities are recorded.
7. Entry fills are clamped (4.3), priced through the cost model, and recorded.
8. `risk.post_bar()` for the new state, so heat and exposure reflect the fills.

Steps 3 to 7 all happen on one bar's close and fill on one bar's open. Nothing reads the
next bar's OHLC to decide anything.

### 4.5 Refused here

| Concept | Reason |
| --- | --- |
| Resting limit and stop orders, order amend, cancel, cancel-replace | R9, no venue order path exists |
| Cancel versus fill races, duplicate submission, unconfirmed cancels | R9, follows from the above |
| Queue position, order-book depth, real market impact | R2, no book data |
| Rejected orders at the venue, halts, reopening auctions | R10 |
| Multi-venue routing and best execution | R7 |

---

## 5. Portfolio allocation

### 5.1 Why this is a correctness bug, not a feature

`core`. Today `run_backtest` folds one pool: `BacktestResult` carries a single `pool_id`.
The allocator that orders a multi-pool bar has landed (`engine/allocate.py`, with the
limits in `risk/portfolio.py` and the F07 to F09 tests), but the loop that calls it is the
next step. The moment two pools can signal on the same bar, the answer to "which one gets
the cash" is whatever order the loop happens to iterate, which is a Python dict or list
order, which is stable but arbitrary. A result that depends on iteration order is not
reproducible in any meaningful sense, and it is exactly the kind of thing a judge can find
by reading the loop.

So the allocator is not an optimisation. It is the thing that makes a multi-pool result
mean something.

### 5.2 The allocation contract

1. Collect the entry intents the strategy produced on this bar.
2. Rank them by `(policy_rank_key, pool_id)`. The `pool_id` tiebreak is not decoration: it
   guarantees a total order, so identical signals never depend on insertion order.
3. Walk the ranked list. For each candidate, ask risk whether its planned size and
   exposure are permitted. Take it if permitted, skip it if not, recording the reason.
4. Stop when a portfolio-wide constraint is reached: `max_positions`, portfolio heat,
   gross exposure, or cash. Every remaining candidate is recorded as rejected against that
   constraint, with "not asked" as the detail, because asking would re-ask a question the
   portfolio has already answered. A candidate-specific refusal, per-token notional or the
   correlated group, skips that candidate and the walk continues.
5. Never re-rank after a rejection. The order is fixed before any decision, so the run
   cannot depend on how the walk went.

Rejected candidates are kept in the ledger, not dropped. "Five signals, three taken, two
rejected because gross exposure bound at 97%" is a sentence the results screen must be
able to print.

### 5.3 Policies

`core`. Declared per run, hashed into the manifest with the risk config.

| Policy | Rank key | Why it exists |
| --- | --- | --- |
| `liquidityFirst` | Trailing median quote volume, descending | Default. Prefers the pool where the order is actually fillable, which is the binding reality on long-tail pools |
| `equalWeight` | Declared order in the strategy document | Makes the sweep comparable across pools, at the cost of ignoring fillability |
| `riskFirst` | Planned loss at stop, ascending | Prefers the smallest planned loss, useful when heat is the binding constraint |

`signalStrength` is deliberately absent: the DSL produces a boolean, not a score. Ranking
by a score that does not exist would be inventing information. A score becomes possible
when the DSL gains one, and that is `later`.

Default is `liquidityFirst`, with a 500-bar trailing median that keeps zero-volume bars
(DECISIONS 103).

### 5.4 Constraints the allocator must respect

It delegates all of these to `risk/`; it does not re-implement any of them:

- `max_positions` (default 5)
- `max_open_stop_risk_pct` (portfolio heat, 2%)
- `max_gross_exposure_pct` (100%)
- `max_symbol_notional_pct` (20% per base token)
- `max_correlated_group_risk_pct` (correlated group is base token, DECISIONS 45)
- available cash, with `min_notional_usd` as the floor

Each answer is a yes or a no. A limit that would leave a partial position refuses the
candidate instead of quietly resizing it: rulebook 5.3 chose rejection for heat so the
reason stays legible, and one rule is easier to defend than four.

The allocator's only job is order and termination. If it ever computes a limit itself, the
boundary check has a hole.

### 5.5 Net versus gross

Identical in spot, where long-only and no leverage mean gross equals net equals the sum of
position notionals. Margin breaks that identity on purpose: gross is the sum of absolute
notionals and net is the signed sum, so a long and a short of the same size are one position
of gross and no net. The result screen shows gross because that is what maintenance and the
leverage cap are measured on, and shows the signed figure beside it so a hedged book cannot
read as an unhedged one.

### 5.6 Rebalancing

`later`. There is no target-weight concept in the DSL, so a scheduled rebalance would have
nothing to rebalance towards. The product is signal-driven: positions are opened by a rule
and closed by a rule. Adding periodic rebalancing needs a portfolio target schema first,
and that is a different product.

What does exist, and is `core`: allocation *changes* when conditions change, because heat,
exposure and halts are re-evaluated every bar. A strategy that would have been allocated
yesterday is not allocated today if the drawdown ladder has scaled risk down.

### 5.7 The determinism test

`test_allocation_is_independent_of_signal_order`: shuffle the entry intents with a seeded
RNG, run, and assert identical fills and an identical `result_hash`. This is the test that
would have caught the bug in 5.1.

---

## 6. Research validation

This is the section the track judges on. "Are the numbers right" is not a claim about
arithmetic, it is a claim about whether the number would survive on data the strategy was
not chosen on.

### 6.1 The three splits, and the holdout rule

`core`. Default time-based split: train 60%, validation 20%, out-of-sample 20%. The
manifest counts and the UI shows `oos_evaluations`, the number of times out-of-sample data
has been evaluated for this strategy (phase-1-2 line 257). That counter is the honest
answer to "did you peek", and it is the reason the counter exists at all.

The holdout rule, stated plainly because it is the rule most often broken quietly:

- Validation is for choosing between candidates. Out-of-sample is for reporting.
- Any change to a strategy *after* looking at its out-of-sample result increments the
  counter and marks the result as `inspected`. The UI shows the count next to the number,
  not in a footnote.
- A result with `oos_evaluations` above 1 is labelled `repeatedly inspected` and is not
  presented as evidence of edge. It is presented as evidence that the strategy was
  iterated.

Implementation notes, landed 5 Dec:

- The split is a partition of one continuous run, not three restarted runs. A position
  opened in training is still open in validation; restarting a segment would start it
  flat and flatter the holdout.
- A trade is attributed to the segment its exit falls in, with its fees, slippage and
  financing, because the PnL landed in one bar.
- The per-run payload reports `holdout_evaluations`: the entry decisions evaluated inside
  the holdout. It is deliberately not called `oos_evaluations`, which is reserved for the
  cross-run peek counter above and needs run history.
- A segment under `LOW_CONFIDENCE_TRADES` is labelled low confidence, never dropped.

### 6.2 Rolling walk-forward

`core`. The build doc says "out-of-sample split (walk-forward)" and that conflates two
different claims. A single 60/20/20 split is a holdout. Walk-forward is a sequence of
holdouts, and it answers a different question: is the edge stable across time, or is it one
lucky window?

Fold structure, declared per run:

```json
{
  "validation": {
    "mode": "walkForward",
    "train_bars": 2000,
    "test_bars": 500,
    "step_bars": 500,
    "anchored": false,
    "refit": "none"
  }
}
```

- `anchored: false` rolls the train window forward; `true` grows it from the start. Rolling
  is the default because a growing window lets an old regime dominate the fit.
- `refit: "none"` re-runs the same fixed rules on each test window. `refit: "sweep"` picks
  the best variant on each train window from the declared sweep and applies it to the test
  window. `refit: "sweep"` is the real thing and it is only available once 6.3 exists.
- Folds where the train window has fewer than `warmup + 100` bars are skipped and counted,
  not silently shortened.
- The result is a fold table: per fold, train metric, test metric, the chosen variant, and
  the bar range. Plus two summaries, `testPositiveFoldShare` and
  `testMedianReturnVsTrainMedianReturn`.

The claim the UI is allowed to make is narrow and specific: "the edge held in 7 of 9
unseen windows". It is not allowed to say "walk-forward validated".

Honesty note for the README: with `refit: "none"`, walk-forward is a stability test, not
an overfitting test. It becomes an overfitting test only with refit, because only then is
something being chosen on past data and judged on future data.

### 6.3 Parameter sensitivity

`core`. The DSL declares which parameters may be swept, and nothing else may be:

```json
{
  "sweep": {
    "axes": [
      { "path": "entry.all[0].left.period", "values": [10, 20, 30, 40] },
      { "path": "stops.stopLoss.mult", "values": [1.5, 2.0, 2.5, 3.0] }
    ],
    "maxVariants": 64
  }
}
```

- Axes are JSON paths into the strategy document, validated against the schema, so a typo
  fails at boot rather than producing a silently ignored axis.
- `maxVariants` caps the grid. A grid above the cap is rejected with the count, rather than
  truncated, because a truncated grid is a different experiment than the one declared.
- The output is a heat table plus three numbers: the share of variants that are positive
  out of sample after 2x costs (`survivorFraction`), the median and the worst. A strategy
  whose neighbourhood collapses is fragile, and the table shows it in one screen.
- The heat table colours by out-of-sample return, never by in-sample. In-sample colouring
  is how a sensitivity plot becomes a sales pitch.

### 6.4 The evaluation count and multiple testing

`core` for the count, `next` for the diagnostic.

The problem is arithmetic, not statistics: if you try 64 variants and keep the best, the
best of 64 noise draws looks like a signal. So:

1. `evaluation_count` = variants times folds, stored in the manifest, shown in the UI, and
   reported next to any headline number that came from a sweep.
2. A variant selected from a sweep is reported with `selectedFrom = evaluation_count`. The
   results screen says "best of 64" beside it, always.
3. **Probability of backtest overfitting** (Bailey et al., combinatorially symmetric cross
   validation) is `next`, and it is gated: reported only when variants ≥ 8 and folds ≥ 8.
   Below that it is suppressed with the reason, not computed and shown. A PBO computed on
   four variants is a number that invites false confidence, which is worse than no number.
4. No deflated Sharpe ratio in v1. It needs a variance estimate across variants that a
   64-point grid does not support honestly, and a wrongly computed deflated Sharpe is more
   misleading than an undeflated one.

### 6.5 Bootstrap and Monte Carlo

`next`, and the first thing to pull forward if M4 lands early.

- **Method**: stationary block bootstrap on the sequence of trade returns, because trade
  returns overlap and losses cluster. An i.i.d. resample would understate drawdown, which
  is the one thing the chart is supposed to show.
- **Block length**: `sqrt(n)` trades by default, declared in config.
- **Seed**: explicit, stored in the manifest. The engine itself stays deterministic; the
  bootstrap is a separate, seeded post-processing pass over stored trades, so a run without
  a bootstrap is byte-identical to today's.
- **Reports**: percentile bands on terminal equity, a distribution of max drawdown, and the
  longest losing streak at the 95th percentile. Those three, not a fan chart of 500 lines.
- **What it does not claim**: it does not model regime change, it does not resample across
  pools jointly in v1 (a per-pool bootstrap would miss correlation between pools), and it
  cannot make a small sample large. Under 30 trades it is suppressed (rulebook 9).

### 6.6 Cost sensitivity

`core`, already specified in phase-1-2: every run can repeat at 1x and 2x costs. The 2x run
is not a scenario, it is a fragility test, and the results screen shows both side by side.
A strategy that dies at 2x costs is a strategy that is paying itself.

Implementation notes, landed 5 Dec:

- The replay goes through `CostModel.scaled`, which multiplies fees, the flat network fee
  and both slippage components. The participation cap, a liquidity snapshot and the
  dead-pool haircut are copied unchanged, because they decide which orders exist rather
  than what those orders cost.
- Rows are stored in the result. The hashed manifest records the multipliers and,
  for new `cpmmLiquidity` reports, `validation.cost_sensitivity.version = 2`.
  The 1x row must have the original result hash. Version 2 scales the adverse
  move after pricing each buy, sale or cover against the original liquidity.
  For example, 5 bps base plus 100 bps impact becomes 210 bps at 2x. Fixed
  inputs isolate the quote change. A whole rerun can resize or refuse trades,
  so total slippage need not double. Borrow and liquidation rates do not scale.
- `reproduce` checks both the schedule and table. An empty schedule requests no
  scenarios. Unversioned or version 1 CPMM tables retain their original impact
  and get a legacy notice. Create a new run for corrected stress figures.
- The default multipliers are 1 and 2, so a run costs three engine passes including its
  own. That is affordable offline and keeps the stored table checkable rather than
  decorative.

---

## 7. Regimes and stress

### 7.1 Segmentation, not classification

`core`, and deliberately narrow. A live regime classifier that switches strategy behaviour
needs a declared regime model, and the catalogue already warns that the filter is often the
part that carries the edge (catalogue, mean reversion). So v1 does the cheap honest thing:

- Label every bar with two trailing, causal labels: a volatility tercile (ATR percentile
  over the last 500 bars) and a trend state (close above or below its own 200-bar SMA).
  Both use only data available at that bar.
- Report the run's metrics per label: trades, return, win rate, max drawdown, time in
  market. That is a segmentation of an existing result, not a new strategy.
- A run whose entire return comes from one volatility bucket is labelled `regimeDependent`
  in the results screen. That label is the deliverable.

Live regime switching is `later`, needs a declared model, and is not in this sprint.

### 7.2 Stress windows

`next`. Replay the run over the worst windows in the universe's own history: the five
deepest drawdowns of the equal-weighted universe, plus the three highest-volatility
30-day windows. Each window is a normal run over a date range, so the code is a filter and
a loop, not a simulator.

The report is a table: window, dates, strategy return, universe return, max drawdown, and
whether the risk engine halted. This is the "when should the system stop trading" question
answered with evidence rather than an assertion.

### 7.3 Refused

| Concept | Reason |
| --- | --- |
| Hypothetical shocks injected into price series (a fabricated -30% bar) | Fabrication. A shock we invent is not evidence about a market, and it would sit in the same table as real windows. The honest version is 7.2, real bad windows. |
| Correlation regime shifts, liquidity shocks as synthetic scenarios | Same reason; real windows cover it |
| Macro event studies around release timestamps | R4 |
| Circuit breakers, halts, reopening auctions | R10 |

---

## 8. Attribution

`next`. Cheap once the run is per-pool, which M4 makes it.

- **Per-pool contribution**: each pool's realised PnL and its share of total return, with
  the dead pools visible in the same table. A run whose return is 100% from one pool out of
  ten is not a portfolio result, and the table says so.
- **Cost decomposition**: fees, slippage and network fees as separate lines, as a share of
  gross return. Already collected per trade; this is a sum.
- **Exposure versus timing**: time in market, average exposure, and the return attributable
  to being in the market at all (buy-and-hold of the equal-weighted universe over the same
  windows). If the strategy does not beat holding, that is the headline.
- **Refused**: factor attribution (momentum, value, size), sector and currency exposure,
  and leverage contribution. R4, R5, and R9 respectively. A single-strategy, unlevered,
  single-asset-class run has no factors to attribute to.

---

## 9. Reproducibility and audit

### 9.1 The manifest

`core`. One JSON object per run, stored in `runs.manifest_json`, hashed, and shown in the
UI. Complete field list, because a manifest with missing fields is a claim of
reproducibility rather than a mechanism:

| Field | Source |
| --- | --- |
| `engine_version` | `engine/loop.py` constant |
| `code_commit` | `git rev-parse HEAD` at run time, `null` if dirty and flagged |
| `strategy_hash` | Canonical JSON of the strategy document |
| `risk_hash` | Risk config (DECISIONS 37, separate on purpose) |
| `allocation_hash` | Allocation policy and its parameters |
| `universe_hash` | Frozen universe document, including dead pools |
| `candle_hashes` | Per pool, per timeframe |
| `cost_model` | Full `CostModel` |
| `validation` | Split or fold config, `oos_evaluations`, `evaluation_count` |
| `bootstrap_seed` | `null` when no bootstrap ran |
| `api_calls` | From the ledger, attempts and credits apart (DECISIONS 33) |
| `result_hash` | `BacktestResult.result_hash()`, extended to cover decisions |
| `started_at`, `finished_at` | Wall clock, for the record only, never an input |

`code_commit` is the field most projects omit and the one a judge will ask about. A dirty
tree is recorded as dirty, not hidden.

### 9.2 `reproduce`

`core`. `pnpm cli reproduce <runId>` re-runs from cache with the manifest's exact inputs and
asserts the same `result_hash`. It fails loudly on the first differing trade or equity
point, naming the bar. Anything but an exact match is a bug, and the command's exit code is
the gate.

`reproduce` also re-derives the hashes and compares them to the stored ones. A run whose
candle hash no longer matches is not reproducible, it is a different run wearing the same
id, and the command says so rather than silently recomputing.

### 9.3 Determinism sources

The engine has no randomness (phase-1-2 line 265). Enumerated so a future contributor does
not add some:

- No `random`, no `uuid`, no wall clock in any decision path.
- Iteration over dicts is always sorted by an explicit key.
- Floats are not accumulated in a different order between runs.
- The bootstrap is seeded and runs after the engine, never inside it.
- The allocator's total order is `(rank_key, pool_id)`, never insertion order (5.2).

### 9.4 The audit trail

`core`. The fill ledger in 4.1 is the audit trail. One row per proposal, one per decision,
one per fill, linked by `intent_id`. Combined with `risk_events`, the six questions in 0.3
are answerable from the database alone, without re-running anything.

That property is worth stating as a test: `test_every_trade_is_explained_by_ledger_rows`.

---

## 10. Paper trading and drift

`core`, and it reuses what exists rather than adding a parallel system.

- **Same code path**: `step(cfg, state, bars)` is the engine. Backtest is a fold over the
  merged timeline; paper is the same fold over live closed bars with state persisted after
  each tick (build doc 6.7).
- **Drift is replay verification**, one mechanism not two. `POST /api/paper/sessions/:id/verify`
  re-runs the backtester over the stored paper bars and compares trade and equity hashes.
  A divergence is not a monitoring signal, it is a bug, and the UI shows the first
  differing event.
- **What drift is not**: it is not a statistical comparison of paper fills against live
  market fills, because there are no live fills. Calling it "model drift detection" would
  be overclaiming. The honest name is replay parity.
- **Feed faults**: a stale feed sets `STALE_FEED` and blocks new entries (rulebook 8). A
  gap in a pool's bars is a gap, not a fill at the previous close.

---

## 11. Configuration

Research config is a run-level object, beside risk, hashed separately.

```json
{
  "research": {
    "validation": {
      "mode": "holdout",
      "train_pct": 60,
      "validation_pct": 20,
      "oos_pct": 20
    },
    "sweep": { "axes": [], "maxVariants": 64 },
    "bootstrap": { "enabled": false, "resamples": 2000, "blockLength": "auto", "seed": null },
    "costSensitivity": [1.0, 2.0],
    "regimeSegments": { "volatilityBars": 500, "trendBars": 200 }
  },
  "allocation": {
    "policy": "liquidityFirst",
    "liquidityLookbackBars": 500
  }
}
```

Validation at boot, rejecting rather than coercing:

- Split percentages must sum to 100 and each must be above 5. A 1% out-of-sample window is
  not a holdout.
- `mode: "walkForward"` requires `test_bars >= 100` and `train_bars >= warmup + 100`.
- `mode: "walkForward"` with `refit: "sweep"` and an empty `axes` list is rejected: refit
  needs something to refit.
- `sweep.maxVariants` below the declared grid size is rejected with both numbers.
- `bootstrap.enabled` requires an integer `seed`. There is no default seed, because a
  default seed is how a bootstrap quietly stops being random.
- `allocation.policy` must be one of the declared policies. An unknown policy is a typo,
  not a fallback.

---

## 12. Acceptance tests

`core` tests are the gate. A `next` test is written when its feature lands.

| ID | Test | Note |
| --- | --- | --- |
| F01 | `test_pool_is_not_tradeable_before_its_creation_timestamp` | Section 2.2 |
| F02 | `test_universe_without_creation_times_is_rejected_at_boot` | 2.2 |
| F03 | `test_every_fill_has_exactly_one_proposal_and_one_decision` | 4.1 |
| F04 | `test_entry_is_clamped_to_participation_cap_and_records_fraction` | 4.3 |
| F05 | `test_clamped_entry_below_min_notional_is_rejected` | 4.3 |
| F06 | `test_exit_is_never_clamped_by_participation_cap` | 4.3, pairs with rulebook R12 |
| F07 | `test_allocation_is_independent_of_signal_order` | 5.7, seeded shuffle |
| F08 | `test_allocation_rejects_the_tail_with_the_binding_constraint_named` | 5.2 |
| F09 | `test_allocation_policy_is_in_the_manifest_hash` | 9.1 |
| F10 | `test_walk_forward_folds_never_overlap_train_and_test` | 6.2 |
| F11 | `test_walk_forward_with_refit_chooses_only_on_train_data` | 6.2, truncation applied per fold |
| F12 | `test_sweep_axis_path_that_does_not_exist_fails_at_boot` | 6.3 |
| F13 | `test_sweep_grid_above_max_variants_is_rejected_with_both_counts` | 6.3 |
| F14 | `test_evaluation_count_equals_variants_times_folds` | 6.4 |
| F15 | `test_regime_labels_use_only_trailing_data` | 7.1, same probe style as the causality check |
| F16 | `test_reproduce_matches_result_hash_and_names_the_first_divergence` | 9.2 |
| F17 | `test_manifest_records_dirty_tree_rather_than_claiming_a_commit` | 9.1 |
| F18 | `test_every_trade_is_explained_by_ledger_rows` | 9.4 |
| F19 | `test_paper_replay_parity_is_exact` | 10, already in rulebook 12 as a paper test |
| F20 | `test_bootstrap_is_suppressed_below_thirty_trades` | 6.5 |

Structural tests, in `scripts/check_boundaries.py`:

- Nothing outside `engine/allocate.py` ranks or orders entry intents.
- Nothing outside `engine/costs.py` computes a fill price or a slippage figure.
- Nothing outside `engine/manifest.py` builds a manifest.
- No module imports `random` outside `research/bootstrap.py`.

---

## 13. Written limits (for README, verbatim)

- Simulation only. No order is ever placed, no exchange key is held, no trading SDK is
  imported.
- One price series per pool, USD quote. There is no depth data, so slippage is a model, not
  a measurement.
- No leverage, no shorting, no funding, no borrow, so there is no liquidation path and no
  margin call to test.
- Venues are 24/7. There are no exchange sessions, holidays or auctions, and all time
  anchors are UTC.
- Out-of-sample results are reported with the number of times that window has been
  evaluated. A strategy inspected repeatedly is labelled as such.
- Walk-forward without refit is a stability test, not proof of an edge.
- A bootstrap of a small sample is still a small sample. Under 30 trades it is not shown.
- Past results on dead pools are evidence about dead pools. They are not a forecast.

---

## 14. Build order

Ordered by dependency, not by desirability. Each step is committable on its own.

1. **Manifest and `reproduce`** (`core`). Nothing else can be validated until a run can be
   reproduced. Extend `result_hash` to cover decisions, add `engine/manifest.py`, add the
   CLI command and F16, F17.
2. **Fill ledger** (`core`). `engine/decisions.py`, wired into `_entry` and `_close`. F03,
   F18.
3. **Entry clamp** (`core`). `CostModel.entry_fill_notional`, `filled_fraction` on `Trade`,
   `planVsFill` in metrics. F04, F05, F06. This changes existing results, so it lands with
   a note in DECISIONS and the golden fixture is recomputed by hand.
4. **Portfolio allocator** (`core`). `engine/allocate.py`, the three policies, the binding
   constraint in the rejection reason. F07, F08, F09. This is the M4 unlock.
5. **Universe gating** (`core`). `first_seen_ts` and `last_trade_ts`, the boot rejection,
   `pre_listing_bars_skipped`. F01, F02.
6. **Sweep and the evaluation count** (`core`). `research/sweep.py`. F12, F13, F14.
7. **Walk-forward** (`core`). `research/walkforward.py`, `refit: "none"` first, then
   `refit: "sweep"` once step 6 is in. F10, F11.
8. **Regime segmentation** (`core`). `research/regimes.py`. F15.
9. **Cost sensitivity reporting** (`core`). Already supported; make the side-by-side view
   and the fragility label.
10. **Attribution** (`next`). Per-pool contribution, cost decomposition, exposure versus
    timing.
11. **Bootstrap** (`next`). F20, then the percentile bands.
12. **Stress windows** (`next`). Five deepest universe drawdowns, three highest-volatility
    windows.

Steps 1 to 5 are the credibility floor. Steps 6 to 9 are what the track judges on. Steps
10 to 12 are what makes it a research platform rather than a backtester.

---

## 15. Out of scope, with reasons

| Block | Reason |
| --- | --- |
| Exchange calendars, sessions, holidays, DST, auctions | R10 |
| Settlement cycles, buying power, unsettled funds | R10 |
| Corporate actions: splits, dividends, index changes | R5 |
| Futures rolls, expiries, contract multipliers | R3 and R9 |
| Margin, maintenance margin, liquidation, borrow | R9 |
| Point-in-time fundamentals, earnings, analyst estimates | R4 |
| Multi-venue routing, best execution, latency | R7 |
| Order-book depth, queue position, real market impact | R2 |
| Resting orders, cancels, cancel-replace, amend | R9 |
| Hypothetical shock injection into price series | fabrication, section 7.3 |
| Factor and sector attribution | R4 and R5 |
| Live regime switching | `later`, needs a declared model |
| Scheduled rebalancing | `later`, no target-weight schema |
| Machine learning models | no time to validate honestly this sprint |

Each row is a candidate README line. A judge who reads "we refused hypothetical shocks
because an invented price bar is not evidence" trusts the real windows more, not less.

---

## 16. Provenance

This file was assembled from a supplied framework for a multi-asset trading research and
simulation platform, which drew on the CFA Institute's backtesting material, the SEC's
investor guidance on order types, and the Bailey et al. work on backtest overfitting.

The module list, the ten-module architecture, the point-in-time requirement, the order
lifecycle proposal, the portfolio allocation responsibilities and the multiple-testing
concerns are the source's. The scope tags, reason codes, the reduction of eight states to
three, the haircut model for partial fills, the allocation policies, the PBO reporting
gate, the regime segmentation choice and the acceptance tests are this project's own
judgement, and have not been validated by running them.

Nothing here has been tested on this project's data. When something is, its result goes in
a run record with a manifest, not in this file.
