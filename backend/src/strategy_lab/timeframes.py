"""Timeframes, shared by the data layer and the strategy layer.

The enum lives here rather than inside the data package so the rule model can
validate timeframe relationships without importing an ingest module.
"""

from __future__ import annotations

from enum import StrEnum


class Timeframe(StrEnum):
    """Timeframes we support, mapped onto the CoinGecko (timeframe, aggregate) pair."""

    M1 = "1m"
    M5 = "5m"
    M15 = "15m"
    H1 = "1h"
    H4 = "4h"
    H12 = "12h"
    D1 = "1d"

    @property
    def seconds(self) -> int:
        return {
            Timeframe.M1: 60,
            Timeframe.M5: 300,
            Timeframe.M15: 900,
            Timeframe.H1: 3_600,
            Timeframe.H4: 14_400,
            Timeframe.H12: 43_200,
            Timeframe.D1: 86_400,
        }[self]

    @property
    def api_path(self) -> str:
        """Path segment for the OHLCV endpoint, e.g. 'minute' or 'hour'."""
        return {
            Timeframe.M1: "minute",
            Timeframe.M5: "minute",
            Timeframe.M15: "minute",
            Timeframe.H1: "hour",
            Timeframe.H4: "hour",
            Timeframe.H12: "hour",
            Timeframe.D1: "day",
        }[self]

    @property
    def api_aggregate(self) -> int:
        return {
            Timeframe.M1: 1,
            Timeframe.M5: 5,
            Timeframe.M15: 15,
            Timeframe.H1: 1,
            Timeframe.H4: 4,
            Timeframe.H12: 12,
            Timeframe.D1: 1,
        }[self]

    def resamples_from(self, base: Timeframe) -> bool:
        """True when this frame can be derived from `base` on aligned boundaries."""
        return self.seconds >= base.seconds and self.seconds % base.seconds == 0

    @classmethod
    def parse(cls, value: str) -> Timeframe:
        try:
            return cls(value)
        except ValueError as exc:
            allowed = ", ".join(tf.value for tf in cls)
            raise ValueError(f"Unsupported timeframe {value!r}. Choose one of: {allowed}") from exc
