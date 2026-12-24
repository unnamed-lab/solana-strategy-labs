from __future__ import annotations

from pathlib import Path

import pytest

from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import Candle
from strategy_lab.markets.models import MarketAsset, MarketCandle
from strategy_lab.markets.store import MarketStore
from strategy_lab.markets.store import initialise as initialise_markets
from strategy_lab.modellab.build import (
    DatasetBuildError,
    build_dataset_from_cache,
    plan_dataset_build,
)
from strategy_lab.modellab.store import get_dataset
from strategy_lab.store import connect
from strategy_lab.timeframes import Timeframe

NOW = 1_700_100_000
START = NOW - NOW % 3600


def _pool_bars(count: int = 5) -> list[Candle]:
    return [
        Candle(
            ts=START + index * 3600,
            o=100.0 + index,
            h=102.0 + index,
            l=99.0 + index,
            c=101.0 + index,
            v=50_000.0,
        )
        for index in range(count)
    ]


def test_a_pool_build_binds_cached_bars_and_rebuilds_without_new_rows(tmp_path: Path) -> None:
    # given
    connection = connect(tmp_path / "lab.sqlite")
    CandleCache(connection).upsert_candles("pool-1", Timeframe.H1, _pool_bars())

    # when
    first = build_dataset_from_cache(
        connection,
        instrument_id="pool-1",
        kind="pool",
        provider="coingecko",
        timeframe=Timeframe.H1,
        window_start=START,
        window_end=START + 5 * 3600,
        now=NOW,
    )
    second = build_dataset_from_cache(
        connection,
        instrument_id="pool-1",
        kind="pool",
        provider="coingecko",
        timeframe=Timeframe.H1,
        window_start=START,
        window_end=START + 5 * 3600,
        now=NOW + 1,
    )

    # then: cache-first, so the second build stores nothing new and calls nothing
    assert first.inserted is True
    assert second.inserted is False
    assert first.snapshot.dataset_hash == second.snapshot.dataset_hash
    assert first.document()["providerCallsMade"] == 0
    assert get_dataset(connection, first.snapshot.dataset_hash) is not None


def test_an_asset_build_uses_coin_bars_with_unavailable_volume(tmp_path: Path) -> None:
    # given
    connection = connect(tmp_path / "lab.sqlite")
    initialise_markets(connection)
    store = MarketStore(connection)
    asset = MarketAsset(
        id="coingecko:crypto:bitcoin",
        provider_asset_id="bitcoin",
        symbol="BTC",
        name="Bitcoin",
        kind="crypto",
        rank=1,
        provider="coingecko",
        updated_at=NOW,
    )
    store.save_assets([asset])
    store.save_candles(
        asset,
        "1h",
        [
            MarketCandle(ts=START + index * 3600, o=100.0, h=102.0, l=99.0, c=101.0)
            for index in range(3)
        ],
        retrieved_at=START + 3 * 3600 + 15,
        volume_unit="unavailable",
    )

    # when
    result = build_dataset_from_cache(
        connection,
        instrument_id="coin:bitcoin",
        kind="asset",
        provider="coingecko",
        timeframe=Timeframe.H1,
        window_start=START,
        window_end=START + 3 * 3600,
        now=NOW,
    )

    # then
    assert result.snapshot.kind == "asset"
    assert result.snapshot.volume_unit == "unavailable"
    assert result.snapshot.bar_count == 3


def test_an_empty_cache_refuses_and_names_the_estimate(tmp_path: Path) -> None:
    # given
    connection = connect(tmp_path / "lab.sqlite")

    # when / then
    with pytest.raises(DatasetBuildError, match=r"No cached bars.*cold-cache estimate"):
        build_dataset_from_cache(
            connection,
            instrument_id="coin:bitcoin",
            kind="asset",
            provider="coingecko",
            timeframe=Timeframe.H1,
            window_start=START,
            window_end=START + 62 * 86_400,
            now=NOW,
        )


def test_gaps_are_counted_or_refused_but_never_filled(tmp_path: Path) -> None:
    # given: bars 0, 1, 3 inside a 4-bar window
    connection = connect(tmp_path / "lab.sqlite")
    bars = _pool_bars(4)
    del bars[2]
    CandleCache(connection).upsert_candles("pool-1", Timeframe.H1, bars)

    # when / then
    with pytest.raises(DatasetBuildError, match="1 missing interval"):
        build_dataset_from_cache(
            connection,
            instrument_id="pool-1",
            kind="pool",
            provider="coingecko",
            timeframe=Timeframe.H1,
            window_start=START,
            window_end=START + 4 * 3600,
            now=NOW,
            allow_gaps=False,
        )
    result = build_dataset_from_cache(
        connection,
        instrument_id="pool-1",
        kind="pool",
        provider="coingecko",
        timeframe=Timeframe.H1,
        window_start=START,
        window_end=START + 4 * 3600,
        now=NOW,
    )
    assert result.snapshot.gap_count == 1


def test_stock_and_forex_builds_are_refused_until_calendars_exist() -> None:
    # given / when / then
    with pytest.raises(DatasetBuildError, match="R10"):
        plan_dataset_build(
            kind="stock",
            timeframe=Timeframe.H1,
            window_start=START,
            window_end=START + 86_400,
        )
