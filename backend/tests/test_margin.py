"""Simulated margin: leverage, shorts, financing and liquidation.

Spot is the baseline. These tests pin three things about margin: at 1x, long
only, it must reproduce the spot result exactly; a leveraged long or a short
must move cash by the signed amount the arithmetic says; and a breach of
maintenance must liquidate at the bar's adverse extreme rather than quietly
letting equity go negative. Nothing here reaches a real venue: the account is
synthetic, marked against the pool's own candles.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

import pytest

from helpers import simple_strategy, trending_bars
from strategy_lab.engine.costs import CostModel
from strategy_lab.engine.loop import BacktestConfig, PoolSpec, run_backtest, run_portfolio
from strategy_lab.engine.types import ExitReason, PositionSide
from strategy_lab.ingest.models import Candle
from strategy_lab.risk import RiskConfig, SizingRejection
from strategy_lab.risk.config import MarketMode
from strategy_lab.strategy.schema import Strategy

FRICTIONLESS = CostModel(fee_bps=0.0, network_fee_usd=0.0, base_slippage_bps=0.0, impact_bps=0.0)
ONE_PERCENT = CostModel(fee_bps=100.0, network_fee_usd=0.0, base_slippage_bps=100.0, impact_bps=0.0)


def bar(ts: int, o: float, h: float, low: float, c: float, v: float = 1_000_000.0) -> Candle:
    return Candle(ts=ts, o=o, h=h, l=low, c=c, v=v)


def margin_config(**risk_overrides: Any) -> BacktestConfig:
    risk: dict[str, Any] = {
        "market_mode": MarketMode.MARGIN,
        "max_leverage": 3.0,
        "allow_short": True,
        "borrow_rate_bps_per_day": 0.0,
        "max_symbol_notional_pct": 100.0,
    }
    risk.update(risk_overrides)
    return BacktestConfig(initial_equity_usd=1_000.0, costs=FRICTIONLESS, risk=RiskConfig(**risk))


def long_strategy(*, usd: float = 1_000.0) -> Strategy:
    return Strategy.model_validate(
        {
            "name": "margin long",
            "baseTimeframe": "15m",
            "entry": {"left": {"price": "close"}, "op": ">", "right": 10},
            "exit": {"left": {"price": "close"}, "op": ">", "right": 12},
            "stops": {"maxHoldBars": 100},
            "sizing": {"type": "fixedUsd", "usd": usd},
        }
    )


def short_strategy(*, usd: float = 1_000.0) -> Strategy:
    return Strategy.model_validate(
        {
            "name": "margin short",
            "baseTimeframe": "15m",
            "entry": {"left": {"price": "close"}, "op": ">", "right": 100},
            "shortEntry": {"left": {"price": "close"}, "op": "<", "right": 9},
            "exit": {"left": {"price": "close"}, "op": "<", "right": 8},
            "stops": {"maxHoldBars": 100},
            "sizing": {"type": "fixedUsd", "usd": usd},
        }
    )


def rising_bars() -> list[Candle]:
    """Ten to twelve and a bit, then a tail low enough not to re-enter."""
    rows = [
        (10.0, 10.2, 9.8, 10.0),
        (10.0, 10.5, 9.9, 10.4),
        (10.4, 10.6, 10.0, 10.5),
        (10.5, 11.5, 10.4, 11.2),
        (11.2, 12.5, 11.1, 12.1),
        (12.1, 12.3, 9.4, 9.5),
    ]
    rows += [(9.5, 9.6, 9.4, 9.5)] * 4
    return [bar(index * 900, *row) for index, row in enumerate(rows)]


def falling_bars() -> list[Candle]:
    """Ten to eight and a half, down to seven and a half, then back above nine."""
    rows = [
        (10.0, 10.2, 9.8, 10.0),
        (10.0, 10.1, 8.4, 8.5),
        (8.5, 8.6, 8.0, 8.2),
        (8.2, 8.3, 7.4, 8.1),
        (8.1, 8.2, 7.2, 7.5),
        (7.5, 9.6, 7.4, 9.5),
    ]
    rows += [(9.5, 9.6, 9.4, 9.5)] * 4
    return [bar(index * 900, *row) for index, row in enumerate(rows)]


def test_margin_at_one_x_long_only_reproduces_spot_exactly() -> None:
    # given: the same strategy and bars, once in spot and once in margin at 1x
    spot = BacktestConfig(
        initial_equity_usd=10_000.0,
        costs=ONE_PERCENT,
    )
    margin = BacktestConfig(
        initial_equity_usd=10_000.0,
        costs=ONE_PERCENT,
        risk=RiskConfig(market_mode=MarketMode.MARGIN, max_leverage=1.0, allow_short=True),
    )

    # when
    spot_result = run_backtest(simple_strategy(), trending_bars(), pool_id="pool-1", config=spot)
    margin_result = run_backtest(
        simple_strategy(), trending_bars(), pool_id="pool-1", config=margin
    )

    # then: every decision, fill and equity point is identical. The result hash
    # differs only because the risk profile itself is part of the manifest.
    assert [asdict(trade) for trade in margin_result.trades] == [
        asdict(trade) for trade in spot_result.trades
    ]
    assert [asdict(point) for point in margin_result.equity] == [
        asdict(point) for point in spot_result.equity
    ]
    assert [asdict(item) for item in margin_result.decisions] == [
        asdict(item) for item in spot_result.decisions
    ]
    assert [asdict(item) for item in margin_result.intents] == [
        asdict(item) for item in spot_result.intents
    ]
    assert margin_result.metrics.financing_usd == 0.0
    assert margin_result.metrics.liquidation_count == 0


def test_a_leveraged_long_borrows_quote_and_can_hold_negative_cash() -> None:
    # given: 1,000 equity, 3x, and a 4,000 USD plan that leverage clamps to 3,000
    result = run_backtest(
        long_strategy(usd=4_000.0),
        rising_bars(),
        pool_id="pool-1",
        config=margin_config(),
    )

    # then: the plan is trimmed to the leverage cap and the fill records it
    assert len(result.trades) == 1
    trade = result.trades[0]
    assert trade.side is PositionSide.LONG
    assert trade.entry_price == pytest.approx(10.4)
    assert trade.quantity == pytest.approx(3_000.0 / 10.4)
    assert trade.entry_notional_usd == pytest.approx(3_000.0)
    # The leverage cap is a sizing decision, so the plan and the fill agree;
    # filled_fraction measures the bar's capacity, not the leverage limit.
    assert trade.filled_fraction == pytest.approx(1.0)
    assert trade.exit_price == pytest.approx(12.1)
    assert trade.pnl_usd == pytest.approx((12.1 - 10.4) * (3_000.0 / 10.4))

    # and: cash went negative at entry, because the quote was borrowed
    assert result.equity[2].cash_usd == pytest.approx(-2_000.0)
    assert result.equity[2].equity_usd == pytest.approx(-2_000.0 + (3_000.0 / 10.4) * 10.5)
    assert result.equity[-1].cash_usd == pytest.approx(1_000.0 + trade.pnl_usd)


def test_a_short_sells_borrowed_base_and_profits_as_price_falls() -> None:
    # given
    result = run_backtest(
        short_strategy(),
        falling_bars(),
        pool_id="pool-1",
        config=margin_config(),
    )

    # then: a short enters by selling and covers lower
    assert len(result.trades) == 1
    trade = result.trades[0]
    assert trade.side is PositionSide.SHORT
    assert trade.entry_price == pytest.approx(8.5)
    assert trade.exit_price == pytest.approx(7.5)
    assert trade.quantity == pytest.approx(1_000.0 / 8.5)
    assert trade.pnl_usd == pytest.approx((8.5 - 7.5) * (1_000.0 / 8.5))

    # and: the sale added cash, and covering paid it back
    assert result.equity[2].cash_usd == pytest.approx(2_000.0)
    assert result.equity[2].equity_usd == pytest.approx(2_000.0 - (1_000.0 / 8.5) * 8.2)
    assert result.equity[-1].cash_usd == pytest.approx(1_000.0 + trade.pnl_usd)


def test_financing_is_charged_on_the_borrowed_quote_for_each_bar_held() -> None:
    # given: 10 bps a day on the 2,000 USD borrowed, held for three 15m bars
    result = run_backtest(
        long_strategy(usd=4_000.0),
        rising_bars(),
        pool_id="pool-1",
        config=margin_config(borrow_rate_bps_per_day=10.0),
    )

    # then: three bars at 2,000 * 0.001 * (900 / 86,400)
    expected = 3 * 2_000.0 * 0.001 * (900 / 86_400)
    trade = result.trades[0]
    assert trade.financing_usd == pytest.approx(expected)
    assert trade.pnl_usd == pytest.approx((12.1 - 10.4) * (3_000.0 / 10.4) - expected)
    assert result.metrics.financing_usd == pytest.approx(expected)


def test_a_maintenance_breach_liquidates_at_the_adverse_extreme() -> None:
    # given: a 3x long, and a bar whose low takes equity under maintenance
    rows = [
        (10.0, 10.2, 9.8, 10.0),
        (10.0, 10.5, 9.9, 10.4),
        (10.4, 10.6, 9.9, 10.5),
        (10.0, 10.1, 6.0, 6.2),
    ]
    rows += [(6.2, 6.3, 6.1, 6.2)] * 4
    bars = [bar(index * 900, *row) for index, row in enumerate(rows)]

    # when
    result = run_backtest(
        long_strategy(usd=4_000.0),
        bars,
        pool_id="pool-1",
        config=margin_config(liquidation_fee_bps=50.0),
    )

    # then: the position is closed at the low, and the fee is charged
    assert len(result.trades) == 1
    trade = result.trades[0]
    quantity = 3_000.0 / 10.4
    exit_notional = quantity * 6.0
    liquidation_fee = exit_notional * 50.0 / 10_000
    assert trade.exit_reason is ExitReason.LIQUIDATION
    assert trade.exit_price == pytest.approx(6.0)
    assert trade.fees_usd == pytest.approx(liquidation_fee)
    assert trade.pnl_usd == pytest.approx(exit_notional - 3_000.0 - liquidation_fee)
    assert result.metrics.liquidation_count == 1
    assert result.equity[-1].cash_usd == pytest.approx(-277.8846, rel=1e-4)


def test_a_short_entry_is_refused_in_spot_before_any_bar() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="spot-only"):
        run_backtest(short_strategy(), falling_bars(), pool_id="pool-1")


def test_a_short_entry_is_refused_when_the_profile_forbids_shorts() -> None:
    # given: margin, but shorts are off
    config = margin_config(allow_short=False)

    # when / then
    with pytest.raises(ValueError, match="forbids shorts"):
        run_backtest(short_strategy(), falling_bars(), pool_id="pool-1", config=config)


def test_the_leverage_ceiling_is_forty_and_enforced() -> None:
    # given / when / then: 40 is allowed, 41 is not
    assert RiskConfig(market_mode=MarketMode.MARGIN, max_leverage=40.0).max_leverage == 40.0
    with pytest.raises(ValueError, match="ceiling"):
        RiskConfig(market_mode=MarketMode.MARGIN, max_leverage=41.0)


def test_long_and_short_signals_on_one_close_take_no_position() -> None:
    # given: both sides true for any close between nine and eleven
    strategy = Strategy.model_validate(
        {
            "name": "both sides",
            "baseTimeframe": "15m",
            "entry": {"left": {"price": "close"}, "op": ">", "right": 0},
            "shortEntry": {"left": {"price": "close"}, "op": "<", "right": 100},
            "stops": {"maxHoldBars": 100},
            "sizing": {"type": "fixedUsd", "usd": 1_000},
        }
    )

    # when
    result = run_backtest(strategy, rising_bars(), pool_id="pool-1", config=margin_config())

    # then: no trade, and the conflict is a recorded refusal rather than a guess
    assert not result.trades
    assert any(
        decision.decision.reason is SizingRejection.CONFLICTING_SIGNAL
        for decision in result.decisions
    )


def test_cover_prices_pay_impact_in_the_adverse_direction() -> None:
    # given
    costs = CostModel(
        fee_bps=0.0,
        network_fee_usd=0.0,
        base_slippage_bps=100.0,
        impact_bps=0.0,
        dead_pool_haircut=0.1,
    )

    # when / then: a sale receives less than the reference, a cover pays more
    assert costs.sell_price(10.0, 1_000.0, 1_000_000.0) == pytest.approx(9.9)
    assert costs.cover_price(10.0, 1_000.0, 1_000_000.0) == pytest.approx(10.1)
    assert costs.forced_cover_price(10.0, 1_000.0, 1_000_000.0) == pytest.approx(11.11)


def test_margin_at_one_x_reproduces_the_spot_portfolio_exactly() -> None:
    # given: two pools and one cash account, once in spot and once in margin
    pools = [
        PoolSpec(pool_id="pool-a", candles=tuple(trending_bars())),
        PoolSpec(pool_id="pool-b", candles=tuple(trending_bars())),
    ]
    spot = BacktestConfig(risk=RiskConfig(max_positions=5))
    margin = BacktestConfig(
        risk=RiskConfig(
            market_mode=MarketMode.MARGIN,
            max_leverage=1.0,
            allow_short=True,
            max_positions=5,
        )
    )

    # when
    spot_result = run_portfolio(simple_strategy(), pools, config=spot)
    margin_result = run_portfolio(simple_strategy(), pools, config=margin)

    # then: every fill and equity point is identical, as it is for one pool
    assert [asdict(trade) for trade in margin_result.trades] == [
        asdict(trade) for trade in spot_result.trades
    ]
    assert [asdict(point) for point in margin_result.equity] == [
        asdict(point) for point in spot_result.equity
    ]
    assert [asdict(item) for item in margin_result.decisions] == [
        asdict(item) for item in spot_result.decisions
    ]


def test_a_second_entry_does_not_borrow_the_first_entrys_deficit_again() -> None:
    # given: two equal pools, 1,500 USD each, on 1,000 of equity at 3x.
    # The first entry borrows 500; the second must borrow 1,500, not 2,000.
    flat = tuple(bar(index * 900, 10.0, 10.05, 9.95, 10.0) for index in range(7))
    pools = [
        PoolSpec(pool_id="pool-a", candles=flat),
        PoolSpec(pool_id="pool-b", candles=flat),
    ]
    strategy = Strategy.model_validate(
        {
            "name": "hold two",
            "baseTimeframe": "15m",
            "entry": {"left": {"price": "close"}, "op": ">", "right": 5},
            "stops": {"maxHoldBars": 100},
            "sizing": {"type": "fixedUsd", "usd": 1_500},
        }
    )
    config = BacktestConfig(
        initial_equity_usd=1_000.0,
        costs=FRICTIONLESS,
        risk=RiskConfig(
            market_mode=MarketMode.MARGIN,
            max_leverage=3.0,
            allow_short=True,
            max_symbol_notional_pct=100.0,
            borrow_rate_bps_per_day=10.0,
        ),
    )

    # when
    result = run_portfolio(strategy, pools, config=config)

    # then: both enter at bar one and are charged on their own borrowing alone
    per_bar = 0.001 * (900 / 86_400)
    held_bars = len(flat) - 1
    assert result.trades == ()
    by_pool = {position.pool_id: position for position in result.open_positions}
    assert by_pool["pool-a"].financing_usd == pytest.approx(500.0 * per_bar * held_bars)
    assert by_pool["pool-b"].financing_usd == pytest.approx(1_500.0 * per_bar * held_bars)
    # and: on flat prices the only loss is carry, so the two borrows are the whole
    # of it; a double count would show up here as well as in the per-pool figure
    total_financing = 2_000.0 * per_bar * held_bars
    assert result.metrics.financing_usd == pytest.approx(total_financing)
    assert result.equity[-1].equity_usd == pytest.approx(1_000.0 - total_financing)
