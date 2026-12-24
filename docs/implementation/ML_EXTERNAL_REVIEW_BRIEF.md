# External review brief: Strategy Lab ML architecture

**For:** an independent expert reviewer (human or AI) with no prior context.
**Date:** 24 December 2026. **Companions (read if you want depth):**
[ML_CURRENT_STATE_AUDIT.md](ML_CURRENT_STATE_AUDIT.md),
[ML_RESEARCH_AND_ARCHITECTURE.md](ML_RESEARCH_AND_ARCHITECTURE.md),
[ML_DATA_AND_EVALUATION.md](ML_DATA_AND_EVALUATION.md),
[ML_TRAINING_AND_BUDGET.md](ML_TRAINING_AND_BUDGET.md),
[ML_IMPLEMENTATION_ROADMAP.md](ML_IMPLEMENTATION_ROADMAP.md).

**How to review this:** disagree freely. Identify unsupported assumptions,
propose simpler or stronger alternatives, and separate evidence-backed
claims from speculation. The proposal is written to be challenged, not
defended. Where the brief says CONFIRMED, the code path is named so you can
verify or refute it. Where it says VERIFY, nobody should rely on the claim
until the owner check named there has run.

## 1. What Strategy Lab is today

A simulation-only strategy research lab for Solana DEX pools and CoinGecko
crypto reference assets. Users write rules in a validated JSON DSL
(`strategy/v1` with entry, optional short entry, exit, stops, sizing),
backtest them through one shared Python engine, compare train/validation/
out-of-sample segments with costs and risk events visible, run forward
paper sessions with the same fold function, and anchor result hashes on
Solana. No live orders exist anywhere. Judging emphasises correct numbers
and handled risk: no lookahead, honest costs, out-of-sample next to
training, reproducible runs (`reproduce` recomputes hashes), dead pools
included in universes to remove survivorship bias.

Stack (CONFIRMED): Python 3.13 backend (FastAPI, Pydantic, direct SQL,
SQLite locally, portable PostgreSQL), Next.js 16 web app proxying the API,
23 registry indicators with causality probes, spot plus synthetic margin
accounts, three cost models, deterministic manifests. Hosted shape: Vercel
web, Render free-plan API (single instance, Docker), worker service
commented out, public paper off. Local machine measured: 8 CPUs,
Python 3.13.3, scikit-learn 1.10.0 installed, Quadro M1000M 2GB GPU treated
as absent for planning.

## 2. Intended direction

Market-agnostic self-improvement on top of the same engine: learn regime
context and signal quality, optimise bounded parameters, compare across
assets/timeframes/regimes/directions, learn from paper outcomes under
replay parity, detect drift/decay, and promote challengers only under
pre-declared holdout evidence with rollback. Long-only, short-only and
long/short research where data semantics permit (pools: synthetic margin;
coin reference assets: shorts refused; stocks: blocked on calendars R10).
Crypto via CoinGecko is primary; nothing assumes CoinGecko covers every
asset, resolution or venue. No profitability is promised; the system must
be able to prove its models do **not** help, and publish that.

## 3. Existing ML capabilities and gaps (CONFIRMED at HEAD 8520a42)

Built and tested (70 offline Model Lab tests pass; full `pnpm check` not
rerun for this review):

- **Splits** (`modellab/splits.py`): chronological purge/embargo/tail-drop
  sample splits plus expanding walk-forward folds, deliberately stricter
  than engine run splits.
- **Datasets** (`datasets.py`, `build.py`, `store.py`): content-hashed
  snapshots (`ml-dataset/v1`) with gaps counted never filled, invented
  volume refused; cache-first builds with zero provider calls; job/store
  lifecycle with dedupe, deadlines, owner scoping.
- **Baselines** (`baselines.py`): buy-and-hold, EMA trend, RSI mean
  reversion, no-trade, all as validated documents through the shared
  engine.
- **Features/labels/regimes/models** (`features.py`, `labels.py`,
  `regime.py`, `models.py`): registry-causal features, fixed-horizon
  forward labels, rule regimes (ADX/volatility/slope), logistic regression
  trained on train only with Brier/calibration reporting.
- **Executor/registry/triggers/optimiser** (`executor.py`, `store.py`,
  `triggers.py`, `optimise.py`): snapshot-verified training writing
  hash-named pickle artifacts; one champion per owner+family with
  append-only promotion/rollback events; schedule/evidence/decay/drift
  triggers that start challengers only; seeded EMA search selecting on
  validation, holdout once, attempts counted.
- **Worker hook** (`worker.py:173-184`): one training pass per paper tick.

Gaps (numbered in audit G1 to G12; load-bearing subset):

- **G1:** no API router, no web UI. Models can be queued only by direct
  Python calls. No real-data training has been driven through the product.
- **G2/G5:** local data thin (pools 38k candles concentrated; coins BTC/ETH
  only, about 900 hourly bars); executor single-instrument; no pooled or
  per-asset-dispersion evidence.
- **G3/G4:** labels unconditional forward direction, long-only, flat 60bps
  default cost, not engine-trade meta-labels.
- **G6:** logistic only; calibration measured not fitted; balanced weights
  shift probabilities.
- **G9/G10 + deployment:** pickle artifacts written, never loaded (load
  policy must precede inference); training blocks the paper tick
  synchronously; hosted Docker image lacks the `ml` extra; hosted worker
  disabled; retention/ephemeral cache unresolved.
- **G11/G12:** no Smart Money Concepts features (order blocks, FVG, sweeps,
  BOS/CHOCH absent; `price_action/` has pivot trendlines only); no
  Sharpe/Sortino/PBO/bootstrap in code; walk-forward refit unwired.

Critical-defect assessment: no engine defect invalidating backtest research
was found. The six smallest safe fixes (image extra, tick separation,
label conditioning/cost honesty, timestamp purge assertion, artifact load
policy, API wiring) are roadmap Phase 0. Challenge this assessment if you
find a deeper invalidator (fill semantics, split attribution, carry or
liquidation accounting are the historically fragile areas).

## 4. Verified constraints

- **Data:** pool OHLCV 1,000 rows/call (1m/5m/15m, 1h/4h/12h, 1d natives);
  coin OHLC hourly 31d/call, daily 180d/call, no volume; Twelve Data
  chart-only stocks/forex (1 to 5,000 bars). All via single-door clients
  with ledger, raw cache, 400/min bucket, budget guard (soft 200k, hard
  350k). Local ledger: 259 attempts. Timestamps UTC open-time (coin close
  converted); gaps never filled; revisions possible within two days (new
  canonical handling in flight, uncommitted).
- **Unverified (VERIFY):** remaining CoinGecko credits (local ledger is
  attempts, not balance; owner dashboard + hosted `pnpm budget` required);
  Twelve Data key/plan/adjustments; hosted CPU training capacity.
- **Costs that dominate:** engine evaluations in search/multi-pool runs,
  then Python feature recomputation, then provider quota for 15m pool
  history (about 18 calls/pool/6mo). Estimator fits are cheap; deep
  learning/RL are deferred with revisit conditions, not enthusiasm.

## 5. Proposed learning architecture (to be challenged)

Deterministic core (rules, costs, risk) stays system of record and outside
every learned component. One registry feature pipeline; snapshots by hash;
labels from engine fills (meta-labels conditioned on signals) as primary
target, fixed-horizon direction as secondary named target. Logistic
meta-labels first with fitted calibration (Platt small-n); gradient
boosting as challenger that must win head-to-head on holdout Brier **and**
filtered-engine expectancy with intervals, else logistic stands. Rule
regimes segment reports; learned regimes deferred until forward-behaviour
labels exist. Bounded seeded search over validated documents (random
first, Bayesian only if evaluation cost justifies); attempts counted,
validation selects, holdout once. Triggers start challengers, never
promote; promotion needs validation win, attached holdout (per-asset/
per-regime/calibration/costs), noise-exceeding economic delta, explanation
from the stored record, explicit event with reason; rollback appends.
Paper outcomes enter only after exact replay parity, via new snapshots.
LLMs draft/explain only, numbers verbatim from records, never optimise.
Rejected for first build: end-to-end neural nets, LLM optimisation,
structure-evolution main loop, RL, external hosted training (revisit
conditions stated in research doc section 2).

Evaluation protocol: three split disciplines kept distinct (engine
continuous 60/20/20; ML purged/embargoed samples; walk-forward labelled
stability vs refit), joint-time splits for pooled assets, timestamp purge
assertions, cost stress 1x/2x, parameter plateaus, leave-one-asset-out
dispersion, 30-trade low-confidence floors, bootstrap intervals, PBO only
above registered thresholds once implemented.

## 6. Unresolved technical questions (where your input matters most)

1. **Meta-label vs forward labels:** is conditioning on full engine trades
   (stops/exits simulated) too strict and sample-starving, vs keeping
   fixed-horizon labels primary with larger n? Proposal keeps both named;
   argue for one.
2. **Calibration data:** fit calibrator on validation (also the selection
   segment) or on dedicated purged folds? Small-n tradeoffs?
3. **GBM entry threshold:** what sample/feature regime justifies boosting
   variance here? Proposal demands economic head-to-head proof but sets
   no n. Propose a defensible rule.
4. **Cross-asset leakage:** is joint-time splitting plus global timestamp
   purge sufficient under market-wide shocks, or are asset-group embargoes
   needed?
5. **SMC features:** build causal BOS/CHOCH/FVG/sweep/last-opposing-bar
   events (evaluation doc definitions, `known_at` discipline) behind
   ablation, or drop the family as unevidenceable overhead?
6. **Promotion minima:** 30 trades/segment and interval-exceeds-noise as
   defaults; should minima scale with attempts (search multiplicity) and
   how, without inventing false precision?
7. **Executor/worker topology:** separate training process vs time-sliced
   passes vs hosted job service, given single-writer SQLite precedent and
   free-tier hosting? What breaks first at 10 assets x 2 years?
8. **Artifact format:** pickle-with-hash-allowlist vs ONNX/data-only, and
   versioning across scikit-learn upgrades for paper replay parity?
9. **Regime learning:** is deferral until forward-behaviour labels too
   conservative? Is there a non-circular learned-regime target?
10. **Stocks:** what minimal calendar/adjustment contract (sessions,
    halts, splits/dividends, borrow) would make Twelve Data rows honestly
    trainable, and who validates it?

## 7. Decisions where expert disagreement is most valuable

- Deferring deep learning and RL (revisit conditions sufficient?).
- Logistic-first sequencing and calibration approach (incl. balanced-weight
  prevalence correction).
- Bayesian optimisation gated behind measured random-search cost.
- Drift gauge adequacy (mean-shift z) and quarantine semantics.
- Promotion gate strictness vs velocity for a hackathon/demo context.
- Whether pooled multi-asset training should precede single-asset breadth
  (S1 then S3) or reverse.

Please cite code paths when disputing CONFIRMED facts, name the check that
would settle VERIFY items, and flag any number in the companions that lacks
a stated basis. If the architecture is wrong at the root (for example,
labels, splits or promotion semantics), say so plainly and propose the
smallest replacement that preserves engine/risk honesty.
