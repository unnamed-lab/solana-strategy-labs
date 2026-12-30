# Global crypto market archive acquisition

## Goal
Collect and validate a durable, honest, offline, global-market top-50 archive before provider access expires.

## Phases
- [x] Audit existing global-coin universe, cache, billing, access and licence constraints
- [x] Build coin-only ranked top-50 cache-aware chunk planner, checkpoints and synthetic offline tests; run the read-only CLI against the existing store (no provider calls)
- [ ] Integrate an approved bounded acquisition operator with a single-flight lease after verifying the actual clearance and current provider budget; current fetch function requires a supplied guarded client and a locked universe
- [ ] Run authorised preflight and breadth-first acquisition (blocked on retention rights; no paid calls)
- [x] Validate existing local coverage without provider calls; report blockers

## Decisions
- Keep global coin data separate from Solana pool OHLCV. Never manufacture candles or volume.
- Preserve the large pre-existing dirty working tree; stage only newly owned paths.

## Blockers and errors
- The hackathon listing confirms Analyst access and use for the builder's hackathon project through 31 December. API Terms section 11.3 prioritises a specific executed or signed-off agreement in a conflict. The owner's reported written clearance is not present in the accessible repository and no email integration is available. Its exact scope for post-access retention and ML training remains unresolved; the listing alone does not answer those two questions. Do not assume an Enterprise plan is necessary. Preserve existing stored data pending that review.
- Offline preflight: `.venv/Scripts/python.exe -m strategy_lab.modellab.coin_archive --database data/strategy-lab.sqlite --start 2018-01-01 --end 2026-12-30` writes only to stdout. Local ranked snapshot: 50 IDs with BTC, ETH, SOL, XRP; 5,124 pending hourly and 918 pending daily chunk windows. Counts are planning estimates, not provider quota or guaranteed historical availability. A report was kept in ignored `.cache/coin-archive-offline-plan.json`. No API request or archive-table migration on the developer database.
- Existing universe snapshot `MODEL_UNIVERSE_50_SNAPSHOT.json` has 41 resolved and 9 ambiguous tickers and is not the market-cap top 50 (XRP absent). No paid provider calls made, quota not rechecked in this session.
- Existing read-only SQLite inspection: 16,400 daily records across 41 assets (400 each), 140,274 hourly records across eight assets, no stored coin 15m. These are previously collected data, not this session's downloads; no raw-data copies or alterations made.
- `pnpm check` stopped at Ruff format on four existing unowned in-flight files (`api/build.py`, `engine/loop.py`, `modellab/fetch.py`, `strategy/compile.py`); no application tests were reached. Do not reformat unrelated work.
