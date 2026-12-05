from __future__ import annotations

import pytest

from helpers import simple_strategy, trending_bars
from strategy_lab.engine.costs import CostModel
from strategy_lab.engine.loop import BacktestConfig, BacktestResult, run_backtest
from strategy_lab.engine.sensitivity import cost_sensitivity, sensitivity_document


def test_scaling_doubles_every_per_unit_cost() -> None:
    # given
    costs = CostModel(fee_bps=30.0, network_fee_usd=0.02, base_slippage_bps=5.0, impact_bps=100.0)

    # when
    doubled = costs.scaled(2.0)

    # then
    assert doubled.fee_bps == 60.0
    assert doubled.network_fee_usd == pytest.approx(0.04)
    assert doubled.base_slippage_bps == 10.0
    assert doubled.impact_bps == 200.0


def test_scaling_leaves_structural_limits_alone() -> None:
    # given: the cap decides which orders exist, not what they cost
    costs = CostModel(max_participation=0.05, dead_pool_haircut=0.1, liquidity_usd=50_000.0)

    # when
    doubled = costs.scaled(2.0)

    # then
    assert doubled.max_participation == 0.05
    assert doubled.dead_pool_haircut == 0.1
    assert doubled.liquidity_usd == 50_000.0


def test_a_non_positive_multiplier_is_refused() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="positive"):
        CostModel().scaled(0.0)


def _run(costs: CostModel) -> BacktestResult:
    return run_backtest(
        simple_strategy(),
        trending_bars(),
        pool_id="pool-1",
        config=BacktestConfig(costs=costs),
    )


def test_the_first_row_is_the_run_itself() -> None:
    # given
    costs = CostModel()
    base = _run(costs)

    # when
    rows = cost_sensitivity(_run, costs)

    # then: the 1x replay is a determinism check on the whole engine
    assert rows[0].multiplier == 1.0
    assert rows[0].result_hash == base.result_hash()


def test_higher_costs_never_improve_a_run_with_trades() -> None:
    # given
    costs = CostModel()

    # when
    rows = cost_sensitivity(_run, costs, (1.0, 2.0))

    # then
    assert rows[0].trade_count > 0
    assert rows[1].fees_usd >= rows[0].fees_usd
    assert rows[1].total_return < rows[0].total_return


def test_the_document_lists_the_multipliers_and_the_rows_in_order() -> None:
    # given / when
    rows = cost_sensitivity(_run, CostModel(), (1.0, 2.0, 3.0))
    document = sensitivity_document(rows)

    # then
    assert document["multipliers"] == [1.0, 2.0, 3.0]
    assert [row["multiplier"] for row in document["runs"]] == [1.0, 2.0, 3.0]
