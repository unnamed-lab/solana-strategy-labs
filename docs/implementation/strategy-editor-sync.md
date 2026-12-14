# Strategy editor synchronisation

## Root cause

The JSON action only staged an AI-style proposal. It did not apply it to the
form, and the textarea retained independent text after apply, undo and visual
edits. Saving used the builder, not that text. Saved loads also trusted builder
metadata without checking its meaning against the stored strategy document.

## Contract

Keep `builder/v1` as the single authoring state for the supported flat visual
editor. Derive `strategy/v1` through the existing schema and registry. A reducer
owns edits, explicit JSON application, draft discard, replacement and undo/redo.
Draft JSON is transient, never executable or persisted until explicitly applied.
Pending draft text blocks save and run. Clean JSON follows visual edits without
an effect. Invalid or unrepresentable imports leave authoring state unchanged.

The backend Strategy schema forbids extra fields. Nested groups, NOT, between,
lag, multi-timeframe operands and optional/non-riskPct exit/sizing configurations
remain explicitly refused by this flat editor, not flattened or substituted.
Pool, history, description, capital and costs remain separate builder settings;
a rule-only import retains them and says so. Short-only is not an engine mode.

## Work list

- [x] Inspect schema, state, persistence and controls; reproduce in MCP browser.
- [x] Centralise transitions and make JSON apply atomic with round-trip checking.
- [x] Test reducer, conversion and real browser workflows including second import.
- [x] Run integrated checks and reviews; record unrelated gate and accessibility gaps.

No provider calls or developer database writes are needed. Use isolated cache-only
SQLite and label all test strategy configurations as test inputs, not results.

## Control audit

| Controls | Source and update | Import/round-trip behaviour |
| --- | --- | --- |
| Name, execution timeframe, direction, version | Reducer config, immutable edits | Replaced from rules; version shown in review |
| Description, pool, history, capital, max positions, fees, slippage | Reducer config; pool options keep selected off-page identities | Separate run metadata, explicitly retained by rules-only import; saved with builder |
| Indicator parameters and output | Registry-backed config, functional edits keyed by study ID | Rebuilt and deduplicated by indicator, resolved parameters and output |
| Indicator visibility | Config checkbox | Local chart setting, persisted in builder, not executable DSL |
| Indicator search/category and pool search | Explicit transient UI state | Filters only, never represented as executable rules |
| Entry, short entry and exit operands/operators/thresholds | Config, functional edits by stable rule ID | Flat ALL/ANY replaced, short group cleared on long-only import |
| Add/remove/reorder/enable conditions | Config with stable IDs and functional list transitions | Only enabled conditions reach engine JSON; metadata survives saved reopen |
| Stop type, ATR selection/period/multiplier, percentage distance | Config and registry-backed ATR ID | Replaced; unsupported/coarser stop configurations refused |
| R target, trailing toggle, max holding bars, risk percentage | Config | Replaced atomically, bounds checked through existing builder/schema |
| JSON textarea | Nullable transient reducer draft, otherwise derived formatted document | Never auto-applied; errors and pending text survive unrelated edits |
| Apply JSON | Parse, schema/registry validate, convert, semantic round-trip check | Single atomic replacement, no save or run |
| Export | Current valid derived document using the page registry | Exports applied rules, not pending text or run metadata |
| Discard JSON | Explicit confirmation, clear draft only | Restores current visual JSON, not an earlier strategy |
| Undo/redo | Reducer history of config snapshots | Ordinary edits and imports, disabled while JSON is unapplied |
| Copilot proposal apply | Same converter, registry and round-trip guard | Blocked while JSON draft is pending; explicit review retained |
| Save draft/strategy and Run | Current config/derived document and saved equality | All blocked by pending JSON; existing data eligibility gates unchanged |
| Load saved | Existing BuilderSchema plus semantic comparison to saved document | Fail closed on drift; same-ID catalogue refresh cannot overwrite edits |

No `defaultValue` or `defaultChecked` drives these strategy fields. Optional engine
features outside this flat editor's model are rejected rather than represented by
default controls. Short-only has no engine mode and is not invented here.

## Verification notes

- Baseline: 25 conversion/builder tests passed before changes. MCP reproduced
  different names in the staged JSON and visual form after the old action.
- Full web suite after changes: 850 passed, eight skipped, with `--maxWorkers=2`.
  The default-worker attempt timed out in unrelated cold Lab imports; no deadline
  was increased and no assertion was removed.
- Backend saved-strategy/persistence tests: 39 passed. Typecheck, changed-file
  ESLint, production build and whitespace check passed. Impeccable detector has
  no findings across the four changed UI components. 21st check of import panel
  has zero findings; its JSON Viewer reference was compared but not adopted.
- Production-server Playwright regression: 11 tests passed using Edge at 3141,
  isolated SQLite at 8141. Evidence:
  `.cache/playwright/2026-12-12T10-40-25-780Z-audit-1ea253bb/`.
  One scenario correctly blocks the backtest/report leg because the copied real
  cache lacks full-period coverage. This is not proof of a completed backtest.
- MCP exercised explicit apply, visual RSI edits reflected in JSON, invalid draft
  preservation, blocked save, Tab/Enter activation and explicit label semantics.
  No document overflow at 1440, 1024, 820, 768, 390 or 320 widths. Own isolated
  browser context has no console errors or failed API requests.
  Measured status-text contrast is 7.13:1, JSON text 14.81:1 on their actual
  surfaces. Keyboard focus reaches Apply and Enter validates; failed JSON keeps
  `aria-invalid` and its described error after unrelated risk edits.
- Full `pnpm check` is blocked by unrelated synthetic Python lint findings.
  Full web lint is blocked by `web/app/runs/[id]/research/page.tsx:13` and
  `web/components/lab/research-market-selector.tsx:124`. These are not edited.
- An automated axe scan and a real screen-reader audit are not established.
  No full WCAG conformance or successful cache-ineligible backtest is claimed.
