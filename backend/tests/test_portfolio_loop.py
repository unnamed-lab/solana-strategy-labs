"""The portfolio loop: many pools, one cash balance, one marked curve.

The single-pool tests in `test_loop.py` pin the bar order. These pin what is
different when several pools share an account: the merged timeline, the total
order the allocator imposes, and the fact that reversing the input list cannot
change a single number.
"""

from __future__ import annotations

import pytest

from helpers import bar, simple_strategy, trending_bars
from strategy_lab.engine.allocate import AllocationConfig, AllocationPolicy
from strategy_lab.engine.decisions import TerminalReason
from strategy_lab.engine.loop import BacktestConfig, PoolSpec, run_portfolio
from strategy_lab.ingest.models import Candle
from strategy_lab.risk.config import RiskConfig
from strategy_lab.risk.portfolio import PortfolioConstraint


def two_pools(*, offset: int = 0) -> list[PoolSpec]:
    return [
        PoolSpec(pool_id="pool-a", candles=tuple(trending_bars())),
        PoolSpec(
            pool_id="pool-b",
            candles=tuple(
                Candle(
                    ts=candle.ts + offset,
                    o=candle.o,
                    h=candle.h,
                    l=candle.l,
                    c=candle.c,
                    v=candle.v,
                )
                for candle in trending_bars()
            ),
        ),
    ]


def test_two_pools_share_one_cash_balance_and_one_curve() -> None:
    # given: two pools with the same bars, so both signal on the same bar
    strategy = simple_strategy()
    config = BacktestConfig(risk=RiskConfig(max_positions=5))

    # when
    result = run_portfolio(strategy, two_pools(), config=config)

    # then: one trade each, one curve over the twenty distinct timestamps
    assert result.pool_id == "portfolio"
    assert result.pool_ids == ("pool-a", "pool-b")
    assert len(result.trades) == 2
    assert {trade.pool_id for trade in result.trades} == {"pool-a", "pool-b"}
    assert len(result.equity) == len(trending_bars())
    assert result.bars == len(trending_bars())

    # and: the last point reconciles cash plus marked positions, with nothing open
    last = result.equity[-1]
    assert last.position_usd == 0.0
    assert last.equity_usd == pytest.approx(last.cash_usd)
    assert last.cash_usd > 0.0


def test_the_same_inputs_produce_the_same_hash() -> None:
    # given
    strategy = simple_strategy()
    config = BacktestConfig(risk=RiskConfig(max_positions=5))

    # when
    first = run_portfolio(strategy, two_pools(), config=config)
    second = run_portfolio(strategy, two_pools(), config=config)

    # then
    assert first.result_hash() == second.result_hash()


def test_pool_order_cannot_change_the_result() -> None:
    # given: the same two pools, declared in the opposite order
    strategy = simple_strategy()
    config = BacktestConfig(risk=RiskConfig(max_positions=5))
    pools = two_pools()

    # when
    forward = run_portfolio(strategy, pools, config=config)
    backward = run_portfolio(strategy, list(reversed(pools)), config=config)

    # then: the allocator's total order makes the input order irrelevant
    assert forward.result_hash() == backward.result_hash()


def test_equal_weight_does_read_the_declared_order() -> None:
    # given: a policy that exists to honour the caller's order
    strategy = simple_strategy()
    config = BacktestConfig(risk=RiskConfig(max_positions=1))
    allocation = AllocationConfig(policy=AllocationPolicy.EQUAL_WEIGHT)

    # when
    forward = run_portfolio(strategy, two_pools(), config=config, allocation=allocation)
    backward = run_portfolio(
        strategy, list(reversed(two_pools())), config=config, allocation=allocation
    )

    # then: the first declared pool wins the single slot, whichever order that is
    assert forward.allocation[0].pool_id == "pool-a"
    assert backward.allocation[0].pool_id == "pool-b"
    assert forward.result_hash() != backward.result_hash()


def test_a_refused_entry_is_recorded_in_the_ledger() -> None:
    # given: one slot and two pools due on the same bar
    strategy = simple_strategy()
    config = BacktestConfig(risk=RiskConfig(max_positions=1))

    # when
    result = run_portfolio(strategy, two_pools(), config=config)

    # then: the allocator took one and refused the other on a portfolio-wide limit
    first = result.allocation[0]
    second = result.allocation[1]
    assert first.taken is True
    assert second.taken is False
    assert second.constraint is PortfolioConstraint.MAX_POSITIONS

    refused = [
        intent for intent in result.intents if intent.reason is TerminalReason.REJECTED_CAPITAL
    ]
    assert refused, "a refused entry must leave a decided row in the ledger"
    assert refused[0].pool_id == second.pool_id


def test_a_pool_that_ends_mid_position_keeps_its_mark() -> None:
    # given: one pool whose data stops while the position is still open
    strategy = simple_strategy()
    truncated = PoolSpec(pool_id="pool-a", candles=tuple(trending_bars()[:4]))

    # when
    result = run_portfolio(strategy, [truncated])

    # then
    assert result.trades == () and len(result.open_positions) == 1
    assert result.terminal[0].reason == "windowEnd"
    assert result.equity[-1].position_usd == result.open_positions[0].notional_usd > 0


def test_a_gap_on_one_pool_does_not_shift_another_pool_bar() -> None:
    # given: pool B is missing one timestamp
    strategy = simple_strategy()
    config = BacktestConfig(risk=RiskConfig(max_positions=5))
    bars_a = list(trending_bars())
    bars_b = [candle for candle in trending_bars() if candle.ts != 4_500]
    pools = [
        PoolSpec(pool_id="pool-a", candles=tuple(bars_a)),
        PoolSpec(pool_id="pool-b", candles=tuple(bars_b)),
    ]

    # when
    result = run_portfolio(strategy, pools, config=config)

    # then: the curve keeps the union of timestamps, and B is marked at its last close
    assert [point.ts for point in result.equity] == [candle.ts for candle in bars_a]
    assert len(result.equity) == len(bars_a)


def test_a_portfolio_needs_at_least_one_pool() -> None:
    with pytest.raises(ValueError, match="at least one pool"):
        run_portfolio(simple_strategy(), [])


def test_the_same_pool_cannot_appear_twice() -> None:
    pool = PoolSpec(pool_id="pool-a", candles=tuple(trending_bars()))
    with pytest.raises(ValueError, match="appears twice"):
        run_portfolio(simple_strategy(), [pool, pool])


def test_a_pool_with_no_bars_is_refused() -> None:
    with pytest.raises(ValueError, match="has no bars"):
        run_portfolio(simple_strategy(), [PoolSpec(pool_id="pool-a", candles=())])


def test_a_pool_error_names_the_pool() -> None:
    # given: bars whose timestamps go backwards
    broken = [bar(900, 1.0, 1.0, 1.0, 1.0), bar(0, 1.0, 1.0, 1.0, 1.0)]
    with pytest.raises(ValueError, match="pool-b: "):
        run_portfolio(
            simple_strategy(),
            [PoolSpec(pool_id="pool-b", candles=tuple(broken))],
        )
