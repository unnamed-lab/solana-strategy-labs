# Replay admission fixes, 11 December 2026

## Scope

Fix client admission of an existing recorded trace. No engine result, trace,
source hash, owner or stored run is changed. No provider call or new dependency.

## Causes and fixes

1. The browser timer adapter passed an unbound `clearTimeout`. Call it through
   `window` so the host receiver is preserved.
2. Guest sessions last 30 days. Their expiry delay exceeds the signed 32-bit
   browser timer maximum of 2,147,483,647 milliseconds. Native timers can then
   fire immediately, cancelling the valid access HEAD request. Schedule bounded
   slices and recheck the actual deadline before revoking access.
3. The backend records a holding-limit exit as `action=exit`, `reason=maxHold`,
   a recorded intent and `signal=null`. That is not a strategy signal. Accept
   that exact shape, retaining required signal evidence for other actions.

Expiry, cookie/artifact binding, polling, per-action access checks, chunk sizes,
independent SHA-256 verification and no-future-evidence checks stay in place.

## Verification

- 410 replay tests passed, including native-overflow simulation at the exact
  timer limit, one millisecond beyond it, and 30 days; hidden-tab rearming and
  exact-deadline failure; and positive/negative maximum-hold wire shapes.
- An independent read-only review found no confirmed remaining defect in the
  timer, disposal, null-signal or unchanged-integrity boundaries.
- Playwright MCP drove a real private replay for `run_53f6b21f99f61610`, a new
  cached research verification run with 2,187 hourly candles and 45 trades.
  Play, pause, keyboard seeking and stepping across candles 1,658/1,659 worked.
  No page errors or failed requests occurred during this transport check.
- Replay had no document overflow at 1440, 1024, 820, 768, 390 or 320 CSS pixels.
  Screenshot: `.playwright-mcp/replay-continuation-ready.png` (ignored local
  evidence). Keyboard and layout checks are not screen-reader certification.
- The original private run `run_2489d851d64335c5` remains unchanged. Concurrent
  work reset the shared browser and lost its guest cookie. No access bypass or
  ownership migration was attempted; the final browser proof uses the new run.
- Full `pnpm check` passed: 1,278 backend tests, 784 web tests with eight skips,
  lint, formatting, strict typechecks, secret/boundary scans and Next.js build.
  Other concurrent executions timed out on cold imports under machine load;
  no test deadlines were relaxed. These distinct outcomes remain recorded.

## Follow-up boundary

The research workspace and its builder/auth/dataset prerequisites span concurrent
working-tree changes. Do not stage those paths as part of this independent replay
fix. A clean integrated checkpoint must include their owners' verified work.
