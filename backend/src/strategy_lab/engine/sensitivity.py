"""Repeat a run at higher costs and report the rows side by side.

A result that only exists at one fee assumption is a result about the
assumption. Every run is therefore replayed at the stated cost multipliers and
the table beside it says what the strategy earns when fills are twice as
expensive as modelled. The replay is deterministic and offline, so the table is
part of the stored result and `reproduce` checks it too.

The multiplier scales per-unit costs only, through `CostModel.scaled`: fees,
the flat network fee and both slippage components. The participation cap and a
liquidity snapshot stay as they are, because they decide which orders exist
rather than what those orders cost.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, replace
from typing import Any

from strategy_lab.engine.costs import CostModel, SlippageModel
from strategy_lab.engine.loop import BacktestResult

__all__ = [
    "DEFAULT_MULTIPLIERS",
    "SENSITIVITY_VERSION",
    "CostSensitivityRow",
    "cost_sensitivity",
    "sensitivity_document",
]

DEFAULT_MULTIPLIERS: tuple[float, ...] = (1.0, 2.0)
SENSITIVITY_VERSION = 2


@dataclass(frozen=True, slots=True)
class CostSensitivityRow:
    multiplier: float
    total_return: float
    max_drawdown_fraction: float
    trade_count: int
    fees_usd: float
    slippage_usd: float
    financing_usd: float
    result_hash: str

    def document(self) -> dict[str, Any]:
        return asdict(self)


def cost_sensitivity(
    run: Callable[[CostModel], BacktestResult],
    costs: CostModel,
    multipliers: Sequence[float] = DEFAULT_MULTIPLIERS,
    *,
    version: int = SENSITIVITY_VERSION,
) -> tuple[CostSensitivityRow, ...]:
    """Replay `run` once per multiplier, in the order given.

    The caller owns the replay, so a single-pool and a portfolio run share this
    table without either of them being special-cased here. The first row is the
    run as modelled, which makes the table self-checking: its hash must equal
    the run's own hash, or the engine is not deterministic.
    """
    if type(version) is not int or version not in (1, SENSITIVITY_VERSION):
        raise ValueError("Unsupported cost sensitivity version")
    rows: list[CostSensitivityRow] = []
    for multiplier in multipliers:
        scaled = costs.scaled(multiplier)
        if version == 1 and costs.slippage_model is SlippageModel.CPMM_LIQUIDITY:
            # Only for reproducing old tables, which stressed base slippage but not impact.
            scaled = replace(scaled, cpmm_impact_multiplier=costs.cpmm_impact_multiplier)
        result = run(scaled)
        metrics = result.metrics
        rows.append(
            CostSensitivityRow(
                multiplier=multiplier,
                total_return=metrics.total_return,
                max_drawdown_fraction=metrics.max_drawdown_fraction,
                trade_count=metrics.trade_count,
                fees_usd=metrics.fees_usd,
                slippage_usd=metrics.slippage_usd,
                financing_usd=metrics.financing_usd,
                result_hash=result.result_hash(),
            )
        )
    return tuple(rows)


def sensitivity_document(
    rows: Sequence[CostSensitivityRow],
) -> dict[str, Any]:
    return {
        "multipliers": [row.multiplier for row in rows],
        "runs": [row.document() for row in rows],
    }
