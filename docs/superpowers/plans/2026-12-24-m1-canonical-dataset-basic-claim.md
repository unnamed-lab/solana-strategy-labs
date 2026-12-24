# M1 Canonical Dataset and Basic Claim Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Land milestone M1 from the 24 Dec reassessment (canonical `dataset/v2` instrument identity and coverage-derived capabilities, additive and fingerprint-stable) plus the owner-approved basic-tier claim gate replacing the judge-code UI.

**Architecture:** New pure capability helpers in `ingest/capabilities.py`; v2 fields merged outside the hashed v1 identity in `ingest/datasets.py`; coin trailing-edge cache TTL shortened inside the revision horizon. Basic tier: new `basic_claims` table, X oEmbed post verification in `api/auth.py`, tier resolution in `api/access.py`, three-step claim UI in `research-access.tsx`.

**Tech Stack:** Python 3.12, FastAPI, Pydantic, SQLite/PostgreSQL store patterns, pytest; Next.js/TypeScript/zod, Vitest.

**Spec:** `docs/audit/2026-12-24-market-agnostic-reassessment/ROADMAP.md` (M1), `BACKTEST_AND_DATASET_CONTRACT.md`, `STRATEGY_SCHEMA_AND_MIGRATION.md`; owner decisions recorded in `docs/implementation/DECISIONS.md` entries 260 to 263.

## Global Constraints

- No live provider calls in tests; X oEmbed verification is mocked in tests.
- Stored `strategy/v1` documents and v1 dataset fingerprints reproduce unchanged.
- No destructive migrations; additive schema only.
- UK English, no em dashes in new prose.
- `pnpm check` green at milestone exit (Stage 0 baseline run in background at branch start).

## Review Focus

- Identity-only asset (no stored candles): capabilities say discoverable, not chartable or backtestable.
- Volume-null coin dataset: `volume_available` false, short model hypothetical-labelled, never executable.
- Claim with a post by another account, malformed URL, or unreachable oEmbed: refused or 503, no grant row.
- Claim without wallet session: 401, no grant.
- Revised trailing coin range: short cache TTL inside revision horizon, long TTL outside.

---

### Task 1: Decision records and plan artefacts

**Files:**
- Modify: `docs/implementation/DECISIONS.md` (entries 260 to 263)
- Create: this plan; ledger `.superpowers/sdd/m1-canonical-dataset-basic-claim/progress.md`
- Replace: `JUDGE_ACCESS.md` contents with rotation notice (never read the old contents)

- [ ] Append DECISIONS 260 to 263 (M1 approval, hypothetical shorts approved for M2, Twelve Data chart-only, basic claim model).
- [ ] Overwrite `JUDGE_ACCESS.md` with a notice that the code moved to env-only claim flow.
- [ ] Verify: `git diff --stat` shows docs only.

### Task 2: Capability derivation and instrument identity

**Files:**
- Create: `backend/src/strategy_lab/ingest/capabilities.py`
- Test: `backend/tests/test_capabilities.py`

**Interfaces:**
- Produces: `pool_instrument_id(address) -> str`, `coin_instrument_id_v2(coin_id) -> str`, `capabilities_for(*, intervals_present, intervals_complete, volume_available, short_model) -> dict`, `REVISION_HORIZON_SECONDS = 172800`, `coin_cache_max_age(start, end, now) -> int`.

- [ ] Write failing tests: instrument id mapping (pool bare address, `solana_` prefixed, coin id); derivation table (identity-only, complete coin 1h, complete pool 15m).
- [ ] Run tests, watch fail (module missing).
- [ ] Implement minimal helpers.
- [ ] Run tests green.

### Task 3: Dataset v2 additive fields and coin revision TTL

**Files:**
- Modify: `backend/src/strategy_lab/ingest/datasets.py`, `backend/src/strategy_lab/ingest/client.py`
- Test: `backend/tests/test_capabilities.py` (extend), existing `test_datasets.py`, `test_client.py` must stay green

**Interfaces:**
- Consumes: Task 2 helpers.
- Produces: `instrument_id`, `capabilities`, `dataset_schema: dataset/v2` fields on both pool and asset dataset dicts (outside hashed identity); coin `revision_horizon_seconds` plus trailing warning; `fetch_coin_ohlc` uses `coin_cache_max_age`.

- [ ] Write failing tests: pool dataset carries v2 fields and fingerprint unchanged for fixture bars; asset dataset capabilities (volume false, short hypothetical, not executable); cache age helper boundaries.
- [ ] Run, watch fail.
- [ ] Implement.
- [ ] Run targeted suites green (`test_capabilities`, `test_datasets`, `test_client`, `test_asset_runs`).

### Task 4: Markets API capability summary and web contract fields

**Files:**
- Modify: `backend/src/strategy_lab/api/markets.py`, web dataset/asset zod contracts under `web/lib/contract/`
- Test: backend markets tests; web typecheck

**Interfaces:**
- Produces: per-asset `capabilities` summary (`backtestable_intervals` from stored `market_candles`, `volume_available: false` for crypto) alongside existing `chartOnly`.

- [ ] Write failing backend test for capability summary on seeded catalogue rows.
- [ ] Implement; run backend markets suites and web typecheck.

### Task 5: Basic-tier claim backend

**Files:**
- Modify: `backend/src/strategy_lab/config.py` (`x_handle`, `backtest_basic_daily`), `backend/src/strategy_lab/store.py` (`basic_claims` in ACCESS_SCHEMA), `backend/src/strategy_lab/api/auth.py` (check + claim endpoints, tier), `backend/src/strategy_lab/api/access.py` (`daily_limit` basic branch)
- Test: `backend/tests/test_basic_claim.py`

**Interfaces:**
- Consumes: wallet session via existing `_account`.
- Produces: `POST /api/auth/basic-claim/check {post_url} -> {verified, author}`, `POST /api/auth/basic-claim {post_url, followed} -> {tier: basic, daily, expires_at}`, access `tier: "basic"`.

- [ ] Write failing tests with mocked oEmbed (`httpx.get` monkeypatch): wrong author refused, malformed URL refused, followed=false refused, no session 401, happy path grants and access tier becomes basic with basic daily, verifier outage 503.
- [ ] Run, watch fail.
- [ ] Implement; run green plus `test_judge_access`, `test_auth`, `test_public_access`.

### Task 6: Claim flow web UI

**Files:**
- Modify: `web/lib/auth/wallet.ts`, `web/lib/contract/api.ts` (tier enum), `web/components/marketing/research-access.tsx`, tier copy in `web/components/shell/wallet-access.tsx` if it branches on tier
- Test: targeted vitest files for auth/wallet if present; typecheck and lint

**Interfaces:**
- Consumes: Task 5 endpoints.
- Produces: three-step flow (paste post, check; follow attestation, claim; unlocked basic summary with Pro $20+/month coming-soon copy). Judge code form removed from UI.

- [ ] Write or extend failing web test where a harness exists; otherwise implement and gate on typecheck/lint plus browser pass in Task 7.
- [ ] Implement steps with existing classes (`m-button`, labels, min-h-11 targets).

### Task 7: Verification, browser pass, records

- [ ] Targeted backend and web suites green.
- [ ] Full `pnpm check` run; record result honestly (background baseline from Stage 0 compared).
- [ ] Browser pass on isolated sandbox: claim flow happy path with mocked verifier is not possible through real X; verify UI states, wrong-format post refusal, unlocked state copy, Lab dataset capability badges at 1440 and 390. Name anything unverified.
- [ ] Update SESSION_LOG and audit ROADMAP notes (hypothetical shorts now approved for M2).
- [ ] Final self-review against diff (subagent tool previously failed; record outcome).
