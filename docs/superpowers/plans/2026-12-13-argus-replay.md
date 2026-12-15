# Argus replay implementation plan

**Goal:** retain every reached simulated fill and protection segment, with shared price action on market, synthetic and replay charts.

**Architecture:** Use the existing immutable replay index and the FastAPI formation walk. Keep recorder evidence and chart-only candle analysis separate; route all interactive charts through the existing coordinate overlays. Next, React, Zod, Lightweight Charts, pytest, Vitest, Playwright. Spec: user phases 1–10 and the diagnosis in notes.md.

## Global constraints

No changes to simulation, eligibility, costs, benchmark truth or private storage. No commits. Use the actual unpublished tree, sandbox only. Check same-bar fills, changing pools, panned views, late pivots and stale responses.

### Task 1: replay memory
- [ ] Reproduce with spot 60/64/136 in web/tests/replay; assert that cursor 142 includes both trades, 63 only the first entry. Test open and closed visibility and recorded level endpoints.
- [ ] Extend web/lib/replay/chart-data.ts and components/replay: separate focus from inclusion, clip historical segments, label and inspect fills, show reached diagnostics. Run pnpm --dir web exec vitest run tests/replay.

### Task 2: candle analysis
- [ ] Test settings, flags, retests, rejection accounting and prefix identity in backend/tests. Use the existing price_action/formations.py and reversals.py, returning timed diagnostics and delayed pivots. Validate strict candle-only input in FastAPI and Next, reject empty derived ranges. Run pytest for formations, synthetic, execution and replay.

### Task 3: shared controls and evidence
- [ ] Test filtered, empty, historical and selected projections in web/tests/lab; connect web/lib/charts/synthetic-replay.ts to both charts. Add shared detection settings, navigation and diagnostics; enable drawing and full reached pan. Run browser regressions, pnpm check and pnpm --dir web test:e2e, inspect viewport and document outcomes.
