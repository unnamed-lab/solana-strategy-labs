from __future__ import annotations

from typing import Any

import pytest

from strategy_lab.engine.costs import CostModel
from strategy_lab.engine.decisions import IntentKind, IntentStage
from strategy_lab.engine.loop import BacktestConfig, BacktestResult, run_backtest
from strategy_lab.engine.types import ExitReason
from strategy_lab.ingest.models import Candle
from strategy_lab.risk import RiskConfig, SizingRejection
from strategy_lab.strategy.schema import Strategy


def bar(ts: int, o: float, h: float, low: float, c: float, v: float = 1_000_000.0) -> Candle:
    return Candle(ts=ts, o=o, h=h, l=low, c=c, v=v)


def golden_bars() -> list[Candle]:
    """Twenty bars. One entry at bar 2's open, one exit at bar 6's open."""
    rows = [
        (9.0, 9.5, 8.5, 9.0),
        (9.5, 10.5, 9.4, 10.4),
        (10.0, 10.6, 9.9, 10.5),
        (10.6, 11.1, 10.5, 11.0),
        (11.0, 11.9, 10.9, 11.8),
        (11.8, 12.6, 11.7, 12.5),
        (12.0, 12.2, 9.8, 9.9),
        (12.2, 12.3, 9.0, 9.4),
    ]
    rows += [(9.4, 9.6, 9.2, 9.5)] * 12
    return [bar(index * 900, *row) for index, row in enumerate(rows)]


def strategy(
    entry: dict[str, Any],
    *,
    exit_: dict[str, Any] | None = None,
    stops: dict[str, Any] | None = None,
    sizing: dict[str, Any] | None = None,
) -> Strategy:
    payload: dict[str, Any] = {
        "name": "loop test",
        "baseTimeframe": "15m",
        "entry": entry,
        "sizing": sizing or {"type": "fixedUsd", "usd": 1_010},
        "stops": {"maxHoldBars": 100} if stops is None else stops,
    }
    if exit_ is not None:
        payload["exit"] = exit_
    return Strategy.model_validate(payload)


def above(value: float) -> dict[str, Any]:
    return {"left": {"price": "close"}, "op": ">", "right": value}


def golden_strategy() -> Strategy:
    return strategy(above(10), exit_=above(12))


def golden_config(**overrides: Any) -> BacktestConfig:
    settings: dict[str, Any] = {
        "fee_bps": 100.0,
        "network_fee_usd": 0.0,
        "base_slippage_bps": 100.0,
        "impact_bps": 0.0,
    }
    settings.update(overrides)
    return BacktestConfig(initial_equity_usd=10_000.0, costs=CostModel(**settings))


def frictionless_config() -> BacktestConfig:
    """No fees and no slippage, so stop levels and fills are exact integers."""
    return BacktestConfig(
        initial_equity_usd=10_000.0,
        costs=CostModel(fee_bps=0.0, network_fee_usd=0.0, base_slippage_bps=0.0, impact_bps=0.0),
    )


def run(
    strategy_doc: Strategy, bars: list[Candle], config: BacktestConfig | None = None
) -> BacktestResult:
    return run_backtest(strategy_doc, bars, pool_id="pool-1", config=config or golden_config())


def test_golden_round_trip_matches_hand_computation() -> None:
    # given: 1,010 USD spent at an open of 10.00 with 1% slippage and 1% fees a side
    result = run(golden_strategy(), golden_bars())

    # then: one trade, filled at 10.10 on bar 2 and 11.88 on bar 6
    assert len(result.trades) == 1
    trade = result.trades[0]
    assert trade.entry_index == 2
    assert trade.exit_index == 6
    assert trade.bars_held == 4
    assert trade.quantity == pytest.approx(100.0, rel=1e-6)
    assert trade.entry_price == pytest.approx(10.1)
    assert trade.exit_price == pytest.approx(11.88)
    assert trade.entry_notional_usd == pytest.approx(1_010.0)
    assert trade.fees_usd == pytest.approx(10.1 + 11.88)
    assert trade.slippage_usd == pytest.approx(10.0 + 12.0)
    assert trade.pnl_usd == pytest.approx(156.02)
    assert trade.exit_reason is ExitReason.SIGNAL

    # cash after the buy, then the marked curve
    assert result.equity[1].equity_usd == pytest.approx(10_000.0)
    assert result.equity[2].cash_usd == pytest.approx(10_000.0 - 1_010.0 - 10.1)
    assert result.equity[2].equity_usd == pytest.approx(10_029.9)
    assert result.equity[5].equity_usd == pytest.approx(10_229.9)
    assert result.equity[6].equity_usd == pytest.approx(10_156.02)
    assert result.equity[6].cash_usd == pytest.approx(10_156.02)
    assert result.equity[19].equity_usd == pytest.approx(10_156.02)


def test_metrics_on_the_golden_run() -> None:
    # given
    metrics = run(golden_strategy(), golden_bars()).metrics

    # then
    assert metrics.total_return == pytest.approx(0.015602)
    assert metrics.max_drawdown_usd == pytest.approx(73.88)
    assert metrics.max_drawdown_fraction == pytest.approx(73.88 / 10_229.9)
    assert metrics.fees_usd == pytest.approx(21.98)
    assert metrics.slippage_usd == pytest.approx(22.0)
    assert metrics.trade_count == 1
    assert metrics.win_rate == pytest.approx(1.0)
    assert metrics.profit_factor is None
    assert metrics.low_confidence is True
    assert metrics.time_in_market == pytest.approx(5 / 20)
    assert metrics.forced_exit_count == 0


def test_a_signal_is_decided_on_the_close_and_filled_on_the_next_open() -> None:
    # given
    result = run(golden_strategy(), golden_bars())

    # then: the close above 10 happened at bar 1, the fill at bar 2
    assert result.decisions[0].index == 2
    assert result.decisions[0].ts == 1_800
    assert result.trades[0].entry_index == 2


def test_two_runs_produce_the_same_result_hash() -> None:
    # given
    first = run(golden_strategy(), golden_bars())
    second = run(golden_strategy(), golden_bars())

    # when
    changed = run(golden_strategy(), golden_bars(), golden_config(fee_bps=150.0))

    # then
    assert first.result_hash() == second.result_hash()
    assert first.result_hash() != changed.result_hash()


def test_truncation_after_the_trade_leaves_the_first_eight_bars_identical() -> None:
    # given
    full = run(golden_strategy(), golden_bars())

    # when
    short = run(golden_strategy(), golden_bars()[:8])

    # then
    assert short.equity == full.equity[:8]
    assert short.trades == full.trades[:1]
    assert short.metrics.total_return == pytest.approx(
        (short.equity[-1].equity_usd - 10_000) / 10_000
    )


def test_truncating_mid_position_cannot_change_the_entry_or_earlier_equity() -> None:
    # given
    full = run(golden_strategy(), golden_bars())

    # when: the series stops on bar 4, while the position is still open
    short = run(golden_strategy(), golden_bars()[:5])

    # then: everything decided before the cut is identical
    assert short.equity == full.equity[:5]
    assert short.open_positions[0].entry_ts == full.trades[0].entry_ts == 1800
    assert short.open_positions[0].entry_price == pytest.approx(full.trades[0].entry_price)
    assert short.open_positions[0].quantity == pytest.approx(full.trades[0].quantity)


def test_a_window_that_ends_mid_position_is_marked_without_exit_costs() -> None:
    # given
    result = run(golden_strategy(), golden_bars()[:5])

    # when
    position = result.open_positions[0]

    # then: mark the last close of 11.80 without a sale
    assert not result.trades and position.mark_price == 11.80
    assert position.unrealised_pnl_usd == pytest.approx(170)
    assert result.metrics.forced_exit_count == 0
    assert result.metrics.fees_usd == pytest.approx(10.1)
    assert result.equity[-1].position_usd == pytest.approx(1180)
    assert result.equity[-1].cash_usd == pytest.approx(8979.9)


def test_a_bar_that_touches_stop_and_target_resolves_to_the_stop_and_is_counted() -> None:
    # given: a 2% stop and a 2% target, and one bar that touches both
    sized = strategy(
        above(0),
        stops={
            "stopLoss": {"type": "percent", "pct": 2},
            "takeProfit": {"type": "percent", "pct": 2},
        },
        sizing={"type": "fixedUsd", "usd": 1_000},
    )
    bars = [
        bar(0, 100, 100, 100, 100),
        bar(900, 100, 103, 97, 100),
    ]

    # when
    result = run(sized, bars, frictionless_config())

    # then
    assert result.ambiguous_bars == 1
    assert result.metrics.ambiguous_bars == 1
    assert len(result.trades) == 1
    assert result.trades[0].exit_reason is ExitReason.STOP_LOSS
    assert result.trades[0].exit_price == pytest.approx(98.0)


def test_a_gap_through_the_stop_fills_at_the_open_and_is_counted_as_a_breach() -> None:
    # given
    sized = strategy(
        above(0),
        stops={"stopLoss": {"type": "percent", "pct": 2}},
        sizing={"type": "fixedUsd", "usd": 1_000},
    )
    bars = [
        bar(0, 100, 100, 100, 100),
        bar(900, 100, 101, 99.5, 100.5),
        bar(1_800, 90, 95, 88, 92),
    ]

    # when
    result = run(sized, bars, frictionless_config())
    trade = result.trades[0]

    # then: the stop was 2% below the fill, and the open gapped through it
    assert trade.exit_reason is ExitReason.STOP_LOSS
    assert trade.exit_price == pytest.approx(90.0)
    assert trade.gap_loss_usd == pytest.approx(80.0)
    assert result.metrics.gap_loss_usd > 70
    assert result.metrics.risk_budget_breach_rate == pytest.approx(1.0)
    assert result.metrics.worst_budget_excess_usd is not None
    assert result.metrics.worst_budget_excess_usd > 0


def test_a_max_hold_exit_is_armed_on_the_close_and_filled_on_the_next_open() -> None:
    # given: entry at bar 1, a two-bar limit
    sized = strategy(above(0), stops={"maxHoldBars": 2}, sizing={"type": "fixedUsd", "usd": 1_000})
    bars = [bar(index * 900, 100, 100, 100, 100) for index in range(5)]

    # when
    result = run(sized, bars)

    # then
    assert result.trades[0].entry_index == 1
    assert result.trades[0].exit_reason is ExitReason.MAX_HOLD
    assert result.trades[0].exit_index == 4


def test_cash_never_goes_negative_under_an_adverse_sequence() -> None:
    # given: all-in sizing and a losing chop
    sized = strategy(
        above(90),
        exit_={"left": {"price": "close"}, "op": "<", "right": 90},
        sizing={"type": "pctEquity", "pct": 100},
    )
    closes = [100, 60] * 20
    bars = [bar(index * 900, close, close, close, close) for index, close in enumerate(closes)]
    config = BacktestConfig(
        costs=CostModel(fee_bps=100.0, base_slippage_bps=100.0, impact_bps=0.0),
        risk=RiskConfig(max_symbol_notional_pct=100),
    )

    # when
    result = run(sized, bars, config)

    # then
    assert all(point.cash_usd >= 0 for point in result.equity)
    assert all(point.equity_usd > 0 for point in result.equity)


def test_an_open_exit_is_not_refused_by_future_volume() -> None:
    # given: a position far larger than the exit bar's volume
    sized = strategy(above(0), exit_={"left": {"price": "close"}, "op": ">=", "right": 100})
    bars = [
        bar(0, 100, 100, 100, 100),
        bar(900, 100, 100, 100, 100),
        bar(1_800, 100, 100, 100, 100, v=100.0),
    ]

    # when
    result = run(sized, bars, BacktestConfig(costs=CostModel(fee_bps=0, network_fee_usd=0)))

    # then
    assert len(result.trades) == 1
    trade = result.trades[0]
    assert trade.exit_index == 2
    assert trade.participation_exceeded_usd == 0
    assert trade.exit_price == pytest.approx(99.9489905)


def test_entry_is_clamped_to_participation_cap_and_records_fraction() -> None:
    # given: 1,010 USD planned into a bar that traded 1,000 USD, so 50 USD of capacity
    sized = strategy(above(0), exit_=above(0))
    bars = [
        bar(0, 100, 100, 100, 100, v=1_000.0),
        bar(900, 100, 100, 100, 100),
        bar(1_800, 100, 100, 100, 100),
    ]

    # when
    result = run(sized, bars, frictionless_config())

    # then: the trade is the clamped size, and the plan is still on the record
    assert len(result.trades) == 1
    trade = result.trades[0]
    assert trade.entry_notional_usd == pytest.approx(50.0)
    assert trade.planned_notional_usd == pytest.approx(1_010.0)
    assert trade.filled_fraction == pytest.approx(50.0 / 1_010.0)
    assert result.metrics.plan_vs_fill_fraction == pytest.approx(50.0 / 1_010.0)

    fills = [
        record
        for record in result.intents
        if record.kind is IntentKind.ENTRY and record.stage is IntentStage.FILLED
    ]
    assert len(fills) == 1
    assert fills[0].approved_notional_usd == pytest.approx(1_010.0)
    assert fills[0].filled_fraction == pytest.approx(50.0 / 1_010.0)


def test_repricing_an_entry_never_fills_more_than_its_approved_notional() -> None:
    # #given sizing and execution reprice an impact-sensitive risk-percent entry
    sized = strategy(
        above(0),
        exit_=above(0),
        stops={"stopLoss": {"type": "percent", "pct": 2}, "maxHoldBars": 100},
        sizing={"type": "riskPct", "pct": 0.5},
    )
    bars = [bar(index * 900, 100, 100, 100, 100, v=100_000) for index in range(3)]
    config = BacktestConfig(costs=CostModel(impact_bps=10_000, base_slippage_bps=5))
    # #when
    result = run(sized, bars, config)
    # #then
    assert result.trades
    trade = result.trades[0]
    assert trade.planned_notional_usd is not None
    assert trade.entry_notional_usd == pytest.approx(trade.quantity * trade.entry_price)
    assert trade.entry_notional_usd <= trade.planned_notional_usd + 1e-9
    assert trade.entry_notional_usd <= config.costs.entry_capacity_usd(bars[1].v) + 1e-9
    assert trade.filled_fraction == pytest.approx(
        trade.entry_notional_usd / trade.planned_notional_usd
    )
    fill = next(
        record
        for record in result.intents
        if record.kind is IntentKind.ENTRY and record.stage is IntentStage.FILLED
    )
    assert fill.filled_fraction == pytest.approx(trade.filled_fraction)
    approved = next(row.decision for row in result.decisions if row.decision.approved)
    assert trade.planned_notional_usd == pytest.approx(approved.notional_usd)
    assert fill.approved_notional_usd == pytest.approx(approved.notional_usd)
    assert all(point.cash_usd >= 0 for point in result.equity)


def test_a_strategy_with_no_defined_risk_is_refused() -> None:
    # given
    naked = strategy(above(0), stops={})

    # when / then
    with pytest.raises(ValueError, match="defined risk"):
        run(naked, golden_bars())


def test_a_bar_with_no_volume_records_a_rejection_rather_than_a_fill() -> None:
    # given
    sized = strategy(above(0), sizing={"type": "fixedUsd", "usd": 1_000})
    bars = [bar(0, 100, 100, 100, 100, v=0.0), bar(900, 100, 100, 100, 100)]

    # when
    result = run(sized, bars)

    # then
    assert result.trades == ()
    assert result.decisions[0].decision.reason is SizingRejection.NO_VOLUME


def test_clamped_entry_below_min_notional_is_rejected() -> None:
    # given: a bar that traded 10 USD
    sized = strategy(above(0), sizing={"type": "fixedUsd", "usd": 1_000})
    bars = [bar(0, 100, 100, 100, 100, v=10.0), bar(900, 100, 100, 100, 100)]

    # when
    result = run(sized, bars)

    # then
    assert result.trades == ()
    assert result.decisions[0].decision.reason is SizingRejection.BELOW_MIN_NOTIONAL


def test_the_equity_curve_has_one_point_per_bar() -> None:
    # given
    result = run(golden_strategy(), golden_bars())

    # then
    assert len(result.equity) == len(golden_bars())
    assert result.bars == 20
    assert result.start_ts == 0
    assert result.end_ts == 19 * 900
