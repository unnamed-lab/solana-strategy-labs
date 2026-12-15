# Paper forward persistence, 13 Dec 2026

The v4 bootstrap compares named columns. Keep v4 intact and add a paper marker and companion rows. SQLite uses BEGIN IMMEDIATE, PostgreSQL translates it to a transaction and an advisory lock shared with saved-strategy writes. Test restore with generated fixtures only. No developer database, live market calls or production allowlist.

# Paper continuity audit, 13 Dec 2026

Archived 970116c (0.8.0) and the edited tree (0.9.0), synthetic `test_paper_tick.bars()` and `session()` in separate interpreters over `:memory:`. At 5 then 6 bars the old forced sale moves from +3600 to +4500 seconds; the current engine marks inventory instead and exits on a signal at +5400. A temporary SQLite delete guard still fails on the 8th candle: `paper/store.py:replace_derived` rewrites published history even when `paper/tick.py` checked equal values. See docs/implementation/PAPER_TRADING_CURRENT_STATE.md. Independent feed and UI/ownership traces agree that hosted paper is disabled.

# Argus replay diagnosis (before fixes, 13 Dec 2026)

- Recorded spot fixture: fills at local indices 60, 64 (stop loss), 136; at frame 142 the browser counted 2 entries and 1 exit but labelled only the second long at $1.9713. `ReplayScreen` automatically selects the current/latest position; `projectReplayMarkers` filters by this ID and `ReplayChart.present` also removes every other level series. Data survives in the verified event chunks and the per-position chart index. `ReplayContext` can mix another open position into a selected closed trade. `.cache/argus/replay-142-before.png`.
- Native synthetic seed 42: [2026-06-01, 2026-12-01) UTC, 17,568 bars, 17,567 successive deltas of 900s. Default Generate explicitly sends `detect:false`. With detection enabled FastAPI supplies **all** bars, 3,148 delayed pivots, 1,623 resistance snapshots, and 653 forming / 195 confirmed / 47 breakout / 479 invalidated / 158 expired geometric snapshots. ATR needs 14 contiguous bars, span-two pivots need two subsequent closes. The 240 limit is a UI slice and boundary clamp. The default 100-bar freshness, quality, lifecycle and budget filters suppress historical structures even when manually selected outside that slice. Browser POST 200, 1,499 selector options at last bar, one plotted line, zero console errors. `.cache/argus/synthetic-before.png`.
- Cache-only sandbox separately contains 17,568 unique 15m SOL/USDC opens in [1781336700,1797147900). Real chart and Replay lack any automatic formation input. The strategy operand only evaluates fixed resistance breakouts; geometric review is not strategy evidence. Synthetic chart explicitly hides Drawing Studio.

# Public access audit

Baseline 970116c plus existing working changes (including untracked history, research, marketing and synthetic code). Use the actual tree, not a clean HEAD. SQLite schema v4, no ORM; single Uvicorn, Next 16.5, SIWS, server guest state. See docs/deployment/PUBLIC_ACCESS_ARCHITECTURE.md for evidence and follow-up.

# Integrity investigation, 13 Dec 2026

At 0.8.1 in the working tree, `test_loop.golden_bars` plus `golden_strategy`,
default costs except network fee 0 and `bars[6].v = 0.1` gave -136983.50816847.
Volume impact extrapolated beyond 100% and `_close` credited negative proceeds.
Only changing `bars[2].v` from 1e6 to 1000 cut quantity 100.948506167 to
4.995004995 at ts 1800. End the same fold at bars 4 and 5: `poolEnded` moves
from ts 3600 to 4500. The shared close phase manufactured both sales.
34/34 cost and loop baseline tests passed. The latest local 1h candle opens
11 Dec 18:00 UTC. Rolling through today is outside that cache.

# Interaction continuation notes

## Authority
- AGENTS.md, PROGRESS.md, DECISIONS.md and docs/ui-design/DESIGN_SPEC.md.
- Operate mode: protect focus for short creation forms; drawers retain table context.
- Existing Instrument Sans, forest surfaces and lime controls remain authoritative.
- Root PRODUCT.md, DESIGN.md and brand.md do not exist. The design specification
  in docs/ui-design is the recorded incumbent system; do not invent a new palette.

## Tool map
- Local tools: read, glob, grep, patch, shell, questions, fetch/search, skills, subagents.
- MCP servers exposed: 21st, hugeicons, opencode, web3auth. No Playwright or CoinGecko MCP currently exposed.
- UI: Impeccable plus frontend-design-guidelines, existing kit and Hugeicons.
- Browser: project Playwright/Chrome scripts. Missing MCP capability disclosed.
- Checks: Vitest, TypeScript, ESLint, Next build; root pnpm check for Python and safety gates too.
- Reviews: independent code, security, test-gap and accessibility agents at the checkpoint, as AGENTS.md requests.
- Commands: package.json scripts; no separate slash-command tool exposed.
- Skills are the installed catalogue exposed by the harness; use only the relevant UI, debugging and verification playbooks, not unrelated product tooling.

## Findings
- RunView includes the canonical parsed strategy and manifest risk/cost documents.
- Fixture summary leverage can differ from manifest risk_config.max_leverage.
- Live API refuses short-only and isolated margin. Never let fixture behaviour hide that.
- Backend derives spot versus margin from request leverage/direction. Do not claim
  a lowered leverage leaves the entire account document unchanged.
- New Run must preserve field input on errors, support Enter, block repeat submits,
  show the stored assumptions, and label fixture loads as loads.
- 21st fintech search returned card activation, a chart and a dashboard, none a
  better fit than the project's native Dialog. No new component adopted from those results.

## Evidence
Record browser output and screenshots in docs/ui-design/INTERACTION_QA.md when verified.

## Replay scope change
The user's Animated Backtest Replay brief supersedes the active interaction
continuation. Start with M1 and report a grounded plan before architectural
changes. The old New Run code is unfinished and must not be mixed into the audit
checkpoint. See docs/implementation/ANIMATED_BACKTEST_REPLAY.md for the audit deliverable.

## R1 findings and baseline
- Existing Python engine remains authoritative. Its ledger timestamps can refer
  to proposals, not fills; no full historical target/trailing/rule evidence exists.
- Replay needs versioned sidecars, a run-bound source dataset and fail-closed
  unavailable states. Never use RunView's 180-point/120-trade previews.
- Current PriceChart marker snapping, empty-data reset and indicator rebuild/null
  handling cannot be reused blindly for replay. No chart library change required.
- Code/engine, provenance, chart, security, test-gap and accessibility planning
  reviews have been incorporated into the detailed plan. No architecture edits.
- Backend tests: 669 passing. Web tests: 183 passing, 8 live-only skipped.
- Both typechecks, backend lint, production web build, secret/boundary scans pass.
- Existing web lint error at web/lib/use-media-query.ts:16 blocks a clean checkpoint.
- Full root check failed at the same web lint error after the backend/safety/web
  type gates passed; separate web tests/build pass. No clean gate or replay commit.
