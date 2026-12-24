# Performance, reliability and security baseline

## Performance (measured 16 Dec 2026, production build, loopback sandbox)

Source: `docs/implementation/PERFORMANCE_AUDIT_2026-12-16.md`, re-verified
claims only. No new timing was taken for this audit; hosted numbers remain
owner-verified because the sandbox cannot reach the deployed hosts.

Baseline before the 16 Dec fixes: `/lab` first hit TTFB 7,144ms (warm 47ms),
`/runs` first hit 3,080ms, `/reports` transferred the 357KB web3 chunk on
view, 12 to 18 fetches per workspace load, two to three duplicate access
checks, full-screen splash on five routes, research search `q=SOL` 4,503ms.

After PERF-01 to PERF-07 (all VERIFIED in ledger): in-shell skeletons
(first byte 19 to 85ms), warm FCP under ~230ms per route, web3 chunk absent
from Reports until an anchor action, `/api/pools?limit=100` warm 22 to 47ms,
research search 1,547ms (`q=SOL`) and 37ms (narrow), no layout shift source
on Universe, 390px clean. Budgets recorded in the audit: warm TTFB under
500ms, FCP under 1,000ms loopback, under 150KB additional JS per route,
layout shift under 0.05, no long task over 200ms in ordinary navigation.

Residuals carried into the roadmap: PERF-05 marketing long tasks (max
274ms cold, deferred), prefetch volume unchanged (17 fetches on Lab),
`marketing.css` imported by root layout for every route (~28KB), hosted
cold-start costs on spun-down free instances unmeasured. M3 acceptance
repeats the route-timing script; no CI timing gate (shared runners make
absolute timings flaky, per the audit's own reasoning).

## Reliability

- Test depth is the reliability story: ~1,950 backend tests and ~1,100 web
  tests at last full records, golden indicator fixtures shared between
  Python and TypeScript, browser audit suite 47 cases. Freshness caveat:
  the 16 Dec slice interrupted the full backend run; this audit reran only
  targeted suites (198 backend + 28 web green, 24 Dec).
- Determinism: engine has no randomness or clock reads; manifests record
  code commit and dirty-tree state (DECISIONS entry 54).
- Failure honesty: bounded timeouts, retry-once idempotent GETs, and
  degradation states (pools failure no longer fails run loading) were
  added during hosted defects in December. Keep that pattern: named
  refusals over silent fallbacks.
- Known fragility: free-tier spin-down plus cold DB pools produced 503s in
  December records; skeleton streaming masks but does not remove cold
  latency. Hosted restore drill remains a DEPLOY-001 gate.

## Security posture (from code and records; no penetration test performed)

Strengths verified in code/tests: SIWS with single-use nonce and domain
binding (`auth/siws.py`, `test_auth.py`); CSRF token plus Origin checks on
cookie-authenticated writes; per-owner quotas and judge shared identity
with daily caps; restricted mode excludes paper, anchor and synthetic
routers (`api/app.py:137`) while history stays behind identity plus budget
guard; one-door CoinGecko client enforced by boundary scan; secret scan in
CI; provider key server-side only; attacker-controlled names sanitised
(printable-only stripping in client parsers).

Findings for this roadmap:

1. **CI actions pinned by mutable tag** (`@v4`, `@v5` in
   `.github/workflows/ci.yml:19`, `:54`, `:80`) against project rule
   "actions pinned by commit SHA" (AGENTS §4.3). Fix: pin SHAs with version
   comments. Small, do in Stage 0.
2. **Judge access code in git history.** Session log records the code being
   written to `JUDGE_ACCESS.md` and committed (`08ddf29`, 15 Dec), with an
   open note that the owner should rotate it since deletion at HEAD does
   not purge history. Treat as accepted debt until rotated to dashboard-
   injected env only. Owner action, flagged not fixed here.
3. **Verification debt**: full `pnpm check` not rerun since 15 Dec records
   except targeted suites. M1 entry gate reruns it.
4. **No audit-log claim beyond records**: IDOR, rate-limit and XSS tests
   exist (`test_public_access.py`, `test_security.py`); this audit did not
   re-run a security suite or perform dynamic testing. A dedicated security
   review pass is scheduled at Stage 5 gate (paper public) and again before
   any execution design.

## Data integrity guards worth keeping verbatim

Closed pool candles immutable (`ON CONFLICT DO NOTHING`); coverage from
`fetch_log`, not row presence; every API attempt ledgered including retries;
budget guard soft/hard stops; dataset fingerprints bind content, window and
provenance. Any M1 adapter must inherit all five, plus the coin revision
window rule.
