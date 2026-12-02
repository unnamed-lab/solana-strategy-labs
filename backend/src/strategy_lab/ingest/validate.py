"""Validation: flag what is wrong, never quietly repair it.

A gap means no trades happened. Forward-filling it would invent volume and
price action that never existed, so gaps stay gaps and are counted.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from strategy_lab.ingest.models import Candle, CandleFlag, PoolQuality, Timeframe

RANGE_SPIKE_RATIO = 0.5  # high/low range above 50% of the close
REVERSAL_SPIKE_RATIO = 0.5  # close beyond the previous high by 50%, then fully reversing
TINY_VOLUME_BARS = 1.0


@dataclass(frozen=True, slots=True)
class ValidationResult:
    candles: list[Candle]
    quality: PoolQuality
    dropped: int


def _is_usable(row: Sequence[float]) -> bool:
    if len(row) < 6:
        return False
    ts, o, h, low, c, v = row[0], row[1], row[2], row[3], row[4], row[5]
    if not float(ts).is_integer():
        return False
    values = (o, h, low, c, v)
    if any(not math.isfinite(float(x)) for x in values):
        return False
    return o > 0 and h > 0 and low > 0 and c > 0 and v >= 0


def validate_candles(
    rows: Iterable[Sequence[float]],
    timeframe: Timeframe,
    *,
    pool_id: str = "unknown",
) -> ValidationResult:
    """Normalise, sort, deduplicate and flag a batch of raw OHLCV rows."""
    dropped = 0
    candidates: dict[int, tuple[int, float, float, float, float, float]] = {}

    for row in rows:
        if not _is_usable(row):
            dropped += 1
            continue
        ts = int(row[0])
        # The first row wins on a duplicate timestamp: the API returns newest
        # first, so the first page already holds the latest revision of the bar.
        candidates.setdefault(
            ts,
            (
                ts,
                float(row[1]),
                float(row[2]),
                float(row[3]),
                float(row[4]),
                float(row[5]),
            ),
        )

    ordered = [candidates[ts] for ts in sorted(candidates)]
    step = timeframe.seconds
    flags = [0] * len(ordered)
    gaps = 0
    missing = 0

    for index, bar in enumerate(ordered):
        if index == 0:
            continue
        delta = bar[0] - ordered[index - 1][0]
        if delta > step:
            gaps += 1
            missing += delta // step - 1
            flags[index] |= int(CandleFlag.GAP_BEFORE)

    for index, bar in enumerate(ordered):
        _, o, h, low, c, v = bar
        if low > min(o, c) or h < max(o, c):
            flags[index] |= int(CandleFlag.INCONSISTENT_OHLC)
        if v == 0:
            flags[index] |= int(CandleFlag.ZERO_VOLUME)
        if c > 0 and (h - low) / c > RANGE_SPIKE_RATIO and v <= TINY_VOLUME_BARS:
            flags[index] |= int(CandleFlag.RANGE_SPIKE)

    for index in range(1, len(ordered) - 1):
        prev_high = ordered[index - 1][2]
        _, _, _, _, close, _ = ordered[index]
        next_close = ordered[index + 1][4]
        spiked = prev_high > 0 and close > prev_high * (1 + REVERSAL_SPIKE_RATIO)
        if spiked and next_close <= prev_high:
            flags[index] |= int(CandleFlag.REVERSAL_SPIKE)

    candles = [
        Candle(ts=bar[0], o=bar[1], h=bar[2], l=bar[3], c=bar[4], v=bar[5], flags=flag)
        for bar, flag in zip(ordered, flags, strict=True)
    ]

    first_ts = candles[0].ts if candles else None
    last_ts = candles[-1].ts if candles else None
    expected = 0
    if first_ts is not None and last_ts is not None:
        expected = (last_ts - first_ts) // step + 1

    quality = PoolQuality(
        pool_id=pool_id,
        timeframe=timeframe,
        rows=len(candles),
        first_ts=first_ts,
        last_ts=last_ts,
        expected_rows=expected,
        gaps=gaps,
        missing_bars=missing,
        flagged_bars=sum(1 for flag in flags if flag),
        zero_volume_bars=sum(1 for flag in flags if flag & int(CandleFlag.ZERO_VOLUME)),
    )
    return ValidationResult(candles=candles, quality=quality, dropped=dropped)
