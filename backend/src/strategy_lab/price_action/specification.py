"""Validate research definitions without registering executable strategy operands.

Rule text is declarative specification, never eval-able code. A validated article
does not establish detector correctness, model accuracy or runtime availability.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Text = Annotated[str, Field(min_length=1, pattern=r"\S")]
TextList = Annotated[list[Text], Field(min_length=1)]
PatternId = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$")]
Version = Annotated[str, Field(pattern=r"^\d+\.\d+\.\d+$")]
Family = Literal["market_structure", "geometric", "candlestick", "support_resistance", "advanced"]


class SpecificationModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class FeatureRequirements(SpecificationModel):
    mandatory: TextList
    optional: list[Text]
    prohibited: TextList


class SpecifiedTestCase(SpecificationModel):
    kind: Literal["positive", "negative", "invalidated", "ambiguous", "time_integrity"]
    input: Text
    expected: Text


class PatternDefinition(SpecificationModel):
    id: PatternId
    version: Version
    name: Text
    aliases: list[Text]
    family: Family
    subtype: PatternId
    bias: Literal["bullish", "bearish", "neutral", "bidirectional"]
    classification: Literal["operational", "heuristic", "methodology_dependent"]
    status: Literal["specification_only", "experimental_runtime"]
    description: Text
    prerequisites: TextList
    geometry: TextList
    formation: TextList
    validity: TextList
    confirmation: TextList
    invalidation: TextList
    expiry: TextList
    failure_modes: TextList
    annotations: TextList
    explanation: Text
    strategy: TextList
    features: FeatureRequirements
    test_cases: Annotated[list[SpecifiedTestCase], Field(min_length=3)]
    limitations: TextList
    references: list[PatternId]
    research_gap: Text | None

    @model_validator(mode="after")
    def honest_source_and_case_coverage(self) -> PatternDefinition:
        if not self.references and self.research_gap is None:
            raise ValueError(f"{self.id}: uncited definitions need an explicit research gap")
        required = {"positive", "negative", "invalidated"}
        if not required <= {case.kind for case in self.test_cases}:
            raise ValueError(f"{self.id}: specify positive, negative and invalidated scenarios")
        return self


class ParameterDefinition(SpecificationModel):
    default: float
    minimum: float
    maximum: float
    unit: Literal["bars", "ratio", "percent", "atr", "count"]
    rationale: Text

    @model_validator(mode="after")
    def bounded_default(self) -> ParameterDefinition:
        if not self.minimum <= self.default <= self.maximum:
            raise ValueError("parameter default must lie within its declared bounds")
        if self.unit in {"bars", "count"} and any(
            not value.is_integer() for value in (self.default, self.minimum, self.maximum)
        ):
            raise ValueError("bar and count parameters must be integers")
        return self


class PatternCatalogue(SpecificationModel):
    schema_id: Literal["price-action-library/v1"] = Field(alias="schema")
    library_version: Version
    parameter_version: Version
    product: Literal["Strategy Labs"]
    timestamp_unit: Literal["utc_epoch_seconds"]
    execution_status: Literal["research_specifications_not_runtime_registration"]
    parameters: dict[PatternId, ParameterDefinition]
    patterns: Annotated[list[PatternDefinition], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_identities(self) -> PatternCatalogue:
        identities = [(pattern.id, pattern.version) for pattern in self.patterns]
        if len(set(identities)) != len(identities):
            raise ValueError("duplicate pattern id/version")
        if not self.parameters:
            raise ValueError("a versioned parameter profile is required")
        values = {key: parameter.default for key, parameter in self.parameters.items()}
        validate_effective_parameters(values)
        return self


def validate_effective_parameters(values: dict[str, float]) -> None:
    """Cross-field feasibility after overrides, not merely per-field bounds."""
    required = {"pivot_span", "minimum_duration", "maximum_age", "trigger_window"}
    if not required <= values.keys():
        raise ValueError("effective parameters need pivot, duration, age and trigger horizon")
    if any(not math.isfinite(value) for value in values.values()):
        raise ValueError("effective parameters must be finite")
    if any(
        value <= 0 or not value.is_integer() for key, value in values.items() if key in required
    ):
        raise ValueError("effective age, span and horizon parameters must be positive integers")
    minimum_age = max(values["minimum_duration"], 2 * values["pivot_span"] + 1)
    if values["maximum_age"] <= minimum_age:
        raise ValueError("maximum age must exceed formation and pivot availability minima")
    if values["trigger_window"] < 2:
        raise ValueError("exclusive trigger horizon needs at least two bars")


Epoch = Annotated[int, Field(strict=True, ge=0)]
PatternLifecycle = Literal[
    "CANDIDATE",
    "DEVELOPING",
    "VALIDATED",
    "CONFIRMED",
    "TRIGGERED",
    "INVALIDATED",
    "EXPIRED",
    "FAILED_BREAKOUT",
]


class PatternAnchor(SpecificationModel):
    source_id: Text
    timestamp: Epoch
    available_at: Epoch
    price: float = Field(gt=0)
    evidence_role: Literal["structure", "trigger"] = "structure"

    @model_validator(mode="after")
    def not_before_source(self) -> PatternAnchor:
        if self.available_at < self.timestamp:
            raise ValueError("anchor availability cannot precede its source")
        return self


class EvidenceCheck(SpecificationModel):
    code: PatternId
    status: Literal["passed", "failed", "undefined", "not_evaluated"]
    observed: float | str | bool | None
    limit: float | str | bool | None
    unit: Text | None
    source_ids: list[Text]
    explanation: Text


class PatternObservation(SpecificationModel):
    """Target integration contract, independent of execution and display state."""

    pattern_id: PatternId
    definition_version: Version
    parameter_version: Version
    config_fingerprint: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    dataset_fingerprint: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    market_id: Text
    timeframe_seconds: Annotated[int, Field(strict=True, gt=0)]
    formation_start_time: Epoch
    first_observed_time: Epoch
    detected_at: Epoch
    confirmed_at: Epoch | None
    triggered_at: Epoch | None
    invalidated_at: Epoch | None
    expired_at: Epoch | None
    evaluation_time: Epoch
    latest_source_available_at: Epoch
    anchors: list[PatternAnchor]
    checks: Annotated[list[EvidenceCheck], Field(min_length=1)]
    lifecycle: PatternLifecycle | None
    observation_status: Literal["classified", "ambiguous", "insufficient_data", "rejected"]
    geometry_valid: bool | None
    confirmation_status: Literal["pending", "confirmed", "not_applicable", "unavailable"]
    trigger_direction: Literal["up", "down", "none", "dual_ambiguous"]
    classification_score: float | None = Field(ge=0, le=1)
    score_kind: Literal["raw_normalised", "calibrated_class_probability"] | None
    model_id: Text | None
    strategy_eligible: bool | None
    trade_outcome: Literal["not_entered", "pending", "win", "loss", "flat"] | None

    @model_validator(mode="after")
    def causal_and_separate_facts(self) -> PatternObservation:
        if not (
            self.formation_start_time
            <= self.first_observed_time
            <= self.detected_at
            <= self.evaluation_time
        ):
            raise ValueError("formation/observation/detection timestamps must be chronological")
        if self.latest_source_available_at > self.evaluation_time:
            raise ValueError("source evidence is not yet available at evaluation")
        if any(anchor.available_at > self.latest_source_available_at for anchor in self.anchors):
            raise ValueError("anchor availability exceeds the declared evidence maximum")
        for anchor in self.anchors:
            supported_at = (
                (self.confirmed_at if self.confirmed_at is not None else self.detected_at)
                if anchor.evidence_role == "structure"
                else (self.triggered_at if self.triggered_at is not None else self.evaluation_time)
            )
            if anchor.available_at > supported_at:
                raise ValueError("anchor evidence was unavailable at the fact it supports")
        for timestamp in (
            self.confirmed_at,
            self.triggered_at,
            self.invalidated_at,
            self.expired_at,
        ):
            if timestamp is not None and not self.detected_at <= timestamp <= self.evaluation_time:
                raise ValueError("lifecycle time must lie between detection and evaluation")
        if self.triggered_at is not None and (
            self.confirmed_at is None or self.triggered_at < self.confirmed_at
        ):
            raise ValueError("a trigger cannot precede required structural confirmation")
        for terminal_at in (self.invalidated_at, self.expired_at):
            if terminal_at is not None and any(
                timestamp is not None and timestamp >= terminal_at
                for timestamp in (self.confirmed_at, self.triggered_at)
            ):
                raise ValueError("confirmation and trigger cannot occur at or after termination")
        if self.lifecycle == "FAILED_BREAKOUT" and (
            self.triggered_at is None
            or self.triggered_at >= self.evaluation_time
            or self.confirmation_status != "confirmed"
            or self.trigger_direction not in {"up", "down"}
        ):
            raise ValueError("failed breakout needs a preceding confirmed directional trigger")
        if self.classification_score is not None and (
            self.model_id is None or self.score_kind is None
        ):
            raise ValueError("classification scores need model identity and score semantics")
        if self.classification_score is None and self.score_kind is not None:
            raise ValueError("score semantics require an actual score")
        if self.observation_status != "classified" and self.strategy_eligible is True:
            raise ValueError("unclassified observations cannot assert strategy eligibility")
        required_time = {
            "CONFIRMED": self.confirmed_at,
            "TRIGGERED": self.triggered_at,
            "INVALIDATED": self.invalidated_at,
            "EXPIRED": self.expired_at,
        }
        if (
            self.lifecycle is not None
            and self.lifecycle in required_time
            and required_time[self.lifecycle] is None
        ):
            raise ValueError("lifecycle state requires its corresponding event timestamp")
        if self.confirmation_status == "confirmed" and (
            self.confirmed_at is None or self.geometry_valid is not True
        ):
            raise ValueError("confirmed status needs a timestamp and valid geometry")
        if self.lifecycle in {"CONFIRMED", "TRIGGERED"} and self.confirmation_status != "confirmed":
            raise ValueError("confirmed/triggered lifecycle needs confirmed structural status")
        return self


def read_catalogue(path: Path) -> PatternCatalogue:
    return PatternCatalogue.model_validate_json(path.read_text(encoding="utf-8"))


def validate_references(catalogue: PatternCatalogue, sources: dict[str, object]) -> None:
    for pattern in catalogue.patterns:
        unknown = set(pattern.references) - sources.keys()
        if unknown:
            raise ValueError(f"{pattern.id}: unknown references {sorted(unknown)}")


def schema_document() -> str:
    return json.dumps(PatternCatalogue.model_json_schema(by_alias=True), indent=2) + "\n"
