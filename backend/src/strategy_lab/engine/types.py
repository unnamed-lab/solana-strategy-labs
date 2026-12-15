"""Plain result types for the engine.

Nothing here performs I/O or reads a clock. The engine folds bars into these
values, the store persists them, and the API serialises them.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


@dataclass(frozen=True, slots=True)
class TerminalEvidence:
    """Optional source record supplied by a trusted caller, never inferred from OHLCV."""

    pool_id: str
    reason: str
    source: str

    def __post_init__(self) -> None:
        if self.reason not in {"confirmedTermination", "coverageEnd", "sourceFailure"}:
            raise ValueError("unknown source ending")
        if not self.source.strip() or not self.pool_id.strip():
            raise ValueError("a source ending requires a pool and evidence")


@dataclass(frozen=True, slots=True)
class TerminalState:
    pool_id: str
    reason: str
    source: str | None
    missing_intervals: int
    zero_volume_bars: int
    unfilled_exits: int


class ExitReason(StrEnum):
    STOP_LOSS = "stopLoss"
    TAKE_PROFIT = "takeProfit"
    TRAILING_STOP = "trailingStop"
    SIGNAL = "signal"
    MAX_HOLD = "maxHold"
    POOL_ENDED = "poolEnded"
    RISK_HALT = "riskHalt"
    LIQUIDATION = "liquidation"


class Side(StrEnum):
    BUY = "buy"
    SELL = "sell"


class PositionSide(StrEnum):
    """Which way a position is exposed, not which order opened it."""

    LONG = "long"
    SHORT = "short"

    @property
    def sign(self) -> int:
        return 1 if self is PositionSide.LONG else -1


@dataclass(frozen=True, slots=True)
class Trade:
    """One completed round trip, with the costs that produced its PnL."""

    pool_id: str
    entry_ts: int
    exit_ts: int
    entry_price: float
    exit_price: float
    quantity: float
    entry_notional_usd: float
    exit_notional_usd: float
    fees_usd: float
    slippage_usd: float
    pnl_usd: float
    exit_reason: ExitReason
    bars_held: int
    entry_index: int
    exit_index: int
    stop_price: float | None = None
    planned_risk_usd: float | None = None
    planned_notional_usd: float | None = None
    filled_fraction: float = 1.0
    participation_exceeded_usd: float = 0.0
    gap_loss_usd: float = 0.0
    side: PositionSide = PositionSide.LONG
    financing_usd: float = 0.0


@dataclass(frozen=True, slots=True)
class EquityPoint:
    ts: int
    cash_usd: float
    position_usd: float
    equity_usd: float


@dataclass(frozen=True, slots=True)
class OpenPosition:
    """A position still open when the fold ended, marked at the last close.

    `unrealised_pnl_usd` is the mark against the entry, before the exit's fee and
    slippage, so it is not what the position would realise.
    """

    pool_id: str
    entry_ts: int
    entry_price: float
    quantity: float
    side: PositionSide
    notional_usd: float
    mark_price: float
    unrealised_pnl_usd: float
    mark_ts: int
    entry_fees_usd: float
    entry_slippage_usd: float
    planned_notional_usd: float | None
    stop_price: float | None = None
    target_price: float | None = None
    borrowed_usd: float = 0.0
    financing_usd: float = 0.0


@dataclass(frozen=True, slots=True)
class Position:
    """An open position, marked to market on every bar."""

    pool_id: str
    entry_ts: int
    entry_index: int
    entry_price: float
    quantity: float
    entry_notional_usd: float
    entry_fees_usd: float
    entry_slippage_usd: float
    stop_price: float | None
    target_price: float | None
    peak_high: float
    risk_per_unit: float | None
    planned_risk_usd: float | None = None
    planned_notional_usd: float | None = None
    side: PositionSide = PositionSide.LONG
    peak_low: float = 0.0
    borrowed_usd: float = 0.0
    borrowed_quantity: float = 0.0
    financing_usd: float = 0.0
