from __future__ import annotations

import pytest

from strategy_lab.risk import RiskConfig
from strategy_lab.risk.config import DEFAULT_LADDER, DrawdownBand


def test_the_shipped_profile_is_valid() -> None:
    # given / when
    config = RiskConfig()

    # then
    assert config.risk_per_trade_pct == pytest.approx(0.25)
    assert config.max_gross_exposure_pct == 100
    assert config.require_defined_risk is True


def test_the_ladder_boundary_at_five_percent_is_half_risk() -> None:
    # given
    config = RiskConfig()

    # when / then
    assert config.multiplier_for(0.0) == pytest.approx(1.0)
    assert config.multiplier_for(4.999) == pytest.approx(1.0)
    assert config.multiplier_for(5.0) == pytest.approx(0.5)
    assert config.multiplier_for(7.999) == pytest.approx(0.5)
    assert config.multiplier_for(8.0) == pytest.approx(0.25)
    assert config.multiplier_for(9.999) == pytest.approx(0.25)
    assert config.multiplier_for(10.0) == pytest.approx(0.0)
    assert config.multiplier_for(40.0) == pytest.approx(0.0)


def test_a_non_contiguous_ladder_is_refused() -> None:
    # given: a gap between 5 and 6 percent
    ladder = (
        DrawdownBand(0.0, 5.0, 1.0),
        DrawdownBand(6.0, 10.0, 0.5),
        DrawdownBand(10.0, None, 0.0),
    )

    # when / then
    with pytest.raises(ValueError, match="not contiguous"):
        RiskConfig(drawdown_ladder=ladder)


def test_a_ladder_that_does_not_end_open_is_refused() -> None:
    # given
    ladder = (DrawdownBand(0.0, 5.0, 1.0),)

    # when / then
    with pytest.raises(ValueError, match="open band"):
        RiskConfig(drawdown_ladder=ladder)


def test_a_ladder_that_raises_the_multiplier_with_depth_is_refused() -> None:
    # given
    ladder = (
        DrawdownBand(0.0, 5.0, 0.5),
        DrawdownBand(5.0, None, 1.0),
    )

    # when / then
    with pytest.raises(ValueError, match="never increase"):
        RiskConfig(drawdown_ladder=ladder)


def test_the_default_ladder_is_the_documented_one() -> None:
    # given / when
    config = RiskConfig()

    # then
    assert config.drawdown_ladder == DEFAULT_LADDER


def test_a_heat_limit_below_the_trade_risk_is_refused() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="heat check"):
        RiskConfig(risk_per_trade_pct=3.0, max_open_stop_risk_pct=2.0)


def test_leverage_by_gross_exposure_is_refused() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="no leverage path"):
        RiskConfig(max_gross_exposure_pct=150)


def test_a_null_correlation_limit_needs_a_symbol_limit() -> None:
    # given / when / then
    with pytest.raises(ValueError, match="not unlimited"):
        RiskConfig(max_correlated_group_risk_pct=None, max_symbol_notional_pct=None)


def test_the_config_hash_is_stable_and_separate_from_the_strategy() -> None:
    # given
    config = RiskConfig()

    # when
    first = config.config_hash()
    second = RiskConfig().config_hash()
    changed = RiskConfig(risk_per_trade_pct=0.5).config_hash()

    # then
    assert first == second
    assert first != changed
    assert len(first) == 64


def test_a_negative_drawdown_is_refused() -> None:
    # given
    config = RiskConfig()

    # when / then
    with pytest.raises(ValueError, match="negative"):
        config.multiplier_for(-1)
