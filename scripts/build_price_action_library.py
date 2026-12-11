"""Assemble versioned research specifications, never register executable signals."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from strategy_lab.price_action.specification import (
    PatternCatalogue,
    PatternDefinition,
    PatternObservation,
    schema_document,
    validate_references,
)

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT / "docs/knowledge-base/price-action"
FAMILY_FILES = {
    "market_structure": "market-structure-patterns.md",
    "geometric": "chart-patterns.md",
    "candlestick": "candlestick-patterns.md",
    "support_resistance": "support-resistance-and-breakouts.md",
    "advanced": "liquidity-and-advanced-market-structure.md",
}
SECTIONS = (
    ("prerequisites", "Prerequisites"),
    ("geometry", "Exact geometry"),
    ("formation", "Formation stages"),
    ("validity", "Validity rules"),
    ("confirmation", "Confirmation and trigger"),
    ("invalidation", "Invalidation"),
    ("expiry", "Expiry"),
    ("failure_modes", "Failure modes"),
    ("annotations", "Chart appearance"),
)
HEURISTICS = {
    "complex_head_and_shoulders",
    "complex_inverse_head_and_shoulders",
    "cup_and_handle",
    "inverse_cup_and_handle",
    "rounding_top",
    "rounding_bottom",
    "diamond_top",
    "diamond_bottom",
    "bump_and_run_reversal",
    "v_shaped_reversal",
    "spike_and_channel",
}


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def pretty(document: object) -> str:
    return json.dumps(document, ensure_ascii=True, indent=2, allow_nan=False) + "\n"


def common_record(
    note: dict[str, Any],
    family: str,
    *,
    geometry: str,
    prerequisite: str,
    confirmation: str,
    invalidation: str,
    positive: str,
    negative: str,
    invalidated: str,
    ambiguity: str,
    features: list[str],
    source: str | None,
) -> dict[str, Any]:
    identity = note["id"]
    return {
        "id": identity,
        "version": "1.0.0",
        "name": note["name"],
        "aliases": [],
        "family": family,
        "subtype": note["subtype"],
        "bias": note["bias"],
        "classification": "methodology_dependent"
        if family == "advanced"
        else ("heuristic" if identity in HEURISTICS else "operational"),
        "status": "specification_only",
        "description": f"{note['name']} describes the following observed structure: {geometry} "
        "It is a versioned research classification, not evidence of a profitable "
        "direction, participant intent or a filled order.",
        "prerequisites": [
            prerequisite,
            (
                "Valid, identity-bound closed OHLC candles; optional "
                "volume filters require reliable volume. Shared parameter profile "
                "and missing-data policy apply; undefined inputs remain unavailable."
            ),
        ],
        "geometry": [geometry],
        "formation": [
            (
                "CANDIDATE/DEVELOPING contain only then-available partial evidence. Provisional "
                "pivots are not confirmed anchors. VALIDATED means all mandatory geometry passes."
            ),
            confirmation,
            (
                "Subsequent failure/expiry is a new reached observation. Never rewrite a "
                "previous confirmation, trigger or geometry snapshot."
            ),
        ],
        "validity": [
            (
                "Mandatory: the stated prerequisites and every geometry predicate hold using "
                "only sources available at the evaluating close; equality follows the stated rule."
            ),
            (
                "Optional volume, trend, higher-timeframe or follow-through filters must be "
                "explicit strategy predicates. They cannot silently redefine geometry."
            ),
        ],
        "confirmation": [
            confirmation,
            (
                "No trading decision follows automatically. A strategy "
                "must explicitly select this state/event and pass its other filters."
            ),
        ],
        "invalidation": [
            invalidation,
            (
                "Distinguish rejection of a developing classification "
                "from failure of an active thesis after a historical fact was recorded."
            ),
        ],
        "expiry": [
            (
                "Shared maximum_age=100 bars from the earliest defining anchor is the default "
                "formation relevance limit; expire at age>=limit before testing a trigger. "
                "A specialised horizon explicitly stated in geometry overrides only that stage."
            ),
            (
                "A pending later confirmation/retest expires at elapsed>=trigger_window=10 "
                "bars from its prerequisite event. Failed-break monitoring uses its separately "
                "declared five-bar inclusive horizon. Expiry never deletes historical evidence."
            ),
        ],
        "failure_modes": [negative, ambiguity],
        "annotations": [
            (
                f"Show {note['name']}, defining source anchors/zone or candle interval, "
                "state, effective boundary values and relevant event direction, never a "
                "guaranteed outcome arrow."
            ),
            (
                "Inspector retains definition/parameter/detector versions, observed/limit/reason "
                "checks, detected/confirmed/triggered timestamps and nullable model metadata. "
                "Cursor t shows only effective records and anchors available by t."
            ),
        ],
        "explanation": f"[pattern_id] {note['name']}: [passed_checks] support the measured "
        "structure at [evaluation_time], using [source_ids] available by "
        "[latest_available_at]. [failed_or_missing_checks] prevent stronger "
        "classification; [invalidation_predicate] would end the active thesis. "
        "If any bracketed evidence is absent, say unavailable rather than invent it.",
        "strategy": [
            (
                "An explicit close-time rule may use the confirmed structure as a setup/filter, "
                "the named reached event as an entry/exit/veto, or its boundary as a risk proposal. "
                "These uses are not enabled merely by showing an overlay."
            ),
            (
                "Missing evidence is undefined, not a passed filter. Existing risk sizing, "
                "account restrictions, fees and slippage apply; a close signal can fill only "
                "at the next available pool-local open. No automatic stop/target or order."
            ),
        ],
        "features": {
            "mandatory": features,
            "optional": [
                "causal prior regime",
                "relative volume if available",
                (
                    "ATR-scaled "
                    "distance with then-available scale, if not already mandatory"
                ),
            ],
            "prohibited": [
                "future pivots or final-chart fitted boundaries",
                ("future outcomes and realised trade PnL"),
                ("later trigger/retest values at an earlier classification timestamp"),
            ],
        },
        "test_cases": [
            {
                "kind": "positive",
                "input": positive,
                "expected": "Apply the explicit geometry/context predicates at the last required "
                "availability close. Publish only the reached structural/event state "
                "described above; no order or profitable outcome is inferred.",
            },
            {
                "kind": "negative",
                "input": negative,
                "expected": "Reject the stated failed predicate; retain the observed/limit and "
                "source identity. Do not round a near miss into a match.",
            },
            {
                "kind": "invalidated",
                "input": invalidated,
                "expected": "End the named active candidate/thesis at this close. If its defining "
                "observation was already confirmed, preserve that historical fact.",
            },
            {
                "kind": "ambiguous",
                "input": ambiguity,
                "expected": "Return the documented uncertainty/limitation; do not manufacture "
                "intrabar order, context, participant intent or model confidence.",
            },
            {
                "kind": "time_integrity",
                "input": "Evaluate a prefix ending immediately before "
                "the last required confirmation close, then append the confirmation candle.",
                "expected": "Before append the missing evidence is unavailable. After append "
                "publish at its actual close; every earlier event remains byte-identical.",
            },
        ],
        "limitations": [
            (
                "Parameter, timeframe, source identity and pivot scale affect classification; "
                "defaults are engineering hypotheses, not fitted or universal thresholds."
            ),
            (
                "OHLCV cannot establish hidden orders or the path between high/low. No empirical "
                "profitability, trained model or integrated runtime detector is established."
            ),
        ],
        "references": [source] if source else [],
        "research_gap": "Numeric, selection and timing rules are Strategy Labs conventions, "
        "not attributed to the cited educational description. No out-of-sample "
        "validation or full conformance detector exists for this entry."
        if source
        else "This operational/methodology convention lacks an "
        "independently verified pattern-specific literature source. It is "
        "explicitly specified for future conformance testing, not universal fact.",
    }


def geometric_records() -> list[dict[str, Any]]:
    result = []
    for note in load_json(LIBRARY / "geometric-notes.json"):
        identity = note["id"]
        range_measure = note["subtype"] == "range_measure"
        record = common_record(
            note,
            "geometric",
            geometry=note["geometry"],
            prerequisite=(
                "Current closed candle and 20 contiguous preceding closed candles with valid "
                "ranges. The comparison mean excludes the current candle. No pivot is required."
            )
            if range_measure
            else "Confirmed, independent swings on all required boundaries; "
            "geometry-specific prior trend/impulse as stated. ATR-based rules "
            "require a valid causal ATR scale.",
            confirmation="CONFIRMED only when the specified structural and contextual "
            "evidence is available. For formations a later buffered boundary "
            "close is TRIGGERED with the actual observed direction. For event "
            "subtypes, the stated sequence completes at its final close. "
            "Conventional bias never restricts what direction can be observed.",
            invalidation=note["invalidation"],
            positive=note["scenario"],
            negative=note["negative"],
            invalidated=(
                "Only 19 prior ranges are available, so the measurement is unavailable. "
                "A later contraction cannot invalidate a previously confirmed expansion."
            )
            if range_measure
            else note["invalidation"] + " Example: the "
            "next close violates the stated defining boundary by 2*eps before trigger, "
            "or the age reaches maximum_age exactly.",
            ambiguity=note["confusion"],
            features=[
                "current closed candle ID, OHLC range and availability",
                "20 preceding contiguous closed candle IDs and ranges, excluding current",
                "causal prior-window range mean and declared expansion ratio",
            ]
            if range_measure
            else [
                "defining confirmed pivot IDs and availability",
                ("normalised boundary slopes/width or declared event sequence"),
                ("duration and independent touch/residual tests"),
                "mandatory prior context when specified",
            ],
            source="fidelity_chart_patterns" if identity not in HEURISTICS else None,
        )
        if range_measure:
            record["confirmation"] = [
                (
                    "CONFIRMED at the current close when the specified range-magnitude test "
                    "passes. This is a historical volatility observation, not a boundary trigger. "
                    "A strategy may separately select it as a filter or define a later trigger."
                )
            ]
            record["expiry"] = [
                (
                    "A completed range measurement remains a historical fact. Missing comparison "
                    "history makes the current measurement unavailable; later strategy eligibility "
                    "has a separately pinned horizon and does not erase the original observation."
                )
            ]
        if identity == "megaphone":
            record["aliases"] = ["megaphone formation"]
        if identity == "expanding_triangle":
            record["aliases"] = ["broadening triangle"]
        result.append(record)
    return result


def candle_records() -> list[dict[str, Any]]:
    result = []
    for note in load_json(LIBRARY / "candlestick-notes.json"):
        identity, bias = note["id"], note["bias"]
        bars = note["bars"]
        note["subtype"] = "single_candle" if bars == 1 else f"sequence_{bars}"
        invalidation = (
            "Before a selected bullish trigger, close below the full pattern low minus "
            "buffer ends the reversal/continuation thesis."
            if bias == "bullish"
            else "Before a selected bearish trigger, close above the full pattern high plus "
            "buffer ends the reversal/continuation thesis."
            if bias == "bearish"
            else "A completed neutral/body-direction candle classification is a historical fact, "
            "not an active directional thesis to invalidate. A separately configured "
            "subsequent trigger hypothesis may fail its selected opposite extreme."
        )
        record = common_record(
            note,
            "candlestick",
            geometry=note["geometry"],
            prerequisite=f"{bars} contiguous closed candles with valid positive-range OHLC. "
            f"Context before the first candle: {note['context']}. "
            "Only specialised ATR/body-history tests stated in geometry require "
            "additional warm-up; missing trend is not inferred from later bars.",
            confirmation=f"At the close of the last of {bars} defining candles, validate "
            "geometry and required prior context and publish structural CONFIRMED. "
            f"Distinct optional strategy trigger: {note['trigger']}. Its later "
            "timestamp must not be backdated to the first pattern candle.",
            invalidation=invalidation
            + " Never reclassify the earlier observed shape as "
            "nonexistent because later price disagrees.",
            positive=note["positive"],
            negative=note["negative"],
            invalidated="After the specified positive case, and before an optional bullish "
            "trigger, close at pattern_low-2*eps; for bearish trigger mirror "
            "at pattern_high+2*eps. Neutral shape remains historically confirmed.",
            ambiguity="A missing prior-context pivot, zero-range ratio, equal undecided "
            "threshold or unavailable gap variant cannot be resolved using future "
            "candles. Return insufficient data or the precise failed predicate.",
            features=[
                "source OHLC IDs/close availability",
                "B,R,U,D and declared ratios",
                ("prior context if required"),
                "gap variant and causal volatility/history when required",
            ],
            source=note["source"],
        )
        record["expiry"] = [
            (
                "The completed shape is an immutable observation and does not disappear. Its "
                "eligibility for a later optional trigger expires at elapsed>=trigger_window "
                "(default10 bars) from final defining close, unless the strategy pins another horizon."
            ),
            (
                "Before all defining candles close, a missing interval or failed mandatory "
                "geometry ends that candidate. No partial candle is silently used."
            ),
        ]
        if identity == "three_white_soldiers":
            record["aliases"] = ["three advancing soldiers"]
        if identity == "three_black_crows":
            record["aliases"] = ["three declining soldiers"]
        record["limitations"].append(
            "Body containment and full-range containment differ. Gap-relaxed variants "
            "must be named and versioned; actual observed OHLC is never modified."
        )
        result.append(record)
    return result


def concept_records() -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for family, notes in load_json(LIBRARY / "concept-notes.json").items():
        result[family] = [
            common_record(
                note,
                family,
                geometry=note["geometry"],
                prerequisite=note["prerequisite"],
                confirmation=note["confirmation"],
                invalidation=note["invalidation"],
                positive=note["scenario"],
                negative=note["negative"],
                invalidated=note["invalidated"],
                ambiguity=note["ambiguity"],
                features=note["features"],
                source=note["reference"],
            )
            for note in notes
        ]
    return result


def section_list(values: list[str]) -> str:
    return "\n".join(f"- {value}" for value in values)


def heading_anchor(value: str) -> str:
    return re.sub(r"[^\w\- ]", "", value.lower()).replace(" ", "-")


def pattern_article(pattern: PatternDefinition, sources: dict[str, Any]) -> str:
    body = [
        f"## {pattern.name}\n",
        "### Identity\n",
        (
            f"`{pattern.id}@{pattern.version}` | {pattern.family}/{pattern.subtype} | "
            f"{pattern.classification} | conventional bias: {pattern.bias} | "
            f"status: **{pattern.status}**. Aliases: {', '.join(pattern.aliases) or 'none'}.\n"
        ),
        "### What it represents\n",
        pattern.description + "\n",
    ]
    for field, heading in SECTIONS:
        body.extend([f"### {heading}\n", section_list(getattr(pattern, field)) + "\n"])
    body.extend(
        [
            "### AI explanation\n",
            pattern.explanation + "\n",
            "### Strategy integration\n",
            section_list(pattern.strategy) + "\n",
            "### ML features\n",
            "Mandatory: " + "; ".join(pattern.features.mandatory) + ".\n",
            "Optional: " + "; ".join(pattern.features.optional) + ".\n",
            "Prohibited: " + "; ".join(pattern.features.prohibited) + ".\n",
            "### Machine-readable definition\n",
            (
                f"The complete entry with ID `{pattern.id}` is in "
                "[`pattern-catalogue.json`](pattern-catalogue.json), validated against "
                "[`pattern-schema.json`](pattern-schema.json). It inherits the pinned "
                "shared parameter profile; it is not executable strategy JSON.\n"
            ),
            "### Testing examples (specified, not executed detector tests)\n",
        ]
    )
    for case in pattern.test_cases:
        body.append(f"- **{case.kind}**: {case.input} Expected: {case.expected}\n")
    body.extend(
        [
            "### Limitations\n",
            section_list(pattern.limitations) + "\n",
            "### References and provenance\n",
        ]
    )
    for reference in pattern.references:
        source = sources[reference]
        body.append(
            f"- [{source['title']}]({source['url']}), accessed {source['accessed']}. "
            f"Evidence: {source['verification']}. Scope: {source['supports']}. "
            f"Limit: {source['limitations']}.\n"
        )
    body.append(
        f"Engineering/research limitation: {pattern.research_gap or 'none recorded'}.\n"
    )
    return "\n".join(body)


def outputs() -> dict[Path, str]:
    generated: dict[Path, str] = {}
    parts = {
        "geometric": geometric_records(),
        "candlestick": candle_records(),
        **concept_records(),
    }
    for name, records in parts.items():
        generated[LIBRARY / "catalogue-parts" / f"{name.replace('_', '-')}.json"] = (
            pretty(records)
        )
    market_path = LIBRARY / "catalogue-parts/market-structure.json"
    if not market_path.exists():
        raise ValueError(
            "market-structure.json is not authored yet; no partial complete catalogue"
        )
    patterns = [
        *load_json(market_path),
        *(record for records in parts.values() for record in records),
    ]
    catalogue = PatternCatalogue.model_validate(
        {
            "schema": "price-action-library/v1",
            "library_version": "1.0.0",
            "parameter_version": "1.0.0",
            "product": "Strategy Labs",
            "timestamp_unit": "utc_epoch_seconds",
            "execution_status": "research_specifications_not_runtime_registration",
            "parameters": load_json(LIBRARY / "parameter-profile.json"),
            "patterns": sorted(patterns, key=lambda record: record["id"]),
        }
    )
    sources = load_json(LIBRARY / "sources.json")
    validate_references(catalogue, sources)
    required = load_json(LIBRARY / "required-patterns.json")
    ids = {pattern.id for pattern in catalogue.patterns}
    missing = set(required["required_ids"]) - ids
    if missing:
        raise ValueError(f"Required pattern definitions missing: {sorted(missing)}")
    generated[LIBRARY / "pattern-catalogue.json"] = pretty(
        catalogue.model_dump(by_alias=True)
    )
    generated[LIBRARY / "pattern-schema.json"] = schema_document()
    generated[LIBRARY / "pattern-observation-schema.json"] = pretty(
        PatternObservation.model_json_schema()
    )
    for family, filename in FAMILY_FILES.items():
        title = family.replace("_", " ").capitalize()
        selected = [
            pattern for pattern in catalogue.patterns if pattern.family == family
        ]
        generated[LIBRARY / filename] = (
            f"# {title} specifications\n\n"
            "Generated from the versioned catalogue. Read the "
            "[universal framework](universal-validity-framework.md) before individual rules. "
            "Structural confirmation, later trigger, strategy eligibility and trade outcome "
            "are separate facts. All numeric choices are configurable engineering hypotheses.\n\n"
            + "\n".join(
                f"- [{pattern.name}](#{heading_anchor(pattern.name)})"
                for pattern in selected
            )
            + "\n\n"
            + "\n".join(pattern_article(pattern, sources) for pattern in selected)
        )
    counts = Counter(pattern.family for pattern in catalogue.patterns)
    taxonomy = [
        "# Pattern taxonomy\n",
        (
            "Names identify definitions, not trading systems. "
            "Bias is conventional; actual direction is observed. Related aliases and "
            "composites are not independent statistical samples.\n"
        ),
        "| Family | Count | Role |\n| --- | ---: | --- |",
    ]
    for family, count in sorted(counts.items()):
        taxonomy.append(
            f"| [{family}]({FAMILY_FILES[family]}) | {count} | "
            "Versioned research classification, optional explicit strategy input |"
        )
    taxonomy.extend(
        [
            "\n## Stable identities\n",
            ("| ID | Name | Class | Bias | Status |\n| --- | --- | --- | --- | --- |"),
        ]
    )
    for pattern in catalogue.patterns:
        taxonomy.append(
            f"| `{pattern.id}` | {pattern.name} | {pattern.classification} | "
            f"{pattern.bias} | {pattern.status} |"
        )
    taxonomy.extend(
        [
            "\n## Aliases and variants\n",
            (
                "Three advancing soldiers maps to three_white_soldiers. The bearish "
                "descriptive counterpart maps to three_black_crows. Broadening triangle "
                "maps to expanding_triangle. Megaphone and contextual broadening "
                "variants share geometric evidence; do not count them as separate wins. "
                "Strict-gap/continuous and body/range alternatives must pin a named variant."
            ),
        ]
    )
    generated[LIBRARY / "pattern-taxonomy.md"] = "\n".join(taxonomy) + "\n"
    gaps = [
        pattern for pattern in catalogue.patterns if pattern.research_gap is not None
    ]
    coverage = [
        "# Coverage and capability report\n",
        (
            "Generated from validated records. Field/case coverage is not semantic "
            "peer-review completion, executable detector coverage or empirical validation.\n"
        ),
        f"- Required distinct IDs: {len(required['required_ids'])}.",
        f"- Documented machine-readable definitions: {len(catalogue.patterns)}.",
        f"- Schema-complete entries: {len(catalogue.patterns)}.",
        f"- Missing required IDs: {len(missing)}.",
        "- Executable catalogue detectors / integrated pattern workflows: 0.",
        "- Separate experimental resistance-line foundation: one, not a catalogue-wide gate.",
        (
            "- Entries with specified positive/negative/invalidated scenarios: "
            f"{len(catalogue.patterns)} (scenario specifications, not executed tests)."
        ),
        (
            "- Entries requiring an ML model: 0. Optional classifier assistance is "
            "permitted only after validation; current compatible validated models: 0."
        ),
        (
            "- Heuristic/methodology-dependent entries requiring review: "
            f"{sum(p.classification != 'operational' for p in catalogue.patterns)}."
        ),
        f"- Entries with explicit research/validation gaps: {len(gaps)}.\n",
        "## Family coverage\n",
        "| Family | Definitions |\n| --- | ---: |",
    ]
    coverage.extend(
        f"| {family} | {count} |" for family, count in sorted(counts.items())
    )
    coverage.extend(
        [
            "\n## Unresolved work\n",
            (
                "The catalogue is specification-only. Formal executable predicate AST, "
                "complete per-pattern OHLCV oracle datasets, detector implementations, "
                "real-market review, calibrated models and UI/backtest/paper integrations "
                "remain separate gates. Sources describe terminology, not our exact "
                "thresholds. Full Fidelity/MIT PDFs were not retrieved in this pass.\n"
            ),
            "## Per-entry source/validation limitations\n",
        ]
    )
    coverage.extend(f"- `{pattern.id}`: {pattern.research_gap}" for pattern in gaps)
    generated[LIBRARY / "coverage-report.md"] = "\n".join(coverage) + "\n"
    return generated


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    arguments = parser.parse_args()
    documents = outputs()
    stale = []
    for path, content in documents.items():
        if arguments.check:
            if not path.exists() or path.read_text(encoding="utf-8") != content:
                stale.append(str(path.relative_to(ROOT)))
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
    if stale:
        raise ValueError("Generated library drift: " + ", ".join(stale))
    print(
        f"{'Checked' if arguments.check else 'Generated'} {len(documents)} library artefacts"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
