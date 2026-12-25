"""Explainable rule-based market regimes (ML-03b, Stage B).

Regime labels come from registered indicators with explicit thresholds:
ADX for trend strength, realised volatility for stress, EMA slope for
direction. These are engineering starting points recorded in the config
document, not calibrated truths; a learned classifier may replace them
only after out-of-sample value is measured against this rule baseline.
Rows without valid inputs are labelled `unknown`, never guessed.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from strategy_lab.ingest.models import Candle
from strategy_lab.modellab.features import FeatureMatrix, FeatureSpec, build_features
from strategy_lab.timeframes import Timeframe

__all__ = [
    "REGIME_FEATURE_SPECS",
    "RegimeConfig",
    "classify_regime",
    "classify_series",
]

REGIME_FEATURE_SPECS: tuple[FeatureSpec, ...] = (
    FeatureSpec(indicator="adx", output="adx", params=(("period", 14),)),
    FeatureSpec(indicator="realised_vol", output="value", params=(("period", 20),)),
    FeatureSpec(indicator="ema_slope", output="pct", params=(("period", 20),)),
)

REGIME_NAMES = ("trending_up", "trending_down", "ranging", "high_volatility", "unknown")


@dataclass(frozen=True, slots=True)
class RegimeConfig:
    """Thresholds are config, versioned into every experiment record."""

    adx_trend_min: float = 25.0
    realised_vol_high: float = 0.04

    def document(self) -> dict[str, object]:
        return {
            "adxTrendMin": self.adx_trend_min,
            "realisedVolHigh": self.realised_vol_high,
            "features": [spec.document() for spec in REGIME_FEATURE_SPECS],
        }


def classify_regime(
    *,
    adx: float | None,
    realised_vol: float | None,
    ema_slope_pct: float | None,
    config: RegimeConfig | None = None,
) -> str:
    """One bar's regime from causal indicator values at its close."""
    cfg = config if config is not None else RegimeConfig()
    if adx is None or realised_vol is None or ema_slope_pct is None:
        return "unknown"
    if realised_vol >= cfg.realised_vol_high:
        return "high_volatility"
    if adx >= cfg.adx_trend_min:
        return "trending_up" if ema_slope_pct >= 0 else "trending_down"
    return "ranging"


def classify_series(
    candles: Sequence[Candle],
    *,
    timeframe: Timeframe,
    config: RegimeConfig | None = None,
) -> tuple[tuple[int, str], ...]:
    """Regime per valid bar, as (bar_index, label) pairs in order."""
    matrix: FeatureMatrix = build_features(candles, REGIME_FEATURE_SPECS, timeframe=timeframe)
    columns = list(zip(*matrix.rows, strict=True)) if matrix.rows else []
    by_indicator = {
        spec.indicator: column for spec, column in zip(matrix.specs, columns, strict=True)
    }
    adx_values = by_indicator["adx"]
    vol_values = by_indicator["realised_vol"]
    slope_values = by_indicator["ema_slope"]
    return tuple(
        (
            bar_index,
            classify_regime(
                adx=adx,
                realised_vol=vol,
                ema_slope_pct=slope,
                config=config,
            ),
        )
        for bar_index, adx, vol, slope in zip(
            matrix.bar_indices, adx_values, vol_values, slope_values, strict=True
        )
    )
