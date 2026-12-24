"""Stage A baselines: the numbers every learned model must beat (ML-03a).

Baselines are ordinary validated `strategy/v1` documents evaluated through
the shared engine (`run_backtest`), never a second backtester. That keeps
fills, costs, risk refusals and metrics identical between a baseline and
any model-assisted strategy evaluated later, so a comparison cannot hide
an engine difference.

All baselines share one sizing rule (10% of equity per entry) and the
shipped risk profile, so performance differences come from the signal,
not from position size. The caller picks the cost model that matches the
dataset kind (pool volume pricing for pool bars, `referencePrice` for
coin reference bars); this module invents no costs of its own.

Buy-and-hold here means: enter on the first available bar, hold to the
end of the series, and mark open inventory at the last close. It records
no forced terminal sale, matching the engine's mark-last-close rule.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from strategy_lab.engine.costs import CostModel
from strategy_lab.engine.loop import BacktestConfig, run_backtest
from strategy_lab.ingest.models import Candle
from strategy_lab.risk.config import RiskConfig
from strategy_lab.strategy.schema import Strategy
from strategy_lab.timeframes import Timeframe

__all__ = [
    "BASELINE_NAMES",
    "BaselineSummary",
    "baseline_strategies",
    "evaluate_baselines",
]

BASELINE_NAMES = ("buyAndHold", "trendEma", "meanReversionRsi", "noTrade")

_SIZING: dict[str, Any] = {"type": "pctEquity", "pct": 10.0}
_NO_FORCED_EXIT = {"maxHoldBars": 100_000}


def _document(
    name: str,
    timeframe: Timeframe,
    entry: Mapping[str, Any],
    exit_rule: Mapping[str, Any] | None,
) -> dict[str, Any]:
    document: dict[str, Any] = {
        "name": name,
        "version": "1.0.0",
        "baseTimeframe": timeframe.value,
        "entry": dict(entry),
        "stops": dict(_NO_FORCED_EXIT),
        "sizing": dict(_SIZING),
    }
    if exit_rule is not None:
        document["exit"] = dict(exit_rule)
    return document


def baseline_strategies(timeframe: Timeframe) -> dict[str, Strategy]:
    """The three executable baselines as validated strategy documents.

    `noTrade` is deliberately absent: it needs no strategy and is reported
    by `evaluate_baselines` as an explicit zero-activity reference.
    """
    fast = {"ind": "ema", "period": 10}
    slow = {"ind": "ema", "period": 30}
    rsi = {"ind": "rsi", "period": 14}
    documents = {
        "buyAndHold": _document(
            "baseline buy and hold",
            timeframe,
            {"left": {"price": "close"}, "op": ">", "right": 0.0},
            None,
        ),
        "trendEma": _document(
            "baseline ema trend",
            timeframe,
            {"left": fast, "op": ">", "right": slow},
            {"left": fast, "op": "crossesBelow", "right": slow},
        ),
        "meanReversionRsi": _document(
            "baseline rsi mean reversion",
            timeframe,
            {"left": rsi, "op": "crossesBelow", "right": 30.0},
            {"left": rsi, "op": ">", "right": 55.0},
        ),
    }
    return {name: Strategy.model_validate(document) for name, document in documents.items()}


@dataclass(frozen=True, slots=True)
class BaselineSummary:
    """One baseline's headline numbers, in the engine's own definitions."""

    name: str
    strategy_hash: str | None
    total_return: float
    final_equity_usd: float
    max_drawdown_fraction: float
    profit_factor: float | None
    win_rate: float | None
    trade_count: int
    open_position_count: int
    fees_usd: float
    slippage_usd: float
    time_in_market: float
    low_confidence: bool

    def document(self) -> dict[str, object]:
        return {
            "name": self.name,
            "strategyHash": self.strategy_hash,
            "totalReturn": self.total_return,
            "finalEquityUsd": self.final_equity_usd,
            "maxDrawdownFraction": self.max_drawdown_fraction,
            "profitFactor": self.profit_factor,
            "winRate": self.win_rate,
            "tradeCount": self.trade_count,
            "openPositionCount": self.open_position_count,
            "feesUsd": self.fees_usd,
            "slippageUsd": self.slippage_usd,
            "timeInMarket": self.time_in_market,
            "lowConfidence": self.low_confidence,
        }


def evaluate_baselines(
    candles: Sequence[Candle],
    *,
    pool_id: str,
    timeframe: Timeframe,
    initial_equity_usd: float = 10_000.0,
    costs: CostModel | None = None,
    risk: RiskConfig | None = None,
) -> tuple[BaselineSummary, ...]:
    """Run every baseline plus the no-trade reference over one series."""
    if not candles:
        raise ValueError("Baselines need at least one bar; empty series are refused")
    config = BacktestConfig(
        initial_equity_usd=initial_equity_usd,
        costs=costs if costs is not None else CostModel(),
        risk=risk if risk is not None else RiskConfig(),
    )
    summaries: list[BaselineSummary] = []
    for name, strategy in baseline_strategies(timeframe).items():
        result = run_backtest(
            strategy,
            list(candles),
            pool_id=pool_id,
            config=config,
        )
        metrics = result.metrics
        summaries.append(
            BaselineSummary(
                name=name,
                strategy_hash=strategy.strategy_hash(),
                total_return=metrics.total_return,
                final_equity_usd=metrics.final_equity_usd,
                max_drawdown_fraction=metrics.max_drawdown_fraction,
                profit_factor=metrics.profit_factor,
                win_rate=metrics.win_rate,
                trade_count=metrics.trade_count,
                open_position_count=len(result.open_positions),
                fees_usd=metrics.fees_usd,
                slippage_usd=metrics.slippage_usd,
                time_in_market=metrics.time_in_market,
                low_confidence=metrics.low_confidence,
            )
        )
    summaries.append(
        BaselineSummary(
            name="noTrade",
            strategy_hash=None,
            total_return=0.0,
            final_equity_usd=initial_equity_usd,
            max_drawdown_fraction=0.0,
            profit_factor=None,
            win_rate=None,
            trade_count=0,
            open_position_count=0,
            fees_usd=0.0,
            slippage_usd=0.0,
            time_in_market=0.0,
            low_confidence=True,
        )
    )
    return tuple(summaries)
