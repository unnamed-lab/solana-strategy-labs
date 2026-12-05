"""Rank the entries a bar produced and walk them until a constraint binds.

The allocator owns two things and nothing else: a total order over the
candidates, and the point at which asking again is pointless. Every limit it
asks about is answered by `strategy_lab.risk.portfolio`, because
`docs/research-framework.md` 5.4 makes that split the reason a multi-pool result
means anything.

Without a total order, two pools that signal on the same bar are served in
whatever order the loop happened to iterate, which is stable but arbitrary. The
`pool_id` tiebreak is therefore part of the contract, not decoration.
"""

from __future__ import annotations

import statistics
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from strategy_lab.ingest.models import Candle
from strategy_lab.risk.config import RiskConfig
from strategy_lab.risk.portfolio import (
    EntryRequest,
    PortfolioConstraint,
    PortfolioState,
    permit_entry,
)

__all__ = [
    "Allocation",
    "AllocationConfig",
    "AllocationPolicy",
    "AllocationRow",
    "EntryCandidate",
    "allocate",
    "rank_key",
    "trailing_median_volume",
]


class AllocationPolicy(StrEnum):
    LIQUIDITY_FIRST = "liquidityFirst"
    EQUAL_WEIGHT = "equalWeight"
    RISK_FIRST = "riskFirst"


@dataclass(frozen=True, slots=True)
class AllocationConfig:
    """The policy a run declares, hashed into the manifest beside the risk config."""

    policy: AllocationPolicy = AllocationPolicy.LIQUIDITY_FIRST
    liquidity_lookback_bars: int = 500

    def __post_init__(self) -> None:
        if self.liquidity_lookback_bars < 1:
            raise ValueError("liquidity_lookback_bars must be at least 1")

    def document(self) -> dict[str, Any]:
        return {
            "policy": self.policy.value,
            "liquidity_lookback_bars": self.liquidity_lookback_bars,
        }

    @classmethod
    def from_document(cls, document: dict[str, Any]) -> AllocationConfig:
        """Read back what `document()` wrote, defaulting nothing silently.

        A missing key means the caller passed a hand-written document, so the
        default applies only when the key is absent; an unknown policy is an
        error rather than a quiet fall back to the default.
        """
        policy = AllocationPolicy(str(document.get("policy", AllocationPolicy.LIQUIDITY_FIRST)))
        lookback = document.get("liquidity_lookback_bars", 500)
        return cls(policy=policy, liquidity_lookback_bars=int(lookback))


@dataclass(frozen=True, slots=True)
class EntryCandidate:
    """One pool's entry on one bar, as the strategy and risk left it."""

    pool_id: str
    symbol: str
    planned_notional_usd: float
    planned_risk_usd: float
    trailing_median_volume_usd: float = 0.0
    declared_rank: int = 0


@dataclass(frozen=True, slots=True)
class AllocationRow:
    pool_id: str
    symbol: str
    rank: int
    requested_notional_usd: float
    approved_notional_usd: float
    taken: bool
    constraint: PortfolioConstraint | None
    detail: str


@dataclass(frozen=True, slots=True)
class Allocation:
    policy: AllocationPolicy
    rows: tuple[AllocationRow, ...]
    state: PortfolioState

    @property
    def taken(self) -> tuple[AllocationRow, ...]:
        return tuple(row for row in self.rows if row.taken)

    @property
    def rejected(self) -> tuple[AllocationRow, ...]:
        return tuple(row for row in self.rows if not row.taken)


def rank_key(candidate: EntryCandidate, policy: AllocationPolicy) -> tuple[float, str]:
    """The total order for one policy. Never called during the walk."""
    if policy is AllocationPolicy.EQUAL_WEIGHT:
        return (float(candidate.declared_rank), candidate.pool_id)
    if policy is AllocationPolicy.RISK_FIRST:
        return (candidate.planned_risk_usd, candidate.pool_id)
    return (-candidate.trailing_median_volume_usd, candidate.pool_id)


def allocate(
    candidates: list[EntryCandidate],
    *,
    config: AllocationConfig,
    state: PortfolioState,
    risk: RiskConfig,
) -> Allocation:
    """Order the candidates once, then walk them until the portfolio says stop."""
    ranked = sorted(candidates, key=lambda candidate: rank_key(candidate, config.policy))
    rows: list[AllocationRow] = []
    stopped: PortfolioConstraint | None = None

    for rank, candidate in enumerate(ranked):
        if stopped is not None:
            rows.append(
                AllocationRow(
                    pool_id=candidate.pool_id,
                    symbol=candidate.symbol,
                    rank=rank,
                    requested_notional_usd=candidate.planned_notional_usd,
                    approved_notional_usd=0.0,
                    taken=False,
                    constraint=stopped,
                    detail=f"not asked: {stopped.value} bound earlier on this bar",
                )
            )
            continue

        request = EntryRequest(
            pool_id=candidate.pool_id,
            symbol=candidate.symbol,
            planned_notional_usd=candidate.planned_notional_usd,
            planned_risk_usd=candidate.planned_risk_usd,
        )
        permission = permit_entry(request, state=state, config=risk)
        rows.append(
            AllocationRow(
                pool_id=candidate.pool_id,
                symbol=candidate.symbol,
                rank=rank,
                requested_notional_usd=candidate.planned_notional_usd,
                approved_notional_usd=permission.approved_notional_usd,
                taken=permission.approved,
                constraint=permission.constraint,
                detail=permission.detail,
            )
        )
        if permission.approved:
            state = state.take(request)
        elif permission.binds_remaining:
            stopped = permission.constraint

    return Allocation(policy=config.policy, rows=tuple(rows), state=state)


def trailing_median_volume(bars: Sequence[Candle], index: int, lookback: int) -> float:
    """Median quote volume over the bars ending at `index`, inclusive.

    A bar that traded nothing stays in the window. Dropping zeros would rank a
    pool that is dead half the time as if it were liquid, which is the opposite
    of what `liquidityFirst` exists to prefer.
    """
    if lookback < 1:
        raise ValueError("lookback must be at least 1")
    if index < 0 or index >= len(bars):
        raise ValueError(f"index {index} is outside the {len(bars)} bars given")
    window = [bar.v for bar in bars[max(0, index - lookback + 1) : index + 1]]
    return float(statistics.median(window))
