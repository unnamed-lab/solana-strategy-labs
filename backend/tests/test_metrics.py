from __future__ import annotations

import pytest

from strategy_lab.engine.metrics import compute_metrics, max_drawdown
from strategy_lab.engine.types import EquityPoint, ExitReason, Trade


def trade(pnl: float, *, fees: float = 1.0, slippage: float = 0.5) -> Trade:
    return Trade(
        pool_id="pool",
        entry_ts=0,
        exit_ts=900,
        entry_price=1.0,
        exit_price=1.0,
        quantity=100.0,
        entry_notional_usd=100.0,
        exit_notional_usd=100.0,
        fees_usd=fees,
        slippage_usd=slippage,
        pnl_usd=pnl,
        exit_reason=ExitReason.SIGNAL,
        bars_held=1,
        entry_index=0,
        exit_index=1,
    )


def equity(*values: float) -> list[EquityPoint]:
    return [
        EquityPoint(ts=index * 900, cash_usd=value, position_usd=0.0, equity_usd=value)
        for index, value in enumerate(values)
    ]


def test_drawdown_is_peak_to_trough_on_marked_equity() -> None:
    # given: up to 120, down to 90, back to 110
    points = equity(100, 120, 90, 110)

    # when
    drawdown = max_drawdown(points)

    # then
    assert drawdown.fraction == pytest.approx(0.25)
    assert drawdown.peak_equity_usd == 120
    assert drawdown.trough_equity_usd == 90
    assert drawdown.peak_index == 1
    assert drawdown.trough_index == 2
    assert drawdown.bars == 1


def test_a_monotonic_rise_has_no_drawdown() -> None:
    # given / when
    drawdown = max_drawdown(equity(100, 110, 120))

    # then
    assert drawdown.fraction == 0.0
    assert drawdown.bars == 0


def test_no_equity_points_means_no_drawdown() -> None:
    # given / when
    drawdown = max_drawdown([])

    # then
    assert drawdown.fraction == 0.0
    assert drawdown.trough_index == 0


def test_profit_factor_win_rate_and_expected_payoff() -> None:
    # given: one 300 winner and one 100 loser
    trades = [trade(300), trade(-100)]

    # when
    metrics = compute_metrics(
        trades,
        equity(1_000, 1_200),
        initial_equity_usd=1_000,
        bars_in_market=10,
        total_bars=40,
    )

    # then
    assert metrics.profit_factor == pytest.approx(3.0)
    assert metrics.win_rate == pytest.approx(0.5)
    assert metrics.average_win_usd == pytest.approx(300)
    assert metrics.average_loss_usd == pytest.approx(-100)
    assert metrics.expected_payoff_usd == pytest.approx(100)
    assert metrics.largest_win_usd == 300
    assert metrics.largest_loss_usd == -100
    assert metrics.trade_count == 2
    assert metrics.winning_trades == 1
    assert metrics.losing_trades == 1
    assert metrics.time_in_market == pytest.approx(0.25)
    assert metrics.total_return == pytest.approx(0.2)
    assert metrics.final_equity_usd == pytest.approx(1_200)


def test_no_losing_trades_leaves_the_profit_factor_undefined_with_a_note() -> None:
    # given
    trades = [trade(50), trade(25)]

    # when
    metrics = compute_metrics(
        trades,
        equity(1_000, 1_075),
        initial_equity_usd=1_000,
        bars_in_market=4,
        total_bars=4,
    )

    # then
    assert metrics.profit_factor is None
    assert metrics.profit_factor_note == "no losing trades, so the profit factor is undefined"
    assert metrics.win_rate == pytest.approx(1.0)
    assert metrics.expected_payoff_usd is None


def test_a_break_even_trade_counts_as_a_trade_but_not_as_a_win_or_a_loss() -> None:
    # given
    trades = [trade(0), trade(10)]

    # when
    metrics = compute_metrics(
        trades,
        equity(1_000, 1_010),
        initial_equity_usd=1_000,
        bars_in_market=2,
        total_bars=2,
    )

    # then
    assert metrics.trade_count == 2
    assert metrics.winning_trades == 1
    assert metrics.losing_trades == 0
    assert metrics.win_rate == pytest.approx(0.5)


def test_fewer_than_thirty_trades_is_marked_low_confidence() -> None:
    # given
    few = [trade(1) for _ in range(29)]
    many = [trade(1) for _ in range(30)]

    # when
    small = compute_metrics(
        few, equity(1_000, 1_000), initial_equity_usd=1_000, bars_in_market=1, total_bars=1
    )
    enough = compute_metrics(
        many, equity(1_000, 1_000), initial_equity_usd=1_000, bars_in_market=1, total_bars=1
    )

    # then
    assert small.low_confidence is True
    assert enough.low_confidence is False


def test_costs_are_summed_across_trades_and_reported() -> None:
    # given
    trades = [trade(10, fees=2.0, slippage=1.5), trade(-5, fees=3.0, slippage=0.5)]

    # when
    metrics = compute_metrics(
        trades,
        equity(1_000, 1_005),
        initial_equity_usd=1_000,
        bars_in_market=2,
        total_bars=2,
    )

    # then
    assert metrics.fees_usd == pytest.approx(5.0)
    assert metrics.slippage_usd == pytest.approx(2.0)


def test_no_trades_reports_none_rather_than_zero_for_ratios() -> None:
    # given / when
    metrics = compute_metrics(
        [], equity(1_000, 1_000), initial_equity_usd=1_000, bars_in_market=0, total_bars=10
    )

    # then
    assert metrics.trade_count == 0
    assert metrics.win_rate is None
    assert metrics.profit_factor is None
    assert metrics.total_return == pytest.approx(0.0)


def test_a_non_positive_starting_equity_is_refused() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="initial equity"):
        compute_metrics([], equity(0, 0), initial_equity_usd=0, bars_in_market=0, total_bars=1)
