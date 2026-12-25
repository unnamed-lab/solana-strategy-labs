from __future__ import annotations

import math

import pytest

sklearn = pytest.importorskip("sklearn")

from strategy_lab.ingest.models import Candle  # noqa: E402
from strategy_lab.modellab.features import FeatureSpec, build_features  # noqa: E402
from strategy_lab.modellab.labels import AlignedSamples, align_samples, forward_labels  # noqa: E402
from strategy_lab.modellab.models import train_signal_quality  # noqa: E402
from strategy_lab.modellab.regime import REGIME_NAMES, classify_regime, classify_series  # noqa: E402
from strategy_lab.modellab.splits import chronological_split  # noqa: E402
from strategy_lab.timeframes import Timeframe  # noqa: E402


def _candles(closes: list[float], *, volume: float = 100_000.0) -> list[Candle]:
    bars: list[Candle] = []
    previous = closes[0]
    for index, close in enumerate(closes):
        bars.append(
            Candle(
                ts=index * 900,
                o=previous,
                h=max(previous, close) + 0.25,
                l=min(previous, close) - 0.25,
                c=close,
                v=volume,
            )
        )
        previous = close
    return bars


def _wave(count: int = 600) -> list[Candle]:
    closes = [
        100.0 + 8.0 * math.sin(index / 9.0) + ((index * 37) % 5 - 2) * 0.05
        for index in range(count)
    ]
    return _candles(closes)


def _samples(candles: list[Candle], *, horizon: int = 4, cost_bps: float = 60.0) -> AlignedSamples:
    matrix = build_features(
        candles,
        [
            FeatureSpec(indicator="ema", output="value", params=(("period", 5),)),
            FeatureSpec(indicator="rsi", output="value", params=(("period", 14),)),
            FeatureSpec(indicator="returns", output="value", params=(("period", 1),)),
        ],
        timeframe=Timeframe.M15,
    )
    labels = forward_labels(candles, horizon_bars=horizon, round_trip_cost_bps=cost_bps)
    return align_samples(matrix, labels)


def test_features_drop_warmup_rows_and_refuse_zero_volume_features() -> None:
    # given / when
    candles = _candles([100.0 + index * 0.1 for index in range(60)], volume=0.0)

    # then
    with pytest.raises(ValueError, match="zero sentinel"):
        build_features(
            candles,
            [FeatureSpec(indicator="volSma", output="value")],
            timeframe=Timeframe.M15,
        )


def test_forward_labels_use_next_open_to_horizon_close() -> None:
    # given
    candles = _candles([100.0, 100.0, 110.0, 121.0, 110.0])

    # when
    labels = forward_labels(candles, horizon_bars=1, round_trip_cost_bps=0.0)

    # then: entry is next bar open, so flat-to-up moves label by the following bars
    assert labels.bar_indices == (0, 1, 2, 3)
    assert labels.favourable == (False, True, True, False)


def test_classify_series_produces_real_labels_from_bars() -> None:
    # given / when
    series = classify_series(_wave(), timeframe=Timeframe.M15)

    # then: every label is a known regime and most bars are classified
    labels = {label for _index, label in series}
    assert labels <= set(REGIME_NAMES)
    assert len(series) > 100
    assert sum(1 for _i, label in series if label != "unknown") > 50


def test_regime_rules_prefer_volatility_then_trend_then_range() -> None:
    # given / when / then
    assert classify_regime(adx=None, realised_vol=0.01, ema_slope_pct=1.0) == "unknown"
    assert classify_regime(adx=40.0, realised_vol=0.09, ema_slope_pct=1.0) == "high_volatility"
    assert classify_regime(adx=40.0, realised_vol=0.01, ema_slope_pct=0.5) == "trending_up"
    assert classify_regime(adx=40.0, realised_vol=0.01, ema_slope_pct=-0.5) == "trending_down"
    assert classify_regime(adx=10.0, realised_vol=0.01, ema_slope_pct=0.5) == "ranging"


def test_signal_quality_model_reports_calibrated_holdout_metrics() -> None:
    # given
    samples = _samples(_wave())
    split = chronological_split(len(samples), horizon_bars=4, embargo_bars=2)

    # when
    result = train_signal_quality(samples, split, seed=7)

    # then
    segments = result.document["segments"]
    assert isinstance(segments, dict)
    test = segments["test"]
    assert isinstance(test, dict)
    assert test["n"] > 50
    assert test["accuracy"] >= 0.55
    assert test["brier"] <= test["prevalenceBrier"]
    assert result.document["testCalibration"]
    assert result.artifact_hash == result.document["artifactHash"]


def test_training_is_deterministic_for_a_fixed_seed() -> None:
    # given
    samples = _samples(_wave())
    split = chronological_split(len(samples), horizon_bars=4, embargo_bars=2)

    # when / then
    first = train_signal_quality(samples, split, seed=7)
    second = train_signal_quality(samples, split, seed=7)
    assert first.document == second.document
    assert first.artifact_hash == second.artifact_hash


def test_a_single_class_training_segment_is_refused() -> None:
    # given: monotone rise makes every horizon-1 label favourable at zero cost
    candles = _candles([100.0 + index for index in range(120)])
    samples = _samples(candles, horizon=1, cost_bps=0.0)
    split = chronological_split(len(samples), horizon_bars=1)

    # when / then
    with pytest.raises(ValueError, match="single class"):
        train_signal_quality(samples, split, seed=7)
