# E2E test plan (existing suite)

The repository already owns the Playwright suite; this plan documents how it
maps to the product journey. No parallel framework was added.

- Config: `web/playwright.config.ts` (Chromium, 1440x900, en-GB, UTC, dark,
  reduced motion; screenshots/video on failure; traces scrubbed by fixture).
- Runner: `pnpm --dir web test:e2e` (`web/scripts/e2e-run.mjs`): isolated
  sandbox DB (market-evidence tables copied from local cache, never source),
  secret-like env vars stripped, loopback-only egress in
  `scripts/e2e-sandbox.py`. Production mode:
  `pnpm --dir web test:e2e:build` then `E2E_SERVER_MODE=production`.
- Specs (`web/tests/e2e/audit/`): navigation/marketing (47-case suite),
  backtest, guided editor, history recovery, markets, strategies,
  strategy-json-sync (create/save/reload, invalid JSON rejection, Hybrid v2
  import), synthetic, typography, universe (duplicate symbols, paging,
  handoff to Lab).
- Manual supplements (MCP interactive driving, labelled as spot checks):
  homepage -> Lab -> editor -> Universe -> mobile 390px; judge empty-DB
  simulation. These do not replace suite evidence.
- Layers: backend pytest (1950), web Vitest (1080 passed/8 skipped),
  typecheck/lint/build, secret + boundary scans. See
  `development-readiness-report.md` section 6 for executed commands/results.
