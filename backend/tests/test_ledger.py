from __future__ import annotations

import pytest

from strategy_lab.ingest.ledger import ApiLedger, BudgetGuard, BudgetLevel, BudgetRefused


def test_every_recorded_call_is_counted(ledger: ApiLedger) -> None:
    # given / when
    for status in ("200", "200", "429"):
        ledger.record(endpoint="/ohlcv", params_hash="abc", status=status)

    # then
    assert ledger.total_calls() == 3
    assert ledger.failure_count() == 1


def test_manual_notes_add_to_the_total(ledger: ApiLedger) -> None:
    # given
    ledger.record(endpoint="/ohlcv", params_hash="abc", status="200")

    # when
    ledger.note(5, "MCP endpoint check")

    # then
    assert ledger.total_calls() == 6
    assert ledger.recent_notes() == [(5, "MCP endpoint check")]


def test_note_requires_a_reason(ledger: ApiLedger) -> None:
    # given / when / then
    with pytest.raises(ValueError):
        ledger.note(5, "   ")


def test_note_rejects_non_positive_calls(ledger: ApiLedger) -> None:
    # given / when / then
    with pytest.raises(ValueError):
        ledger.note(0, "nothing")


def test_calls_are_grouped_by_endpoint(ledger: ApiLedger) -> None:
    # given
    ledger.record(endpoint="/ohlcv", params_hash="a", status="200")
    ledger.record(endpoint="/ohlcv", params_hash="b", status="200")
    ledger.record(endpoint="/pools", params_hash="c", status="200")

    # when
    grouped = ledger.calls_by_endpoint()

    # then
    assert grouped == {"/ohlcv": 2, "/pools": 1}


def test_calls_are_grouped_by_utc_day(ledger: ApiLedger) -> None:
    # given
    ledger.record(endpoint="/ohlcv", params_hash="a", status="200")

    # when
    days = ledger.calls_by_day()

    # then
    assert len(days) == 1
    assert days[0][1] == 1


def test_budget_is_ok_below_the_soft_limit(ledger: ApiLedger) -> None:
    # given
    guard = BudgetGuard(ledger, soft_limit=10, hard_limit=20)
    ledger.record(endpoint="/ohlcv", params_hash="a", status="200")

    # when
    state = guard.state()

    # then
    assert state.level is BudgetLevel.OK
    assert state.remaining == 19
    guard.check(essential=False)


def test_soft_limit_blocks_bulk_work_but_allows_essential_refresh(ledger: ApiLedger) -> None:
    # given
    guard = BudgetGuard(ledger, soft_limit=2, hard_limit=20)
    ledger.note(2, "seeding")
    ledger.note(1, "MCP")

    # when / then
    assert guard.state().level is BudgetLevel.SOFT
    with pytest.raises(BudgetRefused):
        guard.check(essential=False)
    guard.check(essential=True)


def test_bulk_work_can_be_allowed_past_soft_explicitly(ledger: ApiLedger) -> None:
    # given
    guard = BudgetGuard(ledger, soft_limit=1, hard_limit=20)
    ledger.note(1, "seeding")

    # when / then
    guard.check(essential=False, allow_over_soft=True)


def test_hard_limit_blocks_everything(ledger: ApiLedger) -> None:
    # given
    guard = BudgetGuard(ledger, soft_limit=2, hard_limit=3)
    ledger.note(3, "seeding")

    # when / then
    with pytest.raises(BudgetRefused):
        guard.check(essential=True)


def test_guard_rejects_inconsistent_limits(ledger: ApiLedger) -> None:
    # given / when / then
    with pytest.raises(ValueError):
        BudgetGuard(ledger, soft_limit=10, hard_limit=5)


def test_used_fraction_is_relative_to_the_hard_limit(ledger: ApiLedger) -> None:
    # given
    guard = BudgetGuard(ledger, soft_limit=5, hard_limit=10)
    ledger.note(5, "half")

    # when
    state = guard.state()

    # then
    assert state.used_fraction == 0.5
