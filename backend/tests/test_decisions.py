"""The fill ledger: every proposal, decision and fill, and nothing unexplained.

`docs/research-framework.md` section 4.1 and acceptance tests F03 and F18. The
ledger is what makes a run auditable from its own rows, so these tests check the
pairing rather than the prose: one proposal, one decision and one outcome per
intent, and every trade reachable from the rows.
"""

from __future__ import annotations

from dataclasses import asdict

import pytest

from helpers import bar, simple_strategy, trending_bars
from strategy_lab.engine.decisions import (
    FillLedger,
    IntentKind,
    IntentRecord,
    IntentStage,
    LedgerError,
    TerminalReason,
)
from strategy_lab.engine.loop import BacktestResult, run_backtest
from strategy_lab.ingest.models import Candle


def run(bars: list[Candle] | None = None) -> BacktestResult:
    return run_backtest(
        simple_strategy(), bars if bars is not None else trending_bars(), pool_id="pool-1"
    )


def test_every_fill_has_exactly_one_proposal_and_one_decision() -> None:
    # given
    result = run()
    assert result.trades

    # when
    grouped: dict[str, list[IntentRecord]] = {}
    for record in result.intents:
        grouped.setdefault(record.intent_id, []).append(record)

    # then
    assert grouped
    for intent_id, rows in grouped.items():
        assert [row.stage for row in rows] == [
            IntentStage.PROPOSED,
            IntentStage.DECIDED,
            IntentStage.FILLED,
        ], intent_id
        assert rows[0].reason is None
        assert rows[1].reason is None, "a filled intent is approved"
        assert rows[2].reason is not None


def test_a_refused_entry_records_the_reason_and_no_fill() -> None:
    # given: no volume in the last completed bar before the first entry
    bars = trending_bars()
    bars[1] = bar(bars[1].ts, bars[1].o, bars[1].h, bars[1].l, bars[1].c, v=0.0)

    # when
    result = run(bars)

    # then
    refused = [
        record
        for record in result.intents
        if record.kind is IntentKind.ENTRY
        and record.stage is IntentStage.DECIDED
        and record.reason is not None
    ]
    assert refused[0].reason is TerminalReason.REJECTED_NO_VOLUME
    assert not [
        record
        for record in result.intents
        if record.intent_id == refused[0].intent_id and record.stage is IntentStage.FILLED
    ]


def test_an_exit_is_approved_by_construction() -> None:
    # given
    result = run()

    # when
    exit_decisions = [
        record
        for record in result.intents
        if record.kind is IntentKind.EXIT and record.stage is IntentStage.DECIDED
    ]

    # then
    assert exit_decisions
    assert all(record.reason is None for record in exit_decisions)
    assert all(record.approved_notional_usd is not None for record in exit_decisions)


def test_a_pending_exit_without_a_next_bar_is_unfilled() -> None:
    # given: the entry fills on the last bar and the exit signal has no next open
    bars = [
        bar(0, 9.0, 9.5, 8.5, 9.0),
        bar(900, 10.0, 11.2, 9.8, 11.0),
        bar(1_800, 11.5, 13.0, 11.4, 12.5),
    ]

    # when
    result = run(bars)

    # then
    unfilled = [
        record for record in result.intents if record.reason is TerminalReason.UNFILLED_NO_BAR
    ]
    assert len(unfilled) == 1
    assert unfilled[0].filled_fraction == 0.0
    assert not result.trades and result.open_positions[0].mark_price == 12.5
    assert result.terminal[0].reason == "windowEnd"


def test_every_trade_is_explained_by_ledger_rows() -> None:
    # given
    result = run()

    # when
    fills = [record for record in result.intents if record.stage is IntentStage.FILLED]

    # then
    for trade in result.trades:
        entry = [
            record
            for record in fills
            if record.kind is IntentKind.ENTRY and record.fill_price == trade.entry_price
        ]
        exit_ = [
            record
            for record in fills
            if record.kind is IntentKind.EXIT and record.fill_price == trade.exit_price
        ]
        assert len(entry) == 1
        assert len(exit_) == 1
        assert entry[0].fill_notional_usd == pytest.approx(trade.entry_notional_usd)
        assert exit_[0].fill_notional_usd == pytest.approx(trade.exit_notional_usd)


def test_the_ledger_is_deterministic() -> None:
    # given
    first = run()

    # when
    second = run()

    # then
    assert [asdict(record) for record in first.intents] == [
        asdict(record) for record in second.intents
    ]


def test_the_ledger_refuses_a_fill_before_a_decision() -> None:
    # given
    ledger = FillLedger(pool_id="pool-1")
    intent_id = ledger.propose(kind=IntentKind.ENTRY, ts=0, index=1, desired_notional_usd=100.0)

    # when / then
    with pytest.raises(LedgerError, match="cannot fill before it is decided"):
        ledger.fill(
            intent_id,
            fill_price=1.0,
            fill_notional_usd=100.0,
            fees_usd=0.3,
            slippage_usd=0.0,
            filled_fraction=1.0,
        )


def test_the_ledger_refuses_a_second_decision() -> None:
    # given
    ledger = FillLedger(pool_id="pool-1")
    intent_id = ledger.propose(kind=IntentKind.ENTRY, ts=0, index=1, desired_notional_usd=100.0)
    ledger.decide(intent_id, approved_notional_usd=100.0)

    # when / then
    with pytest.raises(LedgerError, match="already been decided"):
        ledger.decide(intent_id, reason=TerminalReason.REJECTED_RISK)


def test_the_ledger_refuses_a_fill_of_a_refused_intent() -> None:
    # given
    ledger = FillLedger(pool_id="pool-1")
    intent_id = ledger.propose(kind=IntentKind.ENTRY, ts=0, index=1, desired_notional_usd=100.0)
    ledger.decide(intent_id, reason=TerminalReason.REJECTED_NO_VOLUME)

    # when / then
    with pytest.raises(LedgerError, match="cannot fill"):
        ledger.fill(
            intent_id,
            fill_price=1.0,
            fill_notional_usd=100.0,
            fees_usd=0.3,
            slippage_usd=0.0,
            filled_fraction=1.0,
        )
