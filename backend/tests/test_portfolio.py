from __future__ import annotations

from typing import Any

import pytest

from strategy_lab.risk.config import RiskConfig
from strategy_lab.risk.portfolio import (
    PORTFOLIO_WIDE,
    EntryRequest,
    PortfolioConstraint,
    PortfolioState,
    permit_entry,
)


def request(
    *,
    pool: str = "pool-a",
    symbol: str = "A",
    notional: float = 1_000.0,
    risk: float = 100.0,
) -> EntryRequest:
    return EntryRequest(
        pool_id=pool,
        symbol=symbol,
        planned_notional_usd=notional,
        planned_risk_usd=risk,
    )


def state(**overrides: Any) -> PortfolioState:
    fields: dict[str, Any] = {"cash_usd": 10_000.0, "equity_usd": 10_000.0}
    fields.update(overrides)
    return PortfolioState(**fields)


def test_an_entry_that_fits_is_approved_at_the_planned_size() -> None:
    # when
    permission = permit_entry(request(), state=state(), config=RiskConfig())

    # then
    assert permission.approved is True
    assert permission.approved_notional_usd == pytest.approx(1_000.0)
    assert permission.approved_risk_usd == pytest.approx(100.0)
    assert permission.constraint is None


def test_the_heat_ceiling_refuses_rather_than_resizing() -> None:
    # given: 200 USD of heat allowed, 150 committed, and an entry that needs 100
    permission = permit_entry(
        request(notional=1_000.0, risk=100.0),
        state=state(open_stop_risk_usd=150.0),
        config=RiskConfig(),
    )

    # then: the rulebook prefers a legible refusal to a quiet resize
    assert permission.approved is False
    assert permission.approved_notional_usd == 0.0
    assert permission.constraint is PortfolioConstraint.HEAT
    assert permission.binds_remaining is True


def test_a_full_heat_budget_refuses() -> None:
    # given
    permission = permit_entry(
        request(),
        state=state(open_stop_risk_usd=200.0),
        config=RiskConfig(),
    )

    # then
    assert permission.approved is False
    assert permission.constraint is PortfolioConstraint.HEAT
    assert permission.binds_remaining is True


def test_gross_exposure_refuses_an_entry_that_would_breach_it() -> None:
    # given: 10,000 USD allowed and 9,500 already deployed, so 1,000 does not fit
    permission = permit_entry(
        request(notional=1_000.0, risk=10.0),
        state=state(gross_exposure_usd=9_500.0),
        config=RiskConfig(),
    )

    # then
    assert permission.approved is False
    assert permission.constraint is PortfolioConstraint.GROSS_EXPOSURE
    assert permission.binds_remaining is True


def test_gross_exposure_that_fits_exactly_is_approved() -> None:
    # given: 500 of room for a 500 USD entry
    permission = permit_entry(
        request(notional=500.0, risk=10.0),
        state=state(gross_exposure_usd=9_500.0),
        config=RiskConfig(),
    )

    # then
    assert permission.approved is True
    assert permission.constraint is None


def test_a_full_per_token_ceiling_skips_only_that_token() -> None:
    # given: 2,000 USD allowed per token and A already holds all of it
    permission = permit_entry(
        request(notional=1_000.0),
        state=state(symbol_notional={"A": 2_000.0}),
        config=RiskConfig(),
    )

    # then
    assert permission.approved is False
    assert permission.constraint is PortfolioConstraint.SYMBOL_NOTIONAL
    assert permission.binds_remaining is False


def test_a_per_token_ceiling_counts_the_existing_holding() -> None:
    # given: 1,500 held against a 2,000 ceiling, so 1,000 no longer fits
    permission = permit_entry(
        request(notional=1_000.0),
        state=state(symbol_notional={"A": 1_500.0}),
        config=RiskConfig(),
    )

    # then
    assert permission.approved is False
    assert permission.constraint is PortfolioConstraint.SYMBOL_NOTIONAL


def test_cash_refuses_an_entry_it_cannot_fund() -> None:
    # given
    permission = permit_entry(
        request(notional=1_000.0, risk=10.0),
        state=state(cash_usd=300.0),
        config=RiskConfig(),
    )

    # then
    assert permission.approved is False
    assert permission.constraint is PortfolioConstraint.CASH
    assert permission.binds_remaining is True


def test_the_position_limit_refuses_before_any_arithmetic() -> None:
    # given: the fifth slot is taken
    permission = permit_entry(
        request(),
        state=state(open_positions=5),
        config=RiskConfig(),
    )

    # then
    assert permission.approved is False
    assert permission.constraint is PortfolioConstraint.MAX_POSITIONS
    assert permission.binds_remaining is True


def test_a_plan_below_the_minimum_is_refused_and_does_not_stop_the_walk() -> None:
    # given
    permission = permit_entry(request(notional=0.5), state=state(), config=RiskConfig())

    # then
    assert permission.approved is False
    assert permission.constraint is PortfolioConstraint.MIN_NOTIONAL
    assert permission.binds_remaining is False


def test_a_correlated_group_ceiling_is_measured_in_risk() -> None:
    # given: 1% of equity is 100 USD of stop risk and 80 is already held
    config = RiskConfig(max_correlated_group_risk_pct=1.0)
    permission = permit_entry(
        request(notional=1_000.0, risk=100.0),
        state=state(group_risk={"A": 80.0}),
        config=config,
    )

    # then: the notional would fit, but the risk would not
    assert permission.approved is False
    assert permission.constraint is PortfolioConstraint.CORRELATED_GROUP
    assert permission.binds_remaining is False


def test_a_taken_entry_updates_every_counter() -> None:
    # given
    before = state()
    entry = request()
    permission = permit_entry(entry, state=before, config=RiskConfig())

    # when
    after = before.take(entry)

    # then
    assert after.cash_usd == pytest.approx(9_000.0)
    assert after.gross_exposure_usd == pytest.approx(1_000.0)
    assert after.open_positions == 1
    assert after.open_stop_risk_usd == pytest.approx(100.0)
    assert after.symbol_notional == {"A": pytest.approx(1_000.0)}
    assert after.group_risk == {"A": pytest.approx(100.0)}
    assert before.cash_usd == pytest.approx(10_000.0)
    assert permission.approved is True


def test_only_portfolio_wide_constraints_stop_the_walk() -> None:
    # then
    assert {
        PortfolioConstraint.MAX_POSITIONS,
        PortfolioConstraint.HEAT,
        PortfolioConstraint.GROSS_EXPOSURE,
        PortfolioConstraint.CASH,
    } == PORTFOLIO_WIDE
