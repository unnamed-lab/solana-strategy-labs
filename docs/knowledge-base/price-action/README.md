# Strategy Labs Price Action Pattern Specification Library

Version: **1.0.0**, schema `price-action-library/v1`, 11 December 2026.

This library defines what a pattern label means, which evidence may support it
and when that evidence becomes available. It is not evidence of predictive power,
a trained model, a live scanner or a completed drawing studio. Strategy Labs is
simulation only. A correct classification can precede a losing simulated trade.

## Read by task

| Task | Read |
| --- | --- |
| Understand names and families | [Taxonomy](pattern-taxonomy.md), [glossary](glossary.md) |
| Decide whether a structure is valid | [Universal framework](universal-validity-framework.md) |
| Inspect individual definitions | [Market structure](market-structure-patterns.md), [chart patterns](chart-patterns.md), [candlesticks](candlestick-patterns.md) |
| Study level interactions | [Support/resistance](support-resistance-and-breakouts.md) |
| Interpret methodology-dependent terminology | [Advanced structure](liquidity-and-advanced-market-structure.md) |
| Implement a detector | [Algorithms](pattern-detection-algorithms.md), [time integrity](pattern-backtesting-and-time-integrity.md) |
| Train or evaluate a classifier | [ML contract](ml-pattern-classification.md) |
| Integrate a screen or builder | [Annotations](chart-annotation-specification.md), [strategy integration](strategy-integration-specification.md) |
| Verify a change | [Testing standard](pattern-testing-standard.md), [coverage](coverage-report.md) |

## Source of truth and regeneration

Market-structure records are authored in `catalogue-parts/market-structure.json`.
The other families are authored as detailed `*-notes.json` and `concept-notes.json`,
then expanded with shared contracts into `catalogue-parts/*.json`. Shared defaults are in
`parameter-profile.json`; literature evidence is in `sources.json`. The assembler
validates these and produces `pattern-catalogue.json`, `pattern-schema.json`, the
five family articles, taxonomy and coverage report. Do not independently edit
generated articles. The Python/Pydantic contract is
`backend/src/strategy_lab/price_action/specification.py`, matching the actual stack.
No TypeScript-only domain or additional dependency is introduced.
The target event contract is also published as `pattern-observation-schema.json`;
it is deliberately distinct from definitions and from current replay wire records.

From the repository root, using the existing virtual environment:

```powershell
.\.venv\Scripts\python.exe scripts/build_price_action_library.py
.\.venv\Scripts\python.exe scripts/build_price_action_library.py --check
.\.venv\Scripts\python.exe -m pytest backend/tests/test_pattern_specification.py backend/tests/test_price_action.py
```

Generation validates structure and reference identity. It cannot prove the prose
defines an accurate detector. Specified scenarios are not executed detector tests.
The coverage report counts them separately.

## Architecture audit and implementation status

The inspected application is Python/FastAPI/Pydantic with standard-library SQLite,
plus Next.js, React, zod and lightweight-charts 5.3.0. It is not Prisma and not the
older all-TypeScript monorepo layout. Relevant seams:

- `ingest/models.py`: canonical `Candle(ts,o,h,l,c,v,flags)`; timestamps are open
  seconds, not milliseconds. `ingest/datasets.py` identifies bounded real datasets.
- `strategy/schema.py`: strict `strategy/v1`, frozen models and canonical hashing.
  The registry and `strategy/compile.py` evaluate completed operands only.
- `engine/loop.py`: close decisions, next available pool-local open fills, existing
  costs/risk and conservative intrabar ordering. A pattern is not a fill.
- `engine/runner.py`, `runstore.py`, `reproduce.py`: one durable run path and hashes.
- `engine/replay.py`: append-only frame/event evidence. Existing web replay clips
  observations to its cursor; do not derive earlier states from a final chart.
- `paper/fold.py`: shares the simulator. A specification is not paper eligibility.
- `web/components/lab/price-chart.tsx`: candlesticks, volume, lines, markers and panes.
  No verified editable domain-coordinate drawing engine was found in the audit.
- `web/lib/strategy-builder.ts` and `web/lib/ai/strategy.ts`: visual and AI/import
  paths converge on canonical rules. The generated AI strategy contract is not
  automatically a consumer of this knowledge base.

The experimental `price_action/detector.py` foundation is separate from the
registered strategy engine. Its tests do not validate every definition below.
Application wiring was paused in favour of this documentation-first deliverable.
No existing saved strategy schema, run hash, navigation or UI is changed by loading
this library. Actual UI integration requires its own browser verification.

## Reading conventions

- **Conventional definition**: a cited description of common terminology.
- **Operational convention**: an explicit Strategy Labs measurement chosen so that
  a future implementation is repeatable. Numeric defaults are hypotheses.
- **Heuristic / methodology-dependent**: not universally standardised; retain the
  specified method/version and allow human review or an unclassified answer.
- **Structurally confirmed**: enough then-known evidence defines the formation.
  A directional trigger, strategy eligibility, risk approval and fill remain separate.
- **Reference**: sourced educational terminology, not an endorsement of a strategy.

The six existing navigation areas stay unchanged. This is a repository knowledge
base, not a claim that a new application page is deployed. No external AI request,
market-data acquisition, telemetry or live trading is performed by the library.
