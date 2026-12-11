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
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, Field

from strategy_lab.ingest.datasets import DatasetWindow
from strategy_lab.strategy.schema import Strategy

__all__ = [
    "AccountRequest",
    "CreateRunRequest",
    "Direction",
    "MarginMode",
    "PaperCreateRequest",
    "SplitRequest",
]


class Direction(StrEnum):
    """Which entry groups the run may use. Not a position side."""

    LONG = "long"
    SHORT = "short"
    BOTH = "both"


class MarginMode(StrEnum):
    """How a margin account is secured. Only cross is modelled."""

    ISOLATED = "isolated"
    CROSS = "cross"


class AccountRequest(Protocol):
    """The fields that decide the account model and the cost model.

    A run and a paper session ask the same questions about the account, so they
    share the code that answers them instead of growing two copies that drift.

    The members are read-only properties because both request models are frozen.
    Declaring them as settable variables makes mypy refuse a frozen pydantic model
    as an implementation, which is what the newer mypy in CI reports.
    """

    @property
    def strategy(self) -> Strategy: ...

    @property
    def direction(self) -> Direction: ...

    @property
    def leverage(self) -> float: ...

    @property
    def margin_mode(self) -> MarginMode: ...

    @property
    def risk(self) -> dict[str, Any] | None: ...

    @property
    def costs(self) -> dict[str, Any] | None: ...


class SplitRequest(BaseModel):
    """Train, validation and holdout as fractions of one continuous run."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    train: float = Field(gt=0, lt=1)
    validation: float = Field(gt=0, lt=1)
    out_of_sample: float = Field(gt=0, lt=1)


class CreateRunRequest(BaseModel):
    """Everything a run needs, and nothing it cannot honour."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    strategy: Strategy
    direction: Direction = Direction.LONG
    leverage: float = Field(default=1.0, ge=1.0, le=40.0)
    margin_mode: MarginMode = MarginMode.ISOLATED
    universe_id: str | None = Field(default=None, min_length=1)
    pool_ids: list[str] | None = Field(default=None, min_length=1, max_length=10)
    initial_equity_usd: float = Field(default=10_000.0, gt=0, le=10_000_000.0)
    risk: dict[str, Any] | None = None
    costs: dict[str, Any] | None = None
    split: SplitRequest | None = None
    label: str | None = Field(default=None, max_length=120)
    dataset: DatasetWindow | None = None


class PaperCreateRequest(BaseModel):
    """A session follows a declared pool list, never an ad hoc query."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    strategy: Strategy
    direction: Direction = Direction.LONG
    leverage: float = Field(default=1.0, ge=1.0, le=40.0)
    margin_mode: MarginMode = MarginMode.ISOLATED
    universe_id: str | None = Field(default=None, min_length=1)
    pool_ids: list[str] | None = Field(default=None, min_length=1, max_length=10)
    initial_equity_usd: float = Field(default=10_000.0, gt=0)
    risk: dict[str, Any] | None = None
    costs: dict[str, Any] | None = None
