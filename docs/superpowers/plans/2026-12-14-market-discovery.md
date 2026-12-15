# Solana market discovery implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Find and inspect a Solana pool, then validate the exact market and dates before running.

**Architecture:** Keep GET cache-only. Use a guarded POST for a bounded CoinGecko search, followed by a separate explicit history POST. The engine and the browser check the content-bound dataset.

**Tech Stack:** FastAPI, SQLite, CoinGeckoClient, Next, Zod, pytest, Vitest, Playwright.

**Spec:** Automatic Solana Market Discovery and Historical Data Availability, DATA-001 in `docs/implementation/TASK_LEDGER.md`.

## Global constraints

Preserve restricted mode, server credentials, quota and existing edits. Only isolated storage and offline tests. No staging, commits or pushes.

## Review focus

- Different mints with the same symbol and case-sensitive addresses.
- Failed discovery is distinct from empty search. Repeat requests reuse cached metadata.
- A different pool, mint or fingerprint must fail even when counts agree.
- A missing middle interval can have full fetch coverage and no flagged bars.
- Editing dates and restoring them must still require revalidation.

### 1. Discovery and selection

- [ ] Add `backend/tests/test_market_discovery.py`: verify absent, excluded and exact matches, no pool writes, quota and retry. Run with `pytest backend/tests/test_market_discovery.py` before and after implementation.
- [ ] Update `api/research.py`, `api/history.py`, `api/security.py` and ingest metadata. Return exclusion counts and snapshots for POST `/api/research/discovery` with `{q,page}`; check expected mints on history load.

### 2. Data quality

- [ ] Exercise duplicate, order and incomplete data with `pytest backend/tests/test_web_history.py backend/tests/test_datasets.py`. Reject invalid pages in `ingest/client.py` and block incomplete strict datasets in `api/runs.py`.
- [ ] Add Vitest regressions for missing, inconsistent, stale and wrong-identity responses. Update `web/lib/contract`, `web/lib/lab/history.ts` and `readiness.ts`.

### 3. Lab and evidence

- [ ] Test and add the discovery proxy, inspector, identity handoff and eligibility evidence in `web/app/api/research`, `web/components/lab` and `web/tests/lab`. Suggestions require observed clean candles, user choice and validation.
- [ ] Run `pnpm check`, `pnpm --dir web test:e2e`, and isolated browser regressions: SPCXx 2184/25, TSLA 180/0, TSLA 532/720 blocked. Check keyboard, mobile, error recovery, invalidation and JSON export.
