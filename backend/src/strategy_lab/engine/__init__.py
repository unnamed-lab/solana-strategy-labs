"""The simulation engine: resampling, costs, metrics, and the bar loop."""

from strategy_lab.engine.costs import CostModel, OrderRejected, SlippageModel
from strategy_lab.engine.loop import (
    ENGINE_VERSION,
    BacktestConfig,
    BacktestResult,
    EntryDecision,
    run_backtest,
    run_compiled,
)
from strategy_lab.engine.metrics import Drawdown, Metrics, compute_metrics, max_drawdown
from strategy_lab.engine.types import EquityPoint, ExitReason, Position, Side, Trade
from strategy_lab.resample import ResampledSeries, resample

__all__ = [
    "ENGINE_VERSION",
    "BacktestConfig",
    "BacktestResult",
    "CostModel",
    "Drawdown",
    "EntryDecision",
    "EquityPoint",
    "ExitReason",
    "Metrics",
    "OrderRejected",
    "Position",
    "ResampledSeries",
    "Side",
    "SlippageModel",
    "Trade",
    "compute_metrics",
    "max_drawdown",
    "resample",
    "run_backtest",
    "run_compiled",
]
