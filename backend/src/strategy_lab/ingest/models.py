"""Bar-level data types shared by the data layer and the engine.

Candles are kept as plain dataclasses rather than pandas frames: the engine is
a hot bar-by-bar loop and the data package must stay cheap to import.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntFlag

from strategy_lab.timeframes import Timeframe

__all__ = ["Candle", "CandleFlag", "Interval", "PoolMeta", "PoolQuality", "Timeframe"]


class CandleFlag(IntFlag):
    """Per-bar data-quality flags. Stored, never silently repaired."""

    NONE = 0
    GAP_BEFORE = 1  # one or more intervals are missing before this bar
    RANGE_SPIKE = 2  # high/low range is more than 50% of the close
    REVERSAL_SPIKE = 4  # a one-bar spike that fully reverses on the next bar
    ZERO_VOLUME = 8  # volume is exactly zero
    INCONSISTENT_OHLC = 16  # low/high contradict open/close; usable only if a rule opts in
    EMPTY_OR_NONPOSITIVE = 32  # bar was dropped outright: non-finite or non-positive price


@dataclass(frozen=True, slots=True)
class Candle:
    ts: int
    o: float
    h: float
    l: float  # noqa: E741 - OHLC names are the domain vocabulary
    c: float
    v: float
    flags: int = 0


@dataclass(frozen=True, slots=True)
class PoolMeta:
    """A pool the lab knows about.

    `reserve_usd` and `volume_h24_usd` are the best values ever observed, not
    the latest ones. A universe filter that used the latest reserve would drop
    the pools that died, which is the survivorship bias this project exists to
    remove.
    """

    pool_id: str
    network: str
    address: str
    api_pool_id: str | None = None
    dex: str | None = None
    base_token: str | None = None
    quote_token: str | None = None
    created_at: int | None = None
    name: str | None = None
    base_symbol: str | None = None
    quote_symbol: str | None = None
    reserve_usd: float | None = None
    volume_h24_usd: float | None = None


@dataclass(frozen=True, slots=True)
class PoolQuality:
    """Summary shown in the UI next to the numbers it qualifies."""

    pool_id: str
    timeframe: Timeframe
    rows: int
    first_ts: int | None
    last_ts: int | None
    expected_rows: int
    gaps: int
    missing_bars: int
    flagged_bars: int
    zero_volume_bars: int

    @property
    def completeness(self) -> float:
        if self.expected_rows <= 0:
            return 0.0
        return max(0.0, min(1.0, self.rows / self.expected_rows))


@dataclass(frozen=True, slots=True)
class Interval:
    """Half-open interval [start, end) in epoch seconds."""

    start: int
    end: int

    def __post_init__(self) -> None:
        if self.end < self.start:
            raise ValueError(f"Interval end {self.end} precedes start {self.start}")
