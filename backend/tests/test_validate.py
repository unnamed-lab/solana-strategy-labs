from __future__ import annotations

from strategy_lab.ingest.models import CandleFlag, Timeframe
from strategy_lab.ingest.validate import validate_candles


def row(ts: int, o: float, h: float, low: float, c: float, v: float) -> list[float]:
    return [ts, o, h, low, c, v]


def test_rows_are_sorted_ascending() -> None:
    # given
    rows = [row(1800, 1, 1, 1, 1, 10), row(0, 1, 1, 1, 1, 10)]

    # when
    result = validate_candles(rows, Timeframe.M15)

    # then
    assert [bar.ts for bar in result.candles] == [0, 1800]


def test_duplicate_timestamps_keep_the_first_row() -> None:
    # given
    rows = [row(0, 5, 5, 5, 5, 1), row(0, 9, 9, 9, 9, 1)]

    # when
    result = validate_candles(rows, Timeframe.M15)

    # then
    assert len(result.candles) == 1
    assert result.candles[0].c == 5


def test_non_positive_and_non_finite_rows_are_dropped() -> None:
    # given
    rows = [
        row(0, 0, 0, 0, 0, 0),
        row(900, 1, 1, 1, float("nan"), 1),
        row(1800, 1, 1, 1, 1, -5),
        row(2700, 1, 1, 1, 1, 1),
    ]

    # when
    result = validate_candles(rows, Timeframe.M15)

    # then
    assert result.dropped == 3
    assert [bar.ts for bar in result.candles] == [2700]


def test_missing_intervals_are_counted_and_flagged_not_filled() -> None:
    # given
    rows = [row(0, 1, 1, 1, 1, 10), row(1800, 1, 1, 1, 1, 10)]

    # when
    result = validate_candles(rows, Timeframe.M15)

    # then
    assert result.quality.gaps == 1
    assert result.quality.missing_bars == 1
    assert result.quality.expected_rows == 3
    assert result.quality.rows == 2
    assert result.candles[1].flags & int(CandleFlag.GAP_BEFORE)


def test_inconsistent_ohlc_is_flagged() -> None:
    # given
    rows = [row(0, 10, 12, 11, 12, 100)]

    # when
    result = validate_candles(rows, Timeframe.M15)

    # then
    assert result.candles[0].flags & int(CandleFlag.INCONSISTENT_OHLC)


def test_wide_range_on_tiny_volume_is_flagged() -> None:
    # given
    rows = [row(0, 100, 200, 50, 100, 0.5)]

    # when
    result = validate_candles(rows, Timeframe.M15)

    # then
    assert result.candles[0].flags & int(CandleFlag.RANGE_SPIKE)


def test_one_bar_spike_that_reverses_is_flagged() -> None:
    # given
    rows = [
        row(0, 100, 100, 100, 100, 10),
        row(900, 100, 160, 100, 160, 10),
        row(1800, 160, 160, 100, 100, 10),
    ]

    # when
    result = validate_candles(rows, Timeframe.M15)

    # then
    assert result.candles[1].flags & int(CandleFlag.REVERSAL_SPIKE)


def test_zero_volume_is_flagged_and_counted() -> None:
    # given
    rows = [row(0, 1, 1, 1, 1, 0)]

    # when
    result = validate_candles(rows, Timeframe.M15)

    # then
    assert result.candles[0].flags & int(CandleFlag.ZERO_VOLUME)
    assert result.quality.zero_volume_bars == 1
    assert result.quality.flagged_bars == 1


def test_clean_series_has_no_flags_and_full_completeness() -> None:
    # given
    rows = [row(ts, 1, 1, 1, 1, 10) for ts in range(0, 2700, 900)]

    # when
    result = validate_candles(rows, Timeframe.M15)

    # then
    assert result.quality.flagged_bars == 0
    assert result.quality.completeness == 1.0


def test_empty_input_reports_zero_rows_without_raising() -> None:
    # given / when
    result = validate_candles([], Timeframe.H1)

    # then
    assert result.candles == []
    assert result.quality.rows == 0
    assert result.quality.first_ts is None
    assert result.quality.completeness == 0.0
