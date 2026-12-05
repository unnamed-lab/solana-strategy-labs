# Decisions

One line each. A new dependency or a changed assumption gets an entry here the
day it happens.

## Stack

1. Python 3.13 for the data layer, engine, risk engine, paper loop and API; Next.js for the web app. The build doc wins over the older all-TypeScript plan, chosen deliberately on 2 Dec.
2. `backend/src/strategy_lab/{ingest,strategy,engine,risk,paper,api}` is one installable package rather than root-level `ingest/`, `engine/` directories. Same component boundaries, but no chance of a generic module name shadowing a dependency.
3. A local `.venv` with pip, not `uv`. `uv` is not installed on this machine and a piped installer is not allowed; `pnpm setup` keeps the same one-command story.
4. SQLite through the standard library `sqlite3`. It is in the build doc and needs no native build step on Windows.
5. httpx for the HTTP client (async, first-class MockTransport for tests). Kept inside `strategy_lab/ingest` only.
6. FastAPI for the API surface.
7. pydantic v2 for settings and boundary validation; the CoinGecko response is parsed by a defensive adapter rather than modelled field by field, so a new attribute never breaks ingestion.
8. ruff (lint and format), mypy in strict mode, pytest. `pnpm check` runs all of them plus the secret scan and the boundary check.
9. structlog for logging, configured once in the CLI. The API key is a `SecretStr`, so it cannot appear in a log line by accident.

## Data layer

10. One door: only `strategy_lab/ingest/client.py` imports an HTTP library. `scripts/check_boundaries.py` fails the build otherwise.
11. Closed candles are immutable: inserts are `ON CONFLICT DO NOTHING`, so re-running a seed is idempotent and cannot rewrite history.
12. Coverage is tracked from `fetch_log`, not from stored rows. A pool with no trades in an interval is covered and empty, and refetching it would waste quota forever.
13. A gap means no trades. It is counted, flagged and stored; it is never forward-filled.
14. Raw responses are stored gzipped under `.cache/http/<sha256>.json.gz`, keyed by a canonical (path, params) hash. The same key is used to replay offline, so a recorded response never needs fetching twice.
15. Every attempt, including each retry, writes a row to `api_ledger`. A retry is a call.
16. The budget guard refuses bulk work at the soft limit and everything at the hard limit (defaults 200k and 350k of 500k).
17. Bulk seeding is a dry run unless `--yes` is passed, and plans above 2,000 calls also need `--i-know-the-cost`.
18. Timeframes are limited to those the OHLCV endpoint documents: 1m, 5m, 15m, 1h, 4h, 12h, 1d. Coarser frames will be derived locally by resampling, never fetched.
19. A single range is capped at six months, which is the documented API limit, and checked before any call is made.
20. Tests never touch the network. The client is tested with `httpx.MockTransport`, and offline replay is tested against a raw store written by the test itself.
21. Indicators live in a registry of metadata (`IndicatorSpec`) plus a separate implementation map, not in a hardcoded switch inside the compiler. The DSL compiler, builder forms, generated reference doc and tests all read the registry, so adding an indicator never edits the compiler or the frontend. Recorded in build doc section 14.
22. Only indicators that pass the causality probe (mutate a future bar, assert earlier outputs unchanged) and a reference comparison can register. `INCREMENTAL` specs must also provide an incremental `update` state machine for the paper worker. `BATCH_ONLY` specs are registered but refused in paper mode.
23. TA-Lib is not a dependency yet. If it is added, functions are bridged as namespaced `tl_*` specs in `WINDOW` mode (bounded trailing recomputation, capped at 2,000 bars) with an explicit denylist that defaults to denied, and the abstract metadata keys are read from the installed version rather than assumed.
24. User-supplied indicator code is out of scope for the hackathon. If it ships later it runs sandboxed and is marked unaudited until it passes the same probe.

## Open questions, answered against the CoinGecko docs on 3 Dec

25. Confirmed. The Pro API takes `x-cg-pro-api-key` as a header (recommended) or `x_cg_pro_api_key` as a query parameter, against `https://pro-api.coingecko.com/api/v3`. The Demo API is a different pair: `x-cg-demo-api-key` or `x_cg_demo_api_key` against `https://api.coingecko.com/api/v3`. Mixing the two returns 10010 for a Pro key on the wrong host and 10011 for a Demo key. We send the header only, so the key never appears in a URL.
26. Confirmed by inference rather than by a sentence. The REST docs say `before_timestamp` returns the candle that contains the timestamp and that the candle covers its full interval, which only holds if the row timestamp is the candle's start, and every documented day timestamp divides exactly by 86,400. The WebSocket field is documented explicitly as candle open time. A one-call check that every timestamp divides by its interval goes into the first live smoke test.
27. Confirmed. The documented example returns newest first, and the paging recipe of oldest timestamp minus one assumes descending order. We still sort ascending on insert, so the assumption is not load bearing.
28. Both confirmed. `limit` is documented as a maximum of 1,000 and defaults to 100. `include_empty_intervals` does exist, defaults to false, and fills a gap with the previous close and zero volume, which is forward filling. We leave it off, so a gap stays a gap.
29. A Demo key is enough for a judge to seed a small universe and not enough for the live stream. Demo is 10,000 credits a month at 100 calls a minute with pool OHLCV capped at 6 months, so a handful of Solana pools over a few months costs a few hundred calls. Demo has no WebSocket, no commercial licence and data freshness "from 60 sec", so the live paper view needs Basic or above and the README must say which features need which plan.

## Facts confirmed on 3 Dec, and what changed because of them

30. The Pro OHLCV endpoint now documents a `second` timeframe with aggregates 1, 15 and 30; the Demo API does not offer it. We still do not use it, so entry 18 stands for strategy timeframes.
31. The WebSocket offers 1s, 1m, 5m, 15m, 1h, 2h, 4h, 8h, 12h and 1d. REST offers no 2h or 8h, so those two are never fetched and a strategy that wants them resamples from 1h or 4h. The timeframe enum already omits them, which is correct.
32. A stream subscription is counted per unique pool, interval and token triple, and the Demo plan has none at all. Paper trading therefore needs a Basic key or better for the live view, while the engine itself still runs off REST closed candles on a Demo key.
33. Credits and the rate limit are different counters. A 200 costs one credit; a 4xx or 5xx costs no credit but still counts against the per-minute limit. The ledger keeps counting every attempt (entry 15 stands), and `pnpm budget` must label attempts apart from credits so reported spend is not over-read.
34. Corrected on 3 Dec after reading the reference pages. `include_inactive_source` is documented only on Top Pools by Token Address, not on Top Pools by Network or Megafilter, and no pool object exposes `last_trade_timestamp`. The honest consequence: a pool that has been delisted from the index cannot be recovered, while a pool that still has an index entry but stopped trading is discoverable, because discovery filters on creation time rather than on current activity. The universe builder never sends a reserve or volume filter, because either would drop the dead pools it exists to keep.
35. The documented example for a day request is a USDT/WETH pool on `eth`, confirming the response shape (`data.attributes.ohlcv_list`, `meta.base`, `meta.quote`) and that the network id is the GeckoTerminal slug, which makes `solana` the id for Solana. The parser tolerates missing attributes, per entry 7.

## Risk engine, decided on 3 Dec against `docs/risk-rulebook.md`

36. The risk engine is its own module, `strategy_lab/risk/`, called from exactly two places in the engine: `post_bar()` on every closed bar, and `pre_trade()` before each proposed entry. A boundary check fails the build if the strategy, the API or the demo sizes a position or approves an entry anywhere else.
37. Risk config is a run-level object, hashed separately from the strategy hash in the run manifest. Changing a limit and changing a rule must be distinguishable when a result moves; one combined hash cannot tell them apart.
38. The shipped profile is 0.25% risk per trade, 2% portfolio heat, 1.5% daily, 4% weekly, 10% peak drawdown, 100% gross exposure, 20% per base token. The DSL still accepts `riskPct` up to 100, so the capability is unchanged; this entry fixes the default the screens start from.
39. Portfolio heat (`sum(qty * |entry - current_stop|) / equity`) is a new hard gate. Exposure caps bound notional, not loss: a tight stop and a loose stop reach the same notional at very different risk. A breach rejects the entry rather than resizing it, so the reason stays legible.
40. Weekly loss is anchored at Monday 00:00 UTC and resets on its own clock. Peak drawdown does not reset and needs an explicit rearm. A drawdown halt does not flatten positions by default, and the results screen says so, because equity can keep falling.
41. Risk states widen from three to six: `ACTIVE`, `DAY_HALTED`, `WEEK_HALTED`, `DRAWDOWN_HALTED`, `STALE_FEED`, `KILLED`. Only `STALE_FEED` clears because a new bar arrived. Widened before the engine loop and the paper worker exist, so nothing has to be renamed later.
42. Exits are never refused by the participation cap; entries are. Today `CostModel.participation()` raises for any order above the cap, which would leave a position open to the end of the series when a stop lands on a thin bar and would corrupt both the stop and dead-pool paths. An oversized exit fills at the model's slippage and records `participation_exceeded_usd` on the trade.
43. Bar ambiguity policy is `stopFirst`, with the count reported as `ambiguous_bars`. No config flag pretends intrabar resolution exists; pool OHLCV cannot answer the question (catalogue reason code R2).
44. Risk-budget breach rate, stop slippage against the planned stop, gap-attributable loss, cost contribution, turnover and expected shortfall join the metrics. The breach rate is the measured gap between the plan and the fill, and it is the honest way to show that a stop is not a guarantee.
45. Correlated group means base token across pools, so two SOL/USDC pools are one position with two fee schedules. A `null` group limit is rejected at boot rather than read as unlimited or as zero.
46. Two reason codes were added to the catalogue vocabulary: R8 (a venue field we do not carry) and R9 (structurally absent by design). The catalogue table stays the single place the codes are defined.

## Research framework, decided on 3 Dec against `docs/research-framework.md`

47. The eight-state order lifecycle from the supplied framework reduces to a three-state fill ledger: proposed, approved or rejected, filled or unfilled. There is no resting order, no cancel and no amend path, so the remaining states would be unreachable enum members (R9). An enum that advertises cancel-versus-fill races the product cannot have is worse than a short one that is complete.
48. Entries clamp to the participation cap and record `filled_fraction`; an exit never clamps. This extends entry 42. Binary fill-or-reject overstates achievable size on quiet bars and the clamp is the truthful model, but a stop that fills 40% is a lie about the risk, so the asymmetry stays.
49. The allocator's total order is `(rank_key, pool_id)` and `liquidityFirst` is the default policy. A multi-pool result must not depend on iteration order, so the tiebreak is part of the contract, not an implementation detail. The policy is hashed separately from the strategy and the risk config.
50. Walk-forward with `refit: "none"` is labelled a stability test in the UI and the README. It becomes an overfitting test only with `refit: "sweep"`, which needs the declared sweep first. Calling a fixed-rule fold sequence "walk-forward validated" would be the exact overclaim the framework warns about.
51. Probability of backtest overfitting is reported only above 8 variants and 8 folds, and suppressed with the reason below that. A PBO computed on four variants invites false confidence, which is worse than no number.
52. The bootstrap takes an explicit seed with no default, runs as a post-processing pass over stored trades rather than inside the engine, and is suppressed below 30 trades. A default seed is how a bootstrap quietly stops being random, and the engine itself stays deterministic.
53. Hypothetical shock injection into a price series is refused as fabrication. The worst windows from the universe's own history replace it, so every stress row is a real date range.
54. The manifest records `code_commit` and marks a dirty tree as dirty rather than claiming a commit. This is the field a judge asks about and the one most projects omit.
55. Reason code R10 is added for a missing calendar, session, auction, settlement or rollover model, and recorded in the catalogue table so there is still one vocabulary. Every venue here is 24/7 with epoch UTC timestamps and no settlement.

## Engine, compiler and sizing, landed 3 Dec

56. Sizing arithmetic lives only in `risk/sizing.py`, including the cash trim the engine needs after it re-costs at the real fill (`affordable_quantity`). The engine hands over the `RiskConfig` rather than the token increment so the boundary check can keep failing any other module that names a sizing field.
57. An exit on a bar that traded nothing has no participation denominator, so it pays base slippage rather than being refused. Refusing would strand the position and inventing a volume would fabricate liquidity.
58. `require_defined_risk` defaults to true: a run refuses a strategy with no stop loss, target, trailing stop or `maxHoldBars`. An exit rule alone is not a risk definition, and a result with unbounded loss is not a result a judge should see.
59. The drawdown ladder is 0 to 5% full risk, 5 to 8% half, 8 to 10% a quarter and 10% or worse zero, with half-open bands so exactly 5.000% is half risk. It is a `RiskConfig` field with that default, hashed into the manifest, so a changed ladder is visible when a result moves.
60. Cross-field rules in the DSL (a `riskPct` or `rMultiple` target needs a stop loss) raise at the model root rather than on a field path, because the error belongs to the strategy, not to one operand. `format_errors` reports it with an empty path and the message names both fields.
61. Resampling moved to `strategy_lab/resample.py`. The compiler needs it and the engine loop needs the compiler, so keeping it under `engine/` made the two packages import each other; a shared pure module is the honest layering, and `engine` still re-exports it.
62. A pool that ends while a position is open forces an exit at the last close with the configured haircut, records `POOL_ENDED`, and rewrites that bar's equity point instead of appending one. The curve then ends on a real timestamp with the exit already paid for.
63. Every entry decision, approved or refused, is stored with its bar and reason code (`EntryDecision`), because a backtest that only shows fills hides how often the risk engine said no.


## Indicator registry, landed 3 Dec

64. Indicator metadata lives in `strategy/registry`, and the DSL validator, the compiler and the reference doc read it instead of their own tables. Adding an indicator is one spec plus one batch callable; before this, `schema.py` and `compile.py` each carried a hardcoded copy of the name and parameter list, which is how two sources of truth drift apart.
65. Every core spec is registered `batch_only` as a statement of fact, not a design preference. The paper worker needs incremental state machines and none exist yet; marking a spec `INCREMENTAL` without an `update` callable makes the registry refuse the registration, which is cheaper than the worker silently recomputing or, worse, guessing.
66. `min_warmup_bars` was replaced by an `Implementation.warmup` callable before anything shipped with the field. Warm-up depends on the parameters (a 200 period average needs 200 bars, a 20 period one needs 20), so a single integer would have been either wrong or a floor that reads as an answer. The docs table shows the number at the probe parameters and a rule-time hint can call `warmup_bars(spec, params)`.
67. `donchian` publishes `upper` and `lower` only. The old compiler accepted a `middle` component and computed it, but no spec ever declared it, and a channel midline is a different indicator from the channel. A rule that asks for `middle` now fails validation with the accepted outputs named.
68. The causality probe compares exact floats rather than a tolerance. Both runs execute the same operations over the same numbers, so a difference is a real dependency on later bars; a tolerance would let a one-bar peek of a small magnitude pass.
69. `docs/indicators.md` is generated by `python -m strategy_lab.strategy.registry docs` and checked in, with a test that fails on drift. The alternative, a hand-written table, is a claim that goes stale the first time someone adds a spec.
70. `register_core()` is idempotent. The package import and the docs renderer both call it, and a duplicate-registration exception on a second import would make the registry unusable from a script that imports it twice.

## Universe discovery, landed 3 Dec

71. Discovery uses the megafilter (`/onchain/pools/megafilter`, 20 pools per page, `sort=pool_created_at_desc`). Paging stops on a short page, on the page's oldest creation time reaching `created_after`, or at `max_pools`. The endpoint has no timestamp cursor, so an arbitrary window cannot be replayed offline by page number; `universe --offline` builds from the cached pool catalogue instead of pretending otherwise.
72. The megafilter is documented as Analyst plan and above, so a free Demo key cannot discover pools. A judge running the seeded demo from stored data is unaffected, but the README must say that discovering a new universe needs Analyst. A Demo fallback would have to use Top Pools by Token Address with a supplied token list, which is a smaller, different universe.
73. Universe criteria are applied locally. `reserve_in_usd_min` and any volume filter are never sent, because they filter on the present and would remove exactly the pools that died. `min_liquidity_usd_seen` reads the best reserve ever observed, stored as a running maximum in `meta_json`, not today's reserve.
74. A pool with no creation time is excluded once a window is set, and counted as `excluded_unknown_created_at`. With no window it is kept. The window is the claim, so a row that cannot be placed inside it cannot support that claim.
75. The frozen universe document holds the criteria, the pool rows and the hash. Alive and dead counts are printed but never written into it: activity depends on which candles have been seeded and moves as data arrives, so embedding it would make a frozen artifact change.
76. Extra pool facts (name, base and quote symbols, reserve and 24h volume) live in the existing `meta_json` column rather than new columns. No migration, and a parser or field change cannot break the candle tables that runs depend on.

## Key plans, landed 3 Dec

77. `COINGECKO_PLAN` (`pro` or `demo`) selects the host and the key header together: pro sends `x-cg-pro-api-key` to `pro-api.coingecko.com`, demo sends `x-cg-demo-api-key` to `api.coingecko.com`. A Pro key on the Demo host or the reverse is the most common setup mistake and the API answers with a bare 401, so the pair is derived from one value rather than left to two independent settings. `COINGECKO_BASE_URL` stays as an override for tests and a local proxy, and an empty value means derive.
78. A refusal is translated into the setup mistake it represents. Documented codes 10002 (key rejected), 10010 (key lacks the plan) and 10011 (key expired) each produce one plain sentence with the fix, and the message carries no key, header or request URL. Anything else falls back to the first 200 characters of the body.
79. Discovery refuses a demo plan before spending a call, because the megafilter needs Analyst. The message points at the two things a demo key can still do: seed candles for a known pool, and run the seeded demo from stored data.
80. Tests never read the developer's `.env`. An autouse fixture sets the settings env file to none and clears the cached settings, so a real key cannot leak into a test and a developer's host cannot change an assertion. This is a correctness rule, not hygiene: the previous plan test failed on a machine with a real `.env`.

## Run registry and reproduction, landed 4 Dec

81. The manifest stores the canonical strategy document, not only its hash. A hash proves two runs used the same inputs; it cannot re-run anything, and `reproduce` has to rebuild the same closures from the same rules. Storing the document makes the run self-contained, and `strategy_hash` stays beside it so the two can still be compared without parsing.
82. `manifest_hash()` covers everything except `started_at`, `finished_at` and `api_calls`. Two runs of the same inputs a day apart must produce the same provenance hash, and a retry must not change it. `code_dirty` stays inside the hash: a result from an uncommitted tree is different provenance even when the numbers are identical, and silently merging the two would let a dirty run inherit a commit it never had.
83. `result_hash()` now covers the entry decisions as well as the trades and the equity curve. A decision records a sizing refusal with its reason code, so two runs that filled the same prices but refused different entries are not the same run.
84. `reproduce` refuses before it computes anything in two cases: the cached candles no longer hash to what the manifest recorded, and the stored result's own hash disagrees with its manifest. Both are cases where a match or a mismatch would be meaningless, and a refusal that names the cause is more useful than a hash comparison over inputs that have already changed.
85. A genuine mismatch names the first differing trade or equity point, with the field and the bar timestamp. "Hashes differ" is a bug report nobody can act on; `trades[3] at bar 1699999200: exit_price 11.88 -> 11.5` says where to look.
86. `engine/runner.py` is the only place that turns candles into a manifest. The CLI, the API and the tests call it. Two entry points each building their own manifest is how provenance formats drift, and the drift only shows up when a judge replays a run.
87. Run ids carry a nonce. The same strategy over the same bars in the same second is a legitimate second run, and a run id derived only from the manifest hash plus a whole-second timestamp would collide. The nonce keeps ids unique without making them depend on anything the caller has to reason about.
88. The CLI exposes one `pnpm cli <command>` task rather than a task per subcommand. The command set is going to grow through M4 to M8, and a task runner that needs an edit per subcommand is a tax on every slice.
89. Multi-pool runs are refused with a named reason until the allocator exists. Splitting capital across pools by an improvised rule would produce a number nobody can defend, and a refusal is cheap to remove later.
90. A pool's identity is its onchain address. Discovery used to store the API id (`solana_<address>`) while `seed` keyed candles by the bare address, so a universe row could not find its own bars; the fix keeps the address as `pool_id` everywhere and stores the API id as `api_pool_id` metadata for endpoints that want it. The CLI strips a leading `solana_` from anything a user pastes, so both spellings resolve to one pool. Nothing was cached yet, so no migration was needed.
91. The fill ledger is three rows per intent, not a mutable status field. A proposal, a decision and an outcome are separate facts recorded when they happen, so "what did risk say" and "what filled" cannot be overwritten by a later stage. The ledger refuses a fill before a decision and a second decision on one proposal, which makes the audit trail a property of the code rather than of discipline.
92. Intent ids are `pool:kind:barIndex:sequence`. They are deterministic, unique within a run and readable without a lookup, so two runs over the same bars produce byte-identical ledgers and the sequence slot distinguishes a pending exit from a forced close on the same bar.
93. A pending exit with no next bar is approved and then recorded as `unfilledNoBar`, rather than dropped. The proposal exists, so leaving it without a decision would break the pairing invariant; approving it states the truth, that the exit would have been taken and the data ended first.
94. `ENGINE_VERSION` moves to 0.4.0 and `result_hash()` now covers the ledger. A run that records different proposals or decisions is a different run, and a hash that ignored them would let a replay pass while the audit trail changed.
95. The ledger is written to an `intents` table in the same transaction as the run. The framework claims the six audit questions are answerable from the database alone, and that claim is only true if the rows are stored, not just returned.

## Entry clamp, landed 4 Dec

96. Capacity is measured against the same depth the slippage model uses. `CostModel.entry_capacity_usd` returns `max_participation` times bar volume, or times pool liquidity under `cpmmLiquidity`. Sizing capped against bar volume while the cost model measured participation against liquidity, so an order could pass the risk cap and then be priced as though it were many times larger. One function now answers how much a bar can take.
97. The participation cap moved out of sizing and into the engine's fill. `size_entry` approves the plan; `CostModel.entry_fill_notional` clamps it to capacity and the fill records `filled_fraction`. Refusing the whole entry hid the fact that on a thin bar part of the order would have filled, and shrinking it silently in risk made "how big was the order" unanswerable. `docs/risk-rulebook.md` 4.3 is updated with the same reason.
98. A clamp that leaves less than `min_notional_usd` is rejected as `rejectedNotional`, not filled as dust. The rejection replaces the sizing answer in the report, so one attempt produces one row and the report never shows an approval that did not fill.
99. `Trade` carries `planned_notional_usd` and `filled_fraction`, and `Metrics.plan_vs_fill_fraction` is the run-level ratio. A partial fill is execution truth that belongs next to the return, not buried in the ledger.
100. `entry_slippage_bps` keeps its ceiling as a guard rather than as the rejection point. The engine clamps before pricing, so a raise from it now means a caller skipped the clamp, which is a bug to fix and not a normal refusal.

## Portfolio allocator, landed 4 Dec

101. The allocator owns order and termination; `risk/portfolio.permit_entry` owns every limit. Ranking is `(policy key, pool_id)`, which makes the order total, so identical signals never depend on insertion order. The allocator does no arithmetic beyond sorting and recording what risk answered, which is what makes the framework's claim that it cannot compute a limit true by construction rather than by review.
102. Portfolio limits refuse rather than resize. The rulebook 5.3 already chose rejection for heat because a resize hides which rule bound; applying that to gross exposure, per-token notional, correlated group and cash keeps one rule and one reason per row. A refusal names its constraint, and `binds_remaining` is true only for the portfolio-wide ones (slots, heat, gross, cash), so a per-token refusal skips one pool and the walk continues.
103. `liquidityFirst` is the default, ranked by the trailing median of quote volume over 500 bars. Zero-volume bars stay in the median: dropping them would rank a pool that is dead half the time as if it were liquid. `equalWeight` follows the strategy's declared order and `riskFirst` the planned loss at the stop. `signalStrength` stays absent because the DSL produces a boolean, and ranking by a score that does not exist would be inventing information.
104. The allocator is not wired into the single-pool loop yet. `single_pool_run` records the policy document beside `mode: single-pool`, so the manifest says the policy existed and did not bind instead of implying it ordered one pool.
105. `ENGINE_VERSION` is 0.5.0, covering the entry clamp and the allocation document. Both change what a result means, so a 0.4.0 run is not comparable with a 0.5.0 one.

## Portfolio loop, landed 4 Dec

106. `run_portfolio` shares one cash account and one marked equity curve across its pools; each pool keeps its own bars, indicators, position and fill ledger. Per-pool sub-accounts would make "how much cash is left" a function of which pool the loop visited first, which is the ordering problem the allocator exists to remove.
107. Allocation happens at the open where the entries fill, not at the close where they were signalled, because sizing reads the fill bar's open and volume. A pool that gapped past the shared bar is allocated on its next open beside whatever else is due then, and the gap count says how often that happened.
108. The portfolio's `pool_ids` are sorted, and trades, intents and decisions are ordered by `(ts, pool_id)`. Reversing the caller's list therefore cannot change the hash under `liquidityFirst`. `equalWeight` is the one policy that reads the declared order, and a test pins both behaviours. `ENGINE_VERSION` is 0.6.0.

## Margin account model, landed 5 Dec

109. The second account model is **synthetic margin on the existing pool universe**, not a connection to a perpetual venue. Drift, Jupiter Perps, Zeta and Kamino were considered and rejected: CoinGecko pool OHLCV carries no funding rate, no mark price and no order book, so a real perp run would have to invent the three numbers that decide its result, and the dead-pool universe this product exists to test does not map onto perps at all. Margin here means a simulated account marked against real pool closes with a modelled borrow rate, and every screen says so.
110. Spot stays selectable. Margin at 1x, long only, must reproduce the spot run's decisions, fills and equity point for point; two tests pin it, one for a single pool and one for a portfolio. A new mode that changes the existing answer is a regression, not an upgrade.
111. `leverage_ceiling` is a hard 40, validated at boot and never clamped, because a profile above the cap is a mistake in the caller rather than a preference. `max_leverage` defaults to 3.0 for long-tail pools, and the UI warns above 10.
112. The per-token ceiling is a share of buying power: `equity * max_leverage * max_symbol_notional_pct / 100`. Spot is unchanged because its leverage is 1. Without the factor a single-pool margin run could never exceed its own equity, which would make the leverage control decorative.
113. Borrowing is attributed to the entry that caused it: `max(0, executed + fee - max(0, cash_before))`. A negative cash balance is already funded by an earlier position's borrow, so charging the new entry for it would count the same loan twice. A portfolio test with two leveraged entries pins the split.
114. Carry accrues on each open position after the trailing update and before the close phase, so a position closed at a bar's open is not charged for that bar. The rate is per day and a bar pays its own fraction of one, whatever the timeframe.
115. Liquidation is cross-margin at the account level and is checked before stops (`liquidation_before_stop`). Equity at every active position's adverse extreme is compared with maintenance on gross at that extreme; a breach closes the positions that have a bar at that timestamp, at the extreme, with the liquidation fee. A pool with no bar at that timestamp is liquidated on its own next bar, because inventing a price for it would be worse than a late exit.
116. Long and short signals true on one close is `CONFLICTING_SIGNAL`, a refusal. Preferring one would make a symmetric rule set asymmetric without saying so. A short strategy on a spot profile, or on a margin profile with `allow_short` false, is refused before the first bar rather than silently ignored.
117. A short covers at `CostModel.cover_price`, and a forced cover at `forced_cover_price`. `buy_price` would apply the entry participation ceiling to an exit, which the rulebook forbids and which would make a thin pool's cover fail exactly when a position most needs to leave.
118. `result_hash()` includes `risk_hash`, so a margin run at 1x and a spot run with identical fills still hash differently: the account model is part of what the result means. Comparing the two means comparing components, which is what the parity tests do.
119. `ENGINE_VERSION` is 0.7.0. The account model, the symbol ceiling and the trade columns all change what a stored result means, so a 0.6.0 run is not comparable with a 0.7.0 one.
120. Accepted edge case: the allocator reserves notional only, so the 30 bps fee can trim the last approved fill slightly. `affordable_quantity` stays the final cash guard, the trim shows in `filled_fraction`, and in the rare case it falls below `min_notional_usd` the ledger records `REJECTED_NOTIONAL` while the allocation row says taken. The two records answer different questions and neither is wrong; the detail line names the shortfall.
