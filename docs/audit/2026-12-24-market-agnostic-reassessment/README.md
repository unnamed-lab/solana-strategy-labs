# Strategy Lab reassessment: market-agnostic, CoinGecko-centred

Date: 24 December 2026. Baseline: branch `main`, HEAD `0728710`
(17 December 2026, "fix(api): materialise candle evidence with portable CTE fence").
Status of this pack: audit only. No product code changed. No commit made.

## Question answered

How Strategy Lab supports a broad range of markets without coupling to Solana
pools, how verified CoinGecko capability gates each workflow, and how
long-only, short-only and long-and-short strategies are represented and tested.

## Documents

| File | Contents |
|---|---|
| `AUDIT_PLAN.md` | Workstreams, method, tools actually used, evidence limits |
| `EXECUTIVE_SUMMARY.md` | Findings, verdicts, first three milestones, highest-value next step |
| `CAPABILITY_MATRIX.md` | Implemented / partial / broken / planned by feature, with file evidence |
| `COINGECKO_CAPABILITIES.md` | Endpoint families used, verified limits, plan dependency, unused families |
| `BACKTEST_AND_DATASET_CONTRACT.md` | Correctness audit, canonical dataset contract, long/short test plan |
| `INDICATORS_AND_MARKET_STRUCTURE.md` | Phased registry programme, Smart Money Concepts honesty rules |
| `STRATEGY_SCHEMA_AND_MIGRATION.md` | Solana coupling inventory, schema v2 proposal, reversible DB/API migration |
| `PRODUCT_UX_AND_INFORMATION_ARCHITECTURE.md` | Why the product feels overwhelming, proposed modes and screens |
| `PAPER_AND_LIVE_EXECUTION.md` | Separate roadmaps and safety gates for backtest, paper, live data, execution, stops |
| `PERFORMANCE_SECURITY_RELIABILITY.md` | Measured baseline (16 Dec), budgets, security findings |
| `ROADMAP.md` | Staged roadmap with acceptance criteria per milestone |

## Status legend

- **Verified**: tests and/or browser evidence on record, scoped to the claim.
- **Implemented**: code exists and targeted tests pass; full-suite or hosted proof may be stale.
- **Partial**: works only within narrowed conditions.
- **Broken**: advertised or implied capability does not work as presented.
- **Planned**: design or partial code exists; no supported user workflow.
- **Blocked**: needs credentials, provider budget, hosting, or an owner decision.

## Evidence rule

Capability means verified from code, tests, recorded provider responses or
browser records dated below. Public CoinGecko marketing material and the
Docs MCP describe what an endpoint can do; they do not prove what the current
key, plan or cache can do. No live provider call was made for this audit.
