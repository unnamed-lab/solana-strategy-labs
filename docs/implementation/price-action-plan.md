# Strategy Labs price action implementation

## Scope and execution list

The owner's follow-up prioritises a complete Pattern Specification Library before
further runtime integration. The product name remains Strategy Labs. The detector
and registry work below is an unfinished, separate slice, not a release claim.

### Knowledge-base work list

- [x] Audit existing architecture and integration seams.
- [x] Define the shared specification contract and source policy.
- [x] Author all requested families with versioned machine-readable entries.
- [x] Add examples, validation tests, generated navigation and coverage report.
- [x] Independently review, run gates and commit only owned paths (`970116c`).

### Application continuation

The owner authorised continuation on 11 December after the library checkpoint.
Verify and commit the six-item library checklist first. Then implement runtime
families with conformance tests, drawing persistence/editing, recorded pattern
backtests/playback and a point-in-time ML evaluation pipeline in separate slices.
Registration alone is not detector implementation. No profitability claim is
authorised without actual held-out evidence including costs and evaluation count.

- [x] Audit the existing implementation and define integration points.
- [x] Implement and test the separate deterministic pattern foundation.
- [ ] Reference-aligned manual chart drawings and restrained tool motion (partial, preserved).
- [ ] In progress: integrate the verified fixed-v1 native-timeframe detector and test an actual strategy run.
- [ ] Improve New strategy layout alongside the execution work, preserving semantics.
- [ ] Exercise chart/playback/report behaviour and review compatibility.
- [ ] Run release gates and record delivered capabilities and remaining gaps.

The library checkpoint precedes application delivery. This plan does not declare the requested release
complete. Existing staged and unstaged work is preserved.

## Constraints

- Product: Strategy Labs, not Argus. Preserve the incumbent design system.
- The actual stack is Python/FastAPI/SQLite and Next.js with pnpm.
- Reuse canonical `Candle`, the strategy registry/compiler, execution loop,
  frozen datasets and recorded replay. Do not introduce a second simulator.
- Closed-bar information only. A pivot's anchor time and availability time differ.
- No live data calls, external inference, new dependency or real order path is
  required for the foundation.
- ML remains unavailable without an artefact and independent evaluation evidence.
- Synthetic fixtures are test inputs, never production market evidence.

## Initial quantitative contract

Begin with a resistance trendline breakout, not a claim that all chart patterns
are available. Two strictly confirmed swing highs define a fixed line. Both
anchors must be available before the line can be used. The close must cross a
percentage-adjusted projected boundary on a later candle. Final-chart fitting,
backdated pivots and same-candle activation/breakout are prohibited.

The detector owns geometry and lifecycle evidence. Strategy rules alone decide
eligibility. The existing risk engine and next-open execution remain authoritative.
Display preferences must not enter detector or strategy fingerprints.

## Verified integration map

| Responsibility | Reuse | Required change / risk |
| --- | --- | --- |
| Canonical candles | `ingest/models.py`, `ingest/datasets.py` | Validate detector inputs; preserve omitted intervals |
| Canonical strategy | `strategy/schema.py`, registry and compiler | Preserve serialised defaults and old hashes; no separate pattern strategy schema |
| Execution | `engine/loop.py`, `engine/costs.py`, `risk/` | Detector cannot approve or fill trades |
| Durable run | `engine/runner.py`, `runstore.py`, `reproduce.py` | Bind detector version, configuration, dataset and event bytes |
| Visual builder / AI | `web/lib/strategy-builder.ts`, generated AI specification | Registry additions must regenerate the AI contract; imports must round-trip |
| Chart | `web/components/lab/price-chart.tsx` | Use chart-domain coordinates; no verified manual drawing engine exists |
| Playback | `engine/replay.py`, `web/lib/replay/`, replay chart | Record pattern transitions; never recompute final geometry in the browser |
| Paper | `paper/fold.py` | Shared simulator exists; incremental capability must not be claimed without proof |
| ML | No validated compatible artefact located | Explicit unavailable status, no invented score |

The registry batch interface currently receives candles and parameters, but not
the timeframe. A detector that enforces gap and close-time semantics must receive
the actual timeframe, not infer one from timestamps. This seam must be resolved
before making the detector selectable as a canonical rule.

Existing replay supports generic JSON event evidence and recorded indicator
samples. It can carry this feature without replacing the chart or simulator.
Manual annotations and their ownership/persistence remain separate later work.

## Library acceptance evidence, 11 December

- Required catalogue: 154 unique IDs, with 26 market-structure records. Generated
  family counts are 44 geometric, 44 candlestick, 18 support/resistance and22
  advanced. Every record is labelled `specification_only`.
- `python scripts/build_price_action_library.py --check`: all14 generated
  artefacts match the authored sources. No network or model inference is used.
- Focused `pytest` over `test_pattern_specification.py` and
  `test_price_action.py`: 126 passed in the working tree and an isolated export
  of the staged index. One upstream Starlette/httpx deprecation
  warning remains. These are validator/foundation tests, not154 detector tests.
- Targeted ruff and strict mypy: passed. Staged secret scan and git whitespace
  check: passed. Independent review findings are closed. Full repository gate
  passed before the final review corrections: 1,395 backend and791 web tests,
  eight skips, typechecks, lint, scans and production build. Final corrections
  separately passed126 focused tests, targeted lint/typechecking and --check.
- No rendered UI changed. Drawing studio, executable family implementations,
  pattern backtests/replay, ML training and profitability validation are not
  established by this checkpoint.

## Next runtime slice after checkpoint

Propagate the resolved native/coarse timeframe as required batch context through
the existing registry, compiler, causality probe and dataset-preview API. Keep
canonical `strategy/v1` fields, defaults, hashes and execution rules unchanged.
Use a test-only adapter to prove that context reaches the experimental detector
at two timeframes; public pattern registration is a later conformance gate.

Before selectable patterns, resolve incomplete resampled buckets, explicit
detector parameters with legacy hash compatibility, cursor-safe recorded evidence
and truthful batch-refold paper capability. Then implement and test catalogue
families in dependency order. Do not turn all154 specification records into
selectable stubs or infer that a deterministic shape is profitable.

## Active runnable hypothesis

`pa_resistance_breakout_v1` pins span2, maximum age100 and a0.1% buffered upward
close cross. Use only on native execution candles. Parameters are intentionally
fixed by its versioned name, not disguised as EMA/RSI parameters or silently
added to every legacy strategy document. Reject coarser operands until incomplete
bucket semantics are tested. Rule: output>0.5; risk/stop/costs and next-open fills
remain the existing engine's responsibility. A resistance breakout is not proof
of an ascending triangle, ML confidence or an edge. Synthetic known-answer tests
precede any cached-data evaluation. Public routes never fetch to make a test pass.
