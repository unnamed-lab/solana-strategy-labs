# Decisions

## Model Lab audit and foundation, 24 December 2026

- Phase 0 audit recorded in [MODEL_LAB_AUDIT.md](MODEL_LAB_AUDIT.md). No ML library is installed yet: scikit-learn with numpy and scipy is the recommended optional extra for ML-03, installed then with its own entry. Deep learning is deferred (no measured GPU, small datasets) and the browser copilot stays drafting-only; quantitative claims come from engine evaluation, never from LLM text.
- New pure package `strategy_lab/modellab` starts with `splits.py`: chronological train/validation/test sample splits with label purge, embargo bars and tail-label dropping, plus expanding walk-forward folds. This is deliberately stricter than the engine run splits (DECISIONS 121), which remain unchanged because positions crossing a boundary is correct for a continuous run and wrong for labelled samples. Stratified or shuffled splits are refused by design for time-series labels.
- Remaining CoinGecko credits and Twelve Data key validity are unverified (method: owner provider dashboard and `pnpm budget` on the hosted database). The local ledger (259 attempts) counts local attempts, not provider balance, and no figure in the audit claims otherwise. No dependency, schema, API or UI change in this slice; full `pnpm check` not rerun, scoped suites recorded in the session log.
- ML-02a (same day): dataset snapshots in `modellab/datasets.py` re-use the provenance per-candle row hashes (`ingest/provenance.py`) under a combined dataset hash, refuse out-of-order, inconsistent or misaligned bars instead of repairing them, and refuse non-zero volume when provider volume is unavailable. Cold-cache ingestion estimates encode the verified CoinGecko caps (coin OHLC hourly 31 days and daily 180 days per call; pool OHLCV 1,000 rows per call) and stay estimates, never spend approvals. Live model updating is designed in [MODEL_LAB_LIVE_UPDATES.md](MODEL_LAB_LIVE_UPDATES.md): triggered challenger training, explicit promotion events, rollback by appended event, running sessions frozen. No provider call was made for this slice.
- ML-02b (same day): `modellab/store.py` adds additive `ml_datasets`, `ml_experiments` and `ml_jobs` tables (MarketStore DDL rules, per-statement, BIGINT timestamps on PostgreSQL) with lifecycle mirroring `backtest_jobs`: digest dedupe, deadline expiry sweep, one running job by default at claim, per-owner pending bound at enqueue, state-guarded transitions, failed experiments requeueable as safe retries. The store executes no training (ML-03 executor) and reads experiments owner-scoped. Boundary check currently fails on a concurrent session's uncommitted `api/auth.py` httpx import, unrelated to these paths and left untouched.
- ML-03a (same day): Stage A baselines in `modellab/baselines.py` are validated `strategy/v1` documents (buy-and-hold marked at last close, EMA 10/30 trend, RSI 14 mean reversion) run through the shared engine `run_backtest`, never a second backtester. Every baseline shares 10% `pctEquity` sizing under the shipped risk profile so differences reflect signal, not size; the caller supplies the cost model matching the dataset kind. `noTrade` is reported alongside as an explicit zero-activity reference. No dependency added; sklearn model work remains ML-03b behind its own DECISIONS entry.
- ML-05 (same day): registry tables `ml_models` and append-only `ml_model_events` in `modellab/store.py`. One champion per (owner, family); promotion archives the incumbent with a superseded event, rollback is a new promotion event, rejected is terminal, archived/deprecated can return only through promote/rollback. Every transition requires a written reason and the owning identity. Running sessions keep frozen snapshots, so promotion cannot mutate them (live-update protocol in MODEL_LAB_LIVE_UPDATES.md).

## Multi-market asset reference research, 15 December 2026

- CoinGecko coin OHLC (`/coins/{id}/ohlc/range`, Analyst and above) is the asset-reference data source: native hourly (at most 31 days per call) and daily (at most 180 days per call), close timestamps converted to open seconds by the existing client. No OHLC is fabricated from `market_chart` price points, and no volume is invented: stored crypto bars refuse volume values, datasets state `volume_unit: unavailable`, and the internal engine zero volume is a sentinel only the reference-price model may ignore.
- New `SlippageModel.REFERENCE_PRICE` (`referencePrice`): fixed base slippage plus the configured fee per side, no participation cap, impact curve or liquidity snapshot. A liquidity snapshot with this model is refused. Sizing's no-volume rejection is bypassed only for this model, because the rejection exists to stop participation pricing against empty bars, which this model never does. Existing models, fills and hashes are unchanged, so the engine version does not move.
- Asset-reference instruments use `coin:<coin_id>` in the existing `pool_id` slots and read `market_candles`; no new tables and no pool-table pollution. Mixed pool and coin selections in one run are refused. Asset runs require `referencePrice` costs and a spot long-only account, enforced in `api/runs.py` with named 422 refusals, because an aggregated reference price is not a venue that can lend, margin or fill a short at pool depth.
- `MarketAsset.rank` may be null for a crypto asset found by live search outside the top-100 page. The top-100 catalogue import stays strict (rank 1 to 100 for every row), so catalogue provenance is unchanged.
- Live coin search (`GET /search`) goes through the same client, ledger, raw cache, CSRF, single-flight lock and hourly allowance as pool discovery. A search hit proves identity only; historical availability is decided when history loads, per asset and interval.

## Hosted history access and market-store portability, 15 December 2026

- `history_router` is registered in restricted mode too. Discovery still refuses itself there, and pool/asset history loads require a wallet session, a configured provider key, the single-flight lock, the hourly allowance and the global budget guard. Excluding the router made hosted history loading a bare 404 (seen in Render logs for `/api/research/asset-history`); paper, anchor and synthetic routers stay excluded in restricted mode.
- `MarketStore` runs on the PostgreSQL session wrapper as well as SQLite: DDL executes per statement (the wrapper has no `executescript`), PostgreSQL gets BIGINT timestamps and DOUBLE PRECISION prices (its INTEGER/REAL would narrow hashed values), and writes use a small transaction helper because only SQLite connections are context managers. Existing SQLite databases are unchanged (`CREATE TABLE IF NOT EXISTS`).
- Asset long margin is synthetic modelled borrowing on reference closes, labelled as such; asset shorts stay refused because a reference series has no borrowable base. Mixed pool+asset portfolios stay refused: one run carries one cost model, and per-instrument pricing is not modelled anywhere else in the engine.
- Judge access gate: when `JUDGE_ACCESS_CODE` is set on a restricted deployment, the code redeems for a stateless signed cookie (`judge:shared` identity) with shared read access to stored runs/replay, the judge daily quota, and mutation rights through the derived CSRF. When no code is configured the gate is hidden and wallet sign-in is compulsory for mutations and run creation, on the smaller free daily quota; `/api/auth/access` reports `sign_in_required` so the UI states the gate instead of failing silently. Anonymous restricted reads remain limited to public replay ids.

## FIN-04: CPMM cost sensitivity, 14 December 2026

- Version the derived table in `validation.cost_sensitivity`, not the baseline engine. Method 2 stresses the adverse price move at fixed reserves. Changing liquidity would also change participation and, for a fixed quantity, the shape of the order's price curve. Reproduce unversioned CPMM reports with the original method and a legacy notice. No backfill.

## Paper continuity, 13 December 2026

- Keep the shared 0.9.0 terminal mark. Append verified trade, risk and equity suffixes; only positions are a replaceable account projection. A conflicting settled observation cannot replace an accepted candle. [Design and later release gates](..\architecture\PAPER_TRADING_DESIGN.md).
- Forward fill identity is session-scoped and corrections enter the keyed journal. Rollback holds the write lock across its empty check (SQLite `BEGIN IMMEDIATE`, PostgreSQL `ACCESS EXCLUSIVE`), and every SQLite connection enables recursive triggers so `REPLACE` cannot bypass history guards.
- `@solana/web3.js` 1.99.0 (web) builds and sends the single SPL Memo anchoring transaction in the browser; the wallet signs, the server confirms by reading the transaction back. No backend key handling.

## Public evaluation, 13 December 2026

- Use `psycopg[binary]` 3.2.13 for PostgreSQL wire types and COPY and `psycopg-pool` 3.2.8 for bounded session pooling. Direct SQL is already the persistence contract. Keep SQLite for local development. No browser database access or second auth provider.
- Rehearse on isolated local PostgreSQL 17; hosted Supabase, TLS and restore checks require operator access. Judges use the existing SIWS identity and verified preloaded history.

One line each. A new dependency or a changed assumption gets an entry here the
day it happens.

## Execution integrity, 13 December 2026

- Engine 0.9.0 supersedes earlier unlimited exit, fill-bar volume and pool-end
  assumptions (including decisions 42 and 57). `prior-bar/v1` bounds entry and
  full exit participation by the adjacent completed interval. A rejected exit
  leaves exposure. `mark-last-close/v1` values inventory without a trade.
  See [execution contract](..\execution-integrity.md) for formulae and limits.
- Store version tags inside hashed manifest validation and inventory in result
  JSON. Do not backfill old records. Legacy builds reproduce their own results.
- Experimental paper folds reject incompatible versions and changed published
  prefixes. No public paper workflow or recovery guarantee. Historical replay
  reads recorded checkpoints, including final positions.
- Use an explicit cache-validated experiment and existing Lab controls for first
  use. No new dependencies. Discovery is bounded and never a coverage promise.

## Synthetic geometry overlays, 12 December 2026

- Preserve production resistance detector/benchmark versions and synthetic truth;
  attach separate candle-only formation events with frozen anchors, availability,
  effective ATR/bar thresholds and deterministic quality, never probability.
- Keep the shared chart-coordinate SVG architecture; solid clipped subpaths have
  no sampled circles. Only explicit forming boundaries are dashed. Relevance and
  independent controls are presentation-only; exports retain every snapshot.
- Experimental triangles, wedges, channels, levels, directional lines and reversal
  morphology are not catalogue conformance or real-market accuracy. Flags and
  pennants remain unsupported without pole validation. No dependency/provider call.

## Chart series styling, 12 December 2026

- Presentation-only series colours derive from indicator name, canonical
  parameters and output, independent of list order, timeframe, pool or session.
  One registry serves Lab and Replay, including visual studies and legends.
  Explicit custom styles win; no preference/store migration, dependency or
  calculation change. Dark/light chart variants are tested, not a new app theme.
  Optional Bollinger fill defaults off and draws below candles at 6% opacity.

## Marketing research site, 12 December 2026

- GSAP 3.13.0 is pinned for the marketing-only hero timeline, chart/ridge reveal,
  count-up metrics and one reversible ScrollTrigger progress stroke. Imports are
  client-only and lazy; site copy and chart data render complete without motion.
  No image-generation dependency or generated financial-result art was added.
- The owner clarified the marketing brand is Strategy Labs. Keep the in-product
  workspace label Strategy Lab so the live preview continues to match the actual
  application. No operational app-wide rename is included in this marketing task.

## AI strategy workflow, 11 December 2026

- 12 December continuation: engine 0.8.1 bounds repriced entry quantity by both
  its approved quantity and fillable notional divided by actual fill price.
  Fees/cash/ledger use the actual bounded quantity; fractions are not clamped.
  Changed fills require a version bump. Reproduction refuses other engine
  versions without recomputing or rewriting stored runs. Use the original build
  for historical execution; no legacy engine emulation or data migration added.
  The original 0.8.0 replay oracle file remains unchanged and its unaffected
  numerical outputs are compared after normalising only the version field.

- 12 December continuation: Lab extracts safe saved run metadata independently
  from visual editing limits, then projects studies from the canonical document.
  It shows the complete saved rules rather than an incomplete flat AND summary.
  Valid partial projections remain usable; backend risk and warm-up checks still
  decide execution. No assumptions are silently substituted for invalid metadata.
- 12 December continuation: failed Git status is unknown provenance, never a
  clean commit. Allocation identity tests supply fixed code provenance to isolate
  allocation from external subprocess timing. Run proxy maps internal contract
  status 0 to HTTP 502 rather than constructing an invalid HTTP response.

- 12 December: public history recovery inspects server-cache availability and applies
  an exact UTC range only on explicit choice. `builder/v1.history_window` stores
  run metadata separately from canonical rules. Availability is not eligibility;
  validation still requires provenance, full boundaries, warm-up and clean bars.
  Operator ingestion remains private. No new dependency or provider fetch.
- 12 December: synthetic benchmark 1.0.1 matches acceptable timing and geometry
  before diagnostic nearest-time candidates; unmatched unlabelled background stays
  unscored. A competing-prediction regression pins one TP and one FP, not a missed
  target. Production detector inputs and results are unchanged.

- 12 December: the complete validated `strategy/v1` document is authoritative.
  `builder/v1` is an editing projection plus local run/chart metadata, never a
  replacement for preserved engine expressions. Explicit JSON application is
  atomic; pending text blocks save/run and is never auto-applied. Nested groups,
  NOT, lag, between, optional exits/sizing and coarser operands remain valid and
  preserved, with unsupported structural controls read-only and path warnings.
  Supported field edits patch the document, not reserialise an incomplete form.
  Saved metadata marks `preserves_document`; legacy flat saves retain a semantic
  drift guard. No dependency or engine/risk-limit changes. JSON carries rules only.

- Python `Strategy` and the indicator registry remain authoritative. Generate
  the AI specification and drift-test it. No second engine, new dependency or
  database migration is needed for this slice.
- Risk and execution costs remain separate run assumptions. AI/import changes
  rules only, after explicit review. Unrepresentable logic is refused, not
  flattened. Flat ANY joins the existing visual ALL control.
- AI requests go directly from browser to the approved provider. Hosted endpoints
  stay pinned; other OpenAI-compatible hosts require Custom. No backend AI proxy,
  automatic save/run or telemetry. Messages remain memory-only.
- Optional persistence uses AES-GCM with random non-extractable 256-bit keys and
  fresh 96-bit nonces in IndexedDB. Both key and ciphertext live in the browser
  profile. This is not an XSS/profile-theft defence, passphrase lock or recovery
  mechanism. No credential localStorage writes.
- This slice is non-streaming, bounded and cancellable. Constrained JSON output
  and persistent version history are follow-ups, not claimed delivery.
- A credential posted in chat is exposed: advise rotation and test only with a
  replacement entered directly in the browser. Never reproduce it in source,
  commands, screenshots, logs or verification notes.
- User-authorised live tests load the dedicated AI_TEST_API_KEY from ignored
  web/.env.local without displaying it. Xingchi browser requests were unreadable
  and preflight returned 403 without CORS permission; do not proxy or disable
  browser security. Do not infer key validity from a preflight failure.
- Explicit live retry confirmed Xingchi has retired Chat Completions and rejects
  Responses access from scripts, SDKs and third-party chat clients. Respect this
  provider policy: no approved-client impersonation or proxy workaround. Responses
  support alone cannot make this host compatible with the browser-direct Copilot.

## Price action specification library, 11 December 2026

- Use Strategy Labs naming and the existing Python/Pydantic domain, with generated
  portable JSON Schema and Markdown. The library does not register pattern
  conditions or change `strategy/v1` hashes. All catalogue definitions remain
  specification-only pending conformance/integration gates. No new dependency.
- Structural confirmation differs from observed directional trigger. Contrary
  breaks of confirmed formations remain events, not erased by a directional
  thesis. Equal-pivot labels use diameter <=eps, distinct from zone half-width.
- Record full-page versus search-excerpt provenance and research gaps. Numeric
  defaults are engineering hypotheses, not literature claims. No calibrated model,
  trade probability or external inference is established by the library.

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

## Splits, cost sensitivity and portfolio runs, landed 5 Dec

121. The three splits partition one continuous run; they do not restart the engine at a boundary. A position opened in training is still open in validation, and this is where a restarted run would flatter the holdout by letting every segment start flat. A trade belongs to the segment its exit falls in, because that is when its PnL is realised, and fees, slippage and financing are attributed with it.
122. A segment with fewer than `LOW_CONFIDENCE_TRADES` trades is labelled low confidence rather than hidden or merged. The rulebook already treats a small sample as a fact to report, and dropping a segment would make the split look tidier than the run is.
123. Split cuts are clamped so three non-empty segments always exist, and a run under three bars is refused with a reason. A proportional cut on a short run with a skewed split used to leave the validation segment empty, which reported a divide by zero instead of "this run is too short".
124. The split percentages live in the manifest's `validation` document and in the result payload. `reproduce` reads them back through `SplitConfig.from_document`, so a replay splits exactly as the stored run did instead of falling back to today's default.
125. `holdout_evaluations` is the number of entry decisions evaluated inside the holdout of that run. It is deliberately not named `oos_evaluations`: the framework reserves that name for the cross-run peek counter (a strategy changed after seeing a holdout result), which needs run history and would be a lie if a single run reported it. The per-segment field is `entry_signals`.
126. Cost sensitivity replays the same run through `CostModel.scaled`, which multiplies fees, the flat network fee and both slippage components. The participation cap, a liquidity snapshot and the dead-pool haircut stay unchanged, because they decide which orders exist rather than what those orders cost; scaling them would answer "does this survive a different order size" instead.
127. Every run is replayed at 1x and 2x costs by default, so a run costs `len(multipliers) + 1` engine passes including its own. That is affordable offline and the 1x row doubles as a determinism check: its `result_hash` must equal the run's own hash.
128. Portfolio runs go through `engine/runner.portfolio_run` and the same `_record` path as a single pool, so the manifest format cannot drift between them. The allocation document records `mode`, the sorted `pool_ids`, the declared `order` and a `symbols` map, and `reproduce` dispatches on the stored mode rather than the pool count, because a one-pool portfolio run has its own code path and must replay through it.
129. Decision 89 is superseded: the CLI now accepts repeated `--pool`, `--policy`, split shares, `--sensitivity`, the market model and leverage flags, and an `--equity-csv` export beside the trade CSV. A run the engine refuses (spot with a short strategy, for example) prints one plain sentence and exits 2, not a traceback.

## Web lane, started 5 Dec

130. The frontend direction, stated before the first line of UI code: for a Solana trader testing a leveraged setup on long-tail DEX pools, including the ones that died; the screen must make obvious whether the leverage survived, with funding and liquidation beside the return rather than in a footnote; one dark green surface, one lime accent reserved for the primary action and the equity line, and liquidation gets its own fourth semantic treatment (amber hatch) so it is never read as an ordinary loss. The palette is the Phase-3 token set already in `AGENTS.md`. Typeface: Instrument Sans, variable, self-hosted through `next/font`, chosen for a contemporary grotesque with distinct g and a shapes and clear tabular figures, instead of the Inter or Geist default. Hierarchy comes from size and weight, not from a second display face.
131. `web/` speaks to a contract it owns until the backend exposes HTTP. The contract is not a sketch: it is strict zod, parsed at every boundary, and the fixture test fails when the engine renames a field. `web/BACKEND-REQUESTS.md` is the request list, not a wish list, and every route in it says which screen it blocks.
132. Real field names win over the brief's names: `maintenance_margin_pct` and `borrow_rate_bps_per_day` stay as the engine ships them. The UI divides a percentage by 100 for display only and never sends a derived value back. Funding and borrow stay separate numbers: the engine's `financing_usd` is borrow interest, and the placeholder funding accrual carries `source: "modelled"` because no historical pool funding series exists.
133. Perp rows that the engine does not emit yet (`positions`, `funding_accruals`, `liquidations`, per-bar margin, per-trade leverage and liquidation price, the perp metrics) are optional in the contract and supplied only by fixtures. Each such document carries `_proposed: "placeholder, not engine output"`, and a missing value means "not reported", never zero. Entirely real engine rows are required, so a rename fails the build.
134. Fixture provenance is enforced by regex, not by trust: every fixture carries `synthetic, generated YYYY-MM-DD by <script>`. The generator runs the real engine against deterministic synthetic candles in a throwaway database, and it refuses to write a scenario that does not demonstrate the feature it is named after.
135. The API client is server-only. Browser code calls the app's own `app/api/*` routes; the client reads fixtures from `web/fixtures` by default and `API_BASE_URL` when the mode is `live`. The CoinGecko key never enters this package, and the fixtures mode can never place an order because no such code path exists.
136. `RunSummary.leverage` and `PaperSession.leverage` are non-negative rather than floored at 1, because the participation cap fills part of an order on a thin pool: the real fixtures include 0.78x and 0.35x effective. The Lab shows requested leverage beside effective leverage, since hiding the difference would overstate what the pool could absorb.
137. A liquidation price is null at or below 1x, because a fully funded position has none. The UI shows "not applicable" rather than a price of zero, and `distance_to_liquidation` is null for the same reason.
138. The split config inside `splits` stays camelCase (`trainPct`, `validationPct`, `outOfSamplePct`) because `SplitConfig.document()` emits it that way. The rule remains camelCase for the strategy DSL and snake_case everywhere else; a mirror of the wire beats a tidier invention.
139. Hugeicons (`@hugeicons/react` with `@hugeicons/core-free-icons`, free stroke-rounded) is the icon set, so icons share one optical weight with the type instead of mixing emoji or two libraries.

## Live CoinGecko data, landed 5 Dec

140. A creation window is sent to the megafilter as a pool-age band (`pool_created_hour_min` and `pool_created_hour_max`) rather than reached by paging from the newest pool. Solana creates about 43,000 pools a day: the 100 newest spanned 198 seconds, so a 90-day-old window sits roughly 195,000 pages back and would spend the whole call budget on one command. Age is a fact about the past, so the band keeps every pool created inside the window whether it trades today or not, and the exact epoch bounds are still applied locally because the API rounds to whole hours. Decision 71's paging rule still holds for an open-ended window; it cannot reach a closed one.
141. The client requests and stores only settled bars, meaning `ts + timeframe + 15s <= now`, and drops any row an API page returns beyond that. A backfill at 01:07 would otherwise cache the 01:00 hourly bar while it was still forming, and `ON CONFLICT DO NOTHING` would keep that partial bar forever, so every later backtest would read a close that had not happened. A bar that closes exactly at the grace boundary counts as settled. Residual risk: a bar the API publishes later than one full bar period after its close would be recorded as a gap rather than asked for again. Pool OHLCV is published within seconds of the close, and the gap counter shows the hole rather than hiding it.
142. Coverage ends at the last settled bar, not at wall-clock now, and a request whose whole range sits inside the forming bar makes no call. Those two rules make "a second seed makes zero calls" true on live data and not only under a frozen test clock, while the next run still asks for any bar that closed since the last one. Measured on 5 Dec: four pools at 15m over 90 days, first run 18 calls and 5,950 bars (fewer pages than the 36 estimated, because dead pools stop trading), second run 0 calls and 0 new rows. A margin portfolio backtest on those bars replayed exactly from cache, splits and cost sensitivity table included.


## UI rebuild, 6 Dec

143. `@web3icons/react` (pinned 4.1.26, MIT, published 17 Nov 2026) supplies the token and network marks, so a pool is identified by the same Solana, USDC, JUP or POPCAT logo a trader already knows instead of a coloured initial. The library does not carry BONK, WIF, MEW or SLERF, so `TokenIcon` falls back to a two-letter tile for those rather than borrowing a lookalike logo: a wrong mark on a financial screen is worse than an initial. `TokenPair` renders base and quote side by side, never overlapped, so both stay legible at 12px.

## Live data, second pass, 7 Dec

144. The pool-age band sent to the megafilter is rounded inward to whole hours, not outward. The API answers in whole hours, so an outward-rounded band returns every pool from the partial hour beyond the window's newest edge: about 1,800 pools at 43,000 a day, which is 90 pages, and a capped universe spends its whole page budget there and selects nothing. That is not hypothetical. A closed 10 to 20 day window returned zero pools for 3 calls on the first live attempt, and every one of the 60 pools fetched sat in that leaked hour. Rounding inward costs at most the partial hour at each edge, and those pools remain inside the window for any later pass that widens it. A window narrower than one hour has no representable band and is refused before a call is spent, on the dry run as well as the live one. The September universe is unaffected because its bounds were whole hours already, so its hash still holds.

## HTTP API, landed 7 Dec

145. `POST /api/runs` runs synchronously and answers `{run_id, status: "succeeded"}`. A single-pool run over a few thousand bars takes well under a second and a 23-pool portfolio takes a few seconds, so a job queue would add a state machine, a worker to supervise and a way for a run to be half-created, in exchange for nothing the screens need. `GET /api/runs/{id}/status` exists because the client asked for it, and it reports `succeeded` for any stored run.
146. The request's `leverage` and `direction` decide the account: spot when `leverage == 1` and `direction == "long"`, cross-margin otherwise with `max_leverage = leverage` and `allow_short = (direction == "both")`. A supplied `risk` document is merged over the shipped defaults and then those three fields are overwritten by the request, so there is one number and one source, and the manifest records the effective values rather than what the ticket claimed.
147. Three requests are refused instead of being quietly changed, because each would otherwise run a different experiment than the one the user asked for: `direction: "short"`, since the DSL has no short-only entry and the engine always evaluates the long group; `margin_mode: "isolated"`, since only cross-margin is modelled; and `label`, since no column stores it and accepting it would drop what the user typed. `direction: "both"` without a `shortEntry` group is a validation error on `strategy.shortEntry`.
148. An unknown field in a supplied `risk` or `costs` document is a 422 naming `risk.<field>`, not a dropped key. `RiskConfig` and `CostModel` remain the only validators of their own fields: the request model carries a plain mapping and the API overlays it on `risk_config_document(RiskConfig())` before validating, so a second copy of twenty thresholds cannot drift from the first.
149. The API's error body is the contract's `{"error": {code, message, field_errors}}` for every failure, including FastAPI's own validation errors, which are rewritten to drop the `body` prefix and join the location with dots. A screen that receives `{"detail": ...}` cannot say which field was wrong.
150. `/api/health` reports `mode: "live"` unconditionally, because this service only ever reads the real cache; there is no fixture mode to switch into. `status` is `degraded` when a database probe fails and `ok` otherwise, and the probe opens its own connection so an unavailable database is reported rather than raised as a 500.
151. `RunSummary.leverage` is the configured maximum from the manifest, not a realised average. A 3x run that never borrowed reports 3, and the borrowing it did do is visible in `financing_usd` per trade. The web contract's comment says "effective leverage at entry", which the engine does not store per run; when the Lab needs it, it becomes a metric rather than a guess made in a route.
152. `universe_id` on a summary is resolved by pool set, and only when exactly one frozen universe holds exactly those pools. A run hashes its pools its own way, so its `universe_hash` is never the universe's hash; the pool set is the honest link, and two identical universes leave the field null rather than picking one.
153. `/api/runs/{id}/risk-events` returns `state: null, events: []` and `/api/runs` reports `anchored: false, anchor_signature: null`. The engine writes no risk events yet and nothing has been anchored, so both answers state that instead of inventing an `ACTIVE` state or an optimistic flag. M6 and M7 replace them.
154. The runs list reads its numbers with `json_extract` on the stored result and parses the split table on its own, so listing twenty runs does not deserialise twenty full result documents. `RunStore` grew `RunRow` and `list_rows` for this; the detail route still returns the stored result verbatim.
155. A CSV export is built from the stored payload, not by re-deriving from a `BacktestResult`, so an export cannot disagree with the run it exports. `report.trades_csv_from_payload` and `equity_csv_from_payload` are the shared builders and the CLI keeps its `BacktestResult` entry points as thin wrappers.
156. Equity is downsampled by keeping every n-th real bar and always the last one. Averaging buckets would draw a peak the account never had, which is the one thing a marked curve must not do.
157. The API opens one SQLite connection per request with `check_same_thread=False`. FastAPI may resolve a dependency on one worker thread and run the endpoint on another, and the two never overlap, so nothing is shared concurrently; a pooled global connection would be shared concurrently and is not safe.
158. Reference documents carry a `provenance` string instead of the `fixture` marker the web contract requires, because the candles are real CoinGecko bars. This is the one outstanding contract mismatch on the read routes, alongside the portfolio `allocation` document's `declaration` and `symbols`, both of which the manifest needs; `web/BACKEND-REPLIES.md` states both with the suggested schema change.

## Halt state machine, landed 7 Dec

159. Four controls, one state machine, evaluated at each completed bar's close: the daily loss limit, the weekly loss limit, the drawdown ladder and the liquidation check. The day and week anchors are the first bar the run observes at or after 00:00 UTC, not literally midnight: the cache holds bars, not ticks, and a run that starts mid-day would otherwise have no anchor at all.
160. `DRAWDOWN_HALTED` fires at `max_drawdown_pct`, not at the ladder's zero band. In the shipped profile the two coincide at 10%, and halting on the configured number means the limit a screen prints is the limit that fired. The ladder stays the budget scaler and reports each step down as a warning event.
161. A halt blocks new entries and nothing else. Stops, targets, trailing and the forced pool-ended exit all run normally, and no position is force-closed, because `flatten_on_halt` is off in the shipped profile. A signal that fires while halted is recorded as an intent with `skippedHalted`, so the log shows the trade the account refused instead of a strategy that looks silent.
162. `DAY_HALTED` clears at the next UTC day, `WEEK_HALTED` at the next UTC week, and `DRAWDOWN_HALTED` never clears in a backtest, because the rulebook requires an explicit rearm and there is nobody to ask. A clear is itself an event, so the last event always carries the state the run ended in.
163. Risk events are stored in the `risk_events` table beside the run and are not part of `result_payload` or `result_hash`. The payload's shape is a contract with the dashboard, which rejects an extra key, and the events are a deterministic function of the equity curve and the risk hash, both of which the hash already covers. `reproduce` still recomputes and compares them and reports "the result is identical but its risk event log is not" when they drift.
164. The risk check runs after the exits and financing and before the close-phase entry decision, using the equity this bar produced. That ordering is what lets a breach block the entry signalled on the same bar rather than the next one.
165. `STALE_FEED` and `KILLED` are not implemented in the backtester. A backtest has no live feed to go stale and no operator to press stop, and `max_simulated_loss_usd` is not a config field yet. Paper trading is where both belong; the state enum and the event vocabulary already carry them.
166. `ENGINE_VERSION` is 0.8.0. The demo portfolio was re-run under it: 54 trades, return -1.25% and max drawdown 2.18%, byte for byte the same numbers, a new hash `714c03a61abf`, and no halt fired. The participation cap keeps notional small enough that a 1.5% daily loss is unreachable on these pools, so that absence is the capacity finding rather than a gap in the controls. The CLI (`run_6b3af3662526a887`) and `POST /api/runs` (`run_b3c25abe06342d5a`) produced the same result hash, so the two entry points still agree at the new engine version.

167. The kill switch lives in the engine as `BacktestConfig.kill_at_ts`, not in a paper-only wrapper, so a paper session and a backtest share one fold and a replay is the same call. It is deliberately absent from `result_hash`: a kill is an input to a session, not a property of the strategy, so a stored run replayed without it keeps its hash.
168. A kill exits through the normal exit cost, not `forced_exit_price`. The dead-pool haircut is for a pool that stopped trading, and an operator pressing stop is not that. It fills at the next available open and never at a price the bar did not offer, and a pool with no bar at the kill bar leaves on its own next bar.
169. `KILLED` is terminal inside the fold. `RiskMonitor.observe` returns early once killed, so a later daily or ladder breach cannot overwrite the state that caused the flatten, and an entry staged at the previous close is dropped rather than filled at the kill open.

170. A paper session's bars are a snapshot in `paper_bars`, not a view over the shared `candles` table. Re-seeding the cache for the demo must not rewrite a session that is already running, and a session that replayed differently after a seed would be the one thing the replay badge exists to rule out.
171. A tick replaces the session's trades, equity and risk log wholesale inside a savepoint rather than reconciling a delta. The fold is pure and deterministic, so recomputing is the same function the backtester runs; a delta would need its own parity proof and would be the more likely source of a duplicate.
172. The fold chooses the single-pool or the portfolio path from the session's declared pools, not from how many have bars at that tick. Choosing by what has bars would let a pool going quiet move the session onto a different code path and back.
173. Pause stops the session ingesting new bars rather than vetoing entries inside the fold, and on resume the bars it missed are caught up and folded. That is a narrower claim than "pause stops new entries": a position opened during the pause is managed by the catch-up, which is what would have happened in the market. The alternative, another engine input that blocks entries from a timestamp, is recorded here because it is the right thing to add if a judge expects the stricter behaviour.
174. A killed session stays in the worker's set until its flatten has landed, which is the first bar at or after `kill_at_ts`. Killing is not the same as stopping: the position must still leave at a price the market offered.
175. The stale feed is decided from the age of the newest stored bar against twice the base timeframe, and reported at read time as `STALE_FEED`. The engine never sees the network, so it cannot know the feed died; putting the judgement in the fold would be a lie in the hashed result.

176. Creating a paper session copies the closed bars the cache already holds and folds them once, with no network call. A public create that fetched thirty days per pool would let anyone spend the Analyst key, and the demo already has the bars. Keeping a session current is the worker's job, not a request's.
177. `sync_session` filters out any bar that is not settled even though the client promises only settled bars. The session's snapshot is the thing a replay is compared against, so it must not depend on a promise made three modules away.
178. `GET /api/paper/sessions/current` returns a killed session rather than 404. The screen watching it has to show the flatten and the replay badge; a later session supersedes it by `started_at`.
179. Open positions are reported by the engine on `BacktestResult.open_positions` and stored per session, not added to `result_payload`. A stored run's payload is a strict contract with the dashboard, and an open position is already described by the trades plus the final mark.
180. The replay hash covers trades, equity and the risk log, not lifecycle events and not positions. Events are a record of ticks rather than of the strategy, and positions are a view of the last mark that the equity curve already carries.
181. A paper document reports `funding: model none` and a separate `financing_accrued_usd`. A pool-margin account has no funding payment, so reporting a zero funding accrual would be a number nobody computed; borrow interest is real and is reported under its own name.

182. A Protocol over a request model declares its members as read-only properties, not as variables. Both request models are frozen, and whether mypy accepts a frozen pydantic model as a mutable member depends on the pydantic plugin version: CI resolved a different pydantic than the local venv and refused all four call sites with "expected settable variable, got read-only attribute". A read-only property in the Protocol is satisfied by an attribute under every version, and the failure is reproducible locally by running mypy without the plugin, which is now the check to run before blaming the code.

183. The sign-in flow accepts only the bytes the server issued. A nonce row stores the exact message text, and verification looks it up by that text before it checks anything else, so an edited domain, address or expiry is refused as unknown instead of being parsed leniently by a second implementation of the message format.
184. A failed signature does not burn the nonce; a successful one does, in the same transaction that creates the session. Burning on every attempt would let anyone lock a legitimate signer out of their own five minute window by posting garbage first, and the nonce is unusable after one success either way.
185. `GET /api/auth/session` answers `{address: null, expires_at: null}` rather than 401. A screen has to render a signed-out state, and a 401 there would turn an ordinary first visit into an error path.
186. Session tokens are random, stored as sha256, and delivered in an httpOnly SameSite=Lax cookie. Signing in proves an address and grants nothing else: there is no route that moves value, and the writes it unlocks are the ones that belong to that address.
187. `cryptography` is the one new dependency, for ed25519 verification only. A hand-rolled curve implementation would be the single worst place in this repository to be clever, and `cryptography` is audited, maintained and does not run an install script.

188. An anchor memo carries the run id prefix and the first 32 hex characters of the result hash, and nothing else. The strategy, the account model and the pool list stay off chain: a transaction should publish nothing a user would not put in a screenshot, and the memo only has to be enough to find the run again.
189. The memo program is v2, `MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr`, confirmed on 7 Dec against the Solana cookbook and the memo program's own documentation rather than recalled. The v1 id exists for legacy transactions and is not used.
190. `confirm` reads the transaction back from the node before storing anything, and stores the signature only when the memo is the run's expected memo. A stored anchor is therefore a confirmed fact; a client that claims success without a transaction cannot create one.
191. `prepare` and `confirm` require a signed-in address, because an anchor is a public statement attributed to a wallet. `verify` is public: a proof page whose answer depends on being signed in is not a proof page.
192. A cluster the deployment is not configured for is refused rather than pointed at a public RPC endpoint. The outbound allowlist names the configured node, and a request that silently reaches a host nobody allowlisted is how a demo becomes a proxy.
193. `reproduce` now compares the whole stored result document, not only the hash and the derived tables. The hash covers the trades, the curve and the ledgers, but a stored document can be edited in a field the hash does not cover, and "the engine still produces this hash" is a weaker claim than "this is the document the engine produced". `first_divergence` returns None when the documents agree, because a hash covers fields the payload does not carry, so "no named divergence" has to be expressible.

194. Rate limits live in one middleware with a declared table, not on individual routes. A limit attached to a route is a limit the next route forgets, and the table states the intent in one screen: six a minute for a run or a paper session, ten for an anchor or a verify, thirty for any other write, three hundred for reads.
195. Limits are keyed by client address and path, and `TRUST_PROXY` is off by default. Behind a proxy every request looks like the proxy, so the first `X-Forwarded-For` entry becomes the key only when the operator says a proxy is there; trusting it unconditionally would let any client choose its own bucket.
196. The counters are per process. One uvicorn worker is the deployment, stated in the Dockerfile, the compose file and the runbook, so a second replica is a change someone makes on purpose rather than a limit that quietly doubles.
197. The image runs as an unprivileged user, keeps its database on a volume, exposes a health check and ships one worker process. CI builds the image and probes `/api/health` inside it without a key, because this machine has no Docker daemon and an unbuilt Dockerfile is a guess.

198. An anchor is attributed to the fee payer the node reports, not to whoever calls `confirm`. The caller must be signed in as that wallet, and the row is written once per run and cluster: overwriting it would let a second caller take the attribution and erase the first timestamp while the verify page still said `match: true`, because it checks the run rather than the payer.
199. A paper session belongs to the wallet that started it. Creating one needs a sign-in, a wallet gets one live session at a time, and pause, resume and kill are refused for anyone else. A terminal kill switch behind no authentication is a public way to end someone else's demo, and AGENTS 4.4 already said control endpoints are authenticated.
200. The rate limiter keys on the matched route template, not the concrete path, and `_matches` compares segment counts exactly. Keying on the path gave every run id its own bucket, which turned a limit on an expensive recompute into a limit per object and handed an attacker the corpus for free from the public list routes; a prefix match made a longer path fall into its parent's bucket, so the tighter rule never applied.
201. Request bodies are capped at 256 KB, `pool_ids` at ten, and a rule tree at eight levels and sixty-four members. A strategy document is a few kilobytes; without the caps one request could hold a worker for its whole duration or reach Python's recursion limit inside validation and answer 500 instead of 422.
202. Non-finite numbers are refused at three layers: the request models (`allow_inf_nan=False`), the two config dataclasses, and the write to the store (`allow_nan=False`). Python's JSON parser accepts `Infinity`, so a threshold of infinity passed every `>= 0` guard and reached the engine; stored, the literal breaks SQLite's JSON functions, which would have made the whole runs list a 500 for every client until someone edited the database by hand.
203. A paper session snapshots a thirty day window rather than every bar the cache has. The window is what the screen folds, and a public create that copied the whole series wrote tens of thousands of rows per request.
204. `connect(read_only=True)` now opens a genuinely read-only connection and the health probe uses it, so a liveness check cannot create or migrate the database it is measuring. The schema is applied once in a lifespan at boot, which is also what makes a fresh volume report healthy.

205. `vwap` is a rolling window over the typical price, `(high + low + close) / 3`, weighted by volume, and it publishes `None` for any window whose total volume is zero. A cumulative session VWAP would need a session boundary the engine does not define for a 24/7 pool, and a zero-volume window has no weighted average at all, so returning zero or carrying the previous value forward would both be a fabricated price.
206. No indicator gets an incremental state machine. The paper worker folds the full stored series on every tick (`paper/fold.py`), so a second, streaming implementation would compute the same numbers down a different code path: dead weight today, and the one place a chart and a result could quietly disagree tomorrow. The registry keeps `BATCH_ONLY` and refuses an `INCREMENTAL` spec that has no `update()`, so the claim cannot be made without the code. If a later cost budget forces streaming, the state machine lands with a bit-for-bit parity test against the batch output before any spec is switched over.

## Animated Backtest Replay plan, 7 Dec

These are planned boundaries from the R1 audit, not claims of implemented replay.

207. Replay is a presentation of the existing full deterministic fold, with optional observation at its actual decision points, not a second engine or repeated prefix backtests; terminal prefix closes would otherwise change the recorded outcome.
208. Replay evidence has its own versioned, immutable sidecar and integrity identity, outside legacy result/manifest hashes. Old source documents remain untouched. Recorded and verified reconstructed traces are distinct, and unsupported historical builds or missing/mismatched candles remain unavailable.
209. A dedicated `/runs/[id]/replay` route keeps the existing shell and lightweight-charts. A persistent chart receives reached candles and recorded indicator/event evidence only, with no future fills, target guesses or final metrics in the active historical view.
210. Replay GETs read existing bounded artifacts only and spend no data quota. Initial old-run preparation is operator-CLI-only; replay reads require ownership or a server-side public/demo allowlist. Source checksum verification, observed execution and sidecar capture use one consistent input snapshot.

## Chart anatomy reference, 9 Dec

211. Lab, Universe and Markets share the existing PriceChart renderer; replay retains its cursor-gated evidence renderer and transport while sharing OHLCV and pane-legend presentation. Volume sits beneath price on its own scale, selected oscillators are visible by default, and market studies remain explicitly visual-only and OHLC-only. No engine maths, provider requests or dependencies were added. The owner's numbered explanatory reference overlays are not shipped UI.

212. Replay unavailable descriptors accept null recorder, origin, final metrics and effective-input metadata because absence is an honest backend state. Ready descriptors still require these fields; no placeholder evidence is generated to satisfy the web contract.
213. Private replay authorisation gates controller actions rather than DOM clicks, so chart/equity keyboard navigation, the slider and pointer transport share the same revalidation path. Pause remains immediate. Polling, expiry and focus checks remain in place for already-running playback.
214. Replay browser loading currently retains full snapshots and refuses beyond 10,000 frames, 100,000 events, 32 MiB, 120 chunks or one MiB per chunk. No LRU/checkpoint performance claim is made until implemented and measured. Exact stored results remain readable when replay is refused.

## Keyless market catalogue, 11 Dec

215. Crypto catalogue ingestion defaults to `--access auto`: try the keyless public endpoint once, then use the configured key only for access, rate-limit or service failures. Explicit `--access keyless` never spends configured credits. Both paths remain operator-only; public chart reads are cache-only.
216. Catalogue responses are reused for 24 hours; identical historical coin OHLC requests reuse recorded raw responses for a year. Keyless attempts and cache reads remain in the ledger but do not reduce the configured paid budget. Exact hourly/daily coin OHLC remains on the configured API, not auto-granularity candles relabelled as daily.
217. CoinGecko Docs MCP confirms refusal codes 10005 (plan restriction), 10010 (Pro key/host mismatch), and 10011 (Demo key/host mismatch). This corrects decision 78's earlier interpretation. Sanitised CLI advice never echoes the provider error message or credentials. No new dependency was added.

## Historical visual builder, 11 Dec

218. `builder/v1` stores visual settings alongside the authoritative `strategy/v1` document using an additive SQLite migration. Save/reopen must preserve the pool, period, indicator settings and rule order; changing them never edits a stored run. No dependency was added.
219. Explicit dataset requests bind native timeframe, half-open UTC range, verified source and candle content through a fingerprint. Runs store immutable snapshot candles for reproduction after the shared cache grows. Unknown legacy provenance cannot be promoted to CoinGecko evidence.
220. Operator history imports plan 2/3/4/6/12 calendar months in bounded 180-day chunks. Public validation/search never imports or spends provider quota. Requests whose actual candles do not span the selected period are visibly ineligible, not silently shortened.
221. Pool ranking is an opt-in browse order, not a strategy-universe filter: non-stablecoin base symbols first, then descending observed 24h volume and liquidity maxima, then pool ID. It retains dead pools and stablecoin-quoted pairs. Symbol matching is disclosed as unverified classification and never token authenticity.
222. Builder previews call the backend indicator registry. Required numeric parameters without registry defaults receive explicit starting values in the form. One execution timeframe governs indicators and rules; inspection cannot change completed results. The form caps risk at the existing conservative two-percent heat ceiling rather than raising an engine limit and locks edits during saves.
223. A separate ignored `.next-builder` output permits bounded browser verification beside an existing dev server. ESLint excludes that generated output exactly as it excludes `.next`; source rules are unchanged. No package version or dependency was changed.

## Research continuation and replay admission, 11 December

- Private replay expiry is scheduled in at most 2,147,483,647 ms slices, rechecking
  the real deadline on each callback. Thirty-day guest sessions overflow native
  browser timers otherwise. Polling, action revalidation and fail-closed expiry
  remain authoritative. No dependency was added.
- A pending replay exit with reason `maxHold` and a recorded intent may have a
  null strategy signal, matching the existing engine trace. This is a holding
  limit, not an invented signal. Other pending actions still require signal
  evidence; immutable trace bytes and checksums are not migrated.
- Lab default UTC dates come from one server-supplied page-open instant so
  hydration across midnight cannot select two different default ranges.

## Market discovery and mint-bound history, 14 Dec

224. The supplied TSLA and SpaceX strings are token mints, not pool addresses. A mint searches for the pools that hold it, never for a pool of its own. Tesla resolves to the Raydium CLMM `TSLA / SOL` pool `13bqzHGwkap8E4R9J7XCiZCM3zi5jhHBzRp6jM3aef8J` (base `TSLAqBbv4CNCnzWFeB7LmydAyEiNMJtve7DYKLpdK4S`); the SpaceX xStock mint `Xs3oZwbHvqis4NYcf4YKWmEia2eC84wSiVrcYcTqpH8` is the base of the Orca `SPCXx / SOL` pool `CN32jwmQBFHM4NYrgkxefihRK8boR8M9n4RUBvgLe816`. Symbol matches in the cache are not treated as token authenticity.
225. `GET /api/research/pools` stays cache-only. Provider discovery is a separate authenticated `POST /api/research/discovery` behind a same-origin Next route, with one bounded query and page. A failed or blocked provider call is reported as a refusal and leaves the cached list untouched; nothing is substituted.
226. A discovery snapshot carries identity only: pool, DEX, pair, creation time and current volume, liquidity and price. It never claims a candle count, a peak or verification, and selection says "History not loaded" until the pool's own candles are loaded separately.
227. History identity binds the pool plus both token mints while the typed address still equals the selected pool. A different pasted address is not refused for carrying stale mints; the provider's own pool identity is checked and the loaded dataset must still match the address.
228. A cache miss is distinct from a filter exclusion. The response carries `hidden` (text matched, filters hid it) and per-rule `excluded` counts in a stable order, and the selector names both so an absent pool is never reported as nonexistent.
229. The verified-range shortcut is offered only for a clean range (CoinGecko provider, no gaps, no flags, at least the minimum). Otherwise the selector states the reason it is not offered and leaves exact dates to the user; a shortcut is never applied automatically.
230. The Lab refuses flagged candles and missing intervals outright. The API accepts incomplete coverage only with explicit partial consent and never in restricted mode, and a range that does not span the request is reported, never shortened.
231. Strict-run admission now requires verified provider history, at least 60 candles, warm-up for every rule, a content-bound fingerprint and matching actual dates. Partial consent is a client decision recorded in the request, not a silent provider repair.
232. The browser pass ran against an isolated SQLite cache with an empty provider key and loopback-only network, so it proves cache, refusal and layout behaviour, not a live discovery answer. No provider call was spent in this slice.
233. Coverage decides the window, not the request. The SpaceX Orca pool holds 2,184 verified hourly candles from 2026-09-13 17:00 to 2026-12-13 17:00 exclusive, so the requested three-month run is available there once history is loaded. The Tesla Raydium pool holds 532 hourly candles from 2026-11-13 with 188 gaps and 108 flagged candles, so the same window is refused rather than shortened or filled.

## Vercel services deployment, 15 Dec

234. One Vercel project, two services, declared in the root `vercel.json`: `web` (root `web`, framework `nextjs`) is the only public service, reached by the catch-all rewrite `/(.*)`. `backend` (root `backend`, framework `fastapi`) stays internal with no public rewrite. The auto-detected root `app` container service was dropped because the repository root holds no servable application, only script delegation.
235. There is deliberately no `/api/(.*)` rewrite to the backend. The Next.js route handlers under `web/app/api/` own the public `/api/*` paths, validate every response against the contract, and proxy server-side; a public rewrite straight to FastAPI would bypass cookie forwarding, the guest-session `set-cookie` relay and the origin/CSRF refusal. The browser never calls FastAPI directly, so no browser-side URL changed.
236. `web` declares one binding on itself, calling `backend` as `BACKEND_URL`. All backend calls resolve through `backendBaseUrl()` in `web/lib/api/backend-url.ts` with precedence `BACKEND_URL`, then `API_BASE_URL`, then the loopback default. Local development and tests that stub `API_BASE_URL` are unchanged. `BACKEND_URL` is injected by Vercel at runtime in functions only and must never be set in the dashboard or the repo.
237. The backend runs as a FastAPI function from `backend/server.py` (`entrypoint: "server:app"`), a thin shim that puts the `src` layout on the path and re-exports `strategy_lab.api.app:app`. The container fallback (a `backend/Dockerfile` reusing the root image's uvicorn command) was not needed: the shim imports and serves health checks locally. Switching runtime later is a `vercel.json` change only.
238. Deployment still requires external provisioning that no config file can supply: PostgreSQL via `DATABASE_URL` with `PUBLIC_ACCESS=true`, exact `WEB_ORIGIN` and `SIWS_DOMAIN`, and `SESSION_SECRET`, because restricted mode refuses to boot without them and SQLite does not persist on Vercel. The owner provisions Postgres and sets these in the Vercel dashboard. Env vars are shared across services in one Vercel project, so backend secrets will be present in the web service environment; nothing secret carries a `NEXT_PUBLIC_` prefix, so the browser still sees none of it.
239. Out of scope for this change, by owner decision: the paper worker (a long-running tick loop, not a request service) is not deployed to Vercel, and the restricted-mode router exclusions in `api/app.py` (paper, anchor, history and synthetic routers off) are unchanged. Anchoring therefore stays unavailable on the public deployment until that gate is revisited separately. Local verification: `vercel dev --local` detected both services correctly but this Windows machine cannot install the CLI builders (`EPERM` on symlinks without the symlink privilege), so binding injection is proven by unit tests and the local two-process path, not by a local Vercel run. Hosted verification remains part of DEPLOY-001.

## Pip share image and status pages, 15 Dec

240. One static 1200x630 card serves every route: `web/app/opengraph-image.png` and `web/app/twitter-image.png` (identical bytes), exported by Playwright from `docs/submission/graphics-source/opengraph.html` via `export-opengraph.mjs`. The card reuses the README banner world and canonical Pip wave defs, carries no URL, domain or repository text (owner instruction), and uses the marketing wordmark "Strategy Labs". `marketingMetadata` sets both images explicitly because a page-level `openGraph` without `images` drops the inherited root file image; verified live in the local production build after the fix (`/`, `/features` and `/lab` all render absolute og:image and twitter:image when `SITE_URL` is set). Absolute URLs on the hosted deployment still require the owner to set `SITE_URL=https://strategy-labs.vercel.app` in the Vercel dashboard; the previous sandbox could not reach the live site to confirm its current value.
241. Pip is now a shared component (`web/components/brand/pip.tsx`, poses wave, rest, react and lean from the canonical lobes) used by the root loading, error, not-found and global-error pages, the new full-screen `global-not-found` (behind `experimental.globalNotFound`, so unmatched URLs such as `/bbv` render without the app sidebar; matched-route `notFound()` still renders the in-shell page), and the existing Runs, Strategies and Replay status pages with their copy and retry behaviour preserved. Animation follows the concept sheet (blink, wave arm, sprout sway, smile and laugh mouth, bob) and only runs under `prefers-reduced-motion: no-preference` without the site reduce-motion class. The root loading page is a fixed full-viewport screen. No `forbidden` or `unauthorized` files were added because nothing calls `forbidden()` or `unauthorized()` today; they would be dead code until auth gating exists. Also fixed in passing: Runs and Strategies error pages destructured a `retry` prop that Next never passes (it passes `reset`), so their Retry buttons would have thrown.

242. Correction (owner instruction, same day): the hosted deployment returns 404 for the plain `/opengraph-image.png` path (owner verified by direct open) while the same build serves it locally. Explicit image URLs were therefore removed from `marketingMetadata` and the root layout, and a static public asset approach was tried and reverted before commit, so Next generates the hashed file-route URLs at build time (`/opengraph-image.png?opengraph-image.<hash>.png`). Known consequence, verified locally on the earlier build: inner marketing pages that define `openGraph` without `images` lose the inherited file image under Next metadata merging, so `/features` class pages may carry no card until they spread the parent metadata in `generateMetadata`. The homepage and app routes keep their generated images.

243. Correction two (owner verified, same day): the hashed generated URL also returns the Next default 404 text on the hosted deployment, while the same build serves both URL forms locally. Root cause is therefore the routing layer in front of the Next app (root `vercel.json` catch-all rewrite to the `web` service) not delivering file-convention image routes; HTML pages pass through, image file routes do not. The earlier exclusion of explicit URLs is reversed: the card now ships as the static public asset `web/public/og-card.png`, referenced by `marketingMetadata` and the root layout, because public files are served by the filesystem layer before that rewrite. DECISIONS 242's merging consequence no longer applies to marketing pages, which again set images explicitly. The colocated `app/opengraph-image.png` and `app/twitter-image.png` files were deleted rather than kept as fallback, because the Next 16.5 precedence rules let a colocated file replace layout-configured images, which would have sent app routes back to the broken hashed URLs. Hosted verification remains owner-side because this sandbox cannot reach vercel.app.


## Access page account-service degradation, 15 Dec

242. When the backend is unreachable the auth proxy correctly answers 503, and reloading the page cannot fix a server-side refusal. The access page account section and the workspace shell wallet button therefore degrade instead of dead-ending: they state that sign-in is temporarily unavailable, that guest research works without an account, and that saved strategies and judge limits need the account service, then offer an in-place retry that re-checks access without a page reload plus a continue-as-guest link on the access page. No quota, tier or sample result is fabricated while the service is down, and the restricted-mode boot gate in DECISIONS 238 is unchanged. A live account service still requires the owner-provisioned PostgreSQL and dashboard env under DEPLOY-001; this change only makes its absence honest and recoverable in the UI.

## Backend on Render, web stays on Vercel, 15 Dec

243. The FastAPI backend moves to Render as a Docker web service from the root `Dockerfile` (Blueprint in root `render.yaml`, service `strategy-lab-api`, free plan, health check `/api/health`, single instance). The Vercel deployment of the backend service is retired: `vercel.json` now declares only the `web` service, the `BACKEND_URL` binding and the temporary `/api/health` rewrite are gone, and the web service reaches the backend through `API_BASE_URL`. The earlier Vercel deployment never answered at the edge, while the Docker image is the same artefact the local Compose workflow already runs. The paper worker stays out (commented Blueprint block) under the same gates as DECISIONS 239.
244. The image command now honours `$PORT` (`${PORT:-8000}` shell form, healthcheck likewise), because Render injects the port and the previous exec-form command hardcoded 8000. Local Docker and Compose set no `PORT` and keep 8000. `DATABASE_URL` stays a dashboard-supplied value rather than a Blueprint database reference: startup validation requires `sslmode=verify-full` on non-loopback hosts (`postgres.py`), which a generated Render connection string does not carry. Relaxing that validator for a managed database is a separate security decision, not taken here.
245. `.env.staging` is retargeted: backend block for the Render dashboard, web block for the Vercel web service with `API_BASE_URL` active (placeholder Render host) and `BACKEND_URL` unset. Verified locally: Blueprint parses (one service, secrets prompted via `sync: false`), `vercel.json` parses (web only), staging values parse into `Settings` with restricted mode on, and the `$PORT` command shape served `/api/health` 200 on an injected port against an isolated temp database. A Docker build was not run (daemon unavailable on this machine); the hosted Render build, boot against real PostgreSQL and the first cross-host call remain owner-verified under DEPLOY-001.
246. The staging domain is `strategy-labs.vercel.app` (plural), the Vercel project's production domain. The singular `strategy-lab.vercel.app` used in early staging values belongs to no project, which is why that host never answered. `WEB_ORIGIN`, `SIWS_DOMAIN` and `SITE_URL` now use the plural domain everywhere (`.env.staging`, `render.yaml`, Vercel production env). Vercel project env was also cleaned at cutover: the 24 backend variables were removed from the Vercel project, leaving `API_BASE_URL` (Render service URL), `API_MODE=live` and `SITE_URL` for the web service in production, plus `API_BASE_URL` and `API_MODE` in preview.
247. Supabase `verify-full` needs the Supabase root CA in the image. Boot reached Postgres TCP/TLS but failed with `root certificate file .../.postgresql/root.crt does not exist`, because the slim image has no such file and system roots do not include Supabase's private root. The public `prod-ca-2021.crt` (SHA-256 fingerprint `807025ad50d4ed219d2c9c7d299c004f824eb00cf7f65afef607d07b72e6cafa`, downloaded from Supabase's public S3 mirror and fingerprint-verified) is committed at `certs/prod-ca-2021.crt` and copied to `/app/certs/` in the image; hosted URLs select it with `sslrootcert=/app/certs/prod-ca-2021.crt`. `sslrootcert=system` was tested and rejected: certificate verification fails against Supabase's private root.
248. Supabase sessions default to `extra_float_digits=0`, which rounds double-precision output and silently breaks candle evidence hashes (23,597 of 23,612 migrated rows mismatched in their last digit). Storage and COPY were always exact; only read-out formatting lost precision. The pool configure hook (`postgres.py`) and the migration transaction (`migrate.py`) now request `extra_float_digits=1` (shortest exact output). Regression coverage: unit test on the configure statements plus an opt-in integration round-trip test. After this fix the mode-1 bootstrap committed cleanly (1,478 pools, 38,094 candles, 23,612 provenance rows, 4 universes, 100 market assets, 1,083 market candles), upgrade advanced the schema marker to 2, and the Render service booted live on commit `67d4d09` with repeat `/api/health` 200s in its logs. Staging deviation, owner-approved scope: the app still runs with the owner-equivalent pooler URL; provisioning the least-privilege `lab_api` runtime login and `runtime-grants.sql` from the migration plan remains outstanding before any production cutover. The first hosted boot and migration are verified; a browser-level web-to-API call from an unrestricted network is the remaining manual check.
249. A shared judge access code now gates the hosted tier. A fresh `SL-JUDGE-...` code (28 characters, generated locally and never printed in chat or logs) is set as `JUDGE_ACCESS_CODE` on the Render backend service and in the local `.env.staging`; `render.yaml` declares it `sync: false` so Blueprint syncs preserve the dashboard value. The code itself has no expiry: it stays valid until the env value is rotated or removed, which covers the 22 Dec judging milestone and beyond. Each redemption mints a 7-day signed judge cookie (`JUDGE_TTL_SECONDS`), and the judge allowance is the configured `BACKTEST_JUDGE_DAILY=12`. By explicit owner decision the code is published in `JUDGE_ACCESS.md` at the repo root, with a Judge quick start section in the README pointing judges to it; anyone who obtains the code therefore receives judge-tier admission until rotation, and rotation means replacing the env value and that file together. Verified: `judge_gate_enabled` parses true in restricted mode with the staging env, the markdown and env values match, the Render deploy of `08ddf29` is Live with clean logs, and the code value itself was never disclosed in agent output.
250. Hosted backtest caps raised so one to two month windows validate and run: `backtest_max_candles` 1000 to 6000 and `backtest_max_work` 50000 to 250000 (config defaults and `render.yaml`; the live Render env was updated via the API with the same values, verified to change only those two keys). Two calendar months at 15m is about 5,900 bars and at 1h about 1,460, both previously refused by the 1,000-candle hosted preview/run cap. The 90-day window cap and the 50s bounded-child timeout are unchanged and remain the real guards. Asset (coin) intervals stay native 1h/1d only: the verified CoinGecko coin OHLC range endpoint offers no 15m candles, and hourly bars cannot be subdivided, so 15m asset backtests are refused rather than synthesised.

## Performance slice, 16 Dec

251. Access checks are single-flight only. Concurrent `fetchAccess` callers (shell wallet button, Lab) share one in-flight request in `web/lib/auth/wallet.ts`; the slot clears on settle, so focus, midnight and post-sign-in refreshes still re-read the service. A short TTL cache was considered and rejected: the access response carries tier and quota decisions, which must not be cached beyond the request that produced them. Staggered island hydration can still issue a second check on the same page; that residual duplicate is accepted.
252. The pool listing page query materialises its matched CTE once and batches pool metadata into one `IN` query per 500-row chunk (`CandleCache.get_pools`), replacing one SELECT per row. Output was proven row-identical to the original query on eight cases (ranked, unranked, paging, status filters, text search, end offset) before the change, and the PostgreSQL statement translator passes both `AS MATERIALIZED` and bound `IN` placeholders through unchanged.
253. Research pool coverage computes candle evidence once per candle instead of three times (the Python `research_evidence` UDF rehashes the candle; the single value is materialised as a CTE with `AS MATERIALIZED`, which both SQLite and PostgreSQL support as an evaluation fence), and the handler pushes its search predicate into the coverage CTE so narrow searches hash only matching pools' candles. Full handler-response hashes are identical before and after on eight sandbox cases. Evidence is never cached across requests: provenance must reflect current candle bytes. Correction (17 Dec, pre-push review): the first implementation used a `LIMIT -1` derived table as the fence; PostgreSQL rejects negative limits with SQLSTATE 2201W, so that form would have broken research pool reads on the hosted deployment. It was replaced with the MATERIALIZED form before pushing, with output equivalence re-verified by direct JSON diff between the two forms. Hash comparisons across UTC midnight are not valid equivalence evidence for this handler because `pool_age_days` depends on the current date.
254. Two stale test expectations were aligned with deliberate behaviour changes made on 15 and 16 Dec, not with this slice: the builder e2e predicate now waits for `/api/research/pools` (the endpoint `a98d369` moved search to), and the load-runs unit expectations use the newest-100 envelope cap and concurrency 3 that `b2be836` introduced. Both files pass with the corrected expectations; no product behaviour changed in either case.
255. `@tanstack/react-query` was removed from `web/package.json`: it was declared but imported nowhere in the web app. Removal is install-time only and has no bundle effect.

## Market-agnostic reassessment, 24 Dec

256. Product direction supersedes Solana-only framing: Strategy Lab is a market-agnostic research platform and CoinGecko is the primary discovery and reference-data integration. Solana pools become one adapter behind a canonical dataset contract, not the product default. Audit pack: `docs/audit/2026-12-24-market-agnostic-reassessment/`.
257. Capability rule: discoverable, reference-chartable, candlestick-analysisable, backtestable, paper-capable and live-eligible are distinct states derived from stored coverage and validated rows, never from catalogue identity alone. The blanket `chart_only` asset flag is scheduled for replacement by derived capabilities in milestone M1. No asset is live-eligible today: no venue adapter exists.
258. Canonical dataset (`dataset/v2`, milestone M1): provider-independent `instrument_id`, candle open timestamps in UTC, volume null with a unit enum when unavailable (never a silent zero), explicit coverage and revision horizon. Coin OHLC values may revise for up to 2 days upstream, so coin datasets refetch a trailing revision window instead of freezing recent bars for a year. Adapters emit the contract; the engine consumes validations, not provider shapes. Reference-price series never fabricate OHLC bars.
259. Direction honesty gap recorded: `strategy/v1` requires a long `entry`, so short-only strategies are inexpressible in the builder and ticket (the ticket's short setting currently emits both entries). Milestone M2 introduces `strategy/v2` with an explicit direction declaration, per-direction entry/exit/stops/sizing and a reversal policy, dual-reading v1 documents without rewriting them. Hypothetical shorts on aggregated coin reference prices are not approved by this entry; coin instruments stay long-only until a borrowable-base model exists and the owner approves labelling.

## Owner approvals and basic tier, 24 Dec

260. Owner approved M1 (canonical instrument and capability dataset) as the next milestone, approved a labelled modelled mode for hypothetical asset shorts, and confirmed Twelve Data stocks/forex stay chart-only until a calendar and cost model exist. The hypothetical mode lands with schema v2 in M2: fixed reference slippage and a modelled borrow rate, stamped hypothetical in manifest, reports and UI, never presented as executable shorting. Until M2, coin instruments declare `short_model: hypothetical_reference` with `short_executable: false` and run submission still refuses shorts by name.
261. The judge-code gate UI is replaced by a basic-tier claim flow modelled on the Recut pattern (romeoonchain resources page): paste a post link, server verifies authorship against the owner X account (@unnamedcodes, env-overridable), the visitor attests they followed the account, and a basic-tier grant is issued to their wallet session. Basic daily limit is a new setting (`backtest_basic_daily`, default 12). Upgrade copy may advertise a future Pro tier from 20 USD/month; no payments exist yet.
262. Claim rules: wallet sign-in is required first (401 otherwise, matching restricted-mode identity). Grants persist in a new `basic_claims` table for 365 days and renew by re-claiming; `judge_grants` is untouched. The judge-code endpoint remains server-side but leaves the UI. The access code previously committed to the repo (`08ddf29`) must rotate in deployment env values; repo files carry no code after this entry.
263. M1 lands additively: `dataset/v2` fields (instrument identity, derived capabilities, revision horizon) sit outside the hashed v1 dataset identity, so stored fingerprints and December runs reproduce unchanged. Coin OHLC ranges inside the 2-day revision horizon use a short cache TTL; older closed ranges keep the long TTL.
