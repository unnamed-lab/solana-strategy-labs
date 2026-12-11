"""Knowledge-contract validation is not a claim of complete detector coverage."""

from __future__ import annotations

import json
import re
import runpy
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from strategy_lab.price_action.specification import (
    ParameterDefinition,
    PatternCatalogue,
    PatternDefinition,
    PatternObservation,
    read_catalogue,
    validate_effective_parameters,
    validate_references,
)

ROOT = Path(__file__).resolve().parents[2]
LIBRARY = ROOT / "docs/knowledge-base/price-action"


@pytest.fixture
def catalogue() -> PatternCatalogue:
    return read_catalogue(LIBRARY / "pattern-catalogue.json")


def test_every_explicitly_requested_identity_is_documented(catalogue: PatternCatalogue) -> None:
    # given
    required = json.loads((LIBRARY / "required-patterns.json").read_text())["required_ids"]
    # when / then
    assert set(required) <= {pattern.id for pattern in catalogue.patterns}


def test_required_identity_manifest_contains_no_duplicates() -> None:
    # given / when
    required = json.loads((LIBRARY / "required-patterns.json").read_text())["required_ids"]
    # then
    assert len(set(required)) == len(required)


def test_all_five_families_are_present(catalogue: PatternCatalogue) -> None:
    # given / when / then
    assert {pattern.family for pattern in catalogue.patterns} == {
        "market_structure",
        "geometric",
        "candlestick",
        "support_resistance",
        "advanced",
    }


def test_references_resolve_to_recorded_source_provenance(catalogue: PatternCatalogue) -> None:
    # given
    sources = json.loads((LIBRARY / "sources.json").read_text())
    # when / then
    validate_references(catalogue, sources)


def test_unknown_literature_reference_is_refused(catalogue: PatternCatalogue) -> None:
    # given
    record = catalogue.patterns[0].model_copy(update={"references": ["invented_source"]})
    changed = catalogue.model_copy(update={"patterns": [record]})
    # when / then
    with pytest.raises(ValueError, match="unknown references"):
        validate_references(changed, {})


def test_duplicate_pattern_versions_are_refused(catalogue: PatternCatalogue) -> None:
    # given
    document = catalogue.model_dump(by_alias=True)
    document["patterns"].append(document["patterns"][0])
    # when / then
    with pytest.raises(ValidationError, match="duplicate pattern"):
        PatternCatalogue.model_validate(document)


@pytest.mark.parametrize(
    "field",
    [
        "geometry",
        "confirmation",
        "invalidation",
        "expiry",
        "validity",
        "annotations",
        "prerequisites",
        "limitations",
        "formation",
        "failure_modes",
    ],
)
def test_mandatory_specification_sections_cannot_be_empty(
    catalogue: PatternCatalogue,
    field: str,
) -> None:
    # given
    document = catalogue.patterns[0].model_dump()
    document[field] = []
    # when / then
    with pytest.raises(ValidationError):
        PatternDefinition.model_validate(document)


def test_a_source_free_definition_requires_an_explicit_gap(catalogue: PatternCatalogue) -> None:
    # given
    document = catalogue.patterns[0].model_dump()
    document.update(references=[], research_gap=None)
    # when / then
    with pytest.raises(ValidationError, match="explicit research gap"):
        PatternDefinition.model_validate(document)


def test_whitespace_cannot_fill_a_required_section(catalogue: PatternCatalogue) -> None:
    # given
    document = catalogue.patterns[0].model_dump()
    document["geometry"] = ["   "]
    # when / then
    with pytest.raises(ValidationError):
        PatternDefinition.model_validate(document)


@pytest.mark.parametrize("kind", ["positive", "negative", "invalidated"])
def test_specified_case_categories_cannot_be_omitted(
    catalogue: PatternCatalogue,
    kind: str,
) -> None:
    # given
    document = catalogue.patterns[0].model_dump()
    document["test_cases"] = [case for case in document["test_cases"] if case["kind"] != kind]
    # when / then
    with pytest.raises(ValidationError):
        PatternDefinition.model_validate(document)


def test_unimplemented_definitions_do_not_claim_runtime_registration(
    catalogue: PatternCatalogue,
) -> None:
    # given / when / then
    assert all(pattern.status == "specification_only" for pattern in catalogue.patterns)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -1.0, 11.0])
def test_parameter_defaults_must_be_finite_and_bounded(value: float) -> None:
    # given / when / then
    with pytest.raises(ValidationError):
        ParameterDefinition(default=value, minimum=0, maximum=10, unit="ratio", rationale="Test")


def test_bar_parameters_cannot_be_fractional() -> None:
    # given / when / then
    with pytest.raises(ValidationError, match="integers"):
        ParameterDefinition(default=2.5, minimum=1, maximum=10, unit="bars", rationale="Test")


@pytest.mark.parametrize("age", [5, 6, 100])
def test_age_must_exceed_the_required_formation_duration(age: int) -> None:
    # given / when / then
    with pytest.raises(ValueError, match="must exceed"):
        validate_effective_parameters(
            {
                "pivot_span": 2,
                "minimum_duration": 100,
                "maximum_age": age,
                "trigger_window": 10,
            }
        )


def test_first_feasible_age_is_accepted() -> None:
    # given / when / then
    validate_effective_parameters(
        {
            "pivot_span": 2,
            "minimum_duration": 6,
            "maximum_age": 7,
            "trigger_window": 2,
        }
    )


def test_exclusive_one_bar_retest_horizon_is_refused() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="at least two"):
        validate_effective_parameters(
            {
                "pivot_span": 2,
                "minimum_duration": 6,
                "maximum_age": 100,
                "trigger_window": 1,
            }
        )


def observation_document() -> dict[str, Any]:
    return {
        "pattern_id": "ascending_triangle",
        "definition_version": "1.0.0",
        "parameter_version": "1.0.0",
        "config_fingerprint": "a" * 64,
        "dataset_fingerprint": "b" * 64,
        "market_id": "synthetic-test",
        "timeframe_seconds": 900,
        "formation_start_time": 0,
        "first_observed_time": 900,
        "detected_at": 4500,
        "confirmed_at": 4500,
        "triggered_at": 6300,
        "invalidated_at": None,
        "expired_at": None,
        "evaluation_time": 6300,
        "latest_source_available_at": 6300,
        "anchors": [
            {"source_id": "synthetic:1800", "timestamp": 1800, "available_at": 4500, "price": 100}
        ],
        "checks": [
            {
                "code": "lower_boundary_cross",
                "status": "passed",
                "observed": 99.7,
                "limit": 99.9,
                "unit": "usd",
                "source_ids": ["synthetic:5400"],
                "explanation": "Closed below the prior known lower boundary buffer",
            }
        ],
        "lifecycle": "TRIGGERED",
        "observation_status": "classified",
        "geometry_valid": True,
        "confirmation_status": "confirmed",
        "trigger_direction": "down",
        "classification_score": None,
        "score_kind": None,
        "model_id": None,
        "strategy_eligible": False,
        "trade_outcome": "not_entered",
    }


def test_structurally_valid_triangle_can_trigger_down_without_strategy_entry() -> None:
    # given / when
    observation = PatternObservation.model_validate(observation_document())
    # then
    assert (observation.trigger_direction, observation.strategy_eligible) == ("down", False)


@pytest.mark.parametrize("field", ["expired_at", "invalidated_at"])
@pytest.mark.parametrize("timestamp", [5400, 6300])
def test_terminal_state_prevents_a_later_or_same_close_trigger(field: str, timestamp: int) -> None:
    # given
    document = observation_document()
    document[field] = timestamp
    # when / then
    with pytest.raises(ValidationError, match="at or after termination"):
        PatternObservation.model_validate(document)


@pytest.mark.parametrize("triggered_at", [None, 6300])
def test_failed_breakout_requires_a_strictly_earlier_trigger(triggered_at: int | None) -> None:
    # given
    document = observation_document()
    document.update(lifecycle="FAILED_BREAKOUT", triggered_at=triggered_at)
    # when / then
    with pytest.raises(ValidationError, match="preceding confirmed directional trigger"):
        PatternObservation.model_validate(document)


def test_expiry_after_a_trigger_preserves_the_historical_trigger() -> None:
    # given
    document = observation_document()
    document.update(lifecycle="EXPIRED", expired_at=7200, evaluation_time=7200)
    # when
    observation = PatternObservation.model_validate(document)
    # then
    assert observation.triggered_at == 6300


def test_failed_breakout_can_follow_a_confirmed_directional_trigger() -> None:
    # given
    document = observation_document()
    document.update(lifecycle="FAILED_BREAKOUT", evaluation_time=7200)
    # when
    observation = PatternObservation.model_validate(document)
    # then
    assert (observation.lifecycle, observation.triggered_at) == ("FAILED_BREAKOUT", 6300)


def test_range_measure_features_do_not_require_pivot_geometry(catalogue: PatternCatalogue) -> None:
    # given
    measurement = next(pattern for pattern in catalogue.patterns if pattern.id == "range_expansion")
    formation = next(
        pattern for pattern in catalogue.patterns if pattern.id == "ascending_triangle"
    )
    # when / then
    assert (
        any("20 preceding" in feature for feature in measurement.features.mandatory)
        and not any("pivot" in feature for feature in measurement.features.mandatory)
        and any("pivot" in feature for feature in formation.features.mandatory)
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("latest_source_available_at", 7200),
        ("triggered_at", 3600),
        ("confirmed_at", 7200),
        ("detected_at", 7200),
        ("evaluation_time", 100),
    ],
)
def test_future_or_backdated_evidence_is_refused(field: str, value: int) -> None:
    # given
    document = observation_document()
    document[field] = value
    # when / then
    with pytest.raises(ValidationError):
        PatternObservation.model_validate(document)


def test_a_deterministic_record_cannot_invent_an_ml_percentage() -> None:
    # given
    document = observation_document()
    document["classification_score"] = 0.8
    # when / then
    with pytest.raises(ValidationError, match="model identity"):
        PatternObservation.model_validate(document)


def test_ambiguous_observation_cannot_assert_strategy_eligibility() -> None:
    # given
    document = observation_document()
    document.update(observation_status="ambiguous", strategy_eligible=True)
    # when / then
    with pytest.raises(ValidationError, match="unclassified observations"):
        PatternObservation.model_validate(document)


def test_triggered_state_requires_a_trigger_timestamp() -> None:
    # given
    document = observation_document()
    document["triggered_at"] = None
    # when / then
    with pytest.raises(ValidationError, match="corresponding event timestamp"):
        PatternObservation.model_validate(document)


def test_confirmation_cannot_assert_invalid_geometry() -> None:
    # given
    document = observation_document()
    document["geometry_valid"] = False
    # when / then
    with pytest.raises(ValidationError, match="valid geometry"):
        PatternObservation.model_validate(document)


def test_generated_library_has_no_drift() -> None:
    # given
    script = runpy.run_path(str(ROOT / "scripts/build_price_action_library.py"))
    # when
    generated = script["outputs"]()
    # then
    assert [
        str(path.relative_to(ROOT))
        for path, content in generated.items()
        if path.read_text(encoding="utf-8") != content
    ] == []


def test_local_markdown_links_resolve() -> None:
    # given
    missing = []
    # when
    for path in LIBRARY.glob("*.md"):
        for target in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
            if target.startswith(("https:", "http:", "#")):
                continue
            filename = target.split("#")[0]
            if filename and not (path.parent / filename).exists():
                missing.append((path.name, target))
    # then
    assert missing == []


def test_synthetic_examples_are_valid_ohlcv_not_market_claims() -> None:
    # given
    document = json.loads((LIBRARY / "pattern-examples/causal-oracles.json").read_text())
    # when
    rows = [row for case in document["cases"] for row in case["candles"]]
    # then
    assert all(
        timestamp % 900 == 0
        and 0 < low <= min(opening, close) <= max(opening, close) <= high
        and volume >= 0
        for timestamp, opening, high, low, close, volume in rows
    ) and document["source"].startswith("synthetic,")


def test_fvg_oracle_distinguishes_buffered_near_miss() -> None:
    # given
    document = json.loads((LIBRARY / "pattern-examples/causal-oracles.json").read_text())
    cases = {case["id"]: case for case in document["cases"]}
    # when
    outcomes = []
    for identity in ("fvg-positive", "fvg-near-miss"):
        first, _middle, third = cases[identity]["candles"]
        eps = ((first[2] + first[3]) / 2) * 0.001
        outcomes.append(third[3] > first[2] + eps)
    # then
    assert outcomes == [True, False]


def test_body_engulfing_oracle_does_not_require_range_engulfment() -> None:
    # given
    document = json.loads((LIBRARY / "pattern-examples/causal-oracles.json").read_text())
    case = next(case for case in document["cases"] if case["id"] == "body-engulfing-no-gap")
    first, second = case["candles"]
    # when / then
    assert second[1] <= first[4] and second[4] >= first[1] and second[3] > first[3]


@pytest.mark.parametrize("returned,failed", [(99.95, False), (99.9, False), (99.89, True)])
def test_opposite_buffer_failure_oracle(returned: float, failed: bool) -> None:
    # given
    threshold = 100 * (1 - 0.1 / 100)
    # when / then
    assert (returned < threshold) is failed


@pytest.mark.parametrize("difference,is_equal", [(0.09, True), (0.1, True), (0.15, False)])
def test_equal_and_directional_pivot_labels_are_disjoint(difference: float, is_equal: bool) -> None:
    # given
    lower = 100.0
    upper = lower + difference
    eps = ((lower + upper) / 2) * 0.001
    # when
    equal = upper - lower <= eps
    directional = upper - lower > eps
    # then
    assert (equal, directional) == (is_equal, not is_equal)


@pytest.mark.parametrize("sign", [-1, 1])
def test_bump_acceleration_magnitude_oracle_is_symmetric(sign: int) -> None:
    # given
    lead, bump, near_miss = sign * 0.2, sign * 0.6, sign * 0.3
    # when / then
    assert abs(bump) >= 2 * abs(lead) and abs(near_miss) < 2 * abs(lead)


def test_display_choices_do_not_exist_in_definition_identity(catalogue: PatternCatalogue) -> None:
    # given
    original = deepcopy(catalogue.model_dump(by_alias=True))
    # when
    invalid = deepcopy(original)
    invalid["patterns"][0]["show_overlay"] = False
    # then
    with pytest.raises(ValidationError, match="Extra inputs"):
        PatternCatalogue.model_validate(invalid)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -1.0, 2.5])
def test_effective_override_helper_refuses_non_finite_or_fractional_counts(value: float) -> None:
    # given / when / then
    with pytest.raises(ValueError):
        validate_effective_parameters(
            {
                "pivot_span": value,
                "minimum_duration": 6.0,
                "maximum_age": 100.0,
                "trigger_window": 10.0,
            }
        )


def test_confirmation_cannot_precede_its_defining_anchor_availability() -> None:
    # given
    document = observation_document()
    document["anchors"][0]["available_at"] = 6300
    # when / then
    with pytest.raises(ValidationError, match="fact it supports"):
        PatternObservation.model_validate(document)


def test_later_trigger_evidence_does_not_backdate_structural_confirmation() -> None:
    # given
    document = observation_document()
    document["anchors"].append(
        {
            "source_id": "synthetic:5400",
            "timestamp": 5400,
            "available_at": 6300,
            "price": 99.7,
            "evidence_role": "trigger",
        }
    )
    # when
    observation = PatternObservation.model_validate(document)
    # then
    assert (observation.confirmed_at, observation.triggered_at) == (4500, 6300)


@pytest.mark.parametrize("status", ["pending", "unavailable", "not_applicable"])
def test_confirmed_lifecycle_cannot_bypass_structural_status(status: str) -> None:
    # given
    document = observation_document()
    document.update(
        lifecycle="CONFIRMED",
        confirmation_status=status,
        geometry_valid=False,
        triggered_at=None,
        trigger_direction="none",
    )
    # when / then
    with pytest.raises(ValidationError, match="confirmed structural status"):
        PatternObservation.model_validate(document)
