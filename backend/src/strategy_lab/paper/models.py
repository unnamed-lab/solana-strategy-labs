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
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from strategy_lab.auth.siws import SiwsError, decode_address
from strategy_lab.engine.allocate import AllocationConfig
from strategy_lab.engine.costs import CostModel
from strategy_lab.engine.loop import ENGINE_VERSION
from strategy_lab.engine.manifest import (
    EXECUTION_MODEL,
    TERMINAL_POLICY,
    cost_model_document,
    cost_model_from_document,
    risk_config_document,
    risk_config_from_document,
)
from strategy_lab.risk.config import RiskConfig, RiskState
from strategy_lab.strategy.schema import Strategy

__all__ = ["PaperConfig", "PaperSession", "PaperStatus", "session_id"]

SCHEMA = "paper/v1"
FORWARD_SCHEMA = "paper/v2"


class _Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False, strict=True)


class SpotMarket(_Frozen):
    """Operator input only. A catalogue listing cannot supply lot or fee assumptions."""

    pool_id: str = Field(min_length=32, max_length=44)
    dex: str = Field(min_length=1, max_length=80)
    base_mint: str = Field(min_length=32, max_length=44)
    quote_mint: str = Field(min_length=32, max_length=44)
    decimals: int = Field(ge=0, le=9)
    fee_bps: float = Field(ge=0, le=1000)
    network: Literal["solana"] = "solana"
    currency: Literal["usd"] = "usd"
    token_side: Literal["base"] = "base"  # noqa: S105 - pool orientation
    timeframe: Literal["15m"] = "15m"
    provider: Literal["coingecko"] = "coingecko"

    @model_validator(mode="after")
    def valid_pair(self) -> SpotMarket:
        try:
            keys = {decode_address(s) for s in (self.pool_id, self.base_mint, self.quote_mint)}
        except SiwsError as exc:
            raise ValueError("Invalid market address") from exc
        if len(keys) != 3:
            raise ValueError("Pool and token addresses must be distinct")
        return self


class ForwardStart(_Frozen):
    saved_id: str = Field(min_length=1, max_length=128)
    revision: int = Field(ge=1)
    pool_id: str = Field(min_length=32, max_length=44)
    initial_equity_usd: float = Field(gt=0, le=10_000_000.0)


class ForwardSnapshot(_Frozen):
    saved_id: str
    saved_revision: int = Field(ge=1)
    strategy_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    market: SpotMarket
    warmup_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    first_open_ts: int
    execution: Literal["prior-bar/v1"]
    valuation: Literal["mark-last-close/v1"]
    journal: Literal["paper-events/v1"] = "paper-events/v1"


class PaperAccount(_Frozen):
    cash_usd: float = Field(ge=0)
    equity_usd: float = Field(ge=0)
    peak_usd: float = Field(gt=0)
    realised_usd: float = 0.0
    fees_usd: float = Field(default=0.0, ge=0)
    risk_state: RiskState = RiskState.ACTIVE
    pending: Literal["entry", "exit"] | None = None


class PaperStatus(StrEnum):
    STARTING = "starting"
    RUNNING = "running"
    PAUSED = "paused"
    KILLED = "killed"
    STOPPING = "stopping"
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
    engine_version: str | None = ENGINE_VERSION
    forward: ForwardSnapshot | None = None

    def __post_init__(self) -> None:
        if self.initial_equity_usd <= 0:
            raise ValueError("a paper session needs a positive starting equity")
        if not self.pools:
            raise ValueError("a paper session needs at least one pool")
        if len(set(self.pools)) != len(self.pools):
            raise ValueError("a paper session cannot repeat a pool")
        if self.forward is not None and (
            self.pools != (self.forward.market.pool_id,)
            or self.strategy.strategy_hash() != self.forward.strategy_hash
            or self.engine_version != ENGINE_VERSION
            or self.forward.execution != EXECUTION_MODEL
            or self.forward.valuation != TERMINAL_POLICY
        ):
            raise ValueError("Incompatible forward snapshot. Use its original engine.")

    def document(self) -> dict[str, Any]:
        return {
            "schema": FORWARD_SCHEMA if self.forward else SCHEMA,
            **({"forward": self.forward.model_dump(mode="json")} if self.forward else {}),
            **({"engine_version": self.engine_version} if self.engine_version else {}),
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
        schema = document.get("schema", SCHEMA)
        if schema not in (SCHEMA, FORWARD_SCHEMA) or (schema == FORWARD_SCHEMA) != (
            "forward" in document
        ):
            raise ValueError("Unknown paper configuration")
        return cls(
            forward=ForwardSnapshot.model_validate(document["forward"])
            if schema == FORWARD_SCHEMA
            else None,
            strategy=Strategy.model_validate(document["strategy"]),
            engine_version=document.get("engine_version"),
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
        return self.status in {
            PaperStatus.STARTING,
            PaperStatus.RUNNING,
            PaperStatus.PAUSED,
            PaperStatus.STOPPING,
        }

    def may_enter(self) -> bool:
        """Paused sessions stop new entries but keep managing stops."""
        return self.status is PaperStatus.RUNNING

    def needs_flatten(self, last_bar_ts: dict[str, int], *, has_inventory: bool = False) -> bool:
        """A killed session still needs one tick, until its flatten has landed.

        The kill asks for a close at the first open after the order. If no bar has
        closed since, there is nothing to close at yet, so the session stays in the
        worker's set until the newest stored bar reaches the kill timestamp.
        """
        if self.status not in {PaperStatus.KILLED, PaperStatus.STOPPING} or self.kill_at_ts is None:
            return False
        if has_inventory or not last_bar_ts:
            return True
        return min(last_bar_ts.values()) < self.kill_at_ts


@dataclass(frozen=True, slots=True)
class ForwardState:
    session: PaperSession
    revision: int
    account: PaperAccount
    last_processed_ts: int | None
    last_data_at: int
    data_status: Literal["current", "delayed", "stale", "gap", "invalid", "rate_limited", "error"]
    resumed_at: int | None
    stopped_at: int | None
    stop_reason: str | None


@dataclass(frozen=True, slots=True)
class Receipt:
    session_id: str
    status: PaperStatus
    revision: int


def session_id(*, nonce: str) -> str:
    """A short id that is unique without being guessable from the inputs."""
    return "paper_" + hashlib.sha256(nonce.encode("utf-8")).hexdigest()[:16]
