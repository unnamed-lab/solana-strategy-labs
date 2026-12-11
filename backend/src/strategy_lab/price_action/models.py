"""Chart-independent contracts. All timestamps are UTC candle-open epoch seconds.

Availability and event timestamps instead name the close when evidence became
known. An anchor's location is not its availability time.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

DETECTOR_VERSION = "resistance-trendline/1.0.0"
PatternState = Literal["confirmed", "breakout", "invalidated", "expired"]


class DetectorConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    pivot_span: int = Field(default=2, ge=1, le=20, strict=True)
    max_age_bars: int = Field(default=100, ge=2, le=1_000, strict=True)
    breakout_pct: float = Field(default=0.1, gt=0, le=10)

    @model_validator(mode="after")
    def require_feasible_formation_age(self) -> DetectorConfig:
        if self.max_age_bars <= 2 * self.pivot_span + 1:
            raise ValueError("maximum age must exceed 2 * pivot span + 1 confirmation bars")
        return self

    def fingerprint(self, timeframe_seconds: int) -> str:
        document = {
            "detector": DETECTOR_VERSION,
            "timeframe_seconds": timeframe_seconds,
            **self.model_dump(),
        }
        return hashlib.sha256(
            json.dumps(document, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()


@dataclass(frozen=True, slots=True)
class Pivot:
    kind: Literal["high", "low"]
    index: int
    timestamp: int
    price: float
    confirmed_index: int
    known_at_ts: int


@dataclass(frozen=True, slots=True)
class Boundary:
    first: Pivot
    second: Pivot

    def at(self, timestamp: int) -> float:
        from strategy_lab.price_action.geometry import project_line

        return project_line(
            self.first.timestamp,
            self.first.price,
            self.second.timestamp,
            self.second.price,
            timestamp,
        )


@dataclass(frozen=True, slots=True)
class PatternEvent:
    id: str
    pattern_id: str
    candle_index: int
    candle_ts: int
    known_at_ts: int
    previous_state: PatternState | None
    state: PatternState
    reason: str
    boundary: Boundary
    boundary_price: float
    threshold_price: float | None
    detected_at_ts: int
    confirmed_at_ts: int
    detector_version: str
    config_fingerprint: str


@dataclass(frozen=True, slots=True)
class DetectionResult:
    pivots: tuple[Pivot, ...]
    events: tuple[PatternEvent, ...]
    resistance: tuple[float | None, ...]
    breakout: tuple[float | None, ...]
    config_fingerprint: str
    detector_version: str = DETECTOR_VERSION
