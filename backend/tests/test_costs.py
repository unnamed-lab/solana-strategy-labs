from __future__ import annotations

import pytest

from strategy_lab.engine.costs import CostModel, OrderRejected, SlippageModel


def volume_model() -> CostModel:
    return CostModel()


def test_slippage_is_the_base_plus_impact_times_participation() -> None:
    # given: 1,000 USD into a bar that traded 100,000 USD
    model = volume_model()

    # when
    bps = model.entry_slippage_bps(1_000, 100_000)

    # then: 5 bps base plus 100 bps per unit of participation, at 1%
    assert bps == pytest.approx(6.0)


def test_a_buy_pays_up_and_a_sell_gives_up_the_same_slippage() -> None:
    # given
    model = volume_model()

    # when
    buy = model.buy_price(100.0, 1_000, 100_000)
    sell = model.sell_price(100.0, 1_000, 100_000)

    # then
    assert buy == pytest.approx(100.06)
    assert sell == pytest.approx(99.94)


def test_the_fee_is_bps_on_notional_plus_a_flat_network_fee() -> None:
    # given
    model = volume_model()

    # when
    fee = model.fee_usd(1_000)

    # then: 30 bps of 1,000 is 3.00, plus 0.02
    assert fee == pytest.approx(3.02)


def test_an_order_above_the_participation_limit_is_refused() -> None:
    # given: 6,000 into 100,000 is 6%, above the 5% ceiling
    model = volume_model()

    # when / then
    with pytest.raises(OrderRejected, match="above the 5% limit"):
        model.entry_slippage_bps(6_000, 100_000)


def test_an_entry_is_clamped_to_the_participation_cap_not_refused() -> None:
    # given: a 5% cap on a bar that traded 1,000 USD, so 50 USD of capacity
    model = volume_model()

    # then: a small order is untouched and a large one is cut to the cap
    assert model.entry_fill_notional(20, 1_000) == pytest.approx(20.0)
    assert model.entry_fill_notional(500, 1_000) == pytest.approx(50.0)


def test_capacity_follows_liquidity_when_the_model_measures_liquidity() -> None:
    # given: an x*y=k model whose pool holds 1,000 USD, and a bar of 1,000,000
    model = CostModel(slippage_model=SlippageModel.CPMM_LIQUIDITY, liquidity_usd=1_000)

    # then: capacity is 5% of the pool, not 5% of the bar
    assert model.entry_capacity_usd(1_000_000) == pytest.approx(50.0)


def test_an_order_into_a_bar_with_no_volume_is_refused() -> None:
    # given
    model = volume_model()

    # when / then
    with pytest.raises(OrderRejected, match="no volume"):
        model.entry_slippage_bps(100, 0)


def test_a_non_positive_notional_is_refused() -> None:
    # given
    model = volume_model()

    # when / then
    with pytest.raises(OrderRejected, match="must be positive"):
        model.entry_slippage_bps(0, 100_000)


def test_the_cpmm_model_uses_twice_the_order_over_liquidity() -> None:
    # given: 1,000 into 200,000 of liquidity is 0.5%, so 100 bps of impact
    model = CostModel(
        slippage_model=SlippageModel.CPMM_LIQUIDITY,
        liquidity_usd=200_000,
        base_slippage_bps=5.0,
    )

    # when
    bps = model.entry_slippage_bps(1_000, 100_000)

    # then
    assert bps == pytest.approx(105.0)


def test_the_cpmm_model_needs_a_liquidity_snapshot() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="liquidity snapshot"):
        CostModel(slippage_model=SlippageModel.CPMM_LIQUIDITY)


def test_a_forced_exit_applies_the_haircut_on_top_of_slippage() -> None:
    # given
    model = CostModel(dead_pool_haircut=0.02)

    # when
    price = model.forced_exit_price(100.0, 1_000, 100_000)

    # then
    assert price == pytest.approx(99.94 * 0.98)


def test_negative_fees_are_refused_at_construction() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="fee_bps"):
        CostModel(fee_bps=-1)


def test_a_participation_ceiling_above_one_is_refused() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="max_participation"):
        CostModel(max_participation=1.5)


def test_exit_impact_is_only_quoted_within_configured_capacity() -> None:
    # given: 10% of the bar, twice the entry ceiling
    model = volume_model()

    # when
    with pytest.raises(OrderRejected, match="above the 5% limit"):
        model.exit_slippage_bps(10_000, 100_000)
    bps = CostModel(max_participation=0.1).exit_slippage_bps(10_000, 100_000)

    # then: 5 base plus 100 per unit of participation, at 10%
    assert bps == pytest.approx(15.0)


def test_an_exit_with_no_observed_volume_has_no_quote() -> None:
    # given
    model = volume_model()

    # when
    with pytest.raises(OrderRejected, match="no volume"):
        model.exit_slippage_bps(500, 0)


def test_an_exit_of_nothing_is_still_refused() -> None:
    # given
    model = volume_model()

    # when / then
    with pytest.raises(OrderRejected, match="exit notional"):
        model.exit_slippage_bps(0, 100_000)
