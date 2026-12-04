from __future__ import annotations

from collections.abc import Callable

import pytest

from strategy_lab.engine.costs import CostModel
from strategy_lab.risk import (
    RiskConfig,
    SizingDecision,
    SizingRejection,
    affordable_quantity,
    size_entry,
)
from strategy_lab.strategy.schema import (
    FixedUsdSizing,
    PercentEquitySizing,
    RiskPercentSizing,
    Sizing,
)


def zero_costs() -> CostModel:
    return CostModel(fee_bps=0.0, network_fee_usd=0.0, base_slippage_bps=0.0, impact_bps=0.0)


def costed() -> CostModel:
    return CostModel(fee_bps=30.0, network_fee_usd=0.02, base_slippage_bps=5.0, impact_bps=100.0)


def risk_intent(pct: float = 0.25) -> RiskPercentSizing:
    return RiskPercentSizing(type="riskPct", pct=pct)


def size(
    intent: Sizing,
    *,
    stop_distance: Callable[[float], float | None],
    volume: float = 1_000_000.0,
    cash: float = 10_000.0,
    equity: float = 10_000.0,
    open_price: float = 100.0,
    costs: CostModel | None = None,
    config: RiskConfig | None = None,
    drawdown_pct: float = 0.0,
) -> SizingDecision:
    return size_entry(
        intent,
        equity_usd=equity,
        cash_usd=cash,
        open_price=open_price,
        bar_volume_usd=volume,
        stop_distance=stop_distance,
        costs=costs or zero_costs(),
        config=config or RiskConfig(),
        drawdown_pct=drawdown_pct,
    )


def test_the_risk_budget_is_a_quarter_percent_of_equity() -> None:
    # given: 10,000 equity at 0.25% is a 25 USD budget, and a 5 USD stop distance
    decision = size(risk_intent(), stop_distance=lambda fill: 5.0)

    # then
    assert decision.approved is True
    assert decision.quantity == pytest.approx(5.0)
    assert decision.notional_usd == pytest.approx(500.0)
    assert decision.planned_risk_usd == pytest.approx(25.0)


def test_sizing_converges_in_two_passes() -> None:
    # given: real costs, so the second pass sees a different unit risk
    decision = size(risk_intent(), stop_distance=lambda fill: 5.0, costs=costed())

    # then
    assert decision.passes == 2
    assert decision.planned_risk_usd == pytest.approx(25.0, rel=0.02)


def test_size_rounds_down_to_the_token_increment() -> None:
    # given: an awkward quantity
    decision = size(risk_intent(), stop_distance=lambda fill: 3.0)

    # when
    steps = decision.quantity / 1e-9

    # then
    assert steps == pytest.approx(round(steps), abs=1e-6)
    assert decision.quantity <= 25.0 / 3.0 + 1e-9


def test_pct_equity_sizes_the_notional_not_the_risk() -> None:
    # given
    decision = size(PercentEquitySizing(type="pctEquity", pct=10), stop_distance=lambda fill: 5.0)

    # then
    assert decision.notional_usd == pytest.approx(1_000.0)


def test_fixed_usd_spends_exactly_the_stated_amount() -> None:
    # given
    decision = size(FixedUsdSizing(type="fixedUsd", usd=500), stop_distance=lambda fill: 5.0)

    # then
    assert decision.notional_usd == pytest.approx(500.0)


def test_the_per_symbol_cap_binds_before_cash_does() -> None:
    # given: 100% of equity but a 20% per-symbol limit
    decision = size(PercentEquitySizing(type="pctEquity", pct=100), stop_distance=lambda fill: 5.0)

    # then
    assert decision.symbol_capped is True
    assert decision.notional_usd == pytest.approx(2_000.0, rel=1e-6)


def test_a_size_larger_than_cash_is_cut_to_cash() -> None:
    # given: a 20,000 order against 10,000 of cash, with the symbol cap lifted
    config = RiskConfig(max_symbol_notional_pct=100)
    decision = size(
        FixedUsdSizing(type="fixedUsd", usd=20_000),
        stop_distance=lambda fill: 5.0,
        cash=10_000,
        config=config,
    )

    # then
    assert decision.cash_capped is True
    assert decision.notional_usd <= 10_000


def test_capacity_does_not_shrink_the_plan() -> None:
    # given: 500 USD into a bar that traded only 1,000 USD, so it could absorb 50
    decision = size(
        FixedUsdSizing(type="fixedUsd", usd=500), stop_distance=lambda fill: 5.0, volume=1_000
    )

    # then: the plan is approved whole; the engine clamps at the fill and records the fraction
    assert decision.approved is True
    assert decision.notional_usd == pytest.approx(500.0)


def test_a_plan_below_the_minimum_notional_is_rejected() -> None:
    # given: half a dollar, below the one dollar minimum
    decision = size(FixedUsdSizing(type="fixedUsd", usd=0.5), stop_distance=lambda fill: 5.0)

    # then
    assert decision.approved is False
    assert decision.reason is SizingRejection.BELOW_MIN_NOTIONAL


def test_a_bar_with_no_volume_is_rejected() -> None:
    # given / when
    decision = size(
        FixedUsdSizing(type="fixedUsd", usd=500), stop_distance=lambda fill: 5.0, volume=0
    )

    # then
    assert decision.reason is SizingRejection.NO_VOLUME


def test_risk_sizing_without_a_defined_stop_is_rejected() -> None:
    # given / when
    decision = size(risk_intent(), stop_distance=lambda fill: None)

    # then
    assert decision.reason is SizingRejection.UNDEFINED_RISK


def test_risk_sizing_with_a_zero_distance_is_rejected() -> None:
    # given / when
    decision = size(risk_intent(), stop_distance=lambda fill: 0.0)

    # then
    assert decision.reason is SizingRejection.ZERO_DISTANCE


def test_the_ladder_scales_the_budget_at_a_five_percent_drawdown() -> None:
    # given
    decision = size(risk_intent(), stop_distance=lambda fill: 5.0, drawdown_pct=5.0)

    # then: half of a 25 USD budget buys half the quantity
    assert decision.quantity == pytest.approx(2.5)
    assert decision.planned_risk_usd == pytest.approx(12.5)


def test_a_zero_ladder_multiplier_blocks_the_entry() -> None:
    # given
    decision = size(risk_intent(), stop_distance=lambda fill: 5.0, drawdown_pct=10.0)

    # then
    assert decision.approved is False
    assert decision.reason is SizingRejection.ZERO_BUDGET


def test_a_percent_stop_sizes_the_same_notional_at_any_price() -> None:
    # given: a 5% stop, so the budget buys the same notional at 10 or at 1,000
    low = size(risk_intent(), stop_distance=lambda fill: fill * 0.05, open_price=10.0)
    high = size(risk_intent(), stop_distance=lambda fill: fill * 0.05, open_price=1_000.0)

    # then
    assert low.notional_usd == pytest.approx(500.0, rel=1e-9)
    assert high.notional_usd == pytest.approx(500.0, rel=1e-9)


def test_a_negative_equity_is_a_programming_error() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="equity"):
        size(FixedUsdSizing(type="fixedUsd", usd=100), stop_distance=lambda fill: 1.0, equity=-1)


def test_a_quantity_is_trimmed_to_what_the_cash_can_pay_at_the_real_fill() -> None:
    # given: 100 units at a 100 USD fill needs 10,000 plus fees, but only 5,000 is held
    seen = affordable_quantity(
        100.0, cash_usd=5_000.0, fill_price=100.0, costs=costed(), config=RiskConfig()
    )

    # then: the 0.02 network fee and 30 bps of fee are reserved before the divide
    expected = (5_000.0 - 0.02) / (100.0 * 1.003)
    assert seen == pytest.approx(expected)
    assert seen <= expected


def test_an_affordable_quantity_is_left_alone() -> None:
    # given
    seen = affordable_quantity(
        10.0, cash_usd=10_000.0, fill_price=100.0, costs=costed(), config=RiskConfig()
    )

    # then
    assert seen == 10.0


def test_no_cash_means_no_quantity() -> None:
    # given / when
    seen = affordable_quantity(
        10.0, cash_usd=0.0, fill_price=100.0, costs=costed(), config=RiskConfig()
    )

    # then
    assert seen == 0.0
