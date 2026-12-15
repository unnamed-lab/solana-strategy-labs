# AI strategy verification and limits

## Continuation results, 12 December 2026

This is the latest evidence; earlier gate tables below are historical snapshots.
No stage or commit was made and no push is authorised.

| Check | Status | Evidence |
| --- | --- | --- |
| Completed former root gate | FAIL | `.cache/final-gate-final.log`: 1,549 backend passed, allocation manifest identity failed; 2,577 seconds. Not a current root pass. |
| Fresh backend suite | PASS, checkpoint | `PYTHONPATH=backend/src .venv/Scripts/python.exe -m pytest backend/tests --maxfail=1 -q`, exit 0; `.cache/continuation-backend.log`. Run began before the latest manifest/fill fixes. |
| Full web suite | PASS | `pnpm --dir web exec vitest run --maxWorkers=2`: 944 passed, eight skipped, 57 files passed, one skipped; `.cache/continuation-web-tests.log`. |
| Web lint and types | PASS | `pnpm --dir web lint` and `pnpm --dir web typecheck`, exit 0. |
| Production build | PASS | `pnpm --dir web test:e2e:build`, exit 0; `.cache/continuation-production-build.log`. |
| Python strict types | PASS | `PYTHONPATH=backend/src .venv/Scripts/python.exe -m mypy --config-file backend/pyproject.toml backend/src backend/tests`: 184 source files, before the entry-fill fix. |
| Manifest/allocation regressions | PASS | `pytest backend/tests/test_manifest.py backend/tests/test_allocate.py -q`: 23 passed after the failed-status provenance fix. |
| Production browser focused | FAIL overall | `E2E_SERVER_MODE=production E2E_CHANNEL=msedge E2E_WEB_PORT=3146 E2E_API_PORT=8146 pnpm test:e2e --grep 'real backtest\|cached history recovery\|late availability\|saved visual metadata\|valid imported sizing'`: four passed, one failed; `.cache/continuation-browser-focused.log`. |
| History recovery browser | PASS | Focused production test validated, saved, reopened and completed an actual backtest. Stale availability and imported sizing recognition passed too. |
| Full production browser snapshot | FAIL | `.cache/continuation-browser-all.log`: 31 scheduled, failures include backtest contract, response deadline, late-handler teardown, unavailable builder and synthetic truth visibility. This was not a final candidate pass. |
| Independent review | PASS, bounded | Follow-up Lab metadata/canonical document and stale-response findings fixed and statically re-reviewed; provenance and run-proxy fixes reviewed without further actionable defects. Entry-fill review is pending. |
| Automated accessibility | PASS, bounded | Integrity-verified axe-core 4.10.3 loaded locally via MCP. `#strategy-selection`: zero violations, 14 passes, two incomplete rules. `#builder-market`: zero violations, 24 passes, ARIA/contrast incomplete findings on chart/legend nodes. Real screen reader not run; no full AA claim. |

### Confirmed fixes in this continuation

Latest engine follow-up: execution is now **0.8.1**, not 0.8.0. Reproduction
refuses other versions before compilation or candle reads and leaves old rows
unchanged. The old replay fixture file was not regenerated. Unaffected replay
outputs retain their historical digest after normalising only the version field.
Independent review closed the versioning issue. Targeted replay/reproduce/loop/
margin command `.venv/Scripts/python.exe -m pytest backend/tests/test_replay.py
backend/tests/test_reproduce.py backend/tests/test_loop.py backend/tests/test_margin.py
-q` passed, 130 progress dots; `.cache/continuation-engine-081.log`.

The production backtest after the quantity fix completed and reloaded its result
without the contract mismatch. That audit then failed at an obsolete ledger
selector, expecting the previous frozen-run UI. The journey now checks the actual
shared newest-exit-first table, its exact row count, formatted prices/times and
exit reasons, followed by the current report link and exact export comparison.
See `.cache/continuation-backtest-fill-fixed.log`. The updated rerun is pending at
`.cache/continuation-backtest-report.log`; no overall pass claimed.

The newest `pnpm check` is recorded at `.cache/continuation-root-check.log`.
Concurrent edits continue, including unrelated reversal-detector tests. A focused
frontend rerun exceeded its 300-second deadline under load, so it is not a pass;
the completed 944-test checkpoint above remains the last full web result.

- Lab now extracts safe saved run metadata before projecting canonical studies,
  accepting valid imported sizing and study counts outside visual editing limits.
  Its native **Complete saved rules** disclosure shows the exact document rather
  than falsely describing OR and nested exits as flat AND/no conditions.
- MCP exercised a real saved 3% strategy with OR entry and NOT/between/lag exit
  in Lab. The full document survived, keyboard Enter toggled it, Tab reached the
  scrollable JSON with a visible outline, and six widths from 1440 to 320px had
  no document overflow. Captures were opened and inspected:
  `.playwright-mcp/continuation-canonical-lab-desktop.png` and
  `.playwright-mcp/continuation-canonical-lab-mobile.png`.
- A Git status failure previously masqueraded as a clean tree. A new regression
  failed before the one-line fix; unreadable status now means unknown/dirty.
  Allocation identity tests use fixed code provenance, not ambient Git timing.
- A contract-validation error used status 0 at the run proxy and threw a
  `RangeError`. A new failing-then-passing regression pins HTTP 502 and preserves
  backend HTTP refusals. Result schemas have not been relaxed.
- Production backtest exposed a real `filled_fraction > 1.000001` trade.
  High-impact synthetic regression reproduces it: sizing and execution can price
  the approved quantity differently. The entry now limits actual quantity to
  `fillable / fill` as well as planned quantity before affordability/grid handling.
  It does not clamp the reported fraction. Targeted engine/replay and production
  backtest reruns are pending; no post-fix pass is claimed.

### Remaining release blockers

Latest production rerun `.cache/continuation-backtest-report.log` finished with
one passed (complete history recovery) and one timeout. The journey diagnostic
confirms stages 01 through 07 passed: actual backtest, reload and the 87-row
persisted trade ledger all passed. Stage 08 reached the report but exceeded the
overall 180-second deadline before export comparison completed. No successful
report-export or full end-to-end claim is made. Repeated broad reruns under shared
machine load have not produced a clean gate; do not continue changing deadlines
or retry indefinitely. The next verification needs a stable isolated candidate
and an agreed long-journey time budget, not weaker correctness assertions.

Latest focused Python command for the fill regression plus manifest/allocation
tests passed 24 tests after strengthening actual notional, approved decision,
ledger fraction and spot cash assertions. The root gate remains active as of this
report update and has only completed lint/format/mypy in its visible log. Its
terminal result must be recorded before any commit.

Current full root and full browser acceptance are not green. Synthetic UI changes
are arriving from a concurrent thread and must be tested as a stable candidate,
not overwritten to match an older UI. Native six-month 15m market evidence and
compatible live Copilot evidence remain absent. Accessibility has incomplete
automated checks and no real screen-reader pass. No commit is permitted while
these mandatory checks are failed, blocked or unrun.

## Current final-gate continuation, 12 December 2026

Candidate: dirty working tree based on
`970116cf002ef2527de2151a927db75d3f7da5ca`, branch `main`, initially four commits
ahead of origin/main. No handoff file exists at `docs/SESSION_HANDOFF.md`.
This section supersedes historical counts below, not their recorded evidence.
Concurrent chart-colour work has changed other paths while checks ran, so there
is not yet a frozen final candidate. No files have been staged or committed.

### Implementation and browser evidence

- Public editor no longer asks visitors to run Python. Available cache coverage
  is inspectable, exact UTC dates require explicit selection, and saved
  `history_window` is metadata rather than a rule-document rewrite. Validation
  still requires source proof, complete coverage, boundaries, warm-up and no
  flagged bars. No automatic pool or timeframe substitution and no provider call.
- A requested range ending 12 December 11:00 while hourly cache ends 11 December
  19:00 has 16 unfetched trailing hours. Refusal is correct. No six-month native
  15m production history was imported or manufactured.
- MCP browser on isolated cache-only 3142/8142 selected 4,400 verified hourly
  SOL/USDC candles (11 June 11:00 to 11 December 19:00 UTC), validated, saved and
  executed the default EMA/RSI strategy: 86 simulated trades, final equity
  $9,543.02. Zero console errors captured for this own-page flow. This is not
  a Hybrid v2 performance claim. Screenshot opened and inspected:
  `.playwright-mcp/history-recovery-completed.png`.
- Recovery surface inspected at 1440, 1024, 820, 768, 390 and 320px: no document
  overflow. Use-range button measured 44px high, no unlabelled form fields, Enter
  toggles disclosure. Mobile screenshot opened:
  `.playwright-mcp/history-recovery-mobile.png`. Real screen-reader and full axe
  audits remain NOT RUN, so no WCAG conformance claim.
- Independent read-only review identified three defects, fixed and re-reviewed:
  unsupported intervals now explain/refuse before requests; warm-up estimates
  include coarser ratios and recursive lag; scorer prioritises a valid geometry
  and timing candidate. Benchmark is 1.0.1. Unlabelled background remains unscored,
  not relabelled as false positives. No production detector input change.
- Root lint accidentally included generated `.next-*` runtime code. Exclusion
  now applies only to generated build directories; real source lint stays enabled.
  The results route moves successful JSX outside fetch try/catch without changing
  private access refusal. No lint rule was disabled.

### Executed checks and current status

| Check | Status | Command / actual result |
| --- | --- | --- |
| Baseline root gate | FAIL | `pnpm check`, 1,548 backend passed, scans passed, then lint failed on generated output and results JSX; `.cache/final-gate-baseline.log` |
| Focused synthetic/schema/persistence backend | PASS | `.venv/Scripts/python.exe -m pytest backend/tests/test_synthetic_evaluation.py backend/tests/test_synthetic_generator.py backend/tests/test_synthetic_api.py backend/tests/test_hybrid_strategy_import.py backend/tests/test_saved_strategies.py -q`, 102 passed before new scorer test |
| Scorer regression | PASS | `.venv/Scripts/python.exe -m pytest backend/tests/test_synthetic_evaluation.py -q`, 23 passed after competing geometry fix |
| Dataset regressions | PASS | `.venv/Scripts/python.exe -m pytest backend/tests/test_datasets.py -q`, 21 passed |
| Full web unit/integration | PASS | `pnpm --dir web exec vitest run --maxWorkers=2`, 920 passed, eight skipped, 56 files passed, one skipped; `.cache/final-gate-web-final.log` |
| Web typecheck | PASS | `pnpm --dir web typecheck`, exit 0 |
| Web lint | PASS | `pnpm --dir web lint`, exit 0; `.cache/final-gate-lint-final.log` |
| Python lint/format | PASS | `.venv/Scripts/python.exe -m ruff check backend` and `ruff format --check backend`, 182 formatted files |
| Python strict types | PASS | `.venv/Scripts/python.exe -m mypy --config-file backend/pyproject.toml backend/src backend/tests`, 180 files |
| Production build | PASS | `pnpm --dir web test:e2e:build`, includes TypeScript and /synthetic route; `.cache/final-gate-production-build-candidate.log` |
| First selected production browser run | FAIL | `E2E_SERVER_MODE=production E2E_CHANNEL=msedge E2E_WEB_PORT=3144 E2E_API_PORT=8144 pnpm test:e2e --grep 'explicit JSON\|Hybrid v2\|cached history recovery\|history availability\|synthetic\|JSON proposals\|cancelling Copilot\|market API failure\|empty market search\|unverified or insufficient'`: nine passed, two synthetic tests failed on label lookup; `.cache/final-gate-browser-first.log` |
| Second selected browser run | FAIL | Same environment, `pnpm test:e2e --grep 'cached history recovery\|history availability\|synthetic'`: two recovery tests passed, synthetic reached-pattern lookup and scenario rate limit failed; `.cache/final-gate-browser-second.log` |
| Third synthetic launch | BLOCKED | Same environment, `pnpm test:e2e --grep synthetic`: backend startup exceeded 60s under load; `.cache/final-gate-browser-synthetic-third.log` |
| Final integrated gate | NOT RUN to completion | `pnpm check` currently running; `.cache/final-gate-final.log`, no pass claimed |
| Full production browser audit | NOT RUN to completion | Same environment, `pnpm test:e2e` currently running; `.cache/final-gate-browser-all.log`, no pass claimed |
| Impeccable detector | PASS | `impeccable.cmd detect --json web/components/strategies/available-history.tsx web/components/strategies/strategy-builder.tsx`, no findings |
| 21st UI check | PASS, bounded | Recovery control snippet, no findings; full-component review not claimed |
| Accessibility | NOT RUN, full gate | Bounded DOM/keyboard/target checks passed, full axe and screen reader not executed |
| Live Copilot provider generation | BLOCKED | No approved replacement provider credential/account tested; mocked direct-provider privacy/cancellation passed, not live service proof |

All Python test commands set `PYTHONPATH=backend/src`; no environment file contents
were displayed. E2E harness copies only existing market evidence into isolated
SQLite and blocks backend non-loopback sockets. Initial copy: 1,402 pools, 20,205
candles, 5,723 provenance rows, 56 fetch logs, four universes. The real cache is
unchanged by this task. Tests do not add provider history or synthetic market rows.

### Release decision

**NOT COMMITTED: mandatory acceptance is incomplete.** Missing final browser and
root-gate completion, full accessibility evidence and live provider evidence may
not be represented as success. Current 15m/six-month production eligibility is
not established. Public arbitrary-market ingestion and automatic catalogue-wide
refresh are not implemented by this change; deployment still needs maintained
server-side cached coverage. Do not stage concurrent chart work or push.

## Implemented slice

- Existing manual builder, extended with flat ALL and ANY groups.
- Engine-derived JSON schema and indicator metadata, valid unexecuted example,
  invalid examples with errors produced by Pydantic, and a generated-file drift test.
- Bounded JSON parse, registry parameter validation, deterministic visual
  conversion, JSON export, and explicit proposal/current diffs.
- Apply/reject and local proposal undo/redo. Editing imported JSON invalidates a
  previously reviewed proposal. No import/generation action saves or runs.
- Seven provider-family adapters with direct browser requests, bounded bodies,
  timeout, cancellation, no retry, no cookies/referrer and rejected redirects.
- Memory-only messages, explicit context opt-in, visible outgoing system prompt,
  versioned provider-independent prompt tasks and copyable external specification.
- Optional encrypted IndexedDB credentials, with save/load/delete independent of
  application strategies. No localStorage credential write or AI backend route.
- Existing strategy persistence, revision conflicts and immutable run snapshots
  are reused. Backend engine validation still occurs on explicit Save and Run.

## Evidence so far

- Focused Vitest: 114 passed, including existing builder tests and new provider,
  crypto, canonical JSON, conversions and proposal comparison tests.
- Backend specification drift test: passed. The generated artefact is
  `web/lib/ai/strategy-specification.json`. Regenerate with
  `.venv/Scripts/python.exe -m strategy_lab.strategy.specification`.
- Backend specification and builder persistence: 26 tests passed.
- Web typecheck and production build passed. The test-owned production rebuild
  after the final prompt-bound correction also passed, including TypeScript.
- Full web suite: 791 passed and eight skipped across 44 files.
- Targeted ESLint passed after the final source and test corrections. Python
  specification lint also passed.
- Impeccable detector on the three new UI components returned no findings.
  21st reviewed the actual draft-review component without findings. Full
  multi-component 21st review is not claimed. Code retrieval was quota-locked.
- Playwright MCP on `/strategies/new`: malformed JSON refused; valid import
  rejected without mutation; apply then undo restored the original name.
- Controlled provider interception: connection probe and chat each went to the
  provider URL, with zero application API POSTs. Responses were explicitly
  mocked, not live model evidence. No provider credential in localStorage.
- Real IndexedDB: encrypted version/nonce/ciphertext, non-extractable CryptoKey;
  clear-memory then reload succeeded; delete then load found no credentials.
- Overflow checked at 1440, 1024, 820, 768, 390 and 320px: none. Desktop and mobile
  captures are local ignored files under `.playwright-mcp/ai-strategy-*.png`.
  Browser console had zero errors and inspected application/provider requests
  succeeded. Captures were opened and visually inspected.
- Standalone E2E initially blocked by missing bundled Chromium. Installed Edge
  works. A test selector ambiguity was fixed; later the shared server stopped.
  The user-authorised isolated AI workflow subsequently passed (1 test, Edge,
  cache-only copy on ports 3128/8128). Evidence is under
  `.cache/playwright/2026-12-11T14-25-36-449Z-audit-fdea017f/` (ignored). This proves
  explicit save and privacy boundaries with controlled provider responses, not
  a live model or the separately failing full backtest/report helper.
- Production-server isolated run on 3131/8131: proposal/privacy and
  duplicate-send/cancellation tests passed in 15.9s and 5.1s. The import-to-engine
  path was refused at history validation: source-verified hourly candles end at
  11:00 UTC while the requested window ends at 14:00 UTC. No missing candle was
  filled, no eligibility rule changed and no market data fetched. Evidence:
  `.cache/playwright/2026-12-11T14-47-36-091Z-audit-49d550f5/`.
- Final updated production run on 3132/8132: audit reporter records two passed,
  zero failed and one blocked. Proposal/privacy and cancellation passed. The
  third test proves disabled Run and ready-save for incomplete real history; it
  explicitly annotates the unexecuted backtest/report path as blocked. Playwright
  exits zero for that safe-refusal assertion, not proof of a completed backtest.
  Evidence: `.cache/playwright/2026-12-11T14-57-07-922Z-audit-08987d52/REPORT.md`.
- Full `pnpm check` failed in paper API tests: 1,277 backend tests passed, one
  failed after a 3,679-second run. The test captures its candle clock at module
  import, then expected a fresh feed much later in the suite. Isolated rerun of
  `test_the_document_describes_the_account_and_the_feed` passed unchanged.
  This does not turn the full gate green; the test was not altered in this slice.

## Independent review fixes

Security review identified unsanitised header exceptions and stale cached vault
keys. Keys now reject non-printable/non-ASCII header characters, and the UI only
displays typed provider errors. Hosted endpoints reject path changes as well as
host changes. Vault reads key and ciphertext in one snapshot transaction and
retains no cached key between operations. Storage controls have an in-flight
guard. This does not provide cross-tab authentication or a passphrase lock.

A real browser markup probe also found that a controlled password input reflected
its synthetic credential in the HTML value attribute. The input now retains the
credential only in its live property and memory, with no value attribute. A
second browser probe confirmed that the attribute no longer contains it. Native
disclosure activation with Enter and Tab reached the provider select, with a
visible focus outline and 44px height.

Test/accessibility review identified an applicable stale proposal after an invalid
import. Editing/revalidating JSON now clears that proposal. The E2E test also
asserts pre-approval disabled actions, actual encrypted IndexedDB record shape,
non-extractable key, sessionStorage/cookie absence and explicit-save payload
separation. Storage/send interleaving UI coverage remains open.

The production browser test now proves one request for two immediate send
activations, explicit cancellation, no applicable late response and unchanged
editor rules. Storage/send interleaving coverage remains open.

Final independent review identified a context/system size-limit mismatch.
The compact generated specification is 20,900 characters. It is now combined
with up to 40 KB of context under a separate 96,000-character system bound;
individual messages remain at 32,000 characters and the entire encoded request
is still capped at 131,072 bytes. A real generated prompt with near-limit context
passes through the mocked provider client; an oversized system prompt is refused
without a request. Re-review found no further concrete defects in this scope.

## Accessibility and craft scope

The new controls use semantic buttons, native disclosures and wrapping labels;
inputs use appropriate types and autocomplete. Errors use alerts, async outcomes
use status roles, text wraps, focus uses incumbent styles and inputs/buttons use
44px minimum height. There is no new animation. Existing dark tokens are kept.

Fresh Vercel Web Interface Guidelines were reviewed. Project sentence case wins
over that guide's Title Case suggestion. Remaining gaps include full keyboard
journey, screen-reader verification, automated axe/Lighthouse scanning, measured
AA contrast and unsaved-navigation warning. No WCAG conformance claim is made.

## Live provider attempt and commit preparation

The user requested a live test and authorised builder/persistence prerequisites
for a coherent local commit. A dedicated replacement credential was loaded from
ignored `web/.env.local` through `AI_TEST_API_KEY`. Its value was never printed,
read into chat, staged, traced or captured in a screenshot. An existing unrelated
environment credential was not sent to the custom host.

Two actual browser-direct requests were attempted against
`https://api.xingchiapi.com/v1/chat/completions`, model `gpt-6`: one generation
request and one short connection probe. Neither produced a readable HTTP
response. The probe returned the app's safe network/CORS error. An unauthenticated
OPTIONS preflight with the app Origin and authorization/content-type request
headers returned HTTP 403 with no Access-Control-Allow-Origin, Allow-Methods or
Allow-Headers. Direct browser connectivity failed in this environment. Key
validity, model availability and live schema generation are not established.
No application writes or uncaught page exceptions occurred. No proxy or browser
security bypass was added, and no further automatic retry was made.

On the user's explicit retry request, the browser connection probe again failed.
A standalone authenticated diagnostic reached chat/completions but returned
HTTP 400. The provider's error explicitly states that this endpoint is disabled
and clients must use `/v1/responses`. Changing the token-limit parameter did not
resolve that endpoint rejection.

One request to `/v1/responses` with model `gpt-6` then returned HTTP 403. The
provider explicitly permits only its listed coding clients and disallows scripts,
direct SDK access and third-party chat clients. Responses preflight also returned
403 without permission for the app Origin. This is an explicit provider client
policy restriction, not merely an unexplained network failure. No approved-client
identity was spoofed, no proxy was added and no restriction was bypassed. Stop
testing this host until the provider authorises this application. No live
completion, credential validity or model availability is established. The current
Copilot custom adapter also uses Chat Completions, not Responses. A compatible
browser provider is required; adding Responses alone would not resolve this host's
client-policy restriction.

Commit preparation uses an index-only export to check the exact staged slice,
not the broader working tree. Mixed research, replay-report and documentation
changes stay unstaged. Builder dataset validation, persistence, frozen datasets,
indicator registry support and isolated E2E tools are included prerequisites.

Staged-slice TypeScript, ruff, mypy and 177 focused backend tests passed. The preview build
initially hit Turbopack's external-junction boundary because dependencies are
shared through a local junction; a webpack preview build is running instead.
The preview's historical fixture checksum tests initially failed because Git's
Windows checkout converted line endings. Re-exporting the exact index bytes for
preview-only fixture files restored all 68 fixture tests, without modifying any
repository fixture or checksum. The full staged-preview web suite passed with
two workers: 782 passed, eight skipped. The unconstrained run had three cold
import timeouts under concurrent machine load; no test timeout was increased.
Two synthetic credential literals also tripped the secret scanner; they were
shortened, not allowlisted. Secret and boundary scans now pass.

The subsequent full working-tree `pnpm check` passed all 1,278 backend tests,
791 web tests (eight skipped), typechecks, lint and secret/boundary scans. It
failed only at the production build: Turbopack could not resolve Next.js. A fresh
output directory reproduced the failure. Inspection identified 23 direct
dependency junctions redirected through `.cache/ai-commit-preview` by the earlier
preview package-manager check. That preview shares the working dependency
directory, so the lexical targets escaped Turbopack's web root even though Node
could resolve them. Only those 23 redirected junctions were restored to their
existing local `.pnpm` targets. No package version, lockfile, application config
or acceptance check was changed. Do not run a package manager in a preview with
shared `node_modules`; use direct tool entry points instead. A fresh build and
full root check have been started after this local tooling repair. They are not
yet claimed as passing.

The post-repair root rerun stopped at lint on newly appeared, unrelated
`backend/src/strategy_lab/price_action/` work: I001 at `__init__.py:3` and E501 at
`detector.py:154`. Those files are not part of this slice and were not changed or
staged. The root gate therefore remains red; the local commit remains blocked.

## Explicit checkpoint exception

The user explicitly authorised a local checkpoint commit despite the red gate
after being told about the two staged-only replay/access assertion failures and
the nearly full disk. This is not an accepted milestone or a production-ready
claim. The staged-only full backend run failed the legacy-public-read and
SQL-pagination assertions in `test_run_replay_flow.py`; later database setup
errors reported `database or disk is full`. The separate working-tree Turbopack
build subsequently completed after the junction repair, with a disk-full cache
warning. The root rerun still stopped on unrelated price-action lint findings.
No test was removed, no access rule weakened and no gate bypass was hidden.
No push is authorised. Resolve storage and the assertion failures, then rerun
the exact committed snapshot before treating it as verified.

## Not implemented or not proven

- Live provider connectivity failed as detailed above. The originally posted
  credential was not reused. Live generation and key/model validity remain
  unverified because the requested host rejected browser preflight.
- Streaming and provider-specific constrained JSON output are not implemented.
  Responses use strict single-document parsing and real schema pre-flight checks.
- Nested/NOT/between/lag/coarser-timeframe strategies can pass engine schema but
  cannot be visually applied. Such imports are refused without dropping logic.
- Persistent historical strategy version journal, version notes, source-method
  metadata, fork/restore-as-new-version and experiment notes are not implemented.
  Existing revision numbers and session undo are not a substitute for that journal.
- Result-explanation/experiment/risk prompt templates and typed context shapes
  exist, but Runs, Reports, Universe, Settings and Lab context UIs are not wired.
  No completed run is automatically shared with a provider.
- Conversation persistence and passphrase-unlocked vault are intentionally absent.
- Full project `pnpm check` is not green. The standalone save-ready/backtest/report
  path remains blocked by incomplete cached coverage. No checkpoint commit is
  authorised by passing focused tests alone.

## Browser-local security limits

AES-GCM uses fresh random 96-bit nonces and a non-extractable random 256-bit key.
The browser profile holds both encrypted records and the usable CryptoKey.
Malicious same-origin script can request decryption. XSS, malicious extensions,
compromised dependencies, copied profiles and compromised AI providers remain
risks. Encryption is not an XSS defence or a recovery mechanism. Local deletion
does not delete prompts already sent to an external provider.
