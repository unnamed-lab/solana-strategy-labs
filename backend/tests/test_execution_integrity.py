"""Synthetic spot scenarios, including the audit's exact 0.8.1 failures."""

import math
from dataclasses import replace

import pytest

from strategy_lab.engine.costs import CostModel, OrderRejected, SlippageModel
from strategy_lab.engine.decisions import TerminalReason
from strategy_lab.engine.loop import BacktestConfig, PoolSpec, run_portfolio
from strategy_lab.engine.report import result_payload
from strategy_lab.engine.splits import split_report
from test_loop import above, bar, golden_bars, golden_strategy, run, strategy


@pytest.mark.parametrize("volume", [0, 1e-300, 0.1, 1999, math.nan, math.inf, -1])
def test_sale_requires_support_for_the_whole_order(volume: float) -> None:
    with pytest.raises(OrderRejected):
        CostModel().sell_price(100, 100, volume)


@pytest.mark.parametrize("price", [1e-12, 1, 100, 1e20])
@pytest.mark.parametrize("size", [1e-8, 100, 1e15])
@pytest.mark.parametrize("impact", [0, 100, 10000, 1e200])
def test_quote_domain(price: float, size: float, impact: float) -> None:
    costs = CostModel(impact_bps=impact)
    if impact > 1e5:
        with pytest.raises(OrderRejected):
            costs.sell_price(price, size, 20 * size)
        return
    sale = costs.sell_price(price, size, 20 * size)
    assert 0 < sale <= price <= costs.buy_price(price, size, 20 * size)
    assert math.isfinite(costs.fee_usd(size * sale / price))


@pytest.mark.parametrize("bad", [0, -1, math.inf, math.nan])
def test_bad_inputs_are_never_fills(bad: float) -> None:
    with pytest.raises(OrderRejected):
        CostModel().sell_price(bad, 10, 10000)
    with pytest.raises(OrderRejected):
        CostModel().sell_price(10, bad, 10000)
    with pytest.raises(ValueError):
        CostModel(slippage_model=SlippageModel.CPMM_LIQUIDITY, liquidity_usd=bad)


def test_cpmm_sale_consumes_base_against_balanced_quote_reserve() -> None:
    # 10 base * $1000 quote. Selling one token leaves 11 base and $10000/11.
    model = CostModel(
        slippage_model=SlippageModel.CPMM_LIQUIDITY, liquidity_usd=2000, base_slippage_bps=0
    )
    assert model.sell_price(100, 100, 1) == pytest.approx(1000 - 10000 / 11)
    assert model.cover_price(100, 100, 1) == pytest.approx(10000 / 9 - 1000)


@pytest.mark.parametrize("index", [2, 6])
@pytest.mark.parametrize("volume", [0, 0.1, 1000])
def test_next_open_ignores_completed_fill_bar_volume(index: int, volume: float) -> None:
    # #given 0.8.1 ended at -136983.51 for (6, .1), or bought 4.995 units for (2, 1000).
    config = BacktestConfig(costs=CostModel(network_fee_usd=0))
    bars = golden_bars()
    original = run(golden_strategy(), bars, config)
    bars[index] = replace(bars[index], v=volume)
    # #when
    changed = run(golden_strategy(), bars, config)
    portfolio = run_portfolio(golden_strategy(), [PoolSpec("pool-1", tuple(bars))], config=config)
    # #then
    for result in (changed, portfolio):
        assert result.decisions == original.decisions
        assert result.trades == original.trades
        assert result.trades[0].entry_ts == 1800
        assert result.trades[0].quantity == pytest.approx(100.948506167)
        assert result.equity[-1].cash_usd == pytest.approx(10194.099423376)


@pytest.mark.parametrize("volume", [0, 0.1, 1e-12])
def test_thin_prior_bar_retains_inventory_and_rejects_exit_once(volume: float) -> None:
    bars = golden_bars()[:7]
    bars[5] = replace(bars[5], v=volume)
    result = run(golden_strategy(), bars, BacktestConfig())
    assert not result.trades
    assert result.equity[-1].cash_usd == result.equity[2].cash_usd
    assert result.equity[-1].position_usd == pytest.approx(100.948506167 * 9.9)
    assert [r.reason for r in result.intents if r.reason] == [
        TerminalReason.FILLED,
        TerminalReason.UNFILLED_LIQUIDITY,
    ]


@pytest.mark.parametrize(("fee", "flat"), [(0, 0), (30, 0.02), (100, 1), (9999, 5)])
def test_spot_cash_reconciles_to_fills(fee: float, flat: float) -> None:
    config = BacktestConfig(costs=CostModel(fee_bps=fee, network_fee_usd=flat))
    result = run(golden_strategy(), golden_bars(), config)
    for point in result.equity:
        assert point.cash_usd >= 0
        assert point.equity_usd == pytest.approx(point.cash_usd + point.position_usd)
    fills = [i for i in result.intents if i.reason is TerminalReason.FILLED]
    assert len(fills) == len({f.intent_id for f in fills})
    assert result.metrics.fees_usd == pytest.approx(sum(f.fees_usd for f in fills))
    assert result.metrics.slippage_usd == pytest.approx(sum(f.slippage_usd for f in fills))
    for trade in result.trades:
        assert 0 < trade.exit_price <= 12 and trade.quantity > 0
        assert trade.pnl_usd == pytest.approx(result.equity[-1].cash_usd - 10000)


def test_tiny_sale_cannot_charge_more_than_it_releases() -> None:
    bars = [bar(i * 900, p, p, p, p) for i, p in enumerate([100, 100, 1e-6])]
    result = run(strategy(above(0), exit_=above(0)), bars, BacktestConfig())
    assert result.equity[-1].cash_usd == result.equity[1].cash_usd
    assert not result.trades and result.open_positions[0].quantity > 0


def test_duplicate_or_overlapping_candles_are_rejected() -> None:
    bars = golden_bars()
    for ts in (0, 899):
        with pytest.raises(ValueError):
            run(golden_strategy(), [bars[0], replace(bars[1], ts=ts)])


def test_marked_window_report_and_split_costs_reconcile() -> None:
    result = run(golden_strategy(), golden_bars()[:5])
    payload = result_payload(result)
    assert payload["terminal"][0]["reason"] == "windowEnd"
    assert payload["realised_pnl_usd"] == 0
    assert payload["open_positions"][0]["mark_ts"] == 3600
    assert payload["open_positions"][0]["quantity"] == pytest.approx(100)
    assert payload["net_pnl_usd"] == pytest.approx(159.9)
    assert sum(s["fees_usd"] for s in split_report(result)["segments"]) == pytest.approx(10.1)


def test_gaps_and_early_coverage_end_are_not_pool_death() -> None:
    bars = golden_bars()
    result = run_portfolio(
        golden_strategy(),
        [
            PoolSpec("a", tuple(bars[:5])),
            PoolSpec("b", tuple(bars[:2] + bars[3:])),
        ],
    )
    a, b = result_payload(result)["terminal"]
    assert a["reason"] == "coverageEnd"
    assert b["reason"] == "windowEnd" and b["missing_intervals"] == 1
    assert result.decisions[1].decision.approved is False


@pytest.mark.parametrize("reason", ["confirmedTermination", "sourceFailure", "coverageEnd"])
def test_explicit_terminal_evidence_is_not_sale_proceeds(reason: str) -> None:
    from strategy_lab.engine.types import TerminalEvidence

    ending = TerminalEvidence("pool-1", reason, "synthetic source record #17")
    result = run(golden_strategy(), golden_bars()[:5], BacktestConfig(endings=(ending,)))
    assert result.terminal[0].reason == reason
    assert not result.trades and result.open_positions[0].quantity > 0
    ordinary = run(golden_strategy(), golden_bars()[:5], BacktestConfig())
    assert result.result_hash() != ordinary.result_hash()
    with pytest.raises(ValueError):
        TerminalEvidence("pool-1", reason, "")


def test_increment_rounding_never_relaxes_capacity() -> None:
    from strategy_lab.risk.sizing import round_down_to_increment

    assert round_down_to_increment(2000, 1e-9) == 2000


def test_gap_stop_precedes_a_later_target_even_under_target_first() -> None:
    from strategy_lab.risk.config import AmbiguousBarPolicy, RiskConfig
    from test_loop import frictionless_config

    doc = strategy(
        above(0),
        stops={
            "stopLoss": {"type": "percent", "pct": 10},
            "takeProfit": {"type": "percent", "pct": 10},
        },
    )
    config = replace(
        frictionless_config(), risk=RiskConfig(ambiguous_bar_policy=AmbiguousBarPolicy.TARGET_FIRST)
    )
    for high in (100, 111):
        bars = [
            bar(0, 100, 100, 100, 100),
            bar(900, 100, 100, 100, 100),
            bar(1800, 80, high, 79, 100),
        ]
        assert run(doc, bars, config).trades[0].exit_price == 80


def test_unfillable_margin_liquidation_cannot_disappear_after_recovery() -> None:
    from test_margin import margin_config, short_strategy

    bars = [
        bar(0, 8, 8, 8, 8),
        bar(900, 100, 100, 100, 100, 20000),
        bar(1800, 100, 200, 100, 100),
        bar(2700, 100, 100, 100, 100),
    ]
    config = margin_config()
    doc = short_strategy()
    portfolio = run_portfolio(doc, [PoolSpec("a", tuple(bars))], config=config)
    for result in (run(doc, bars, config), portfolio):
        assert result.terminal[0].unfilled_exits == 1
        assert len(result.trades) == 1 and result.trades[0].exit_ts == 2700
        assert result.trades[0].exit_reason == "liquidation"
        assert result.metrics.fees_usd == pytest.approx(5)
        assert result.equity[-1].cash_usd == pytest.approx(995)


def test_extreme_fees_refuse_entry_before_posting_cash() -> None:
    from test_margin import margin_config

    config = replace(margin_config(), costs=CostModel(fee_bps=1e308))
    result = run(golden_strategy(), golden_bars(), config)
    assert not result.decisions[0].decision.approved
    assert all(point.cash_usd == 1000 for point in result.equity)


def test_rejected_open_signal_does_not_cancel_an_affordable_intrabar_stop() -> None:
    from test_loop import frictionless_config

    # given a $950 budget and ten units, too much for the $100 open
    doc = strategy(
        above(0),
        exit_=above(0),
        sizing={"type": "fixedUsd", "usd": 1000},
        stops={"stopLoss": {"type": "percent", "pct": 10}},
    )
    bars = [
        bar(0, 100, 100, 100, 100),
        bar(900, 100, 100, 100, 100, 19000),
        bar(1800, 100, 100, 80, 85),
    ]
    # when a protective stop can fill for $900
    result = run(doc, bars, frictionless_config())
    # then one rejection and one separate sale, never two sales
    assert result.terminal[0].unfilled_exits == 1
    assert [(t.exit_reason, t.exit_price) for t in result.trades] == [("stopLoss", 90)]
    assert result.equity[-1].cash_usd == 9900 and not result.open_positions


def test_short_stop_estimate_respects_symbol_cap_before_pricing_cover() -> None:
    from strategy_lab.engine.types import PositionSide
    from strategy_lab.risk.sizing import size_entry
    from test_margin import margin_config, short_strategy

    # given $1,000 capacity, a 10% stop and a binding $400 symbol cap
    config = margin_config(max_leverage=2, max_symbol_notional_pct=20)
    # when
    decision = size_entry(
        short_strategy().sizing,
        equity_usd=1000,
        cash_usd=1000,
        open_price=100,
        bar_volume_usd=20000,
        stop_distance=lambda p: p / 10,
        costs=config.costs,
        config=config.risk,
        side=PositionSide.SHORT,
    )
    # then
    assert decision.approved and decision.symbol_capped and decision.quantity == 4
    assert decision.planned_risk_usd == pytest.approx(40)
