"""The halt state machine and its event log.

The rulebook's second question is whether the risk is handled, and a halt that
silently suppressed an entry would look exactly like a strategy that never asked.
These tests pin three things: the thresholds trip at the exact number, the halts
that expire do so on their own clock, and the log says what happened.

Time is the bar's timestamp throughout. A test that read the wall clock could pass
in the morning and fail after midnight UTC, which is the bug it is meant to catch.
"""

from __future__ import annotations

import sqlite3

import pytest

from strategy_lab.engine.loop import BacktestConfig, BacktestResult, run_compiled
from strategy_lab.engine.reproduce import reproduce_run
from strategy_lab.engine.runner import single_pool_run
from strategy_lab.engine.runstore import RunStore
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import Candle, Timeframe
from strategy_lab.risk.config import RiskConfig, RiskState
from strategy_lab.risk.events import RiskMonitor, Severity
from strategy_lab.strategy.compile import compile_strategy
from strategy_lab.strategy.schema import Strategy

DAY = 86_400
STEP = 900
# Any multiple of a day is a UTC midnight, which is where the windows roll. Day
# 19,600 is a Thursday, so the next UTC week starts four days later.
DAY_ONE = 19_600 * DAY
DAY_TWO = DAY_ONE + DAY
NEXT_WEEK = DAY_ONE + 4 * DAY
NO_LOSS_LIMITS = RiskConfig(daily_loss_limit_pct=50.0, weekly_loss_limit_pct=50.0)
# The default profile caps one token at 20% of buying power, which would make a
# 5,000 USD position a 2,000 USD one. These tests are about the halt, so the cap
# is opened up and the drawdown is the only variable.
HALT_CONFIG = RiskConfig(max_symbol_notional_pct=100.0)


def bar(ts: int, o: float, h: float, low: float, c: float, v: float = 1_000_000.0) -> Candle:
    return Candle(ts=ts, o=o, h=h, l=low, c=c, v=v)


def halt_strategy() -> Strategy:
    """Enters whenever the close is above 90, leaves whenever it is below 99."""
    return Strategy.model_validate(
        {
            "name": "halt test",
            "baseTimeframe": "15m",
            "entry": {"left": {"price": "close"}, "op": ">", "right": 90.0},
            "exit": {"left": {"price": "close"}, "op": "<", "right": 99.0},
            "stops": {"maxHoldBars": 10_000},
            "sizing": {"type": "fixedUsd", "usd": 5_000.0},
        }
    )


def loss_then_flat_bars() -> list[Candle]:
    """One 3% drop that closes the position, then flat bars into the next day.

    The drop costs 150 USD on a 5,000 USD position, which is 1.5% of a 10,000 USD
    account before fees, so the default daily limit trades at its own threshold.
    """
    return [
        bar(DAY_ONE, 100.0, 100.0, 100.0, 100.0),
        bar(DAY_ONE + STEP, 100.0, 100.0, 96.0, 97.0),
        bar(DAY_ONE + 2 * STEP, 97.0, 97.0, 97.0, 97.0),
        bar(DAY_ONE + 3 * STEP, 97.0, 97.0, 97.0, 97.0),
        bar(DAY_ONE + 4 * STEP, 97.0, 97.0, 97.0, 97.0),
        bar(DAY_TWO, 97.0, 97.0, 97.0, 97.0),
        bar(DAY_TWO + STEP, 97.0, 97.0, 97.0, 97.0),
    ]


def observe(
    monitor: RiskMonitor,
    *,
    ts: int,
    equity: float,
    peak: float | None = None,
) -> RiskState:
    return monitor.observe(ts=ts, equity_usd=equity, high_water_usd=peak or equity)


# The monitor on its own ------------------------------------------------


def test_the_daily_limit_halts_at_exactly_its_threshold() -> None:
    # given
    monitor = RiskMonitor(RiskConfig(), initial_equity_usd=10_000.0)
    observe(monitor, ts=DAY_ONE, equity=10_000.0)

    # when
    state = observe(monitor, ts=DAY_ONE + STEP, equity=9_850.0)

    # then
    assert state is RiskState.DAY_HALTED
    event = monitor.events[-1]
    assert event.rule == "dailyLoss"
    assert event.observed == pytest.approx(1.5)
    assert event.limit is not None
    assert event.limit == pytest.approx(1.5)
    assert event.severity == Severity.HALT.value


def test_a_loss_just_short_of_the_limit_does_not_halt() -> None:
    # given
    monitor = RiskMonitor(RiskConfig(), initial_equity_usd=10_000.0)
    observe(monitor, ts=DAY_ONE, equity=10_000.0)

    # when
    state = observe(monitor, ts=DAY_ONE + STEP, equity=9_851.0)

    # then
    assert state is RiskState.ACTIVE
    assert monitor.events == ()


def test_the_daily_halt_clears_at_the_next_utc_day() -> None:
    # given
    monitor = RiskMonitor(RiskConfig(), initial_equity_usd=10_000.0)
    observe(monitor, ts=DAY_ONE, equity=10_000.0)
    observe(monitor, ts=DAY_ONE + STEP, equity=9_800.0)
    assert monitor.state is RiskState.DAY_HALTED

    # when
    state = observe(monitor, ts=DAY_TWO, equity=9_800.0)

    # then
    assert state is RiskState.ACTIVE
    assert monitor.events[-1].action == "resumedEntries"
    assert monitor.events[-1].state_after == RiskState.ACTIVE.value


def test_the_weekly_halt_holds_until_the_next_utc_week() -> None:
    # given
    monitor = RiskMonitor(
        RiskConfig(daily_loss_limit_pct=50.0, weekly_loss_limit_pct=2.0),
        initial_equity_usd=10_000.0,
    )
    observe(monitor, ts=DAY_ONE, equity=10_000.0)
    assert observe(monitor, ts=DAY_ONE + STEP, equity=9_700.0) is RiskState.WEEK_HALTED

    # when
    still_halted = observe(monitor, ts=NEXT_WEEK - STEP, equity=9_700.0)
    resumed = observe(monitor, ts=NEXT_WEEK, equity=9_700.0)

    # then
    assert still_halted is RiskState.WEEK_HALTED
    assert resumed is RiskState.ACTIVE


def test_the_ladder_reports_each_step_down_and_halts_at_the_configured_drawdown() -> None:
    # given
    monitor = RiskMonitor(NO_LOSS_LIMITS, initial_equity_usd=10_000.0)
    peak = 10_000.0
    observe(monitor, ts=DAY_ONE, equity=peak, peak=peak)

    # when
    observe(monitor, ts=DAY_ONE + STEP, equity=9_400.0, peak=peak)
    observe(monitor, ts=DAY_ONE + 2 * STEP, equity=9_150.0, peak=peak)
    state = observe(monitor, ts=DAY_ONE + 3 * STEP, equity=8_900.0, peak=peak)

    # then
    warnings = [event for event in monitor.events if event.rule == "drawdownLadder"]
    assert [warning.action for warning in warnings] == ["reducedBudget"] * 3
    assert state is RiskState.DRAWDOWN_HALTED
    halt = monitor.events[-1]
    assert halt.rule == "drawdownHalt"
    assert halt.limit is not None
    assert halt.limit == pytest.approx(NO_LOSS_LIMITS.max_drawdown_pct)


def test_a_drawdown_halt_never_clears_on_its_own() -> None:
    # given
    monitor = RiskMonitor(NO_LOSS_LIMITS, initial_equity_usd=10_000.0)
    observe(monitor, ts=DAY_ONE, equity=10_000.0, peak=10_000.0)
    observe(monitor, ts=DAY_ONE + STEP, equity=8_500.0, peak=10_000.0)
    assert monitor.state is RiskState.DRAWDOWN_HALTED

    # when
    state = observe(monitor, ts=NEXT_WEEK, equity=9_900.0, peak=9_900.0)

    # then
    assert state is RiskState.DRAWDOWN_HALTED
    assert monitor.can_enter() is False


def test_a_liquidation_is_logged_with_the_numbers_that_caused_it() -> None:
    # given
    monitor = RiskMonitor(RiskConfig(), initial_equity_usd=10_000.0)

    # when
    monitor.liquidation(
        ts=DAY_ONE,
        pool_id="pool-1",
        equity_usd=300.0,
        maintenance_usd=520.0,
        gross_usd=10_400.0,
    )

    # then
    event = monitor.events[0]
    assert event.severity == Severity.LIQUIDATION.value
    assert event.observed == pytest.approx(300.0)
    assert event.limit is not None
    assert event.limit == pytest.approx(520.0)
    assert event.pool_id == "pool-1"


# Through the engine ----------------------------------------------------


def _halted_result() -> BacktestResult:
    return run_compiled(
        compile_strategy(halt_strategy(), loss_then_flat_bars()),
        pool_id="pool-1",
        config=BacktestConfig(initial_equity_usd=10_000.0, risk=HALT_CONFIG),
    )


def test_a_daily_halt_blocks_the_next_entry_and_records_the_refusal() -> None:
    # given
    result = _halted_result()

    # when
    skipped = [intent for intent in result.intents if intent.reason == "skippedHalted"]

    # then
    # the run ends after the next UTC day resumes, so the state to check is the
    # one the event recorded, not the state at the final bar
    assert any(event.state_after == RiskState.DAY_HALTED.value for event in result.risk_events)
    assert skipped, "a signal while halted must appear in the ledger"
    assert all(intent.detail.startswith("the account is DAY_HALTED") for intent in skipped)


def test_a_daily_halt_takes_no_fill_until_the_next_utc_day() -> None:
    # given
    result = _halted_result()

    # when
    # Window-end inventory is a real entry too, even without a realised exit.
    entries = [trade.entry_ts for trade in result.trades]
    entries.extend(position.entry_ts for position in result.open_positions)

    # then
    halted_at = next(event.ts for event in result.risk_events if event.rule == "dailyLoss")
    assert all(ts <= halted_at or ts >= DAY_TWO for ts in entries)
    assert any(ts >= DAY_TWO for ts in entries), "the next day must be able to trade again"


def test_a_halt_does_not_force_the_open_position_out() -> None:
    # given
    result = _halted_result()
    halted_at = next(event.ts for event in result.risk_events if event.rule == "dailyLoss")

    # when
    first = result.trades[0]

    # then
    # the position was open when the halt fired at that bar's close, and it left
    # on its own signal at the next open rather than being flushed by the halt
    assert first.entry_ts <= halted_at < first.exit_ts
    assert first.exit_reason == "signal"
    assert all(event.action != "closedPositions" for event in result.risk_events)


def test_the_result_carries_the_events_and_the_state() -> None:
    # given
    result = _halted_result()

    # when
    documents = [event.document(run_id=None) for event in result.risk_events]

    # then
    assert documents
    assert all(document["run_id"] is None for document in documents)
    assert all(document["session_id"] is None for document in documents)
    assert result.risk_state.value == documents[-1]["state_after"]


def test_a_run_that_never_breaches_reports_active_and_no_events() -> None:
    # given
    flat = [bar(DAY_ONE + index * STEP, 100.0, 100.0, 100.0, 100.0) for index in range(8)]

    # when
    result = run_compiled(
        compile_strategy(halt_strategy(), flat),
        pool_id="pool-1",
        config=BacktestConfig(initial_equity_usd=10_000.0, risk=RiskConfig()),
    )

    # then
    assert result.risk_events == ()
    assert result.risk_state is RiskState.ACTIVE


# Storage and replay ----------------------------------------------------


@pytest.fixture
def store(connection: sqlite3.Connection) -> RunStore:
    return RunStore(connection)


def _store_halted_run(store: RunStore, connection: sqlite3.Connection) -> str:
    cache = CandleCache(connection)
    bars = loss_then_flat_bars()
    cache.upsert_candles("pool-1", Timeframe.M15, bars)
    outcome = single_pool_run(
        strategy=halt_strategy(),
        pool_id="pool-1",
        candles=bars,
        store=store,
        risk=HALT_CONFIG,
    )
    return outcome.run_id


def test_the_store_keeps_the_risk_log_with_the_run(
    store: RunStore,
    connection: sqlite3.Connection,
) -> None:
    # given
    run_id = _store_halted_run(store, connection)

    # when
    stored = store.get(run_id)

    # then
    assert stored is not None
    assert stored.risk_events
    assert stored.risk_events[0]["run_id"] == run_id
    assert stored.risk_events[-1]["action"] == "resumedEntries"


def test_reproduce_compares_the_risk_log(
    store: RunStore,
    connection: sqlite3.Connection,
) -> None:
    # given
    run_id = _store_halted_run(store, connection)
    connection.execute(
        "UPDATE risk_events SET payload_json = ? WHERE run_id = ? AND seq = 0",
        ('{"seq": 0, "rule": "dailyLoss", "action": "nothingHappened"}', run_id),
    )
    cache = CandleCache(connection)

    # when
    report = reproduce_run(run_id, store=store, cache=cache)

    # then
    assert report.ok is False
    assert report.first_divergence is not None
    assert "risk event" in report.first_divergence


def test_reproduce_passes_with_an_untouched_log(
    store: RunStore,
    connection: sqlite3.Connection,
) -> None:
    # given
    run_id = _store_halted_run(store, connection)
    cache = CandleCache(connection)

    # when
    report = reproduce_run(run_id, store=store, cache=cache)

    # then
    assert report.ok is True, report.message
