"""Stable time-relative geometry, independent of chart pixels and token price scale."""

from __future__ import annotations

import math


def project_line(
    first_ts: int, first_price: float, second_ts: int, second_price: float, at_ts: int
) -> float:
    if second_ts <= first_ts:
        raise ValueError("line anchors must have strictly increasing timestamps")
    if not all(math.isfinite(price) and price > 0 for price in (first_price, second_price)):
        raise ValueError("line anchors need finite positive prices")
    value = first_price + (second_price - first_price) * (
        (at_ts - first_ts) / (second_ts - first_ts)
    )
    if not math.isfinite(value):
        raise ValueError("line projection is not finite")
    return value


def breakout_threshold(boundary: float, tolerance_pct: float) -> float:
    if not math.isfinite(boundary) or boundary <= 0:
        raise ValueError("breakout boundary must be finite and positive")
    if not math.isfinite(tolerance_pct) or not 0 < tolerance_pct <= 10:
        raise ValueError("breakout tolerance must be greater than zero and at most 10 percent")
    threshold = boundary * (1 + tolerance_pct / 100)
    if not math.isfinite(threshold):
        raise ValueError("breakout threshold is not finite")
    return threshold
