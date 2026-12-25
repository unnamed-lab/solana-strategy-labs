# ML data and evaluation

**Date:** 24 December 2026. **Builds on:**
[ML_CURRENT_STATE_AUDIT.md](ML_CURRENT_STATE_AUDIT.md).
**Architecture:** [ML_RESEARCH_AND_ARCHITECTURE.md](ML_RESEARCH_AND_ARCHITECTURE.md).

## 1. Data reality: what can actually be obtained

CONFIRMED from code, Docs MCP verification (24 December 2026) and local
measurement. Estimates are labelled with their basis; nothing here assumes
remaining credits (VERIFY in audit section 6).

| Source | Instruments | Native resolutions | History per call | Volume | History depth | Status |
|---|---|---|---|---|---|---|
| CoinGecko pool OHLCV | Solana pools (Raydium, Orca, Meteora index) | `minute` aggregates 1/5/15, `hour` 1/4/12, `day` 1 | 1,000 rows (`limit=1000`) | USD volume (quote) | Pool lifetime, max 6 months per call span, paged by `before_timestamp` | Production path (`ingest/client.py:910`) |
| CoinGecko coin OHLC range | Top-100 catalogue plus live search hits | `hourly`, `daily` only | 31 days hourly, 180 days daily | **Unavailable** (zero sentinel) | Analyst plan history from coin coverage | Production path (`ingest/client.py:536`) |
| CoinGecko WebSocket | Subscribed pools | 1s to 1d (incl. 2h/8h, REST-resampled only) | Streaming | Per update `v` | Live only | Display path; Demo plan excluded |
| Twelve Data | Stocks, forex pairs catalogues | Intraday intervals, 1 to 5,000 bars | 5,000 bars | Chart volume where provided | Plan-dependent (VERIFY) | Chart-only; backtests blocked (R10) |

Local holdings (measured, audit section 5): pool candles 38,094 (mostly 15m
across 32 pools, 1h across 5 pools); coin candles 1,083 (BTC 1h/1d, ETH 1d).
Catalogue: 100 crypto assets, zero stocks. Any ML dataset built before new
ingestion is therefore a **small-sample study**, and documents must say so.

Cold-cache call arithmetic from verified caps (estimates, basis stated):

| Dataset wish | Calls (cold) | Formula |
|---|---|---|
| 10 assets, 1h, 2 years | 240 | 730 days / 31 per call = 24 per asset |
| 10 assets, 1d, 2 years | 50 | 730 / 180 = 5 per asset (rounded up) |
| 1 pool, 15m, 6 months | 18 | 17,520 bars / 1,000 rows |
| 10 pools, 15m, 1 year | 360 | 35,040 bars / 1,000 = 36 per pool (rounded up) |
| Top-10 snapshot refresh (catalogue) | 1 to few | `/coins/markets` one page |

These are calls, not credits: a 200 costs one credit, errors cost none but
still count against per-minute limits (DECISIONS entry 33). The client
already enforces at most 400 requests per minute, concurrency 5, backoff
with jitter, single-flight dedupe and the soft/hard budget guard. Cache
coverage only lowers real counts; `fetch_log` decides missing intervals,
never stored-row guesses.

### 1.1 Missing providers (named, not pretended)

- **Stocks/equities:** no validated adjusted-price feed, exchange calendar,
  session, auction, split/dividend semantics (R10). Twelve Data chart rows
  cannot become training or backtest datasets until those semantics exist
  and are tested. `modellab/build.py:103-107` correctly refuses them.
- **Shorting venues for coin reference assets:** none exist; reference
  prices are aggregates, not borrowable bases. Shorts stay synthetic-margin
  on pools only, labelled as modelled semantics.
- **Order-book, trades-tape, funding, open interest:** not available from
  the wired endpoints. Features needing them must refuse, notProxy from
  candles. "Liquidity proxies" in this system mean trailing bar volume
  (pools only) and participation headroom, nothing more.
- **Longer coin history at fine resolutions:** coin OHLC offers hourly and
  daily natives only. Finer bases are refused, never substituted
  (`modellab/datasets.py:247-251`); 4h operands resample from 1h in-engine.

Without inventing data: if a feature needs an unavailable field, the
experiment refuses that feature (the zero-volume-sentinel refusal in
`modellab/features.py:125-131` is the pattern to generalise).

## 2. Versioned dataset and feature pipeline

### 2.1 Canonical identity and capabilities

The committed code binds datasets by content hash over provenance row
hashes (`modellab/datasets.py:165-199`, schema `ml-dataset/v1`): instrument,
kind, provider, timeframe, epoch-aligned half-open UTC window
`[window_start, window_end)`, bar count, expected bars, gap count, flagged
bar count, volume unit, candle hash, dataset hash. Gaps and flagged bars are
**counted and carried**, never repaired (audit DECISIONS entry 13 analogue
for datasets). Out-of-order, duplicate, misaligned, non-finite,
non-positive or OHLC-inconsistent bars refuse the snapshot
(`datasets.py:141-162`).

The dirty-tree canonical work adds provider-independent instrument ids
(`pool:coingecko:solana:{address}`, `crypto:coingecko:{coin_id}`) and
coverage-derived capability facts (`discoverable`, `backtestable_intervals`,
`volume_available`, `short_model`, `paper_capable=false`,
`live_eligible=false`) in `ingest/capabilities.py:15-52`. Recommendation:
land that identity scheme as dataset `v2` behind its own DECISIONS entry,
because capabilities must be **derived from validated stored coverage**,
never from catalogue presence. Until it lands, ML datasets use `pool` and
`coin:` forms and say so.

### 2.2 Ingestion hygiene (already enforced, keep)

- **Timestamps:** UTC epoch seconds, open-time for stored bars; coin close
  timestamps converted at ingest; forming candle plus 15-second grace
  excluded from dataset ends (`ingest/datasets.py:85-86` pattern).
- **Duplicates/out-of-order:** refuse (strictly increasing check in both
  `ingest/datasets.py` and `modellab/datasets.py`).
- **Missing intervals:** gap means no trades (pools) or no bars (coins);
  counted via expected-minus-actual; never forward-filled; the
  `include_empty_intervals` API option stays off (it fabricates flat bars).
- **Coverage vs rows:** `fetch_log` is truth for "fetched and empty";
  missing intervals inside a fetched window are gaps, outside are
  unfetched. Both counts travel in the document.
- **Provenance:** per-candle `source`, `candle_hash`, `observed_at` in
  `candle_provenance`; dataset candle hash recomputes from rows years
  later, like `reproduce` (`ingest/provenance.py`).
- **Revision horizon:** CoinGecko may revise coin values for two days after
  each bar (dirty-tree `capabilities.py:10,55-63`). Training datasets must
  exclude bars inside the revision horizon or record `retrieved_at` and
  accept that hashes bind what was retrieved, with re-snapshot semantics
  when values revise. VERIFY current server behaviour before long-history
  claims; the safe default is to freeze snapshots and version revisions as
  new datasets, never mutate hashes in place.
- **Corporate actions/calendars:** not applicable to 24/7 crypto pools and
  reference assets; blocking for stocks (R10). No calendar code may be
  faked for equities.

### 2.3 Feature pipeline (registry-only)

Features are registry batch outputs at bar close
(`modellab/features.py:96-176`), exactly the callables the DSL compiler
uses, so train/serve skew by construction is impossible for registered
features. Rules:

1. A feature that cannot pass the registry causality probe (future-bar
   mutation leaves earlier outputs unchanged) cannot be trained on.
2. Warm-up rows drop; never zero-pad (a zero is a value with meaning).
3. Volume-input indicators refuse on zero-sentinel series.
4. Resampled operands use completed coarser bars only (engine semantics).
5. Feature spec (indicator, output, resolved params) is stored in the
   experiment document; matrix hash stored with it
   (`features.py:70-78`). Feature-set version = hash of sorted specs.
6. Transforms fitted on train only (scaler in `models.py:153-167` is the
   pattern; any imputer, selector or calibrator follows the same rule).

Incremental/paper parity: all specs are `BATCH_ONLY`, so paper inference
recomputes from the full stored series each bar (the engine's existing
contract). Any future `INCREMENTAL` spec must ship an `update` callable
and pass a batch-vs-incremental equality test before training use.

### 2.4 Which features plausibly add value (prioritise, do not hoard)

Adding indicators is cheap to propose and expensive in variance. The
proposal is a small, pre-declared feature set per experiment family, with
ablation (feature-group removal) reported on validation:

- **Trend:** `ema` outputs, `ema_slope(pct)`, `adx`/`plus_di`/`minus_di`,
  `macd` histogram. Hypothesis: signal quality varies with trend strength.
- **Mean reversion / stretch:** `rsi`, `returns(n)`, `roc`,
  `bollinger_pos`, `stoch k/d`. Hypothesis: entries against stretch behave
  differently from entries with trend confirmation.
- **Volatility state:** `atr` (normalised by price), `realised_vol`.
  Hypothesis: high-volatility bars degrade fills (gaps, stop slippage) even
  when direction is right; the label cost model must reflect this.
- **Volume context (pools only):** `volSma`, `volume_spike(ratio)`, `obv`
  slope. Hypothesis: participation headroom and abnormal volume condition
  fill quality. Refused on coin data.
- **Regime conditioning:** rule-regime label as categorical feature or
  segmenter (never both without disclosure).
- **Signal-relative features (meta-labels):** distance to stop/target in
  ATR units, expected participation fraction at signal bar volume,
  bars since last signal. These exist only inside engine-labelled
  meta-datasets and need new code (roadmap).

Explicitly deprioritised: raw price levels (non-stationary, asset-specific
memorisation), calendar dummies without a hypothesis, and indicator
"shotgun" sets of 50+ correlated transforms. Gu, Kelly and Xiu,
"Empirical Asset Pricing via Machine Learning" (2020) report large gains
from trees and neural networks through nonlinear interactions in US equity
cross-sections, a far larger sample than anything available here; the local
analogue is feature-group ablation before any flexible model (corrected
25 December 2026, see ML_RECONCILIATION.md D5).

### 2.5 Smart Money Concepts as causal event features

SMC vocabulary (order blocks, fair value gaps, liquidity sweeps, BOS,
CHOCH) has **no authoritative predictive evidence base** comparable to the
evaluation literature above, and no implementation exists in the repo
(grep-confirmed, audit G11). Treating chart annotations as institutional
intent would also violate the honesty rule. If SMC features are built,
they must be defined as **deterministic, causal bar-pattern events** with
availability timestamps, in the spirit of `price_action.Pivot`
(`confirmed_index`, `known_at_ts`, `price_action/models.py:44-52`):

| Family | Causal definition sketch (all known only at confirmation bar close) |
|---|---|
| BOS (break of structure) | Last confirmed swing high/low (pivot span frozen, e.g. 2) broken by a later **close** beyond it; event time = break bar; features: break distance in ATR, bars since swing, swing age |
| CHOCH (change of character) | First close opposite to the prevailing confirmed swing sequence, same pivot discipline; features as BOS plus sequence length |
| Fair value gap | Three-bar imbalance: bar i+2 low above bar i high (bullish) confirmed at bar i+2 close; features: gap size in ATR, age, whether price has revisited; never the middle bar alone |
| Order block (narrow definition) | Last opposing bar before a confirmed BOS/CHOCH displacement, bounded by the next opposing close; features: block age, mitigation state (tested/touched), distance from price. Named `last-opposing-bar`, not institutional intent |
| Liquidity sweep | Equal highs/lows (within ATR tolerance) taken by a wick beyond, closing back inside, confirmed at that bar close; features: wick exceedance in ATR, tolerance, count of prior equal extremes |

Repainting prevention: pivots confirm only after `pivot_span` bars to the
right **that have already closed**; events carry `known_at_ts` (confirmation
close) distinct from anchor timestamps; features at bar t use events with
`known_at_ts <= t close` only; parameter sets frozen in code with tests on
labelled synthetic series (the UI-001 benchmark pattern). Any SMC feature
must then survive ablation against trend/volatility features (2.4):
incremental holdout Brier and filtered-engine expectancy, or it is removed.
Until that evidence exists, SMC is a research backlog item, not a feature
promise. The reviewer is invited to argue for dropping it entirely
(section 5).

### 2.6 Leakage controls (complete list)

1. **Time:** chronological splits only; purge `horizon` plus embargo at
   every boundary (`modellab/splits.py`); tail labels dropped. Add the
   timestamp assertion for warm-up holes (G8).
2. **Features:** causal registry outputs at close; labels future-only by
   construction; scalers/selectors/calibrators fit on train/validation
   segments only, never test.
3. **Labels:** engine fills for meta-labels (no future bar beyond exit
   logic); fixed-horizon labels disclose horizon and cost bps; overlapping
   label windows purged by signal time.
4. **Across assets:** pooled training must split by **time across all
   assets jointly** (same calendar cut for every asset) or by asset groups
   with embargo; never random bar splits (same-bar cross-asset correlation
   leaks regimes). Per-asset holdout bars must not appear in any training
   asset's label window (global timestamp purge).
5. **Across selection:** holdout (engine `outOfSample` / ML `test`) never
   scores candidates; validation selects; attempts counter travels into
   every report; spent holdout spans are retired per dataset version
   (MODEL_LAB_LIVE_UPDATES holdout honesty).
6. **Across versions:** dataset hash, feature hash, split document, seed
   and code provenance (`code_dirty` inside manifest hash) recorded per
   experiment; a hash mismatch refuses training (executor pattern,
   `executor.py:147-160`).

## 3. Evaluation protocol

### 3.1 Splits: three disciplines, never mixed silently

- **Engine run splits (60/20/20, continuous run):** positions may cross
  boundaries; trades attributed by exit time (`engine/splits.py`); used for
  strategy backtests and optimiser candidates. Train and out-of-sample
  always shown side by side; segments under 30 trades flagged.
- **Labelled-sample splits (ML-01):** chronological with purge and embargo
  over sample indices; tail dropped; used for signal-quality training.
  Stricter by design; the two must never be conflated in one chart without
  naming which is shown.
- **Walk-forward (expanding folds):** `modellab/splits.py:171-218` builds
  folds; two flavours must be labelled honestly (DECISIONS entry 50):
  fixed-rule folds are a **stability test**; refit-per-fold ("sweep") is
  the overfitting test and needs the declared sweep. UI and reports must
  say which ran.

Costs at 1x and 2x accompany every headline result (engine sensitivity
machinery exists). A candidate that only wins at 1x is reported as fragile.

### 3.2 Selection bias and multiple testing

Every search records: candidates tried, selection segment, eligibility
caps, seed, and the winner's holdout reported exactly once
(`optimise.py:192-202` document shape). Roadmap adds, in code with tests:
probability of backtest overfitting (PBO) reported only above 8 variants
and 8 folds (suppressed with reason below, entry 51), and a deflated
performance assessment that discounts for trial count. Until those exist,
reports carry the raw attempts count and the caveat in plain language.
Holdout evaluations by humans (changing the strategy after seeing
out-of-sample) are tracked by run history, deliberately not conflated with
per-run `holdout_evaluations` (engine DECISIONS on FIN-05 semantics).

### 3.3 Metric framework

**Economic (engine, per segment and overall):** total return, max drawdown
(fraction, USD, duration on marked equity), profit factor (null with note),
expectancy (win rate times avg win minus loss rate times avg loss), win
rate, average/largest win and loss, trade count, holding time, time in
market, fees, slippage, financing, liquidation count, turnover, cost
contribution, plan-vs-fill fraction, stop slippage mean/worst, gap loss,
risk-budget breach rate, expected shortfall, streaks, R multiples where
stops define risk. Sharpe/Sortino: add to `engine/metrics.py` with tests
before any claim uses them (definition choices documented there).

**Probabilistic (signal quality):** Brier vs prevalence baseline, log loss,
calibration bins with counts and mean-predicted vs observed, AUC secondary,
by segment, regime, asset and direction. Accuracy/wins alone are not
evidence: a 90% win-rate filter can still destroy expectancy by removing
asymmetric winners, and raw profit without drawdown, turnover and trial
count rewards luck and leverage of search. Trade count alone rewards
churn; turnover and cost contribution expose it.

**Breakdowns required for promotion:** per asset, per direction (long/short
where permitted), per timeframe, per rule-regime, per cost scale (1x/2x),
with sample counts and low-confidence flags. One lucky market must not
carry a verdict (LIVE_UPDATES promotion rule 2).

**Uncertainty:** bootstrap over stored trades (explicit seed, suppressed
below 30 trades, entry 52) or block bootstrap over time for overlapping
samples; report intervals beside point estimates for expectancy deltas.
Fixed-seed determinism in the engine is preserved; resampling is a
post-processing pass over stored evidence.

### 3.4 Sensitivity and generalisation

- Parameter plateau: winner plus neighbours; cliff-edge winners refused
  for promotion without justification.
- Cost stress: 1x/2x mandatory; CPMM stress versioned (FIN-04).
- Cross-market: pooled model must report leave-one-asset-out validation
  dispersion before any "market-agnostic" claim. Until then the honest
  claim is per-dataset.
- Regime-conditional: expectancy by regime with counts; regimes with
  insufficient samples shown as unknown, never merged silently.

### 3.5 Champion/challenger acceptance (promotion gates)

A challenger may replace a champion only when **all** hold, recorded in the
promotion event document:

1. Beats champion on validation under the pre-declared multi-objective
   with hard risk caps met (risk outside search).
2. Holdout report attached (per-asset, per-regime, calibration, costs),
   sample counts at or above pre-declared minima (default: 30 trades per
   reported segment or flagged low-confidence with explicit acceptance).
3. Economic delta (filtered engine expectancy/drawdown) exceeds sampling
   noise by the pre-declared interval method.
4. Improvement explanation generated from the stored record (what changed,
   evidence, what improved/deteriorated, residual risk), numbers verbatim.
5. Explicit promotion event with actor and reason; previous champion
   archived, still rollback-able; running paper sessions keep frozen
   snapshots. Automatic promotion, if ever enabled, must be a
   pre-approved rule with identical evidence attached; default manual.

Rollback appends a new event; nothing is edited or deleted. Rejected is
terminal per registry semantics (`store.py` transitions); a fixed candidate
returns as a new model id with a new experiment.

## 4. Drift, decay and paper evidence

- **Drift gauge today:** mean-shift z of feature distributions
  (`triggers.py:102-119`), labelled crude. Roadmap adds per-feature
  population-stability style checks and corrupted-data quarantine (drift
  on broken ingestion triggers investigation, not training).
- **Decay:** forward paper expectancy below a pre-set band over consecutive
  windows, minimum 30 forward samples before the band can fire
  (`triggers.py:147-152` defaults). A handful of paper trades is an
  anecdote, not drift.
- **Paper feedback (ML-08, blocked on PAPER-003):** paper outcomes may
  move **calibration comparison** only after exact replay parity
  (`/verify` hash match). They join training data only via a new dataset
  snapshot with provenance, counted as new evidence, never by mutating the
  champion's dataset. Limited paper samples weight evidence; they do not
  override holdout discipline.

## 5. Questions for the reviewer

1. Is joint-time splitting across assets sufficient, or must pooled
   training also embargo by asset-group events (for example, shared
   market-wide shocks)?
2. Should SMC event features be built at all, or does the ablation burden
   exceed any plausible value over trend/volatility features?
3. Are the promotion minima (30 trades, interval-exceeds-noise) the right
   defaults, or should they scale with search attempts?

See [ML_EXTERNAL_REVIEW_BRIEF.md](ML_EXTERNAL_REVIEW_BRIEF.md).

## Reconciliation addendum, 25 December 2026 (supersedes conflicting text above)

Full reasoning in [ML_RECONCILIATION.md](ML_RECONCILIATION.md). In summary:

- **Licensing is a blocker (D1).** CoinGecko FAQ 12: current licences do
  not permit AI model training or public dataset creation; FAQ 13: caching
  only under an active paid subscription (display caches refresh at least
  every 24 hours, secure storage), delete stored data on termination,
  dated published reports excepted. No training ingestion until the owner
  holds written answers; "permitted history" means licence-permitted.
- **Labels are events (D3).** Every entry-rule firing is independently
  simulated (next-open entry, strategy stop/target/trailing/hold/exit,
  fixed notional) recording `t0`, `t1`, status, net return and R.
  Purge by `t1` plus embargo, never by fixed sample horizon, for event
  datasets. Dying pools record censored `died` outcomes on a declared
  haircut grid including total loss; `open_at_end` excluded from training
  (D2). Engine parity at equal notional is a golden test.
- **Pessimistic fills gate every claim (D4).** Trade-through targets
  (close beyond, or next-open fill) plus declared pool stress add-ons.
  Base engine semantics unchanged in the ML slice.
- **Verdicts default to inconclusive (D8).** Four-verdict ladder
  (Worse / Inconclusive / Candidate / Confirmed-forward); detectable
  effect computed before any run; project-wide trial and holdout-look
  ledgers; random-veto and noise-search nulls; per-asset worst-case and
  leave-one-out reporting.
- **Point-in-time universes (D14).** Pool creation-window selection is
  retained; coin top-N results are labelled current-constituent biased
  until a point-in-time membership source exists.
