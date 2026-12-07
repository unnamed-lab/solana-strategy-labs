"""Request bodies, mirroring `web/lib/contract/api.ts` field for field.

The frontend validates the body before it sends it and the backend validates it
again before it uses it. Both are strict about unknown fields, so a rename shows
up as a 422 that names the field instead of a default that quietly applied.

`risk` and `costs` stay plain mappings here on purpose: `RiskConfig` and
`CostModel` are the only validators of their own fields, and a second copy of
twenty thresholds in pydantic would drift from them.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from strategy_lab.strategy.schema import Strategy

__all__ = ["CreateRunRequest", "Direction", "MarginMode", "SplitRequest"]


class Direction(StrEnum):
    """Which entry groups the run may use. Not a position side."""

    LONG = "long"
    SHORT = "short"
    BOTH = "both"


class MarginMode(StrEnum):
    """How a margin account is secured. Only cross is modelled."""

    ISOLATED = "isolated"
    CROSS = "cross"


class SplitRequest(BaseModel):
    """Train, validation and holdout as fractions of one continuous run."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    train: float = Field(gt=0, lt=1)
    validation: float = Field(gt=0, lt=1)
    out_of_sample: float = Field(gt=0, lt=1)


class CreateRunRequest(BaseModel):
    """Everything a run needs, and nothing it cannot honour."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    strategy: Strategy
    direction: Direction = Direction.LONG
    leverage: float = Field(default=1.0, ge=1.0, le=40.0)
    margin_mode: MarginMode = MarginMode.ISOLATED
    universe_id: str | None = Field(default=None, min_length=1)
    pool_ids: list[str] | None = Field(default=None, min_length=1)
    initial_equity_usd: float = Field(default=10_000.0, gt=0)
    risk: dict[str, Any] | None = None
    costs: dict[str, Any] | None = None
    split: SplitRequest | None = None
    label: str | None = Field(default=None, max_length=120)
