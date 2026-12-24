# Model Lab: Phase 0 audit and recommended design

**Date:** 2026-12-24. **Status:** audit complete; first foundation slice implemented (ML-01).
**Labels used below:** CONFIRMED means read in code, docs, tests or the local
database during this audit. ASSUMPTION means a planning judgement that needs
evidence later. VERIFY means nobody should rely on it until the named check
has run. No live provider call was made for this audit, and no secret value
was read, printed or copied: environment variable names only.

One conflict recorded plainly: the generic model-training skill advises
stratified random splits. For time-series labels that advice is unsafe, so
it is rejected here in favour of chronological, purged and embargoed splits
(research framework sections 2 and 6). Project rules win over skill text.

## 1. Current architecture and existing ML capabilities

CONFIRMED. Python 3.13-class backend (`backend/src/strategy_lab/`:
`api`, `ingest`, `strategy`, `engine`, `risk`, `paper`, `markets`, `auth`,
`anchor`, `price_action`, `synthetic`, plus `worker.py` and `cli.py`), Next.js
web app with route handlers proxying FastAPI, SQLite locally and portable
PostgreSQL stores for the newer tables. The backtest engine evaluates the
validated `strategy/v1` DSL through one shared loop for pools and `coin:`
assets, with spot and synthetic margin accounts, three cost models
(`volumeParticipation`, `cpmmLiquidity`, `referencePrice`), deterministic
manifests, `reproduce`, cost sensitivity at 1x and 2x, and per-segment
reporting. Paper forward journal and processing exist; the public paper
router stays off in restricted deployments (PAPER-003, M7 gates).

ML capability today: none, and that is a fact rather than a gap in the
search. Backend dependencies are FastAPI, httpx, pydantic, psycopg,
structlog and uvicorn (`backend/pyproject.toml`); numpy, scipy and
scikit-learn are not installed in the project venv (checked directly).
There is no training code, no model registry, no experiment table, and no
feature matrix builder. What does exist and is reusable:

- The indicator registry (23 causal, probe-tested indicators with declared
  outputs and warm-up rules) is exactly the shared feature-definition layer
  a training pipeline needs. Adding a feature means registering a spec.
- The engine split report (60/20/20 over one continuous run), metrics set
  (drawdown, profit factor, expectancy, turnover, streaks, cost
  contribution, plan-vs-fill) and the manifest/result-hash machinery give
  quantified evaluation and reproducibility for strategies. Sharpe and
  Sortino are absent; **VERIFY** any future claim that needs them by adding
  them to `engine/metrics.py` with tests rather than computing them ad hoc.
- `backtest_jobs` is a working bounded-job pattern (owner, digest,
  deadline, state, run id; expiry sweep in `api/access.py`). Training jobs
  should generalise this pattern, not invent a queue.
- Dataset evidence: `describe_dataset` / `describe_asset_dataset` produce
  exact-window, provenance-carrying dataset descriptions, and candle
  hashes already bind runs to the bars they used.
- An AI strategy copilot exists in the browser (`web/components/
  strategies/copilot.tsx`): browser-direct provider calls, keys in
  IndexedDB-only encrypted storage, output constrained to `strategy/v1`
  after explicit user review (DECISIONS, 11 to 12 December). It drafts
  rules; it proves nothing about predictive power, and the design below
  keeps it that way.
- Walk-forward, probability of backtest overfitting and bootstrap appear
  in `docs/research-framework.md` as specified validation machinery. In
  code, only a manifest `bootstrap_seed` field exists; there is no
  walk-forward evaluator yet. Treat those as design contracts, not
  capabilities.

## 2. Providers, verified capabilities and quota evidence

CONFIRMED in code and local ledger. CoinGecko Pro is the market-data door:
pool OHLCV for Solana pools, coin catalogue (`/coins/markets`, top 100 by
market cap), `/search`, and coin OHLC range for asset history. Every call
passes the single-flight client, raw-response cache, `api_ledger`,
`fetch_log` coverage and the budget guard (soft 200,000, hard 350,000 in
`config.py`). Docs MCP verification on 2026-12-24 confirmed: `/coins/markets`
defaults to `order=market_cap_desc`, 100 per page; coin OHLC range with
`interval=hourly` allows any 31 days per request and `interval=daily` any
180 days, both Analyst-and-above, timestamps are candle close time (the
client already converts to open time). That supports a reproducible
top-10 rule: a snapshot at a recorded timestamp, market-cap descending,
with eligibility decided by measured coverage per experiment, never a
hardcoded list.

Local evidence only: the developer database ledger holds 259 recorded
attempts (72 megafilter discovery calls included) and coverage of 38,094
pool candles, 1,478 pools, 4 frozen universes, 13 runs, 7 saved strategies,
and asset candles for exactly two coins (BTC 1h 720 bars and 1d 180, ETH 1d
183). The catalogue holds 100 crypto assets and no stocks yet. **VERIFY:**
remaining plan credits cannot be read from this ledger, which counts local
attempts rather than provider balance, and the hosted database is a
separate store this audit did not query. The named verification is
`pnpm budget` against the hosted database plus a provider-dashboard check
by the owner. Until then, every ingestion figure in section 5 is an
estimate labelled as such.

Twelve Data is wired, not proven: `ingest/twelvedata.py` calls `/stocks`,
`/forex_pairs` and `/time_series` (intraday intervals, 1 to 5,000 bars)
behind the same ledger and raw-cache rules, and `markets/` stores its
catalogues. Settings carry `TWELVEDATA_API_KEY` as an optional secret and
the client refuses cleanly when it is unset. **VERIFY:** whether a valid,
paid key exists anywhere (configuration only was inspected, and staging
documentation recorded an empty placeholder in December). Stock and forex
catalogues are chart-only today: stock backtests stay blocked on exchange
calendars and adjustment semantics (reason code R10, MM-08), and no ML
stage may pretend otherwise.

## 3. Current data and backtesting limitations

- Asset coverage is far below ML needs: roughly 900 hourly bars across two
  coins. No regime or signal-quality result on this data would survive
  scrutiny; ML-02 therefore starts with a bounded ingestion estimate and a
  small representative sample before any full-universe run.
- Coin bars carry no volume (`volume_unit: unavailable`); volume features
  must refuse rather than read the engine's zero sentinel.
- Native asset resolutions are 1h and 1d only. Finer bases are refused,
  never substituted; 4h operands resample from 1h inside the engine.
- Engine splits partition one continuous run and correctly let positions
  cross boundaries. Labelled-sample splits need purge and embargo instead;
  that contract is ML-01, implemented in this slice.
- Stored-run reproduction, dead-pool handling and paper replay parity are
  strong (PAPER-001 verified, PG17 drills recorded). Known open items that
  touch ML trust: ENG-002 clean-checkout recovery, FIN-08 to FIN-10 unit
  presentations, and the stale state document corrected in this slice. No
  new critical engine defect was found in this audit's scope; focused
  baseline suites (splits, metrics, datasets: 65 tests) passed before the
  new module was added, and the full `pnpm check` was not rerun for this
  slice.
- Hosted training compute is **VERIFY**: the Render free-tier backend
  recorded in December has not been measured for CPU training, and the
  local machine observed here has 8 logical CPUs (Windows 11). No GPU is
  assumed anywhere in the design.

## 4. Recommended model architecture and learning loop

A hybrid, in dependency order. Deterministic rules and the risk engine
stay explicit and outside every learned component; models may only
estimate, classify, rank or propose inside bounded schemas.

1. **Datasets (ML-02).** Versioned dataset snapshots built from existing
   stores: assets, timeframe, exact window, provider, candle hashes,
   coverage and quality flags. A dataset hash joins the experiment record
   the way candle hashes join a run manifest today.
2. **Features (ML-03).** Causal indicator outputs from the registry at
   bar close, plus price-derived features (returns already registered).
   Feature definitions are versioned by registry spec and parameters; a
   feature that cannot pass the causality probe cannot be trained on.
3. **Targets.** For signal quality: did the defined strategy signal,
   entered at the next bar open under the run's cost model, reach a
   favourable outcome within a stated horizon? The target definition is
   part of the experiment record. For regimes: rule-threshold labels from
   registered indicators first (ADX, realised volatility), upgraded to a
   learned classifier only if out-of-sample value is measured.
4. **Splits and evaluation (ML-01 done).** Chronological purge/embargo
   splits for single experiments, expanding walk-forward folds for
   robustness, final holdout untouched during selection, and an
   experiments-attempted count carried into every report so selection
   bias stays visible. Metrics reuse engine definitions; calibration
   (predicted probability versus realised frequency) is reported beside
   accuracy-style numbers.
5. **Optimisation (ML-04).** Structured parameter search over validated
   `strategy/v1` documents and risk-profile fields, scored by a
   configurable multi-objective with hard risk constraints outside the
   search. No generated code is executed; every candidate is a document
   the existing compiler and engine already accept or refuse.
6. **Registry and promotion (ML-05).** Candidate models and optimised
   strategies are evaluated champion-versus-challenger on the untouched
   holdout and per asset. Promotion is an explicit, recorded user action;
   rollback restores the previous champion pointer. A running paper
   session keeps its frozen snapshot regardless (PAPER-001 precedent).
7. **Explanations (ML-06).** Each proposal states what changed, the
   evidence, which metrics moved, where it generalises, and the residual
   risk, using numbers from the evaluation record. The existing copilot
   may phrase these explanations; it may not supply the numbers.

Baselines come before models (user Stage A): buy-and-hold, a registered
trend baseline and a mean-reversion baseline through the same engine and
costs, plus the no-trade reference. A model that cannot beat its baseline
out of sample is reported as such, not promoted.

## 5. Training stack and compute approach

Recommended: scikit-learn (with numpy and scipy) as an optional backend
extra, installed in the ML-03 slice with its own DECISIONS line, pinned in
the existing pyproject style. Reasons: the data is tabular bars-by-
indicators at thousands-to-hundreds-of-thousands of rows; logistic
regression and gradient-boosted trees with probability calibration cover
Stages B and C honestly; seeds make runs reproducible; CPU inference fits
the worker model. Deep learning is deferred (no measured GPU, small
datasets, high overfit risk) and an LLM is never the optimiser of record
(DECISIONS 11 December already fixes the copilot as drafting-only).

Compute: training runs in the background worker, never in a request
handler. ML-02 generalises `backtest_jobs` into bounded training jobs
(concurrency 1 by default, deadline, cancel via state transition, progress
in the job record, artifacts under the gitignored cache with sha256
references). Local CPU is the first deployment target. Hosted sizing is
**VERIFY** before any hosted training is promised. Data ingestion for a
first ML sample is cheap if credits remain: ten assets, hourly, two years
is about 24 calls per asset at 31 days per call (roughly 240 calls), plus
daily history at about 5 calls per asset. That is an estimate from the
verified endpoint limits, not a balance claim.

## 6. Proposed Model Lab journey and navigation

Name: **Model Lab**, route `/model-lab`, sidebar entry after Markets. It
reuses the shell, tokens and owner model instead of a second application.
The journey, in plain steps a non-ML user can follow:

1. **Overview.** Active champion and challenger, jobs running or failed,
   datasets with coverage, holdout performance side by side, drift and
   retraining-due warnings, promotion history. Empty and stale states say
   what is missing and offer the one next action.
2. **New experiment.** Progressive disclosure: assets and dataset version,
   timeframe and spread of history, direction mode, strategy family,
   objective and risk constraints in plain language first; feature groups,
   seeds, budgets and schedules behind an Advanced section. A dry-run
   estimate (calls, rows, minutes) precedes any expensive run.
3. **Experiment detail.** Split diagram, per-asset and per-regime metrics,
   calibration, costs at 1x and 2x, champion-versus-challenger deltas, the
   attempts counter, and the eight-point improvement explanation from the
   brief, each number traceable to the stored record.
4. **Registry.** Versioned models with candidate, champion, rejected,
   archived and deprecated states; promote and roll back are explicit
   buttons with confirmations and a written reason, both recorded.

UI delivery is ML-06 under the global UI workflow (lead
frontend-design-guidelines, impeccable decisions, Playwright driving the
real routes at 1440 and 390 widths). No placeholder screens ship: the
entry appears only with working states behind it.

## 7. Database, job-processing and registry changes

All additive and backward compatible, following the MarketStore rules
(per-statement DDL, BIGINT timestamps and DOUBLE PRECISION on PostgreSQL,
`CREATE TABLE IF NOT EXISTS`, schema version in `schema_meta`):

- `ml_datasets`: dataset hash, provider, kind (pool or asset), instrument
  ids, timeframe, window, candle-hash, coverage and quality summary JSON.
- `ml_experiments`: experiment id (content-hash derived, nonce-suffixed
  like run ids), owner, dataset hash, strategy document and hash where
  applicable, feature spec version, model family and hyperparameters
  JSON, seeds, split document (ML-01), metrics JSON, attempts counter,
  state, failure reason, runtime and resource usage, artifact reference.
- `ml_models`: model id and version, originating experiment, family,
  artifact sha256 and path, compatibility (engine and registry versions),
  evaluation summary.
- `ml_model_events`: append-only promotion and rollback history with actor
  and reason. Current champion is a pointer derived from the latest
  promotion event, so rollback is a new event, not an edit.
- `ml_jobs`: the generalised bounded job table (owner, digest, deadline,
  work JSON, state, experiment id), replacing nothing: `backtest_jobs`
  keeps serving backtests until a reviewed migration folds the two.

Artifacts live under the cache directory (gitignored, retained per a
documented policy in the runbook), referenced by hash. Pickle-based
artifacts are loaded only from our own training output; the hash check
runs before any load, and untrusted artifacts are refused outright.

## 8. Leakage, risk and security controls

- ML-01 is the split contract; dataset builders must call it and the
  experiment record stores its document. Final holdout samples are
  excluded from selection by construction, and every report carries the
  attempts count for that strategy family.
- Features are causal by registry probe; labels may use future bars only
  inside the purged horizon; volume features refuse on asset data;
  stock data stays out of backtests until R10 semantics exist.
- Risk limits live in `risk/` and the search cannot widen them: budgets
  for provider calls, wall-clock, concurrency and estimated cost are
  experiment config fields enforced by the job layer, with graceful stop
  preserving completed folds. A model output can at most filter or size
  within existing pre-trade checks; it cannot bypass them.
- Owner scoping, CSRF and rate limits reuse the existing mutation guard;
  experiment and registry reads follow the same identity rules as runs.
  No key, prompt or artifact content enters logs or the browser bundle;
  the three budgets (market data, LLM, local compute) are accounted
  separately, with LLM spend expected to stay at explanation drafting.
- Simulation stays simulation-only on every Model Lab screen. Short
  evaluation is labelled synthetic margin semantics, never venue proof.

## 9. Incremental roadmap, acceptance criteria and cost drivers

Complexity is relative implementation size; cost drivers name what makes a
milestone grow. Each milestone keeps `pnpm check` scoped verification
green and updates the ledger before the next starts.

| ID | Milestone (user phase) | Depends on | Size | Acceptance |
|---|---|---|---|---|
| ML-00 | This audit (Phase 0) | - | S | Sections 1 to 10 recorded; no live spend |
| ML-01 | Leakage-resistant splits (Phase 1 to 2) | ML-00 | S | Done: 11 tests, strict mypy, purge/embargo/tail proven |
| ML-02 | Dataset snapshots + bounded top-10 ingestion + training jobs (Phase 1 to 2) | ML-01, credit verification | M | Dataset hash reproduces; second build makes zero provider calls; job cancel/retry proven |
| ML-03 | Baselines + regime and signal-quality models, sklearn extra (Phase 3) | ML-02 | M | Beats-or-reports baselines out of sample with calibration; per-asset dispersion shown |
| ML-04 | Bounded strategy optimisation over `strategy/v1` (Phase 4) | ML-03 | L | Every candidate schema- and risk-valid; attempts counted; holdout untouched by search |
| ML-05 | Registry, champion/challenger, promotion events (Phase 2, 6) | ML-03 | M | Promotion never mutates running sessions; rollback restores pointer by new event |
| ML-06 | Model Lab UI (Phase 5) | ML-02 to ML-05 APIs | L | Playwright journeys at 1440/390; empty, loading, error, stale states; no placeholder data |
| ML-07 | Drift checks and scheduled retraining (Phase 6) | ML-05, ML-06 | M | Retrain triggers need minimum samples; dry-run estimate precedes spend; full audit trail |
| ML-08 | Paper-outcome calibration feed (Phase 7) | PAPER-003 release gates, ML-07 | L | Only after public paper release; replay parity still exact before calibration moves |

Principal cost drivers: provider credits for history depth (bounded in
ML-02 by the dry-run estimate), dependency surface when sklearn lands
(ML-03), candidate count in optimisation (ML-04, hard-capped by config),
and UI surface (ML-06). Hosted compute cost stays unverified until ML-02
measures one small job on the target host.

## 10. What remains unverified

1. Remaining CoinGecko credits and the hosted ledger (owner dashboard
   check plus `pnpm budget` on the hosted database).
2. Twelve Data key validity, plan limits and adjusted-price semantics.
3. Hosted CPU capacity for training jobs; local 8-core CPU is measured,
   hosted is not.
4. Whether any regime or signal-quality pattern beats baselines out of
   sample; that is ML-03's question to answer with numbers, and a
   negative answer is a publishable result, not a failure to hide.
5. Full `pnpm check` on the tree including this slice; scoped suites,
   strict mypy on the new package, Ruff, boundary and secret scans ran
   clean, and the full gate is recorded as not rerun.
