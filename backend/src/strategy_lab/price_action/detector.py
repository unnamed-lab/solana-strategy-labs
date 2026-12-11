"""Confirmed descending/flat swing-high resistance, followed by a close breakout.

No final-chart fitting: the two latest strict high pivots fix each boundary.
Gaps end a structure and reset pivot confirmation; no price is forward-filled.
The same append-only walk is used for batch research and prefix recomputation.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Sequence
from itertools import chain
from typing import Literal

from strategy_lab.ingest.models import Candle
from strategy_lab.price_action.geometry import breakout_threshold
from strategy_lab.price_action.models import (
    DETECTOR_VERSION,
    Boundary,
    DetectionResult,
    DetectorConfig,
    PatternEvent,
    PatternState,
    Pivot,
)


def _validate(candles: Sequence[Candle], timeframe_seconds: int) -> None:
    if isinstance(timeframe_seconds, bool) or not isinstance(timeframe_seconds, int):
        raise ValueError("timeframe seconds must be an integer")
    if timeframe_seconds <= 0:
        raise ValueError("timeframe seconds must be positive")
    previous = -1
    for candle in candles:
        if (
            isinstance(candle.ts, bool)
            or not isinstance(candle.ts, int)
            or candle.ts < 0
            or candle.ts <= previous
            or candle.ts % timeframe_seconds
        ):
            raise ValueError("candles must have unique ascending aligned epoch-second timestamps")
        if not all(
            math.isfinite(value) and value > 0
            for value in (
                candle.o,
                candle.h,
                candle.l,
                candle.c,
            )
        ):
            raise ValueError("candles need finite positive OHLC prices")
        if candle.l > min(candle.o, candle.c) or candle.h < max(candle.o, candle.c):
            raise ValueError("candle high/low must contain open and close")
        if not math.isfinite(candle.v) or candle.v < 0:
            raise ValueError("candle volume must be finite and non-negative")
        previous = candle.ts


def detect_trendline_breakouts(
    candles: Sequence[Candle], timeframe_seconds: int, config: DetectorConfig | None = None
) -> DetectionResult:
    _validate(candles, timeframe_seconds)
    settings = config or DetectorConfig()
    fingerprint = settings.fingerprint(timeframe_seconds)
    pivots: list[Pivot] = []
    highs: list[Pivot] = []
    events: list[PatternEvent] = []
    resistance: list[float | None] = []
    breakout: list[float | None] = []
    active: Boundary | None = None
    pattern_id = ""
    segment_start = 0
    span = settings.pivot_span

    def emit(index: int, state: PatternState, reason: str, *, initial: bool = False) -> None:
        if active is None:
            raise RuntimeError("a pattern event requires an active boundary")
        candle = candles[index]
        price = active.at(candle.ts)
        events.append(
            PatternEvent(
                id=f"{pattern_id}:{state}",
                pattern_id=pattern_id,
                candle_index=index,
                candle_ts=candle.ts,
                known_at_ts=candle.ts + timeframe_seconds,
                previous_state=None if initial else "confirmed",
                state=state,
                reason=reason,
                boundary=active,
                boundary_price=price,
                threshold_price=breakout_threshold(price, settings.breakout_pct)
                if price > 0
                else None,
                detected_at_ts=active.second.known_at_ts,
                confirmed_at_ts=active.second.known_at_ts,
                detector_version=DETECTOR_VERSION,
                config_fingerprint=fingerprint,
            )
        )

    for index, candle in enumerate(candles):
        if index and candle.ts != candles[index - 1].ts + timeframe_seconds:
            if active is not None:
                emit(index, "expired", "dataGap")
                active = None
            highs.clear()
            segment_start = index

        resistance.append(None)
        breakout.append(None if index - segment_start < 2 * span else 0.0)

        # Evaluate the boundary known before this close, not a new pivot that
        # happens to become available at the same close.
        if active is not None:
            projected = active.at(candle.ts)
            if projected <= 0:
                emit(index, "invalidated", "nonPositiveProjection")
                active = None
            elif index - active.first.index >= settings.max_age_bars:
                emit(index, "expired", "maximumAge")
                active = None
            else:
                threshold = breakout_threshold(projected, settings.breakout_pct)
                resistance[-1] = projected
                previous_threshold = breakout_threshold(
                    active.at(candles[index - 1].ts),
                    settings.breakout_pct,
                )
                if candles[index - 1].c <= previous_threshold and candle.c > threshold:
                    emit(index, "breakout", "closeCrossedResistance")
                    breakout[-1] = 1.0
                    active = None

        if index - segment_start < 2 * span:
            continue
        pivot_index = index - span
        pivot_bar = candles[pivot_index]
        neighbours = tuple(
            chain(
                candles[pivot_index - span : pivot_index],
                candles[pivot_index + 1 : index + 1],
            )
        )
        candidates: tuple[tuple[Literal["high", "low"], float], ...] = (
            ("high", pivot_bar.h),
            ("low", pivot_bar.l),
        )
        for kind, price in candidates:
            strict_pivot = all(
                price > neighbour.h if kind == "high" else price < neighbour.l
                for neighbour in neighbours
            )
            if not strict_pivot:
                continue
            pivot = Pivot(
                kind=kind,
                index=pivot_index,
                timestamp=pivot_bar.ts,
                price=price,
                confirmed_index=index,
                known_at_ts=candle.ts + timeframe_seconds,
            )
            pivots.append(pivot)
            if kind == "high":
                highs.append(pivot)
                highs[:] = highs[-2:]

        # Only a newly confirmed high may replace a line. A consumed/expired
        # anchor pair cannot create the same pattern again on subsequent bars.
        if len(highs) < 2 or highs[-1].confirmed_index != index:
            continue
        first, second = highs
        if active is not None:
            emit(index, "expired", "supersededByConfirmedPivot")
            active = None
        if second.price > first.price or index - first.index >= settings.max_age_bars:
            continue
        boundary = Boundary(first, second)
        projected = boundary.at(candle.ts)
        if projected <= 0 or candle.c > breakout_threshold(projected, settings.breakout_pct):
            continue
        active = boundary
        identity = (
            f"{fingerprint}:{first.timestamp}:{first.price}:{second.timestamp}:{second.price}"
        )
        pattern_id = hashlib.sha256(identity.encode()).hexdigest()
        emit(index, "confirmed", "twoConfirmedSwingHighs", initial=True)
        resistance[-1] = projected

    return DetectionResult(
        pivots=tuple(pivots),
        events=tuple(events),
        resistance=tuple(resistance),
        breakout=tuple(breakout),
        config_fingerprint=fingerprint,
    )
