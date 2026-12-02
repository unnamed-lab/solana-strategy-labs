"""The simulation engine: resampling, costs, metrics, and the bar loop."""

from strategy_lab.engine.costs import CostModel, OrderRejected, SlippageModel
from strategy_lab.engine.metrics import Drawdown, Metrics, compute_metrics, max_drawdown
from strategy_lab.engine.resample import ResampledSeries, resample
from strategy_lab.engine.types import EquityPoint, ExitReason, Position, Side, Trade

__all__ = [
    "CostModel",
    "Drawdown",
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
]
