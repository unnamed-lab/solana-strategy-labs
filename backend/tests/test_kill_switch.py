"""The emergency stop: flatten once, at the next open, and never trade again.

A kill is the one risk action a user takes by hand, so it has to be exactly the
thing it claims: every open position leaves at the first price available after
the order, pays the normal exit cost, and the account is terminal. It must not
invent a price, reuse the dead-pool haircut, or let the entry that was already
staged at the previous close slip through.

`kill_at_ts` is an input to the fold and not to `result_hash`, so a stored run
replayed without it keeps its hash. That is what lets a backtest and a paper
session share one engine.
"""

from __future__ import annotations

from strategy_lab.engine.loop import (
    BacktestConfig,
    BacktestResult,
    PoolSpec,
    run_compiled,
    run_portfolio,
)
from strategy_lab.ingest.models import Candle
from strategy_lab.risk.config import RiskConfig, RiskState
from strategy_lab.strategy.compile import compile_strategy
from strategy_lab.strategy.schema import Strategy

STEP = 900
START = 19_600 * 86_400
KILL_AT = START + 3 * STEP
# A 20% symbol cap would make the 5,000 USD position a 2,000 USD one, and these
# tests are about the kill, not about the cap.
CONFIG = RiskConfig(max_symbol_notional_pct=100.0)


def bar(ts: int, o: float, h: float, low: float, c: float, v: float = 1_000_000.0) -> Candle:
    return Candle(ts=ts, o=o, h=h, l=low, c=c, v=v)


def holding_bars(*, offset: int = 0, price: float = 100.0) -> list[Candle]:
    """Enter on the second open, hold, and never trigger the exit condition."""
    base = START + offset
    return [
        bar(base, price, price, price, price),
        bar(base + STEP, price, price, price, price),
        bar(base + 2 * STEP, price, price, price, price),
        bar(base + 3 * STEP, price, price, price, price),
        bar(base + 4 * STEP, price, price, price, price),
    ]


def hold_strategy() -> Strategy:
    return Strategy.model_validate(
        {
            "name": "kill test",
            "baseTimeframe": "15m",
            "entry": {"left": {"price": "close"}, "op": ">", "right": 90.0},
            "exit": {"left": {"price": "close"}, "op": "<", "right": 1.0},
            "stops": {"maxHoldBars": 10_000},
            "sizing": {"type": "fixedUsd", "usd": 5_000.0},
        }
    )


def run_single(*, kill_at_ts: int | None) -> BacktestResult:
    bars = holding_bars()
    return run_compiled(
        compile_strategy(hold_strategy(), bars),
        pool_id="pool-1",
        config=BacktestConfig(initial_equity_usd=10_000.0, risk=CONFIG, kill_at_ts=kill_at_ts),
    )


def test_the_kill_closes_the_position_at_the_next_open() -> None:
    # given
    result = run_single(kill_at_ts=KILL_AT)

    # when
    closed = [trade for trade in result.trades if trade.exit_reason == "riskHalt"]

    # then
    assert len(closed) == 1
    assert closed[0].exit_ts == KILL_AT
    # the fill is the bar's open less exit slippage, never the stop or the close
    assert closed[0].exit_price < bar(KILL_AT, 100.0, 100.0, 100.0, 100.0).o
    assert closed[0].exit_price > 99.0


def test_the_kill_sets_the_terminal_state_and_logs_one_event() -> None:
    # given
    result = run_single(kill_at_ts=KILL_AT)

    # when
    kill_events = [event for event in result.risk_events if event.rule == "killSwitch"]

    # then
    assert result.risk_state is RiskState.KILLED
    assert len(kill_events) == 1
    assert kill_events[0].action == "flattenedPositions"
    assert kill_events[0].state_after == RiskState.KILLED.value


def test_the_kill_lets_no_entry_through_afterwards() -> None:
    # given
    result = run_single(kill_at_ts=KILL_AT)

    # when
    later = [trade for trade in result.trades if trade.entry_ts > KILL_AT]

    # then
    assert later == []


def test_a_kill_with_no_open_position_still_kills_the_account() -> None:
    # given
    result = run_single(kill_at_ts=START)

    # when
    trades = [trade for trade in result.trades if trade.exit_reason == "riskHalt"]

    # then
    assert trades == []
    assert result.risk_state is RiskState.KILLED


def test_a_kill_after_the_last_bar_changes_nothing() -> None:
    # given
    without = run_single(kill_at_ts=None)
    last_ts = START + 4 * STEP

    # when
    with_late_kill = run_single(kill_at_ts=last_ts + STEP)

    # then
    assert with_late_kill.result_hash() == without.result_hash()
    assert with_late_kill.risk_state is RiskState.ACTIVE


def test_a_kill_in_a_portfolio_flattens_every_pool_holding_a_position() -> None:
    # given
    specs = [
        PoolSpec(pool_id="pool-a", candles=tuple(holding_bars()), symbol="AAA"),
        PoolSpec(pool_id="pool-b", candles=tuple(holding_bars(offset=STEP)), symbol="BBB"),
    ]

    # when
    result = run_portfolio(
        hold_strategy(),
        specs,
        config=BacktestConfig(initial_equity_usd=10_000.0, risk=CONFIG, kill_at_ts=KILL_AT),
    )

    # then
    flattened = {trade.pool_id for trade in result.trades if trade.exit_reason == "riskHalt"}
    assert flattened == {"pool-a", "pool-b"}
    assert result.risk_state is RiskState.KILLED


def test_a_pool_with_no_bar_at_the_kill_is_closed_on_its_own_next_bar() -> None:
    # given
    # a position opened before the kill, then a gap with no bar at KILL_AT
    late = [
        bar(START, 100.0, 100.0, 100.0, 100.0),
        bar(START + STEP, 100.0, 100.0, 100.0, 100.0),
        bar(START + 2 * STEP, 100.0, 100.0, 100.0, 100.0),
        bar(START + 5 * STEP, 100.0, 100.0, 100.0, 100.0),
        bar(START + 6 * STEP, 100.0, 100.0, 100.0, 100.0),
    ]
    specs = [
        PoolSpec(pool_id="pool-a", candles=tuple(holding_bars()), symbol="AAA"),
        PoolSpec(pool_id="pool-b", candles=tuple(late), symbol="BBB"),
    ]

    # when
    result = run_portfolio(
        hold_strategy(),
        specs,
        config=BacktestConfig(initial_equity_usd=10_000.0, risk=CONFIG, kill_at_ts=KILL_AT),
    )

    # then
    # pool-b had no bar at KILL_AT, so it leaves at its own first open afterwards
    exits = {
        trade.pool_id: trade.exit_ts for trade in result.trades if trade.exit_reason == "riskHalt"
    }
    assert exits.get("pool-a") == KILL_AT
    assert exits.get("pool-b", 0) > KILL_AT
