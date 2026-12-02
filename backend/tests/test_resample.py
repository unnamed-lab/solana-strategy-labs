from __future__ import annotations

import pytest

from strategy_lab.engine.resample import resample
from strategy_lab.ingest.models import Candle, CandleFlag
from strategy_lab.timeframes import Timeframe


def bar(ts: int, o: float, h: float, low: float, c: float, v: float) -> Candle:
    return Candle(ts=ts, o=o, h=h, l=low, c=c, v=v)


def quarter_hours() -> list[Candle]:
    return [
        bar(3_600, 100.0, 102.0, 99.0, 101.0, 10.0),
        bar(4_500, 101.0, 105.0, 100.5, 104.0, 20.0),
        bar(5_400, 104.0, 104.5, 98.0, 99.0, 30.0),
        bar(6_300, 99.0, 101.0, 97.5, 100.0, 40.0),
    ]


def test_four_quarter_hours_become_one_hour() -> None:
    # given
    candles = quarter_hours()

    # when
    series = resample(candles, Timeframe.M15, Timeframe.H1)

    # then
    assert len(series.candles) == 1
    hour = series.candles[0]
    assert hour.ts == 3_600
    assert hour.o == 100.0
    assert hour.h == 105.0
    assert hour.l == 97.5
    assert hour.c == 100.0
    assert hour.v == 100.0


def test_a_coarser_bar_is_not_available_until_its_last_base_bar_closes() -> None:
    # given
    series = resample(quarter_hours(), Timeframe.M15, Timeframe.H1)

    # when / then
    assert series.closed_at(3_600) is None
    assert series.closed_at(4_500) is None
    assert series.closed_at(5_400) is None
    assert series.closed_at(6_300) is not None


def test_the_second_hour_becomes_available_when_it_closes() -> None:
    # given
    candles = [*quarter_hours(), *[bar(7_200 + i * 900, 1, 1, 1, 1, 1) for i in range(4)]]
    series = resample(candles, Timeframe.M15, Timeframe.H1)

    # when
    first = series.closed_at(6_300)
    second = series.closed_at(6_300 + 3_600)

    # then
    assert first is not None and first.ts == 3_600
    assert second is not None and second.ts == 7_200


def test_a_missing_base_bar_marks_the_bucket_and_is_refused_by_default() -> None:
    # given
    candles = [candle for candle in quarter_hours() if candle.ts != 4_500]
    series = resample(candles, Timeframe.M15, Timeframe.H1)

    # when
    strict = series.closed_at(6_300)
    lenient = series.closed_at(6_300, require_complete=False)

    # then
    assert strict is None
    assert lenient is not None
    assert lenient.flags & CandleFlag.GAP_BEFORE


def test_resampling_to_the_base_timeframe_is_an_identity() -> None:
    # given
    candles = [bar(3_600, 1, 2, 0.5, 1.5, 3), bar(7_200, 2, 3, 1.5, 2.5, 4)]

    # when
    series = resample(candles, Timeframe.H1, Timeframe.H1)

    # then
    assert series.candles == tuple(candles)
    assert series.closed_at(3_600) == candles[0]
    assert series.closed_at(7_200) == candles[1]


def test_a_target_that_does_not_divide_the_base_is_refused() -> None:
    # given
    candles = quarter_hours()

    # when / then
    with pytest.raises(ValueError, match="whole multiple"):
        resample(candles, Timeframe.M15, Timeframe.M5)


def test_a_misaligned_bar_is_refused_rather_than_silently_bucketed() -> None:
    # given
    candles = [bar(3_601, 1, 2, 0.5, 1.5, 3)]

    # when / then
    with pytest.raises(ValueError, match="not aligned"):
        resample(candles, Timeframe.M15, Timeframe.H1)


def test_volume_adds_and_flags_are_carried_up() -> None:
    # given
    candles = [
        Candle(ts=3_600, o=1, h=2, l=0.5, c=1.5, v=5, flags=int(CandleFlag.ZERO_VOLUME)),
        Candle(ts=4_500, o=1, h=2, l=0.5, c=1.5, v=7),
        Candle(ts=5_400, o=1, h=2, l=0.5, c=1.5, v=11),
        Candle(ts=6_300, o=1, h=2, l=0.5, c=1.5, v=13),
    ]

    # when
    series = resample(candles, Timeframe.M15, Timeframe.H1)

    # then
    assert series.candles[0].v == 36
    assert series.candles[0].flags & CandleFlag.ZERO_VOLUME


def test_buckets_start_on_the_epoch_boundary_not_on_the_first_bar() -> None:
    # given: a complete bucket that starts at the epoch
    candles = [bar(0, 1, 1, 1, 1, 1), bar(900, 1, 1, 1, 1, 1)]
    candles += [bar(1_800, 1, 1, 1, 1, 1), bar(2_700, 1, 1, 1, 1, 1)]
    candles += [bar(3_600, 1, 1, 1, 1, 1), bar(4_500, 1, 1, 1, 1, 1)]
    series = resample(candles, Timeframe.M15, Timeframe.H1)

    # when / then
    first = series.closed_at(2_700)
    assert first is not None and first.ts == 0
    # at the close of bar 4,500 the newest closed bucket is still the first one
    still_first = series.closed_at(4_500)
    assert still_first is not None and still_first.ts == 0
    # the second bucket ended at 7,200 but is short of base bars, so it is refused
    assert series.closed_at(6_300) is None
