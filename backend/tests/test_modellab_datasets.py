from __future__ import annotations

from dataclasses import replace

import pytest

from strategy_lab.ingest.models import Candle
from strategy_lab.modellab.datasets import (
    DatasetSnapshot,
    build_snapshot,
    estimate_ingestion_calls,
)
from strategy_lab.timeframes import Timeframe

WINDOW_START = 1_700_000_100 // 3600 * 3600  # aligned hourly boundary
WINDOW_END = WINDOW_START + 5 * 3600


def _bars(count: int = 4, *, volume: float = 100.0) -> list[Candle]:
    return [
        Candle(
            ts=WINDOW_START + index * 3600,
            o=100.0 + index,
            h=102.0 + index,
            l=99.0 + index,
            c=101.0 + index,
            v=volume,
        )
        for index in range(count)
    ]


def _snapshot(
    candles: list[Candle],
    *,
    volume_unit: str = "usd",
    window_start: int = WINDOW_START,
) -> DatasetSnapshot:
    return build_snapshot(
        candles,
        instrument_id="coin:bitcoin",
        kind="asset",
        provider="coingecko",
        timeframe=Timeframe.H1,
        window_start=window_start,
        window_end=WINDOW_END,
        volume_unit=volume_unit,
    )


def test_a_snapshot_counts_gaps_and_binds_every_bar() -> None:
    # given / when: 4 bars inside a 5-bar window
    snapshot = _snapshot(_bars(4))

    # then
    assert snapshot.bar_count == 4
    assert snapshot.expected_bars == 5
    assert snapshot.gap_count == 1
    assert snapshot.dataset_hash


def test_the_snapshot_is_deterministic_and_price_sensitive() -> None:
    # given / when
    first = _snapshot(_bars(4))
    second = _snapshot(_bars(4))
    tampered_bars = _bars(4)
    tampered_bars[1] = replace(tampered_bars[1], c=100.5)
    tampered = _snapshot(tampered_bars)

    # then
    assert first.document() == second.document()
    assert first.candle_hash != tampered.candle_hash
    assert first.dataset_hash != tampered.dataset_hash


def test_out_of_order_and_duplicate_bars_are_refused() -> None:
    # given / when / then
    bars = _bars(3)
    bars[1], bars[2] = bars[2], bars[1]
    with pytest.raises(ValueError, match="out-of-order"):
        _snapshot(bars)
    duplicated = _bars(2)
    duplicated.append(duplicated[-1])
    with pytest.raises(ValueError, match="out-of-order"):
        _snapshot(duplicated)


def test_inconsistent_ohlc_is_refused_not_repaired() -> None:
    # given
    bars = _bars(2)
    bars[0] = replace(bars[0], h=90.0)

    # when / then
    with pytest.raises(ValueError, match="inconsistent OHLC"):
        _snapshot(bars)


def test_unavailable_volume_refuses_invented_values() -> None:
    # given / when / then: asset bars carry the zero sentinel only
    with pytest.raises(ValueError, match="invented data"):
        _snapshot(_bars(2, volume=50.0), volume_unit="unavailable")
    snapshot = _snapshot(_bars(2, volume=0.0), volume_unit="unavailable")
    assert snapshot.volume_unit == "unavailable"


def test_misaligned_and_empty_windows_are_refused() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="align"):
        _snapshot(_bars(2), window_start=WINDOW_START + 1)
    with pytest.raises(ValueError, match="at least one bar"):
        _snapshot([])


def test_hourly_ingestion_estimates_use_the_verified_call_cap() -> None:
    # given / when: ten assets, two years hourly at 31 days per call
    estimate = estimate_ingestion_calls(
        source="coin_ohlc",
        timeframe=Timeframe.H1,
        instrument_count=10,
        window_start=WINDOW_START,
        window_end=WINDOW_START + 730 * 86_400,
    )

    # then
    assert estimate.calls_per_instrument == 24
    assert estimate.total_calls == 240


def test_daily_and_pool_estimates_follow_their_caps() -> None:
    # given / when / then
    daily = estimate_ingestion_calls(
        source="coin_ohlc",
        timeframe=Timeframe.D1,
        instrument_count=10,
        window_start=WINDOW_START,
        window_end=WINDOW_START + 730 * 86_400,
    )
    assert daily.calls_per_instrument == 5
    pool = estimate_ingestion_calls(
        source="pool_ohlcv",
        timeframe=Timeframe.M15,
        instrument_count=3,
        window_start=WINDOW_START,
        window_end=WINDOW_START + 30 * 86_400,
    )
    assert pool.calls_per_instrument == 3  # 2,880 bars at 1,000 per call
    assert pool.total_calls == 9


def test_coin_ohlc_refuses_timeframes_the_provider_does_not_offer() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="hourly and daily"):
        estimate_ingestion_calls(
            source="coin_ohlc",
            timeframe=Timeframe.M15,
            instrument_count=1,
            window_start=WINDOW_START,
            window_end=WINDOW_START + 86_400,
        )
