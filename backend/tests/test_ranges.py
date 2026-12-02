from __future__ import annotations

import pytest

from strategy_lab.ingest.models import Interval
from strategy_lab.ingest.ranges import bar_count, merge, subtract


def test_merge_joins_overlapping_and_touching_intervals() -> None:
    # given
    intervals = [Interval(10, 20), Interval(15, 25), Interval(25, 30), Interval(40, 50)]

    # when
    merged = merge(intervals)

    # then
    assert merged == [Interval(10, 30), Interval(40, 50)]


def test_merge_sorts_unordered_input() -> None:
    # given
    intervals = [Interval(40, 50), Interval(10, 20)]

    # when
    merged = merge(intervals)

    # then
    assert merged == [Interval(10, 20), Interval(40, 50)]


def test_subtract_returns_gap_in_the_middle() -> None:
    # given
    covered = [Interval(10, 20), Interval(30, 40)]

    # when
    remaining = subtract(Interval(0, 50), covered)

    # then
    assert remaining == [Interval(0, 10), Interval(20, 30), Interval(40, 50)]


def test_subtract_returns_nothing_when_fully_covered() -> None:
    # given
    covered = [Interval(0, 100)]

    # when
    remaining = subtract(Interval(10, 20), covered)

    # then
    assert remaining == []


def test_subtract_ignores_coverage_outside_the_request() -> None:
    # given
    covered = [Interval(-100, 5), Interval(90, 200)]

    # when
    remaining = subtract(Interval(10, 20), covered)

    # then
    assert remaining == [Interval(10, 20)]


def test_subtract_handles_empty_request() -> None:
    # given
    covered = [Interval(0, 100)]

    # when
    remaining = subtract(Interval(50, 50), covered)

    # then
    assert remaining == []


def test_bar_count_counts_open_times_inside_interval() -> None:
    # given
    interval = Interval(0, 3600)

    # when
    count = bar_count(interval, 900)

    # then
    assert count == 4


def test_interval_rejects_reversed_bounds() -> None:
    # given / when / then
    with pytest.raises(ValueError):
        Interval(20, 10)
