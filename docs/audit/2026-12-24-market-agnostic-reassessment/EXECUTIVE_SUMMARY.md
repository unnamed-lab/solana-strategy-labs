# Executive summary

## Where Strategy Lab stands

Strategy Lab is a mature simulation-only research product, not a demo shell.
On `main` at `0728710` it has: a deterministic engine (v0.9.0) with spot and
synthetic margin, next-open fills, three cost models and reproducible runs;
22 registered indicators with causality checks; a Solana-pool dataset path
and a CoinGecko coin-OHLC path (1h/1d, `referencePrice` costs, long-only);
historical replay; wallet sign-in and result anchoring; a forward paper
journal and processor that are deliberately not public; and extensive tests
(last full records 15 to 16 December 2026). The 9 December audit's critical
financial defects (split attribution, halted entries, liquidation
obligations, CPMM stress scaling) are recorded as fixed and verified in the
ledger (FIN-01 to FIN-07).

What it is not yet: a coherent market-agnostic product. Multi-market support
exists as a second, quieter path bolted onto a pool-first product: the asset
flow was added on 15 December without changing navigation, vocabulary or the
capability model. The result is honest machinery under a confusing surface.

## What works

- Backtest core for pools (spot long, margin long/short, modelled borrow and
  cross-margin liquidation): implemented and tested; targeted suites green
  again on 24 December (198 backend tests across asset runs, margin,
  datasets, client, loop, execution integrity).
- Coin reference backtests (BTC/ETH class): implemented, reproduced exactly
  in December records (`run_7ec8e7757759ed4e`, `run_a5d81326113c9b46`),
  volume-reading strategies and shorts refused by name.
- Dataset integrity: content-hashed fingerprints, provenance per candle,
  gap counts without forward fill, exact-window refusals.
- Reproducibility: manifest hashing and `reproduce` with legacy semantics
  preserved (FIN-04, FIN-11).
- Paper journal integrity (M1) including PostgreSQL restore drills.
- Performance fixes of 16 December (skeletons, single-flight access, deferred
  web3, batched pool listing, materialised evidence CTE).

## What is broken or misleading

1. **Short-only cannot be built.** The schema requires a long `entry`
   (`strategy/schema.py:337`); the ticket emits both entries when set to
   "short" (`web/lib/lab/ticket.ts:93`); the builder schema allows only
   `long|both` (`web/lib/strategy-builder.ts:36`). Short-only runs exist only
   as test fixtures with an inert long entry. Direction is derived five
   different ways across ticket, projection, builder, contract and manifest.
2. **Capability is invisible until failure.** `MarketAsset` hard-codes
   `chart_only=True` (`markets/models.py:50`) even for backtestable coins;
   eligibility surfaces as 422 errors at run submission, not as search-time
   facts. Discoverable, chartable, backtestable and paper-capable are not
   distinguished anywhere in the UI.
3. **The coin path is labelled in pool vocabulary.** Asset datasets store the
   instrument in a field named `pool_id` with value `coin:<id>`
   (`ingest/datasets.py:293`); `pool_ids` is the run request field for coins
   too. Pool datasets hard-code `network: solana` and `token_side: base`
   (`ingest/datasets.py:124`).
4. **Discovery has four doors.** `/markets` is routed but absent from sidebar
   navigation (`sidebar.tsx:37` lists Lab, Runs, Strategies, Universe,
   Reports, Settings); Universe is pool-only; Lab contains separate pool and
   asset history forms and selectors. Users cannot tell where a market
   search should start.
5. **Coin candle immutability is overstated near the trailing edge.**
   CoinGecko warns values may revise for up to 2 days; the client caches
   closed coin ranges for a year (`client.py:547`) with only a 15-second
   close grace. Stored runs still reproduce (they replay stored bars), but
   "verified" provenance for the newest two days is stronger than the source
   supports.
6. **Documentation drift.** `docs/PRODUCT.md:6` still defines the user as a
   "Solana spot trader"; `PROJECT_STATE.md:7` describes a stale branch and
   187 tracked modifications that no longer exist. The judge access code was
   committed to git history (`08ddf29`, recorded in SESSION_LOG 15 Dec);
   rotation is an owner action still open.

## Why the product feels overwhelming

The machinery offers power through accumulation: two market paths, two
strategy editors (guided ticket and visual builder), five direction
derivations, pool and asset history forms, Runs plus Reports plus Replay for
one run lifecycle, and a Universe page that duplicates discovery. Every
screen asks the user to re-derive what the system already knows: is this
asset backtestable, at what timeframe, with what costs, in which direction?
Progressive disclosure exists in places (quick guide, ticket sheet) but the
underlying model leaks everywhere: `pool_id`, `coin:`, `spot/margin`
duplicating direction, and refusal-at-submit instead of eligibility-at-search.

## Preserve, refactor, replace

**Preserve**: engine loop, compiler, indicator registry and causality probe,
cost models, splits, manifest/reproduce, replay store, cache provenance and
ledger/budget guard, paper journal design, auth model, design tokens and
shell components.

**Refactor**: dataset identity (`pool_id` to `instrument_id`, `dataset/v2`),
capability derivation from coverage, direction handling (one declaration,
schema v2), Lab market selection (one picker), navigation (Discover merges
Markets and Universe), run lifecycle routes (Reports as run detail).

**Replace**: nothing wholesale. The pool path becomes one adapter behind the
canonical dataset contract, not a parallel product. Twelve Data stock/forex
catalogue stays chart-only until a calendar and cost model exist, or is
retired by owner decision. No live execution code exists to replace.

## Recommended product experience

Modes as workspace states inside one Lab, not new top-level navigation:

- **Discover**: one capability-aware search (crypto coins, pools, chart-only
  stocks/forex clearly labelled). Each result states four facts: reference
  chart, candlestick analysis, backtest at native timeframes, forward paper.
- **Explore**: chart-first analysis of one instrument with coverage,
  indicators and causal price-action overlays; no ticket visible.
- **Research**: same Lab surface with rule building (direction first-class:
  long only, short only, both), dataset validation, backtest, splits,
  costs and risk side by side. Advanced controls disclosed progressively.
- **Forward** (later, gated): paper sessions appear only with a supported
  feed; live execution stays absent until venue gates in
  `PAPER_AND_LIVE_EXECUTION.md` pass.

## Highest-value next milestone

**M1: Canonical instrument and capability dataset (`dataset/v2`).** One
provider-independent instrument identity, coverage-derived capability flags,
and adapter boundaries for pool OHLCV and coin OHLC, with zero engine
semantics change and zero provider calls required. It precedes UX work
because eligibility must be true before screens can show it; it precedes
schema v2 because direction validation needs declared dataset capabilities
(volume, native intervals, short eligibility); and it is reversible because
stored `strategy/v1` documents and run manifests are untouched. Detailed in
`ROADMAP.md`. Entry gate: one full `pnpm check` rerun plus the stale-state
corrections already applied with this pack.

## First three milestones

1. **M1 Canonical dataset and capability model** (data architecture).
2. **M2 Direction-first strategy schema v2** with exhaustive long/short
   oracle tests and reversible v1 migration.
3. **M3 Lab and discovery consolidation** (one picker, Discover navigation,
   Explore/Research modes, fresh browser suite).

## Principal risks

- The Analyst key expires 31 December 2026 (project AGENTS): after that,
  live seeding must use stored data or a renewed/demo arrangement; M1 needs
  no calls, which is deliberate.
- Hosted verification remains owner-side (DEPLOY-001); sandbox egress cannot
  reach the deployed hosts. Hosted catalogue seeding is blocked (MM-10).
- Schema v2 touches compiler, loop, contracts and saved documents: the
  largest correctness risk in the roadmap, contained by dual-read migration
  and legacy reproduction tests.
- Any live-execution ambition before feed, reconciliation and credential
  design exist would be unsafe; the roadmap keeps it last and gated.
