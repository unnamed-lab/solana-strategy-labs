"""Immutable contracts for synthetic market generation.

The generator has no knowledge of any detector. A `TruthCase` is a planned
construction label: it records what was drawn and where, not what a later
evaluator predicted. Planned labels may legitimately fail a detector benchmark.
There is no confidence field because nothing here is calibrated.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from strategy_lab.ingest.models import Candle

TimeframeName = Literal["1m", "5m", "15m", "1h", "4h", "1d"]
GenerationMode = Literal["comprehensive", "focused"]
ScenarioName = Literal[
    "clean",
    "noisy",
    "unconfirmed",
    "failed",
    "near_miss",
    "ambiguous",
    "insufficient",
]
Polarity = Literal["positive", "negative", "ambiguous"]


class GenerationConfig(BaseModel):
    """One deterministic request. Extra fields are refused, not ignored."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    name: str = Field(default="Six-month synthetic market", min_length=1, max_length=80)
    seed: int = Field(default=42, strict=True, ge=0, le=2**32 - 1)
    start: str = Field(default="2026-06-01")
    timeframe: TimeframeName = "15m"
    mode: GenerationMode = "comprehensive"
    scenario: ScenarioName = "clean"
    starting_price: float = Field(default=100.0, ge=0.0001, le=1_000_000)
    noise: float = Field(default=0.15, ge=0, le=1)
    gaps: bool = False

    @field_validator("start")
    @classmethod
    def require_iso_calendar_date(cls, value: str) -> str:
        try:
            parsed = date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("start must be an ISO date (YYYY-MM-DD)") from exc
        if parsed.isoformat() != value:
            raise ValueError("start must be a zero-padded ISO date (YYYY-MM-DD)")
        if not 1970 <= parsed.year <= 9998:
            raise ValueError("start must be between 1970 and 9998")
        return value


@dataclass(frozen=True, slots=True, kw_only=True)
class TruthCase:
    """A labelled construction region in candle-index space.

    `identifiable_index` locates the second designed anchor, while
    `confirmation_index` locates the bar whose close first proves that anchor
    (detector span 2 in the current contract). Negative and ambiguous cases
    leave later fields null rather than predicting a detector outcome.
    """

    id: str
    pattern_id: str = "breakout"
    family: str = "support_resistance"
    scenario: str
    polarity: Polarity
    start_index: int
    end_index: int
    anchor_indices: tuple[int, ...]
    anchor_prices: tuple[float, ...]
    identifiable_index: int | None
    confirmation_index: int | None
    breakout_index: int | None
    invalidation_index: int | None
    expected_rejection: str | None


@dataclass(frozen=True, slots=True)
class Dataset:
    """Candles, planned truth and the generation manifest travel separately."""

    config: GenerationConfig
    candles: tuple[Candle, ...]
    truth: tuple[TruthCase, ...]
    manifest: dict[str, object]
