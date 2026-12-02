from __future__ import annotations

from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import Candle, CandleFlag, Interval, PoolMeta, Timeframe


def bar(ts: int, price: float = 1.0, *, flags: int = 0) -> Candle:
    return Candle(ts=ts, o=price, h=price, l=price, c=price, v=10.0, flags=flags)


def test_inserting_the_same_candles_twice_adds_nothing(cache: CandleCache) -> None:
    # given
    candles = [bar(0), bar(900), bar(1800)]

    # when
    first = cache.upsert_candles("pool", Timeframe.M15, candles)
    second = cache.upsert_candles("pool", Timeframe.M15, candles)

    # then
    assert first == 3
    assert second == 0
    assert cache.row_count("pool", Timeframe.M15) == 3


def test_existing_candles_are_not_overwritten(cache: CandleCache) -> None:
    # given
    cache.upsert_candles("pool", Timeframe.M15, [bar(0, 1.0)])

    # when
    cache.upsert_candles("pool", Timeframe.M15, [bar(0, 99.0)])

    # then
    assert cache.read_candles("pool", Timeframe.M15)[0].c == 1.0


def test_read_range_is_start_inclusive_and_end_exclusive(cache: CandleCache) -> None:
    # given
    cache.upsert_candles("pool", Timeframe.M15, [bar(0), bar(900), bar(1800)])

    # when
    candles = cache.read_candles("pool", Timeframe.M15, start=900, end=1800)

    # then
    assert [candle.ts for candle in candles] == [900]


def test_candles_are_read_back_in_time_order(cache: CandleCache) -> None:
    # given
    cache.upsert_candles("pool", Timeframe.M15, [bar(1800), bar(0), bar(900)])

    # when
    candles = cache.read_candles("pool", Timeframe.M15)

    # then
    assert [candle.ts for candle in candles] == [0, 900, 1800]


def test_coverage_drives_the_missing_ranges(cache: CandleCache) -> None:
    # given
    cache.record_fetch("pool", Timeframe.M15, Interval(0, 1800), rows=2)

    # when
    missing = cache.missing("pool", Timeframe.M15, Interval(0, 3600))

    # then
    assert missing == [Interval(1800, 3600)]


def test_nothing_is_missing_when_fully_covered(cache: CandleCache) -> None:
    # given
    cache.record_fetch("pool", Timeframe.M15, Interval(0, 3600), rows=4)

    # when
    missing = cache.missing("pool", Timeframe.M15, Interval(0, 3600))

    # then
    assert missing == []


def test_quality_recomputes_gaps_from_stored_flags(cache: CandleCache) -> None:
    # given
    cache.upsert_candles(
        "pool",
        Timeframe.M15,
        [bar(0, flags=int(CandleFlag.ZERO_VOLUME)), bar(1800, flags=int(CandleFlag.GAP_BEFORE))],
    )

    # when
    quality = cache.quality("pool", Timeframe.M15)

    # then
    assert quality.gaps == 1
    assert quality.missing_bars == 1
    assert quality.flagged_bars == 2
    assert quality.zero_volume_bars == 1
    assert quality.completeness == 2 / 3


def test_pool_metadata_upserts_without_losing_known_fields(cache: CandleCache) -> None:
    # given
    cache.upsert_pool(
        PoolMeta(pool_id="p1", network="solana", address="addr", dex="orca", base_token="SOL")
    )

    # when
    cache.upsert_pool(PoolMeta(pool_id="p1", network="solana", address="addr"))

    # then
    stored = cache.get_pool("p1")
    assert stored is not None
    assert stored.dex == "orca"
    assert stored.base_token == "SOL"
    assert cache.pool_ids() == ["p1"]


def test_unknown_pool_returns_none(cache: CandleCache) -> None:
    # given / when / then
    assert cache.get_pool("missing") is None
