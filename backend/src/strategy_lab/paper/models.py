"""A paper session's inputs and status.

A session is a strategy, an account model and a frozen pool list, plus the clock
that says when it started, when it last ticked and whether it is paused or dead.
The inputs are stored as one document rather than as columns, because the fold
needs exactly what a run manifest needs and a column per threshold would drift
from `RiskConfig` the first time one changed.

Nothing here reads the live cache or the clock: the caller supplies both, so a
test can drive a session through a dozen ticks in a second and a replay is the
same code path.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from strategy_lab.engine.allocate import AllocationConfig
from strategy_lab.engine.costs import CostModel
from strategy_lab.engine.manifest import (
    cost_model_document,
    cost_model_from_document,
    risk_config_document,
    risk_config_from_document,
)
from strategy_lab.risk.config import RiskConfig
from strategy_lab.strategy.schema import Strategy

__all__ = ["PaperConfig", "PaperSession", "PaperStatus", "session_id"]

SCHEMA = "paper/v1"


class PaperStatus(StrEnum):
    STARTING = "starting"
    RUNNING = "running"
    PAUSED = "paused"
    KILLED = "killed"
    STOPPED = "stopped"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class PaperConfig:
    """Everything the fold needs, in the shape it was chosen."""

    strategy: Strategy
    risk: RiskConfig
    costs: CostModel
    allocation: AllocationConfig
    initial_equity_usd: float
    pools: tuple[str, ...]
    symbols: dict[str, str | None]

    def __post_init__(self) -> None:
        if self.initial_equity_usd <= 0:
            raise ValueError("a paper session needs a positive starting equity")
        if not self.pools:
            raise ValueError("a paper session needs at least one pool")
        if len(set(self.pools)) != len(self.pools):
            raise ValueError("a paper session cannot repeat a pool")

    def document(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA,
            "initial_equity_usd": self.initial_equity_usd,
            "strategy": json.loads(self.strategy.canonical()),
            "risk": risk_config_document(self.risk),
            "costs": cost_model_document(self.costs),
            "allocation": self.allocation.document(),
            "pools": list(self.pools),
            "symbols": dict(self.symbols),
        }

    @classmethod
    def from_document(cls, document: dict[str, Any]) -> PaperConfig:
        return cls(
            strategy=Strategy.model_validate(document["strategy"]),
            risk=risk_config_from_document(document["risk"]),
            costs=cost_model_from_document(document["costs"]),
            allocation=AllocationConfig.from_document(document["allocation"]),
            initial_equity_usd=float(document["initial_equity_usd"]),
            pools=tuple(str(pool) for pool in document["pools"]),
            symbols={
                str(pool): None if symbol is None else str(symbol)
                for pool, symbol in dict(document.get("symbols") or {}).items()
            },
        )

    def hash(self) -> str:
        """The session's inputs, hashed, so two sessions cannot be confused."""
        text = json.dumps(self.document(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class PaperSession:
    """One stored session row."""

    id: str
    status: PaperStatus
    config: PaperConfig
    created_at: int
    started_at: int
    last_tick_at: int | None
    paused_at: int | None
    killed_at: int | None
    kill_at_ts: int | None
    error: str | None = None
    # The address that created the session, which is the only one allowed to
    # pause, resume or kill it. A session is a simulated account, and a public
    # kill switch is a public way to end someone else's demo.
    owner: str | None = None

    @property
    def strategy_name(self) -> str:
        return self.config.strategy.name

    @property
    def strategy_version(self) -> str:
        return self.config.strategy.version

    def is_live(self) -> bool:
        """Running or paused: a tick may still advance it."""
        return self.status in {PaperStatus.STARTING, PaperStatus.RUNNING, PaperStatus.PAUSED}

    def may_enter(self) -> bool:
        """Paused sessions stop new entries but keep managing stops."""
        return self.status is PaperStatus.RUNNING

    def needs_flatten(self, last_bar_ts: dict[str, int]) -> bool:
        """A killed session still needs one tick, until its flatten has landed.

        The kill asks for a close at the first open after the order. If no bar has
        closed since, there is nothing to close at yet, so the session stays in the
        worker's set until the newest stored bar reaches the kill timestamp.
        """
        if self.status is not PaperStatus.KILLED or self.kill_at_ts is None:
            return False
        if not last_bar_ts:
            return True
        return max(last_bar_ts.values()) < self.kill_at_ts


def session_id(*, nonce: str) -> str:
    """A short id that is unique without being guessable from the inputs."""
    return "paper_" + hashlib.sha256(nonce.encode("utf-8")).hexdigest()[:16]
