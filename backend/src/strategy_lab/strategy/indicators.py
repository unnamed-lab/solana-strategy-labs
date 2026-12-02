"""Indicator maths.

Every function returns a list the same length as its input, with `None` during
warm-up. Nothing is zero-padded, because a padded zero is a number the market
never produced.

Smoothing methods are fixed and documented per indicator: EMA and MACD use the
standard 2/(n+1) multiplier seeded with a simple average, RSI and ATR use Wilder
smoothing, Bollinger bands use the population standard deviation.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass

Series = list[float | None]


def _require_period(period: int) -> None:
    if period < 1:
        raise ValueError(f"period must be at least 1, got {period}")


def _require_same_length(*series: Sequence[float]) -> None:
    lengths = {len(item) for item in series}
    if len(lengths) > 1:
        raise ValueError(f"series must share a length, got {sorted(lengths)}")


def sma(values: Sequence[float], period: int) -> Series:
    _require_period(period)
    out: Series = [None] * len(values)
    if len(values) < period:
        return out

    window = 0.0
    for index, value in enumerate(values):
        window += value
        if index >= period:
            window -= values[index - period]
        if index >= period - 1:
            out[index] = window / period
    return out


def ema(values: Sequence[float], period: int) -> Series:
    """Exponential moving average, seeded with the first simple average."""
    _require_period(period)
    out: Series = [None] * len(values)
    if len(values) < period:
        return out

    seed = sum(values[:period]) / period
    out[period - 1] = seed
    multiplier = 2.0 / (period + 1.0)
    previous = seed
    for index in range(period, len(values)):
        previous = values[index] * multiplier + previous * (1.0 - multiplier)
        out[index] = previous
    return out


def _rsi_from_averages(avg_gain: float, avg_loss: float) -> float:
    if avg_loss == 0.0:
        # No losses at all. A flat series is neutral, not overbought.
        return 100.0 if avg_gain > 0.0 else 50.0
    rs = avg_gain / avg_loss
    return 100.0 - 100.0 / (1.0 + rs)


def rsi(values: Sequence[float], period: int = 14) -> Series:
    """Relative Strength Index with Wilder smoothing."""
    _require_period(period)
    out: Series = [None] * len(values)
    if len(values) <= period:
        return out

    gains = 0.0
    losses = 0.0
    for index in range(1, period + 1):
        change = values[index] - values[index - 1]
        if change > 0.0:
            gains += change
        else:
            losses -= change

    avg_gain = gains / period
    avg_loss = losses / period
    out[period] = _rsi_from_averages(avg_gain, avg_loss)

    for index in range(period + 1, len(values)):
        change = values[index] - values[index - 1]
        gain = change if change > 0.0 else 0.0
        loss = -change if change < 0.0 else 0.0
        avg_gain = (avg_gain * (period - 1) + gain) / period
        avg_loss = (avg_loss * (period - 1) + loss) / period
        out[index] = _rsi_from_averages(avg_gain, avg_loss)
    return out


def true_range(
    highs: Sequence[float], lows: Sequence[float], closes: Sequence[float]
) -> list[float]:
    _require_same_length(highs, lows, closes)
    ranges: list[float] = []
    for index in range(len(highs)):
        if index == 0:
            ranges.append(highs[0] - lows[0])
            continue
        previous_close = closes[index - 1]
        ranges.append(
            max(
                highs[index] - lows[index],
                abs(highs[index] - previous_close),
                abs(lows[index] - previous_close),
            )
        )
    return ranges


def atr(
    highs: Sequence[float],
    lows: Sequence[float],
    closes: Sequence[float],
    period: int = 14,
) -> Series:
    """Average True Range with Wilder smoothing."""
    _require_period(period)
    ranges = true_range(highs, lows, closes)
    out: Series = [None] * len(ranges)
    if len(ranges) < period:
        return out

    previous = sum(ranges[:period]) / period
    out[period - 1] = previous
    for index in range(period, len(ranges)):
        previous = (previous * (period - 1) + ranges[index]) / period
        out[index] = previous
    return out


def _apply_optional(
    series: Sequence[float | None], transform: Callable[[Sequence[float]], Series]
) -> Series:
    """Run a plain indicator over the defined part of an optional series."""
    first = next((index for index, value in enumerate(series) if value is not None), None)
    if first is None:
        return [None] * len(series)

    defined = [value for value in series[first:] if value is not None]
    computed = transform(defined)
    out: Series = [None] * len(series)
    for offset, value in enumerate(computed):
        out[first + offset] = value
    return out


@dataclass(frozen=True, slots=True)
class Macd:
    line: Series
    signal: Series
    histogram: Series


def macd(values: Sequence[float], fast: int = 12, slow: int = 26, signal: int = 9) -> Macd:
    _require_period(fast)
    _require_period(slow)
    _require_period(signal)
    if fast >= slow:
        raise ValueError("fast period must be shorter than slow period")

    fast_series = ema(values, fast)
    slow_series = ema(values, slow)
    line: Series = [
        None if fast_value is None or slow_value is None else fast_value - slow_value
        for fast_value, slow_value in zip(fast_series, slow_series, strict=True)
    ]
    signal_series = _apply_optional(line, lambda series: ema(series, signal))
    histogram: Series = [
        None if value is None or signal_value is None else value - signal_value
        for value, signal_value in zip(line, signal_series, strict=True)
    ]
    return Macd(line=line, signal=signal_series, histogram=histogram)


@dataclass(frozen=True, slots=True)
class Bollinger:
    upper: Series
    middle: Series
    lower: Series
    width: Series


def bollinger(values: Sequence[float], period: int = 20, deviations: float = 2.0) -> Bollinger:
    """Bollinger bands using the population standard deviation."""
    _require_period(period)
    if deviations <= 0:
        raise ValueError("deviations must be positive")

    middle = sma(values, period)
    upper: Series = [None] * len(values)
    lower: Series = [None] * len(values)
    width: Series = [None] * len(values)

    window_sum = 0.0
    window_squares = 0.0
    for index, value in enumerate(values):
        window_sum += value
        window_squares += value * value
        if index >= period:
            leaving = values[index - period]
            window_sum -= leaving
            window_squares -= leaving * leaving
        if index < period - 1:
            continue

        mean = window_sum / period
        variance = max(0.0, window_squares / period - mean * mean)
        spread = math.sqrt(variance) * deviations
        upper_value = mean + spread
        lower_value = mean - spread
        upper[index] = upper_value
        lower[index] = lower_value
        if mean != 0.0:
            width[index] = (upper_value - lower_value) / mean
    return Bollinger(upper=upper, middle=middle, lower=lower, width=width)


@dataclass(frozen=True, slots=True)
class Stochastic:
    k: Series
    d: Series


def stochastic(
    highs: Sequence[float],
    lows: Sequence[float],
    closes: Sequence[float],
    period: int = 14,
    smoothing: int = 3,
) -> Stochastic:
    _require_period(period)
    _require_same_length(highs, lows, closes)

    raw: Series = [None] * len(closes)
    for index in range(period - 1, len(closes)):
        highest = max(highs[index - period + 1 : index + 1])
        lowest = min(lows[index - period + 1 : index + 1])
        if highest == lowest:
            raw[index] = 50.0
        else:
            raw[index] = (closes[index] - lowest) / (highest - lowest) * 100.0

    return Stochastic(k=raw, d=_apply_optional(raw, lambda series: sma(series, smoothing)))


@dataclass(frozen=True, slots=True)
class Donchian:
    upper: Series
    lower: Series


def donchian(highs: Sequence[float], lows: Sequence[float], period: int = 20) -> Donchian:
    _require_period(period)
    _require_same_length(highs, lows)

    upper: Series = [None] * len(highs)
    lower: Series = [None] * len(lows)
    for index in range(period - 1, len(highs)):
        upper[index] = max(highs[index - period + 1 : index + 1])
        lower[index] = min(lows[index - period + 1 : index + 1])
    return Donchian(upper=upper, lower=lower)


def volume_sma(volumes: Sequence[float], period: int = 20) -> Series:
    return sma(volumes, period)


def returns(values: Sequence[float], period: int = 1) -> Series:
    _require_period(period)
    out: Series = [None] * len(values)
    for index in range(period, len(values)):
        previous = values[index - period]
        out[index] = None if previous == 0.0 else values[index] / previous - 1.0
    return out
