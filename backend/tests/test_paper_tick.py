"""The paper fold and one tick of it.

The claims under test are the ones the demo rests on: the fold is deterministic,
a tick writes what the fold produced, a second tick over the same bars changes
nothing, and a killed session flattens at the next open rather than at the price
it had when the button was pressed.
"""

from __future__ import annotations

import sqlite3

import pytest

from helpers import bar as helper_bar
from helpers import simple_strategy, trending_bars
from strategy_lab.engine.allocate import AllocationConfig
from strategy_lab.engine.costs import CostModel
from strategy_lab.ingest.models import Candle, Timeframe
from strategy_lab.paper import PaperConfig, PaperSession, PaperStatus, PaperStore
from strategy_lab.paper.fold import fold_session
from strategy_lab.paper.models import session_id
from strategy_lab.paper.tick import feed_status, next_bar_at, state_for_report, tick_session
from strategy_lab.risk.config import RiskConfig, RiskState

STEP = 900
START = 19_600 * 86_400


def config(
    *,
    pools: tuple[str, ...] = ("pool-a",),
    symbol_cap: float = 100.0,
    exit_above: float = 12.0,
) -> PaperConfig:
    return PaperConfig(
        strategy=simple_strategy(exit_above=exit_above),
        risk=RiskConfig(max_symbol_notional_pct=symbol_cap),
        costs=CostModel(),
        allocation=AllocationConfig(),
        initial_equity_usd=10_000.0,
        pools=pools,
        symbols={pool: f"SYM{index}" for index, pool in enumerate(pools)},
    )


def session(
    *,
    nonce: str = "tick",
    status: PaperStatus = PaperStatus.RUNNING,
    pools: tuple[str, ...] = ("pool-a",),
    kill_at_ts: int | None = None,
    exit_above: float = 12.0,
) -> PaperSession:
    return PaperSession(
        id=session_id(nonce=nonce),
        status=status,
        config=config(pools=pools, exit_above=exit_above),
        created_at=START,
        started_at=START,
        last_tick_at=None,
        paused_at=None,
        killed_at=None,
        kill_at_ts=kill_at_ts,
    )


def bars() -> list[Candle]:
    """The helper series, moved onto a real UTC day so the clock reads sanely."""
    return [
        helper_bar(row.ts + START, row.o, row.h, row.l, row.c, row.v) for row in trending_bars()
    ]


@pytest.fixture
def store(connection: sqlite3.Connection) -> PaperStore:
    return PaperStore(connection)


def holding_bars() -> list[Candle]:
    """Enter once and never leave: the coarser case the kill switch exists for."""
    closes = [9.0, 9.5, 10.4, 10.8, 11.2, 11.6, 12.0, 12.4, 12.8, 13.2]
    closes += [13.2] * 10
    return [
        helper_bar(START + index * STEP, close, close, close, close)
        for index, close in enumerate(closes)
    ]


def seeded(
    store: PaperStore, created: PaperSession, *, pools: tuple[str, ...] = ("pool-a",)
) -> None:
    store.create(created)
    for pool in pools:
        store.append_bars(created.id, pool, bars())


def test_a_fold_with_no_bars_is_empty_and_active() -> None:
    # given
    created = session()

    # when
    fold = fold_session(created, {})

    # then
    assert fold.bars == 0
    assert fold.trades == ()
    assert fold.state is RiskState.ACTIVE


def test_two_folds_of_the_same_bars_agree() -> None:
    # given
    created = session()
    data = {"pool-a": bars()}

    # when
    first = fold_session(created, data)
    second = fold_session(created, data)

    # then
    assert first.replay_hash() == second.replay_hash()
    assert first.trades == second.trades


def test_a_tick_writes_the_trades_and_the_marked_curve(store: PaperStore) -> None:
    # given
    created = session()
    seeded(store, created)

    # when
    report = tick_session(store, created, now=START + 19 * STEP)

    # then
    assert report.fold.trades
    assert len(store.read_trades(created.id)) == len(report.fold.trades)
    assert len(store.read_equity(created.id)) == len(report.fold.equity)
    assert report.session.status is PaperStatus.RUNNING


def test_a_second_tick_over_the_same_bars_changes_nothing(store: PaperStore) -> None:
    # given
    created = session()
    seeded(store, created)
    first = tick_session(store, created, now=START + 19 * STEP)
    before = store.get(created.id)

    # when
    second = tick_session(store, before or created, now=START + 19 * STEP + 1)

    # then
    assert second.fold.replay_hash() == first.fold.replay_hash()
    assert len(store.read_trades(created.id)) == len(first.fold.trades)
    assert store.bar_count(created.id) == 20


def test_a_killed_session_flattens_at_the_next_open(store: PaperStore) -> None:
    # given
    created = session(kill_at_ts=START + 10 * STEP, exit_above=1_000.0)
    store.create(created)
    store.append_bars(created.id, "pool-a", holding_bars())

    # when
    report = tick_session(store, created, now=START + 19 * STEP)

    # then
    flattened = [trade for trade in report.fold.trades if trade["exit_reason"] == "riskHalt"]
    assert len(flattened) == 1
    assert flattened[0]["exit_ts"] >= START + 10 * STEP
    assert report.fold.state is RiskState.KILLED


def test_a_killed_session_keeps_ticking_until_the_flatten_lands() -> None:
    # given
    created = session(status=PaperStatus.KILLED, kill_at_ts=START + 30 * STEP)

    # when
    early = created.needs_flatten({"pool-a": START + 9 * STEP})
    late = created.needs_flatten({"pool-a": START + 31 * STEP})

    # then
    assert early is True
    assert late is False


def test_a_starting_session_becomes_running_on_its_first_tick(store: PaperStore) -> None:
    # given
    created = session(status=PaperStatus.STARTING, nonce="start")
    seeded(store, created)

    # when
    report = tick_session(store, created, now=START + 19 * STEP)

    # then
    assert report.session.status is PaperStatus.RUNNING
    assert [event["kind"] for event in report.events] == ["system"]


def test_a_stale_feed_is_reported_and_shown_as_stale_feed(store: PaperStore) -> None:
    # given
    created = session(nonce="stale")
    seeded(store, created)
    last_bar = START + 19 * STEP

    # when
    report = tick_session(store, created, now=last_bar + 60 * 60)

    # then
    assert report.stale is True
    assert state_for_report(state=report.fold.state, stale=report.stale) is RiskState.STALE_FEED
    assert any(event["kind"] == "feed" for event in report.events)


def test_a_fresh_feed_is_not_called_stale(store: PaperStore) -> None:
    # given
    created = session(nonce="fresh")
    seeded(store, created)
    last_bar = START + 19 * STEP

    # when
    report = tick_session(store, created, now=last_bar + STEP)

    # then
    assert report.stale is False
    assert state_for_report(state=report.fold.state, stale=report.stale) is report.fold.state
    assert report.events == ()


def test_the_feed_status_bands_are_two_timeframes() -> None:
    # given
    seconds = Timeframe.M15.seconds

    # when
    fresh = feed_status(age_seconds=2 * seconds, timeframe_seconds=seconds)
    stale = feed_status(age_seconds=2 * seconds + 1, timeframe_seconds=seconds)

    # then
    assert fresh == "fresh"
    assert stale == "stale"
    assert feed_status(age_seconds=None, timeframe_seconds=seconds) == "unknown"


def test_the_next_bar_boundary_is_the_one_after_now() -> None:
    # given
    seconds = Timeframe.M15.seconds

    # when
    boundary = next_bar_at(now=START + 5 * seconds + 1, timeframe_seconds=seconds)

    # then
    assert boundary == START + 6 * seconds


def test_a_portfolio_session_folds_every_pool_on_one_account(store: PaperStore) -> None:
    # given
    created = session(nonce="portfolio", pools=("pool-a", "pool-b"))
    seeded(store, created, pools=("pool-a", "pool-b"))

    # when
    report = tick_session(store, created, now=START + 19 * STEP)

    # then
    assert report.fold.bars == 20
    assert {trade["pool_id"] for trade in report.fold.trades} == {"pool-a", "pool-b"}


def test_a_session_whose_bars_vanished_folds_to_nothing_rather_than_crashing(
    store: PaperStore, connection: sqlite3.Connection
) -> None:
    # given
    created = session(nonce="vanish")
    seeded(store, created)
    first = tick_session(store, created, now=START + 19 * STEP)
    connection.execute(
        "DELETE FROM paper_bars WHERE session_id = ? AND pool_id = ?", (created.id, "pool-a")
    )

    # when
    report = tick_session(store, store.get(created.id) or created, now=START + 20 * STEP)

    # then
    # the stored rows follow the fold: no bars means no invented position
    assert first.fold.trades != ()
    assert report.fold.bars == 0
    assert store.read_trades(created.id) == []


def test_a_new_bar_invalidates_the_replay_badge(store: PaperStore) -> None:
    # given
    created = session(nonce="replay-badge")
    seeded(store, created)
    tick_session(store, created, now=START + 19 * STEP)
    store.save_replay(
        created.id,
        verified=True,
        bars=20,
        trades=1,
        first_difference=None,
        checked_at=START,
    )

    # when
    tick_session(store, store.get(created.id) or created, now=START + 19 * STEP, new_bars=1)

    # then
    replay = store.get_replay(created.id)
    assert replay is not None
    assert replay["verified"] is False
