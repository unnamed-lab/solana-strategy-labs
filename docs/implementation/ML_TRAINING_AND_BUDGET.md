# ML training and budget

**Date:** 24 December 2026. **Builds on:**
[ML_CURRENT_STATE_AUDIT.md](ML_CURRENT_STATE_AUDIT.md) sections 5 and 6.

Three budgets are accounted separately and never traded against each other
silently: **(i)** market-data provider calls/credits, **(ii)** LLM/API
inference spend, **(iii)** local/hosted compute. A refusal in any one stops
the affected work and says why; the champion keeps serving.

## 1. Market-data budget: verified mechanics, unverified balance

CONFIRMED mechanics (`config.py:48-59`, `.env.example:13-24`):

- Keys: `COINGECKO_API_KEY` (Pro plan `COINGECKO_PLAN=pro` derives host
  `pro-api.coingecko.com` and header `x-cg-pro-api-key`; Demo derives the
  pair for `api.coingecko.com`). `TWELVEDATA_API_KEY` optional, refuses when
  unset. Key names only are recorded here; values were not read.
- Guard: `COINGECKO_BUDGET_SOFT=200000`, `COINGECKO_BUDGET_HARD=350000` of a
  500,000-call Analyst envelope (AGENTS.md section 3.3 reserves the final
  150,000 for the human/demo/judging). Past soft: warn and require human
  confirmation for bulk work. Past hard: refuse non-essential calls.
  `COINGECKO_MAX_RPM=400`, concurrency 5, timeout 20s, max attempts 5.
- Ledger: every attempt including retries writes `api_ledger`
  (endpoint, params hash, status, source). Local measured state:
  259 attempts (254 successes), dominated by megafilter discovery (72).
  **This is not a provider balance.** VERIFY remaining credits via the
  owner provider dashboard and `pnpm budget` on the hosted database
  before any ingestion over a de minimis threshold. No exploratory live
  calls were made for these documents.

Envelope guidance (AGENTS.md 3.3, still governing): development/fixtures
40k, universe seeding/refresh 60k, paper 40k, analytics 40k, hosted demo
80k, reserve 150k, slack 90k. ML ingestion draws from development/seeding
envelopes and must name which. Paper defaults (15m, at most 10 pools,
roughly 1,000 calls/day) override older plan defaults.

Cost drivers for ML datasets (cold-cache estimates from verified caps;
cache coverage only lowers actuals; see evaluation doc section 1):
hourly coin history dominates (31 days per call). A first representative
sample (10 assets, 1h, 2 years, about 240 calls, plus daily about 50) is
cheap **if** credits remain. VERIFY before spending. Pool 15m history is
the expensive axis (about 18 calls per pool per 6 months) and must be
budgeted pool-by-pool with dry-run prints (`plan_dataset_build`,
`modellab/build.py:60-85`). Plans over 2,000 calls need `--yes
--i-know-the-cost` by existing CLI convention.

Controls already in place, reused unchanged: cache-first with zero calls on
repeat builds, raw-response replay, single-flight dedupe, token bucket,
backoff honouring `Retry-After`, circuit refusal past hard budget, dry-run
estimates before spend, ingestion estimator in
`modellab/datasets.py:232-265` whose document states its basis.

## 2. LLM/API budget: drafting only, expected near zero for training

CONFIRMED: the only LLM surface is the browser-direct copilot (audit 3.6):
keys in IndexedDB-only encrypted storage, memory-only messages, explicit
user review, output constrained to `strategy/v1`, no backend proxy, no
telemetry, cancellable. DECISIONS (11 December) fix it as drafting-only.

Policy for Model Lab:

- LLMs may phrase explanations from stored evaluation JSON (numbers
  verbatim) and draft candidate rule documents for human review.
- LLMs must never optimise parameters, score candidates, set probabilities
  or promote models. Deterministic search over the engine is orders of
  magnitude cheaper per trial and auditable; LLM trials are not counted
  in attempts because they must never enter selection.
- Spend is opt-in per user action in the browser; there is no server-side
  LLM budget to guard and none is proposed. If explanation drafting moves
  server-side later, it needs its own counter, cap and DECISIONS entry
  before any token is spent.
- Provider validity anecdotes from December (preflight failures, retired
  endpoints) are recorded in DECISIONS and must not be worked around by
  proxying browser security. Do not infer key validity from preflight.

## 3. Compute: what is measured

CONFIRMED measurements (24 December 2026, developer machine):

- 8 logical CPUs, Windows 11, Python 3.13.3.
- Optional `ml` extra installed: scikit-learn 1.10.0, numpy 2.5.5,
  scipy 1.18.1. Default installs import `modellab` without the extra
  (lazy import, `models.py:116-124`).
- GPU: NVIDIA Quadro M1000M, 2048 MiB (Maxwell). Modern PyTorch CUDA wheels
  do not target this generation usefully; **no GPU training is planned or
  costed anywhere in these documents**. Treat GPU as absent for planning.
- Storage: local database 325 MB; raw cache and artifacts gitignored.
  Artifact retention belongs in the runbook (hash-referenced files under
  the models directory, `executor.py:173-177`).

VERIFY (hosted): Render free-plan API (`render.yaml:29`), single instance
by design (per-process limiter, SQLite single writer precedent), Docker
image installs the package **without** `[ml]` (`Dockerfile:20`), paper
worker service commented out (`render.yaml:92-104`), cache on `/tmp`
(ephemeral). Hosted training today would fail on import and would lose
artifacts on restart. Fixes are roadmap Phase 0 (image extra, persistent
volume decision, worker separation). No hosted training cost is claimed
until one small bounded job is measured on the target host class.

### 3.1 Training cost model (estimates, assumptions stated)

Tabular logistic/GBM training cost scales roughly with rows times features
times iterations. Order-of-magnitude planning estimates on 8 CPU cores
(ASSUMPTION, to be replaced by measured timings in ML-03 real runs):

| Workload | Rows x features | Estimator time (planning) | Notes |
|---|---|---|---|
| Logistic, 1 asset 1h 2y | ~17k x 20 | seconds | Current executor scale |
| Logistic, 10 assets pooled 1h 2y | ~170k x 20 | under a minute | Feature build dominates |
| GBM shallow, 170k x 20 | ~170k x 20 | 1 to 5 minutes | Early stopping on validation |
| Engine backtest, 1 pool 15m 6mo | 17.5k bars | seconds to a minute (measured by existing caps: 50s child timeout, 6k candle hosted cap) | Optimiser cost = candidates x this |
| Optimiser, 24 candidates, 1 pool | 24 backtests | minutes | Hosted candle/timeout caps bind first |

Bottlenecks in order: (1) engine evaluations in optimisation (multi-pool
15m worst), (2) registry batch feature recomputation (pure Python loops;
vectorisation is roadmap work only if profiling demands it), (3) provider
quota for history depth, (4) worker tick contention (G10). Estimator fit
itself is rarely the bottleneck at these sizes, which is why deep learning
adds cost without adding feasible capacity.

Job discipline (built, `modellab/store.py`): digest dedupe (identical work
runs once), deadline expiry sweep, one running job at claim, per-owner
pending bound, state-guarded finish/cancel, failed-experiment safe retry,
graceful stop preserving completed folds. Roadmap moves claims out of the
10-second paper tick (separate worker or time-sliced passes) before
multi-asset sizes; until then training passes are bounded and may delay a
tick (accepted at current sizes, DECISIONS ML-03c).

## 4. Efficient local vs external: decision

Local CPU with scikit-learn wins for every planned workload: data is
small, models are tabular, reproducibility requires same-machine
determinism for replay parity, and artifacts/context never leave the
store. External training/inference is rejected until measured local cost
fails a stated budget (roadmap acceptance thresholds). LLMs stay external
only where language is the task (drafting/explanation), browser-direct,
never in the numerical loop. This separation is already the project's
recorded position (DECISIONS 11 December; audit section 5).

## 5. Staged scaling plan (each stage gated)

| Stage | Scope | Gate to enter | Gate to exit |
|---|---|---|---|
| S0 | Synthetic/cache-local pipeline proofs (done: 70 tests) | ML-01..07 code | API wiring (roadmap Phase 0) |
| S1 | One-asset real-data baseline vs logistic meta-label (BTC 1h after verified ingestion, or best-covered pool 1h) | Credit verification; label fix (G3/G4) | Holdout report vs baselines published either way |
| S2 | Efficient model comparison: logistic vs GBM challenger, same splits/labels | S1 instrumentation (calibration fit, plateau, 1x/2x) | Head-to-head verdict with intervals |
| S3 | Small multi-asset experiment (top-10 snapshot rule, pooled + per-asset dispersion, joint-time splits) | S2 winner or honest tie-keeps-logistic | Leave-one-asset-out dispersion reported |
| S4 | Broader crypto coverage (pools 15m/1h within envelope; dead pools included by universe criteria) | S3 cost measured; budget envelope named | Universe-seeded dataset v2 frozen |
| S5 | Stocks expansion | R10 calendar/adjustment semantics + validated Twelve Data plan (VERIFY) | Refusals lifted by tests, not by flag |
| S6 | Continuous learning + paper feedback | PAPER-003/DEPLOY-001 gates; replay parity exact | ML-08 calibration feed behind parity |

No stage may borrow budget silently from another: provider calls charge
the named envelope, LLM spend stays browser-opt-in, compute stays inside
job deadlines/concurrency. Dry-run estimates precede every spend; the
estimate document travels with the experiment.

## 6. Observability for cost

Per experiment document: provider calls estimated and (on refresh) actual
from `api_ledger` accounting, engine evaluations count (optimiser
attempts), wall-clock runtime, rows/features, artifact bytes, seed and
code provenance. `pnpm budget` remains the human surface for provider
totals (attempts vs credits labelled distinctly). Job failures record
plain reasons; budget refusals surface as named refusals, never silent
skips. Hosted metrics: none claimed until the worker separation lands;
then tick delay, job queue depth and refusal counts join the health
surface (roadmap).

## 7. Unverified budget items

1. Remaining CoinGecko credits (owner dashboard + hosted `pnpm budget`).
2. Twelve Data plan, validity and adjustment semantics (owner check).
3. Hosted CPU speed, memory and volume persistence for training (measure
   one S1-class job on target host class).
4. LLM provider costs for explanation drafting (browser-opt-in; measure
   only if server-side drafting is ever proposed).
5. Whether GBM beats logistic enough to pay its (small) extra compute;
   S2 answers with measured times and holdout deltas.

## Reconciliation addendum, 25 December 2026 (supersedes conflicting text above)

Full reasoning in [ML_RECONCILIATION.md](ML_RECONCILIATION.md) (D1, D11).
The market-data training budget is **zero until written licensing answers
exist**: CoinGecko's current licences do not permit AI model training, and
stored data must be deleted when access ends (dated published reports
excepted). Quota arithmetic (full coin history about 105 calls per asset)
is retained only as feasibility information for a future permitted source.
Training runs locally from the command line. The Render free tier
(verified: 0.1 CPU, 512 MB, spin-down with filesystem loss, no background
workers) cannot train; the hosted image (Python 3.12) serves stored JSON
reports only and needs no scikit-learn. Staged scaling S0 to S6 is replaced
by reconciled phases R0 to R6, R3 being the first licence-gated evidence run.
