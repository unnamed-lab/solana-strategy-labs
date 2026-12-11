# Pattern library authoring contract

Version: `price-action-library/v1`. Product: Strategy Labs. All conventions are
research definitions, not empirical claims of profitability or live capabilities.

Author market-structure records as a JSON array in `catalogue-parts/market-structure.json`.
Other families use `geometric-notes.json`, `candlestick-notes.json` and
`concept-notes.json`, expanded by the assembler into `catalogue-parts/*.json`.
The assembled
`pattern-catalogue.json` and family Markdown are generated from these records.
Each entry must have all the keys below. Do not add arbitrary keys.

## The 18 template areas

| Area | Authoritative schema fields |
| --- | --- |
| 1. Identity and classification | `id`, `version`, `name`, `aliases`, `family`, `subtype`, `bias`, `classification`, `status` |
| 2. What it represents | `description` |
| 3. Prerequisites | `prerequisites` |
| 4. Exact geometry | `geometry` |
| 5. Formation stages | `formation` |
| 6. Validity rules | `validity` |
| 7. Confirmation and distinct trigger | `confirmation` |
| 8. Invalidation | `invalidation` |
| 9. Expiry | `expiry` |
| 10. Failure modes | `failure_modes` |
| 11. Chart appearance | `annotations` |
| 12. Evidence-grounded AI explanation | `explanation` |
| 13. Strategy integration | `strategy` |
| 14. ML features and prohibited inputs | `features` |
| 15. Machine-readable definition | The complete `PatternDefinition` record in `pattern-catalogue.json`, validated by `pattern-schema.json` |
| 16. Specified testing examples | `test_cases` |
| 17. Limitations | `limitations` |
| 18. References and provenance | `references`, `research_gap`, resolved against `sources.json` |

## Field contract

```text
id: stable snake_case string
version: semantic version, initially 1.0.0
name: canonical display name
aliases: list of alternative names, can be empty
family: market_structure | geometric | candlestick | support_resistance | advanced
subtype: short snake_case category
bias: bullish | bearish | neutral | bidirectional
classification: operational | heuristic | methodology_dependent
status: specification_only | experimental_runtime
description: what it measures and what it does not prove
prerequisites: non-empty list of concrete data/context requirements
geometry: non-empty list of formulae or ordered measurable structural conditions
formation: non-empty list of lifecycle stages and evidence
validity: non-empty list of mandatory requirements, separate optional filters
confirmation: non-empty list of exact structure-confirmation and trigger semantics
invalidation: non-empty list of structure failure versus post-trigger thesis failure
expiry: non-empty list referencing configured age and exact age origin
failure_modes: non-empty list of near misses / ambiguous cases
annotations: non-empty list of geometry, state and cursor-bounded rendering metadata
explanation: evidence-grounded template; bracketed names are required stored inputs,
             not licence to generate absent values
strategy: non-empty list: close-time setup/trigger/filter/exit use; no automatic sizing
features: { mandatory: list, optional: list, prohibited: list }
test_cases: non-empty list of {kind, input, expected}; kind is
            positive | negative | invalidated | ambiguous | time_integrity
            input and expected are concise concrete scenario strings;
            these are specified test cases, not executed detector tests
limitations: non-empty list of data/method/timeframe limitations
references: list of source IDs from sources.json; can be empty only with explicit
            research_gap explaining that this is an engineering convention
research_gap: null or an explicit unresolved research limitation
```

Every entry inherits the numeric parameter profile, data policy, feature timing
and annotation contract from `universal-validity-framework.md`. If a pattern needs
a specialised parameter, name its unit, default and rationale in its geometry or
validity. Defaults are starting hypotheses, never universal thresholds. Do not
use undeclared thresholds or undefined words such as 'strong' as executable rules.

Shared formula vocabulary: `R=H-L`, `B=abs(C-O)`, `U=H-max(O,C)`,
`D=min(O,C)-L`; `ATR` is Wilder ATR(14) available at the evaluating close.
`eps=0.001*reference_price` is the configurable 0.1% equality/zone buffer.
`q` is a confirmed pivot, default strict span 2 on each side; it becomes known
at the close of q+2. Distinct touches need at least 3 bars and a 1 ATR departure.
`prior_up/prior_down`: last two confirmed highs and lows both rise/fall beyond eps.
Equal-pivot clusters instead require total diameter <=eps; zone half-width is
not a substitute for equality. Candle-only eps freezes the median defining-candle
midpoint unless a specific entry declares its local reference override.
`upper(t),lower(t)` are fixed then-known lines, time measured in candle intervals.
Shared defaults and precedence must be explained in the universal framework.

For each scenario use actual numbers, symbolic inequalities with assigned values,
or explicit swing sequences. Never write just 'valid example' or 'near miss'.
Classical source definitions must not be credited with our exact numeric choices.
Source lookup failures remain research gaps. No copied remote images or performance
percentages. UK English, no em dashes. No empty placeholder articles.
