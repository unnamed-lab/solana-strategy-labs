from __future__ import annotations

import pytest

from helpers import simple_strategy, trending_bars
from strategy_lab.engine.loop import BacktestResult, run_backtest
from strategy_lab.engine.splits import SplitConfig, split_report


def test_the_default_split_is_sixty_twenty_twenty() -> None:
    # given / when
    document = SplitConfig().document()

    # then
    assert document == {"trainPct": 60.0, "validationPct": 20.0, "outOfSamplePct": 20.0}


def test_a_share_at_or_below_five_percent_is_refused() -> None:
    # given / when / then: a 1% holdout is not a holdout
    with pytest.raises(ValueError, match="above 5%"):
        SplitConfig(train_pct=94.0, validation_pct=5.0, out_of_sample_pct=1.0)


def test_shares_that_do_not_sum_to_one_hundred_are_refused() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="not 100"):
        SplitConfig(train_pct=60.0, validation_pct=20.0, out_of_sample_pct=30.0)


def test_the_three_segments_cover_every_bar_exactly_once() -> None:
    # given
    split = SplitConfig()

    # when
    cuts = split.cuts(20)

    # then
    assert cuts == ((0, 11), (12, 15), (16, 19))
    covered = [index for first, last in cuts for index in range(first, last + 1)]
    assert covered == list(range(20))


def test_every_segment_keeps_at_least_one_bar() -> None:
    # given: three bars, the smallest run a split can describe
    # when
    cuts = SplitConfig().cuts(3)

    # then
    assert cuts == ((0, 0), (1, 1), (2, 2))


def test_a_skewed_split_on_the_shortest_run_still_fills_three_segments() -> None:
    # given: three bars and a split that would otherwise leave validation empty
    split = SplitConfig(train_pct=88.0, validation_pct=6.0, out_of_sample_pct=6.0)

    # when
    cuts = split.cuts(3)

    # then
    assert cuts == ((0, 0), (1, 1), (2, 2))


def test_a_split_needs_at_least_three_bars() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="at least three bars"):
        SplitConfig().cuts(2)


def _result() -> BacktestResult:
    return run_backtest(simple_strategy(), trending_bars(), pool_id="pool-1")


def test_a_trade_is_counted_in_the_segment_it_exited_in() -> None:
    # given
    result = _result()
    assert result.trades  # the helper data enters once and leaves once

    # when
    report = split_report(result)

    # then
    counts = sum(int(segment["trade_count"]) for segment in report["segments"])
    assert counts == len(result.trades)
    exit_index = result.trades[0].exit_index
    owner = next(
        segment
        for segment in report["segments"]
        if segment["first_index"] <= exit_index <= segment["last_index"]
    )
    assert owner["trade_count"] >= 1


def test_the_holdout_counts_the_entries_it_evaluated() -> None:
    # given
    result = _result()
    report = split_report(result)
    first_index = report["segments"][-1]["first_index"]

    # when
    expected = sum(1 for decision in result.decisions if decision.index >= first_index)

    # then
    assert report["holdout_evaluations"] == expected
    assert sum(segment["entry_signals"] for segment in report["segments"]) == len(result.decisions)


def test_a_later_segment_starts_from_the_previous_close() -> None:
    # given
    result = _result()
    report = split_report(result)

    # when
    validation = report["segments"][1]

    # then
    previous = result.equity[validation["first_index"] - 1]
    assert validation["initial_equity_usd"] == previous.equity_usd
    assert validation["start_ts"] == result.equity[validation["first_index"]].ts
