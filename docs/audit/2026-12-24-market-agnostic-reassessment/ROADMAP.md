# Implementation roadmap: market-agnostic Strategy Lab

> **For agentic workers:** REQUIRED SUB-SKILL: execute task-by-task with
> test-first steps and a reviewer gate per milestone. This roadmap is the
> spec; each milestone below names files, tests and acceptance numbers.

**Goal:** a capability-driven, market-agnostic research platform where every
workflow (discover, chart, backtest, paper) is gated by verified data.

**Architecture:** one engine, one canonical dataset contract, provider
adapters at the edge (pool OHLCV, coin OHLC), direction-first strategy
documents (v2) with dual-read v1 migration, modes inside Lab.

**Tech stack:** Python/FastAPI/SQLite+PostgreSQL (existing), Next.js/zod
(existing), CoinGecko REST via the one-door client. No new paid services.

## Global constraints

- Simulation only until Stage 6 gates; no live order path before then.
- No provider calls in tests; live sampling capped and ledgered, fixtures
  recorded from first real response.
- Stored `strategy/v1` documents and run manifests reproduce unchanged.
- No destructive migrations; expand-contract only, with rollback noted.
- UK English, no em dashes, tabular numerals, Simulation badge persistent.
- `pnpm check` green at every milestone exit (full run, not targeted only).

## Review focus (failure inputs every milestone must pin with a test)

1. Asset with identity but no history for the requested window: refusal by name, nothing shortened.
2. Volume-reading strategy on a volume-null dataset: refusal before simulation.
3. Short-only strategy on spot curves and on coin series: named refusal with the fixing action.
4. Revised trailing coin bars changing a fingerprint between validate and run: revalidation required.
5. Mixed instruments with incompatible cost models in one selection: grouped or refused at selection time, never at submit only.

---

## Stage 0: Stabilisation (entry gate for M1, about half a day)

| Item | Acceptance |
|---|---|
| Full `pnpm check` rerun on HEAD | Green, or failures triaged into ledger with owners before M1 starts |
| Stale state corrections | PROJECT_STATE branch/addendum fixed (done with this audit pack); PRODUCT.md Solana-only user definition queued for M3 rewrite |
| CI action pinning | `.github/workflows/ci.yml` actions pinned by SHA with version comments; workflow green |
| Judge code rotation | Owner decision recorded; code removed from repo files proposed, dashboard-injected only |

## Stage 1: Research engine honesty

### M1. Canonical instrument and capability dataset (`dataset/v2`): highest value

**User problem:** eligibility is invisible; pool vocabulary leaks into asset
identity; trailing coin revisions can freeze stale bars as "verified".

**Scope:**

- `dataset/v2` document per the contract in
  `BACKTEST_AND_DATASET_CONTRACT.md`: `instrument_id`, volume null-safe,
  revision horizon, coverage ranges, execution hints.
- Capability derivation from stored coverage: discoverable, reference-chartable,
  candlestick-analysisable per interval, backtestable per strategy
  requirements, paper-capable (false everywhere until Stage 5 feed).
  Replaces the `chart_only` blanket (`markets/models.py:50`) with derived
  fields; stored rows gain capabilities only via re-derivation jobs, never
  by editing history.
- Adapters: pool OHLCV (network parameterised, Solana first) and coin OHLC
  range (revision window: refetch trailing 2 days plus grace on dataset
  build; fingerprint includes `retrieved_at`).
- Additive storage: `instruments` table and `instrument_id` mapping;
  `coin:<id>` and pool addresses map deterministically. API: dataset
  responses gain `instrument_id` and `capabilities`; `pool_ids` remains an
  accepted alias. No engine file changes beyond dataset intake types.

**Files:** create `ingest/dataset_v2.py`, `ingest/capabilities.py`,
adapter modules under `ingest/adapters/`; modify `ingest/datasets.py`
(emit v2 alongside v1), `ingest/client.py` (network param, coin trailing
refetch), `api/research.py`, `api/markets.py`, `api/history.py` (capability
fields), web dataset contracts (`web/lib/contract/`), Lab selectors display
badges (minimal: text only, full UX in M3).

**Tests (task order):** adapter golden fixtures (pool, coin 1h, coin daily,
gap series, revision-window series); capability derivation table tests
(identity-only, partial coverage, complete, volume-null, wrong interval);
dataset refusal tests (duplicate conflict, misaligned, forming, revised
trailing bar invalidates fingerprint); parity test: v1 pool dataset content
hash equals v2 content hash for same bars.

**Acceptance:** targeted suites plus full `pnpm check` green; zero provider
calls in tests (network-blocked run); BTC 1h stored dataset revalidates with
identical fingerprint; capabilities shown for BTC, a pool, and a chart-only
stock fixture differ correctly; rollback drill: flag off v2 emission, v1
paths serve December runs unchanged.

**Exclusions:** no schema v2, no UI restructuring, no new instruments, no
live calls beyond already-recorded fixtures.

### M2. Direction-first strategy schema v2

**User problem:** short-only inexpressible; direction derived five ways;
shared exit/stops; no flip policy.

**Scope:** schema v2 per `STRATEGY_SCHEMA_AND_MIGRATION.md` (direction enum,
per-direction entry/exit/stops/sizing, `reversal` policy, `requires`
capabilities); compiler dual-read v1 and v2 into one IR; loop changes
limited to per-direction evaluation, flip grouping, and requirement checks
against M1 capabilities; manifest records document schema plus IR hash;
web contracts gain v2 union; ticket emits explicit direction (short-only
either emits short-only v2 or is hidden where unsupported, never both).

**Files:** `strategy/schema.py`, `strategy/compile.py`, `engine/loop.py`
(close phase, flip grouping), `engine/manifest.py`, `api/runs.py`
(requirement refusals replace derived-direction logic), `web/lib/contract/
strategy.ts`, `web/lib/lab/ticket.ts`, `web/lib/strategy-projection.ts`,
engine and contract tests.

**Tests:** the 12-oracle long/short plan in
`BACKTEST_AND_DATASET_CONTRACT.md`; v1-to-IR canonicalisation fixtures for
every stored-shape family (spot long, margin both, fixture short-only);
legacy reproduction suite unchanged (FIN-04, FIN-11, FIN-01 patterns);
builder round-trip: short-only document survives save/reopen byte-stable.

**Acceptance:** all oracles green; December pool and BTC runs reproduce
bit-identical; a short-only pool strategy runs from the ticket with all
trades short; coin short-only refuses at validation with the capability
reason; full `pnpm check` green. Rollback: IR flag returns to v1-only
compilation; v2 documents refuse by name on old code paths in tests.

**Exclusions:** live execution, per-direction portfolio allocation beyond
shared account rules. Owner decision 24 Dec (DECISIONS 260): hypothetical
asset shorts are approved as a labelled modelled mode and land here:
fixed reference slippage, modelled borrow, stamped hypothetical in
manifest, reports and UI, never presented as executable.

### M3. Lab and discovery consolidation

**User problem:** four discovery doors; eligibility touchpoints missing;
pool vocabulary in asset flows.

**Scope:** Discover surface merging Markets and Universe (redirects kept);
one capability-aware instrument picker in Lab; Explore/Research mode switch
sharing chart and dataset context; direction rendered from stored document
only; Reports becomes the run-detail destination with redirects from the
per-run research page; PRODUCT.md and README feature status rewritten in
market-agnostic terms; copy pass removing pool-first onboarding.

**Files:** `web/app/markets`, `web/app/universe` (redirects), new Discover
components, `web/components/lab/*` (picker consolidation, mode switch),
`web/components/shell/sidebar.tsx`, `web/app/reports`, docs.

**Tests:** Playwright suite extended: discover-to-chart-to-run journey for
a coin and a pool; capability badge assertions; direction short-only journey
end-to-end in the sandbox; keyboard path; 390px and 320px overflow checks;
screenshot baselines at 1440 and 390.

**Acceptance:** 47-case suite plus new journeys green on production build;
no route loses a deep link (redirect tests); `pnpm check` green; impeccable
detect clean on changed files.

**Exclusions:** new indicators, paper UI, execution anything.

## Stage 2: Advanced analysis (after M3)

### M4. Indicator completion (Phase A)

StochRSI, Supertrend, Keltner, UTC-day session VWAP with volume gating.
Registry spec gains `capability`/`kind`/`known_at`. Acceptance: golden
fixtures Python↔web parity per indicator, causality probe pass, capability
refusal tests on volume-null datasets.

### M5. Market structure events (Phases B and C)

Swing detector, BOS/CHOCH states, FVG, sweep/equal levels, premium/discount
series: visual overlays first with confirmed-only rendering, then executable
operands one by one behind the graduation rule (visual parity, truncation
invariance, paper probe, version bump). SMC copy carries the honesty
boundary at point of use. Acceptance per detector: oracle series tests and
rewind parity in replay.

## Stage 3: Forward paper (Stage 5 in long-term numbering)

### M6. Instrument-generic paper over a real feed

`instrument_id` paper bars, `ClosedBarSource` with REST poller for pools
and coins, freshness and gap rules, staged public release gates per
`PAPER_AND_LIVE_EXECUTION.md` B and C. Acceptance: restart catch-up parity
against continuous run on feed-backed bars, kill-switch drill, quota proof,
restore drill with a live session. Security review pass mandated here.

## Stage 4: Controlled execution design

### M7. Execution and stop-management design (no funds)

Venue selection criteria, credential custody design, order lifecycle and
reconciliation spec, stop guarantee labelling. Implementation only after a
separate owner-approved design and sandbox proof. Explicitly excluded from
M7: real-money trading.

## Stage 5: Advanced research

Walk-forward refit sweeps with declared parameter spaces, PBO surfacing,
portfolio comparison across runs with differing dates/costs made explicit
(FIN-08 to FIN-10 backlog), guarded AI draft assistance with verification
records. Each item enters only with acceptance tests named up front.

## Milestone order rationale

M1 before M2: direction validation needs declared capabilities. M2 before
M3: the UI must render one direction truth. M3 before indicators: overlays
need the Explore surface. Paper after structure work because the journal
already exists and the missing piece is a trustworthy feed, which M1
revision and freshness rules inform. Execution last, gated, as the risk
register in `PAPER_AND_LIVE_EXECUTION.md` requires.

## Next action

Approve M1 scope (or amend the hypothetical-short and Twelve Data decisions
noted in the executive summary), then run Stage 0 gates and start M1 with
the task list above.
