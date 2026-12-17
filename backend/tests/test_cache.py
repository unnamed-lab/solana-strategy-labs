from __future__ import annotations

import sqlite3

from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import Candle, CandleFlag, Interval, PoolMeta, Timeframe
from strategy_lab.ingest.universes import UniverseCriteria, make_universe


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


def test_get_pools_batches_a_page_and_skips_missing(cache: CandleCache) -> None:
    # given
    cache.upsert_pool(
        PoolMeta(pool_id="p1", network="solana", address="a1", dex="orca", base_token="SOL")
    )
    cache.upsert_pool(
        PoolMeta(pool_id="p2", network="solana", address="a2", dex="raydium", base_token="BONK")
    )

    # when
    found = cache.get_pools(["p2", "missing", "p1"])

    # then
    assert set(found) == {"p1", "p2"}
    assert found["p1"] == cache.get_pool("p1")
    assert found["p2"] == cache.get_pool("p2")
    assert cache.get_pools([]) == {}


# Pool catalogue and universes ---------------------------------------------


def full_pool(*, reserve_usd: float = 10.0, volume_h24_usd: float = 5.0) -> PoolMeta:
    return PoolMeta(
        pool_id="p",
        network="solana",
        address="ADDRESS",
        dex="orca",
        base_token="BASE",
        quote_token="QUOTE",
        created_at=1_700_000_000,
        name="BONK / SOL",
        base_symbol="BONK",
        quote_symbol="SOL",
        reserve_usd=reserve_usd,
        volume_h24_usd=volume_h24_usd,
    )


def test_pool_metadata_round_trips_with_its_extra_fields(cache: CandleCache) -> None:
    # given
    meta = full_pool()

    # when
    cache.upsert_pool(meta)

    # then
    assert cache.get_pool("p") == meta
    assert cache.iter_pools() == [meta]


def test_the_best_reserve_ever_seen_is_kept(cache: CandleCache) -> None:
    # given
    cache.upsert_pool(full_pool(reserve_usd=100.0, volume_h24_usd=10.0))

    # when
    cache.upsert_pool(full_pool(reserve_usd=50.0, volume_h24_usd=30.0))

    # then
    stored = cache.get_pool("p")
    assert stored is not None
    assert stored.reserve_usd == 100.0
    assert stored.volume_h24_usd == 30.0


def test_a_corrupt_metadata_blob_does_not_hide_the_pool(
    cache: CandleCache, connection: sqlite3.Connection
) -> None:
    # given
    cache.upsert_pool(full_pool())
    connection.execute("UPDATE pools SET meta_json = 'not json' WHERE pool_id = 'p'")

    # when
    stored = cache.get_pool("p")

    # then
    assert stored is not None
    assert stored.address == "ADDRESS"
    assert stored.name is None


def test_last_bar_ts_groups_by_pool_and_timeframe(cache: CandleCache) -> None:
    # given
    cache.upsert_candles("a", Timeframe.M15, [bar(0), bar(900)])
    cache.upsert_candles("b", Timeframe.M15, [bar(1800)])
    cache.upsert_candles("a", Timeframe.H1, [bar(7200)])

    # when
    latest = cache.last_bar_ts(Timeframe.M15)

    # then
    assert latest == {"a": 900, "b": 1800}


def test_a_frozen_universe_reads_back_unchanged(cache: CandleCache) -> None:
    # given
    criteria = UniverseCriteria(created_after=1, dexes=("orca",), max_pools=5)
    universe = make_universe(criteria, ["b", "a"], created_at=123)

    # when
    cache.save_universe(universe)

    # then
    assert cache.get_universe(universe.id) == universe
