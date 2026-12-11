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


@dataclass(frozen=True, slots=True)
class Adx:
    adx: Series
    plus_di: Series
    minus_di: Series


def adx(
    highs: Sequence[float],
    lows: Sequence[float],
    closes: Sequence[float],
    period: int = 14,
) -> Adx:
    """Wilder's directional movement system.

    The first smoothed sums cover bars 1 to `period`, so the DI pair starts at
    index `period`. ADX is the Wilder average of DX, which needs `period` DX
    values, so it starts at index `2 * period - 1`. A bar with no true range
    reports zero directional pressure rather than dividing by zero.
    """
    _require_period(period)
    _require_same_length(highs, lows, closes)

    length = len(closes)
    adx_out: Series = [None] * length
    plus_out: Series = [None] * length
    minus_out: Series = [None] * length
    first_di = period
    if length <= first_di:
        return Adx(adx=adx_out, plus_di=plus_out, minus_di=minus_out)

    ranges = true_range(highs, lows, closes)
    true_sum = sum(ranges[1 : first_di + 1])
    plus_sum = 0.0
    minus_sum = 0.0
    for index in range(1, first_di + 1):
        up = highs[index] - highs[index - 1]
        down = lows[index - 1] - lows[index]
        if up > down and up > 0.0:
            plus_sum += up
        elif down > up and down > 0.0:
            minus_sum += down

    dx: dict[int, float] = {}

    def record(index: int, true_total: float, plus_total: float, minus_total: float) -> None:
        plus_di = 100.0 * plus_total / true_total if true_total > 0.0 else 0.0
        minus_di = 100.0 * minus_total / true_total if true_total > 0.0 else 0.0
        plus_out[index] = plus_di
        minus_out[index] = minus_di
        direction = plus_di + minus_di
        dx[index] = 0.0 if direction == 0.0 else 100.0 * abs(plus_di - minus_di) / direction

    record(first_di, true_sum, plus_sum, minus_sum)

    for index in range(first_di + 1, length):
        up = highs[index] - highs[index - 1]
        down = lows[index - 1] - lows[index]
        plus_move = up if up > down and up > 0.0 else 0.0
        minus_move = down if down > up and down > 0.0 else 0.0
        true_sum = true_sum - true_sum / period + ranges[index]
        plus_sum = plus_sum - plus_sum / period + plus_move
        minus_sum = minus_sum - minus_sum / period + minus_move
        record(index, true_sum, plus_sum, minus_sum)

    first_adx = 2 * period - 1
    if length <= first_adx:
        return Adx(adx=adx_out, plus_di=plus_out, minus_di=minus_out)

    seed = sum(dx[index] for index in range(first_di, first_adx + 1)) / period
    adx_out[first_adx] = seed
    previous = seed
    for index in range(first_adx + 1, length):
        previous = (previous * (period - 1) + dx[index]) / period
        adx_out[index] = previous
    return Adx(adx=adx_out, plus_di=plus_out, minus_di=minus_out)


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


def vwap(
    highs: Sequence[float],
    lows: Sequence[float],
    closes: Sequence[float],
    volumes: Sequence[float],
    period: int = 20,
) -> Series:
    """Rolling Volume-Weighted Average Price over typical price (H + L + C) / 3.

    Returns `None` during warm-up and on any window whose total volume is zero.
    """
    _require_period(period)
    _require_same_length(highs, lows, closes, volumes)
    out: Series = [None] * len(closes)
    if len(closes) < period:
        return out

    for index in range(period - 1, len(closes)):
        pv_sum = 0.0
        vol_sum = 0.0
        for offset in range(index - period + 1, index + 1):
            typical = (highs[offset] + lows[offset] + closes[offset]) / 3.0
            vol = volumes[offset]
            pv_sum += typical * vol
            vol_sum += vol
        if vol_sum > 0.0:
            out[index] = pv_sum / vol_sum
    return out


def wma(values: Sequence[float], period: int = 20) -> Series:
    """Linearly weighted moving average.

    The most recent bar in the window carries weight `period` and the oldest
    carries weight 1, so the denominator is `period * (period + 1) / 2`. There
    is no smoothing state and therefore no seed choice to disagree about.
    """
    _require_period(period)
    out: Series = [None] * len(values)
    if len(values) < period:
        return out

    denominator = period * (period + 1) / 2.0
    for index in range(period - 1, len(values)):
        weighted = 0.0
        for offset in range(period):
            weighted += values[index - period + 1 + offset] * (offset + 1)
        out[index] = weighted / denominator
    return out


def roc(values: Sequence[float], period: int = 1) -> Series:
    """Rate of change over `period` bars, in percent.

    `(value[i] / value[i - period] - 1) * 100`, the same comparison as `returns`
    expressed as a percentage for rules that read thresholds such as 5 percent.
    A zero base price has no defined change, so that bar is `None`.
    """
    _require_period(period)
    out: Series = [None] * len(values)
    for index in range(period, len(values)):
        previous = values[index - period]
        if previous != 0.0:
            out[index] = (values[index] / previous - 1.0) * 100.0
    return out


def obv(closes: Sequence[float], volumes: Sequence[float]) -> Series:
    """On-balance volume, cumulative from the first close change.

    The line starts at bar 1. Publishing an anchor value at bar 0 would be a
    level carrying no sign, and this engine does not publish numbers the market
    did not produce. A flat close adds nothing and zero volume adds nothing, so
    a dead pool's line stays flat rather than jumping on a zero-volume bar.
    """
    _require_same_length(closes, volumes)
    out: Series = [None] * len(closes)
    if len(closes) < 2:
        return out

    cumulative = 0.0
    for index in range(1, len(closes)):
        if closes[index] > closes[index - 1]:
            cumulative += volumes[index]
        elif closes[index] < closes[index - 1]:
            cumulative -= volumes[index]
        out[index] = cumulative
    return out


def _mfi_from_flows(positive: float, negative: float) -> float:
    if negative == 0.0:
        # No negative flow at all. A flat window is neutral; a one-sided up
        # window reads fully overbought. This matches the RSI convention.
        return 100.0 if positive > 0.0 else 50.0
    return 100.0 - 100.0 / (1.0 + positive / negative)


def mfi(
    highs: Sequence[float],
    lows: Sequence[float],
    closes: Sequence[float],
    volumes: Sequence[float],
    period: int = 14,
) -> Series:
    """Money Flow Index over the typical price (H + L + C) / 3.

    Each bar's raw money flow is typical price times volume, assigned to the
    positive side when the typical price rose, the negative side when it fell,
    and to neither when it was unchanged. The window is a simple rolling sum of
    the last `period` flows, so the first value lands at index `period`.

    Zero denominators: a window with no negative flow reads 100 when positive
    flow exists and 50 when both sides are zero (a flat or zero-volume pool).
    """
    _require_period(period)
    _require_same_length(highs, lows, closes, volumes)
    out: Series = [None] * len(closes)
    if len(closes) <= period:
        return out

    typical = [(highs[i] + lows[i] + closes[i]) / 3.0 for i in range(len(closes))]
    raw = [typical[i] * volumes[i] for i in range(len(closes))]
    for index in range(period, len(closes)):
        positive = 0.0
        negative = 0.0
        for offset in range(index - period + 1, index + 1):
            if typical[offset] > typical[offset - 1]:
                positive += raw[offset]
            elif typical[offset] < typical[offset - 1]:
                negative += raw[offset]
        out[index] = _mfi_from_flows(positive, negative)
    return out


def cmf(
    highs: Sequence[float],
    lows: Sequence[float],
    closes: Sequence[float],
    volumes: Sequence[float],
    period: int = 20,
) -> Series:
    """Chaikin Money Flow: window money-flow volume over window volume.

    A bar's money-flow volume is `(2c - h - l) / (h - l) * v`, which lies in
    `[-v, v]` and measures where the close sits inside the bar's range. A bar
    with no range contributes zero flow but still counts its volume, so a quiet
    pool reads zero pressure instead of dividing by zero. A window whose total
    volume is zero has no defined pressure and is `None`.
    """
    _require_period(period)
    _require_same_length(highs, lows, closes, volumes)
    out: Series = [None] * len(closes)
    if len(closes) < period:
        return out

    for index in range(period - 1, len(closes)):
        flow = 0.0
        total = 0.0
        for offset in range(index - period + 1, index + 1):
            high = highs[offset]
            low = lows[offset]
            volume = volumes[offset]
            total += volume
            if high > low:
                flow += (2.0 * closes[offset] - high - low) / (high - low) * volume
        if total > 0.0:
            out[index] = flow / total
    return out


def realised_vol(values: Sequence[float], period: int = 20) -> Series:
    """Population standard deviation of simple returns over `period` bars.

    The figure is per bar and deliberately not annualised: the function is not
    told the timeframe, so annualising here would invent a number. Multiply by
    the square root of bars per year outside the engine when a report needs an
    annual figure.

    A window containing a zero base price has no defined return, so the whole
    window is `None` rather than a window quietly shortened by one bar. A flat
    series has a defined deviation of zero.
    """
    _require_period(period)
    out: Series = [None] * len(values)
    if len(values) <= period:
        return out

    for index in range(period, len(values)):
        window: list[float] = []
        for offset in range(index - period + 1, index + 1):
            base = values[offset - 1]
            if base == 0.0:
                window = []
                break
            window.append(values[offset] / base - 1.0)
        if not window:
            continue
        mean = sum(window) / period
        variance = sum((value - mean) ** 2 for value in window) / period
        out[index] = math.sqrt(variance)
    return out
