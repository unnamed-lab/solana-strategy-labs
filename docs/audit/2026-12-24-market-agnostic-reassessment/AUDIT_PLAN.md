# Audit plan and method

## Goal

Evidence-based reassessment of Strategy Lab as a long-term, market-agnostic,
CoinGecko-centred research platform, with a staged roadmap. Audit and plan
only in this pass: no production code changes, no commit, no provider spend.

## Workstreams completed

- [x] WS1 Repository and implementation audit (capability matrix)
- [x] WS2 Product and UX reassessment (code-level; browser evidence reused, labelled)
- [x] WS3 Quantitative and backtesting audit (canonical contract, long/short plan)
- [x] WS4 Indicator and market-structure roadmap (registry-based, phased)
- [x] WS5 Strategy architecture (schema v2 proposal and migration)
- [x] WS6 Paper, live data and execution separation (roadmaps A to E)
- [x] WS7 Performance, reliability, security (16 Dec baseline reused; no re-measurement except tests)
- [x] WS8 Skill and tool inventory (below)
- [x] WS9 Prioritised roadmap (Stages 0 to 6, first three milestones detailed)
- [x] WS10 Documentation pack (this folder; state files updated separately)

## Skills loaded and used

| Skill | Used for |
|---|---|
| `brainstorming` | Framing; user's detailed brief acted as the approved design for the audit itself, so no approval gate was re-opened |
| `strategy-lab-ux-redesign` | Route tracing through contract to FastAPI handler; eligibility never inferred from catalogue reads |
| `planning-with-files` | This plan file as working memory |
| `writing-plans` | Milestone structure in `ROADMAP.md` (files, tests, acceptance per task) |
| `impeccable` | `context` run 24 Dec: confirms product/design sources; detector not run (no UI changed) |

## Tools actually used

- Direct reads and greps across `backend/src`, `backend/tests`, `web/app`,
  `web/components`, `web/lib`, `web/tests`, `scripts`, `.github`, `docs`.
- CoinGecko Docs MCP search (3 queries, documentation only, no quota): coin
  OHLC range, coin markets, pool OHLCV notes.
- Targeted tests run 24 Dec (see limits below).
- `impeccable context` command.

## Tools unavailable or not used, honestly recorded

- **Subagents**: both `explore` dispatches failed immediately with a harness
  `tool_choice` error (unsupported choice mode). Exploration was done
  lead-side instead. No subagent findings are claimed.
- **Browser**: no fresh Playwright pass. No local server was listening, and
  this audit changes no UI. UX findings rest on code plus browser records
  dated 15 and 16 December 2026, labelled with those dates.
- **Live CoinGecko**: no calls made. Verified capability therefore means
  code, fixtures, tests and session-log records of ledgered December calls.
- **`21st`, Figma, Hugeicons MCPs**: available in this environment, not used;
  no component design or build was in scope.
- **`.env*` files**: never read, per project security rules.

## Tests run on 24 December 2026

| Command | Result |
|---|---|
| `pytest test_asset_runs test_margin test_datasets test_client test_loop test_execution_integrity` | 198 tests, exit 0 (dot output; summary line cropped by harness filter, no failures shown) |
| `vitest run tests/contract/strategy.test.ts tests/lab/saved-strategy.test.ts tests/lab/indicators.test.ts` | 3 files, 28 tests passed |

Not run: full `pnpm check` (last full records: 15 Dec, 1,971 backend + 1,097
web; 16 Dec performance slice explicitly did not rerun the full backend
suite). Not rerun: browser e2e suite (47 cases passed 15 Dec; 46 plus
isolated 5/5 on 16 Dec).

## Git state at audit start

Branch `main`, HEAD `0728710` (2026-12-17). No tracked modifications, nothing
staged. Large untracked sets preserved untouched: prior `docs/audit/` work
(including the 9 December audit and remediation logs), `video/` thumbnails,
`.opencode/skills/strategy-lab-ux-redesign/SKILL.md`, `.taste-skill/build.json`.
Note: `docs/implementation/PROJECT_STATE.md:7` still describes a
`feat/coingecko-universe` branch with 187 tracked modifications; that is stale
against today's Git state and is corrected by addendum with this pack.
