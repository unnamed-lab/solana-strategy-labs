from __future__ import annotations

from dataclasses import replace

import pytest

from helpers import simple_strategy, trending_bars
from strategy_lab.engine.loop import (
    BacktestConfig,
    BacktestResult,
    PoolSpec,
    run_backtest,
    run_portfolio,
)
from strategy_lab.engine.splits import SplitConfig, split_report
from strategy_lab.risk.config import RiskConfig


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
    start_ts = report["segments"][-1]["start_ts"]

    # when
    expected = sum(1 for decision in result.decisions if decision.ts >= start_ts)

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


def _staggered_portfolio(*, gap: bool = False, reverse: bool = False) -> BacktestResult:
    bars = trending_bars()
    shifted = [replace(bar, ts=bar.ts + 27_000) for bar in bars]
    if gap:
        shifted = [bar for index, bar in enumerate(shifted) if index not in {3, 8}]
    pools = [PoolSpec("synthetic-early", tuple(bars)), PoolSpec("synthetic-late", tuple(shifted))]
    return run_portfolio(
        simple_strategy(),
        list(reversed(pools)) if reverse else pools,
        config=BacktestConfig(risk=RiskConfig(max_positions=5)),
    )


@pytest.mark.parametrize("gap", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
def test_staggered_portfolio_trade_statistics_follow_exit_timestamps(
    gap: bool, reverse: bool
) -> None:
    # #given synthetic pools with disjoint time ranges but overlapping local indices
    result = _staggered_portfolio(gap=gap, reverse=reverse)
    assert len(result.trades) == 2

    # #when the shared equity timeline is split
    report = split_report(result)

    # #then every trade-derived statistic matches the independent time partition
    for segment in report["segments"]:
        trades = [
            trade
            for trade in result.trades
            if segment["start_ts"] <= trade.exit_ts <= segment["end_ts"]
        ]
        wins = [trade for trade in trades if trade.pnl_usd > 0]
        losses = abs(sum(trade.pnl_usd for trade in trades if trade.pnl_usd < 0))
        expected = {
            "trade_count": len(trades),
            "win_rate": len(wins) / len(trades) if trades else None,
            "profit_factor": sum(trade.pnl_usd for trade in wins) / losses if losses else None,
            "fees_usd": sum(trade.fees_usd for trade in trades),
            "slippage_usd": sum(trade.slippage_usd for trade in trades),
            "financing_usd": sum(trade.financing_usd for trade in trades),
            "liquidation_count": sum(trade.exit_reason.value == "liquidation" for trade in trades),
            "low_confidence": len(trades) < 30,
        }
        assert {key: segment[key] for key in expected} == expected


def test_staggered_portfolio_decisions_follow_their_recorded_timestamps() -> None:
    # #given pool-local decision indices that do not identify merged timeline positions
    result = _staggered_portfolio()

    # #when the run's decisions are assigned to segments
    report = split_report(result)

    # #then each segment counts decisions whose recorded timestamps belong to it
    assert [segment["entry_signals"] for segment in report["segments"]] == [
        sum(
            segment["start_ts"] <= decision.ts <= segment["end_ts"] for decision in result.decisions
        )
        for segment in report["segments"]
    ]


@pytest.mark.parametrize("gap", [False, True])
def test_staggered_portfolio_counts_every_trade_once(gap: bool) -> None:
    # #given a synthetic portfolio containing complete and optionally gapped histories
    result = _staggered_portfolio(gap=gap)

    # #when all segment trade counts are reconciled
    report = split_report(result)

    # #then partitioning cannot drop or double-count a completed trade
    assert sum(segment["trade_count"] for segment in report["segments"]) == len(result.trades)


def test_split_reporting_does_not_change_execution_evidence() -> None:
    # #given a completed synthetic portfolio before reporting
    result = _staggered_portfolio()
    before = (result.result_hash(), result.trades, result.equity)

    # #when corrected segment reporting is computed
    split_report(result)

    # #then fills, marked equity and their execution identity remain unchanged
    assert (result.result_hash(), result.trades, result.equity) == before


def _curve(values: list[float], initial: float) -> BacktestResult:
    from strategy_lab.engine.types import EquityPoint

    points = tuple(
        EquityPoint(ts=1000 + 900 * i, cash_usd=value, position_usd=0.0, equity_usd=value)
        for i, value in enumerate(values)
    )
    return replace(
        _result(),
        equity=points,
        initial_equity_usd=initial,
        trades=(),
        decisions=(),
        open_positions=(),
    )


def test_segment_drawdown_includes_the_opening_equity() -> None:
    # #given a loss on the first bar against the initial equity
    result = _curve(
        [9000.0, 9500.0, 9200.0, 9600.0, 9400.0, 9700.0, 9800.0, 9900.0, 9950.0, 10000.0], 10_000.0
    )

    # #when the current report version is computed
    report = split_report(result)

    # #then train drawdown measures the fall from the opening 10,000
    assert report["segments"][0]["max_drawdown_fraction"] == pytest.approx(0.1)


def test_one_bar_segments_measure_against_their_opening_equity() -> None:
    # #given three bars, so every segment holds exactly one bar
    result = _curve([8000.0, 9000.0, 8500.0], 10_000.0)

    # #when
    report = split_report(result)

    # #then each segment opens at the previous close (initial equity first)
    fractions = [segment["max_drawdown_fraction"] for segment in report["segments"]]
    assert fractions[0] == pytest.approx(0.2)
    assert fractions[1] == pytest.approx(0.0)
    assert fractions[2] == pytest.approx(500.0 / 9000.0)


def test_legacy_report_version_keeps_points_only_drawdown() -> None:
    # #given the same curve a version 2 report described
    result = _curve([8000.0, 9000.0, 8500.0], 10_000.0)

    # #when version 2 is requested explicitly
    report = split_report(result, version=2)

    # #then the first segment still starts at its first close
    assert report["segments"][0]["max_drawdown_fraction"] == pytest.approx(0.0)


@pytest.mark.parametrize("segment_index", [0, 1, 2])
@pytest.mark.parametrize("edge", ["first_index", "last_index"])
def test_a_trade_at_a_segment_boundary_is_counted_once(segment_index: int, edge: str) -> None:
    # #given one synthetic trade at a precise global timestamp with a misleading local index
    result = _result()
    initial = split_report(result)
    point = result.equity[initial["segments"][segment_index][edge]]
    trade = replace(result.trades[0], exit_ts=point.ts, exit_index=0)

    # #when the timestamp is the first or last bar of a segment
    report = split_report(replace(result, trades=(trade,)))

    # #then the trade belongs to that segment and no other
    assert [segment["trade_count"] for segment in report["segments"]] == [
        int(index == segment_index) for index in range(3)
    ]
