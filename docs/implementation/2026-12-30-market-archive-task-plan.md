# Global crypto market archive acquisition

## Goal
Collect and validate a durable, honest, offline, global-market top-50 archive before provider access expires.

## Phases
- [x] Audit existing global-coin universe, cache, billing, access and licence constraints
- [ ] Design bounded cache-aware requests and persistent archive with offline tests (blocked on retention and training rights)
- [ ] Run authorised preflight and breadth-first acquisition (blocked on retention rights; no paid calls)
- [x] Validate existing local coverage without provider calls; report blockers

## Decisions
- Keep global coin data separate from Solana pool OHLCV. Never manufacture candles or volume.
- Preserve the large pre-existing dirty working tree; stage only newly owned paths.

## Blockers and errors
- Provider terms at https://www.coingecko.com/en/api_terms sections 6 and 10 require deletion of stored API data on termination. Licensing FAQ at https://support.coingecko.com/articles/1043089972-what-are-the-differences-between-commercial-and-custom-licenses FAQ 12-13 explicitly excludes AI training and public dataset creation under standard licences. Need written, scope-specific permission for offline retention after 31 Dec and model training before further collection for this objective. Existing owner training confirmation is not documented post-expiry retention permission.
- Existing universe snapshot `MODEL_UNIVERSE_50_SNAPSHOT.json` has 41 resolved and 9 ambiguous tickers and is not the market-cap top 50 (XRP absent). No paid provider calls made, quota not rechecked in this session.
- Existing read-only SQLite inspection: 16,400 daily records across 41 assets (400 each), 140,274 hourly records across eight assets, no stored coin 15m. These are previously collected data, not this session's downloads; no raw-data copies or alterations made.
- `pnpm check` stopped at Ruff format on four existing unowned in-flight files (`api/build.py`, `engine/loop.py`, `modellab/fetch.py`, `strategy/compile.py`); no application tests were reached. Do not reformat unrelated work.
