# Strategy Lab workflow redesign

Mode: Operate. Existing product redesign for first-time and experienced strategy researchers.

## Direction and constraints

- Keep the established forest/lime tokens, locally hosted typefaces, six destinations and simulation-only scope. This is a working application, not a marketing-page rebuild.
- Guide the Lab through market, strategy, history validation and final review. Preserve selections between stages. The canonical strategy document and backend dataset validation stay authoritative.
- Use the existing visual editor and registry, with contextual settings rather than a second rule engine. No silent rule conversion, fabricated eligibility, provider fetch or authentication bypass.
- Keep prior uncommitted work. The lead owns writes; reviewers are read-only. Do not push. Commit only owned, verified changes after the repository gate passes.

## Progress

Exactly one phase is in progress. Check off each when its evidence exists.

- [x] Phase 1, audit and baseline. Headless Edge, `.cache/ux-redesign/before/`, 1440×900 and 390×844, seven routes including the editor. Cache-only isolated SQLite: 1,422 pools, 20,205 candles. Session, strategies, research and discovery responded 200; the discovery snapshot is a separate import.
- [x] Phase 2, shared design system. Shared button implementation, responsive rail, keyboard tabs, page header and scoped workspace tokens. Browser comparison deferred to phase 8.
- [x] Phase 3, guided Lab. Isolated Edge starter journey passed after an initial timeout under load. Real hourly range, date invalidation, crossover operands, fingerprint and returned run checked.
- [x] Phase 4, strategy creation. Guided editor, explicit all-settings mode, reviewed bound request, duplicate and archive/restore. Edge verified navigation, disabled rule retention and Escape/discard. Lifecycle tests follow.
- [x] Phase 5, onboarding. Six optional tips and synthetic example. Browser caught Settings hydration mismatch on restart (preference key count). Fix in phase 6.
- [x] Phase 6, remaining pages. Reports and Runs use recorded figures and guarded reruns. Universe separates snapshot filters. Settings restart passed after removing the hydration-dependent count.
- [ ] **In progress: Phase 7, functional verification.** New regression tests first, full lint/typecheck/unit/integration/build and root gate, independent code/security/test-gap/accessibility reviews.
- [ ] Phase 8, visual verification. Real Playwright interactions, six widths (1440, 1024, 820, 768, 390, 320), console/network checks, before/after screenshots, design/accessibility review and explicit remaining gaps.

## Verification contract

- Backtest uses the existing `POST /api/runs`, an exact validated dataset fingerprint and the saved canonical rules; success is shown only after a successful response.
- Metadata, observed historical maxima, cached candles and current snapshots are distinct facts. Unknown metrics stay unavailable.
- Returning to earlier stages retains valid work; a changed market/timeframe/date invalidates previous dataset eligibility.
- Onboarding never writes a strategy or executes a run. Skipping leaves the app usable. Preferences tolerate missing/blocked browser storage.
- Keyboard focus, field labels, native controls, live status, 44px targets, reduced motion and no document overflow are tested on the changed flow.

## Initial audit

Next 16 App Router, React 19, Zod and Tailwind v4 over FastAPI/SQLite. Reuse `ShellFrame`, `PageHeader`, native `Dialog`, `usePreference`, `useResearchResource`, `strategyEditorReducer`, registry, `PriceChart` and `CompletedRun`. `/lab` selects a pool via `/api/research/pools`, resolves saved documents via session and `/api/strategies`, validates `/api/dataset` and submits `/api/runs`. `/strategies/new` uses separate run metadata beside canonical JSON. Runs, Reports and Strategies fold stored results in `lib/view/load`; Settings also reads a universe. Replay has a separate reader.

1. Two Create links, saved-first instructions and market-first anchors compete. Replace with a single staged setup and an editable summary.
2. Five numerical/age filters and duplicated explanations push the first matching pool below the fold. Show real history spans before advanced controls.
3. Builder jump links leave every rule, study and cost visible. Use focused sections, with explicit advanced access and preserved editor state.
4. Independent request construction and preview guards risk divergence and stale readiness. Share a bound request and fail closed on mismatches and retries.
5. Reports mix whole-library averages with a selected run. Source the headline and curve from the same result. Remove unsupported notification and billing affordances.

Blockers: the session proxy passes the app origin; FastAPI compares it with WEB_ORIGIN (defaults to http://localhost:3000). Running the sandbox with matching http://localhost:3142 resolves the refusal locally. No access-policy change. API_MODE=fixtures explicitly refuses real research and dataset reads; API_MODE=live needs a running API and populated history. Only one hourly pool met default filters. A provider snapshot is not execution evidence. Strategies support reversible archive, not permanent deletion.

Checks: `pnpm check`, `pnpm --dir web test --maxWorkers=1`, `pnpm --dir web test:e2e` (E2E_CHANNEL=msedge), plus targeted browser interactions. Existing uncommitted dependencies make a clean worktree unsuitable: use current feature branch, an isolated database and Next output, with no broad staging.
