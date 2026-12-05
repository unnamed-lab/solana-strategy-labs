"""The risk engine: configuration, sizing decisions and account state.

Only this package may turn a strategy's sizing intent into a quantity, and only
the engine loop may call it. `scripts/check_boundaries.py` enforces the first half.
"""

from strategy_lab.risk.config import (
    DEFAULT_LADDER,
    AmbiguousBarPolicy,
    DrawdownBand,
    MarketMode,
    RiskConfig,
    RiskState,
)
from strategy_lab.risk.portfolio import (
    PORTFOLIO_WIDE,
    EntryRequest,
    Permission,
    PortfolioConstraint,
    PortfolioState,
    permit_entry,
)
from strategy_lab.risk.sizing import (
    SizingDecision,
    SizingRejection,
    affordable_quantity,
    size_entry,
)

__all__ = [
    "DEFAULT_LADDER",
    "PORTFOLIO_WIDE",
    "AmbiguousBarPolicy",
    "DrawdownBand",
    "EntryRequest",
    "MarketMode",
    "Permission",
    "PortfolioConstraint",
    "PortfolioState",
    "RiskConfig",
    "RiskState",
    "SizingDecision",
    "SizingRejection",
    "affordable_quantity",
    "permit_entry",
    "size_entry",
]
