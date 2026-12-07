"""The paper session store: snapshot, dedupe, rewrite, rollback.

These tests are about the storage contract the tick relies on. The engine-side
behaviour is pinned in `test_kill_switch.py` and `test_loop.py`; here the only
question is whether a session's rows can be trusted to survive a second write.
"""

from __future__ import annotations

import sqlite3

import pytest

from helpers import simple_strategy
from strategy_lab.engine.allocate import AllocationConfig
from strategy_lab.engine.costs import CostModel
from strategy_lab.ingest.models import Candle, Timeframe
from strategy_lab.paper import PaperConfig, PaperExists, PaperSession, PaperStatus, PaperStore
from strategy_lab.paper.models import session_id
from strategy_lab.risk.config import RiskConfig

START = 19_600 * 86_400
STEP = 900


def bar(ts: int, price: float = 100.0) -> Candle:
    return Candle(ts=ts, o=price, h=price, l=price, c=price, v=1_000_000.0)


def config() -> PaperConfig:
    return PaperConfig(
        strategy=simple_strategy(),
        risk=RiskConfig(),
        costs=CostModel(),
        allocation=AllocationConfig(),
        initial_equity_usd=10_000.0,
        pools=("pool-a", "pool-b"),
        symbols={"pool-a": "AAA", "pool-b": "BBB"},
    )


def session(*, nonce: str = "test", status: PaperStatus = PaperStatus.RUNNING) -> PaperSession:
    return PaperSession(
        id=session_id(nonce=nonce),
        status=status,
        config=config(),
        created_at=START,
        started_at=START,
        last_tick_at=None,
        paused_at=None,
        killed_at=None,
        kill_at_ts=None,
    )


@pytest.fixture
def store(connection: sqlite3.Connection) -> PaperStore:
    return PaperStore(connection)


def test_a_session_round_trips_with_its_exact_inputs(store: PaperStore) -> None:
    # given
    created = session()

    # when
    store.create(created)
    read = store.get(created.id)

    # then
    assert read is not None
    assert read.config.document() == created.config.document()
    assert read.config.hash() == created.config.hash()
    assert read.strategy_name == "reproduction test"


def test_a_duplicate_session_id_is_refused(store: PaperStore) -> None:
    # given
    created = session()
    store.create(created)

    # when
    with pytest.raises(PaperExists):
        store.create(created)

    # then
    assert store.get(created.id) is not None


def test_current_ignores_a_finished_session(store: PaperStore) -> None:
    # given
    killed = session(nonce="killed", status=PaperStatus.KILLED)
    live = session(nonce="live", status=PaperStatus.RUNNING)
    store.create(killed)
    store.create(live)

    # when
    current = store.current()

    # then
    assert current is not None
    assert current.id == live.id


def test_appending_the_same_bars_twice_writes_nothing_new(store: PaperStore) -> None:
    # given
    created = session()
    store.create(created)
    bars = [bar(START + index * STEP) for index in range(5)]

    # when
    first = store.append_bars(created.id, "pool-a", bars)
    second = store.append_bars(created.id, "pool-a", bars)

    # then
    assert first == 5
    assert second == 0
    assert store.bar_count(created.id) == 5


def test_bars_come_back_per_pool_in_time_order(store: PaperStore) -> None:
    # given
    created = session()
    store.create(created)
    store.append_bars(created.id, "pool-b", [bar(START), bar(START + STEP)])
    store.append_bars(created.id, "pool-a", [bar(START + 2 * STEP)])

    # when
    bars = store.read_bars(created.id)

    # then
    assert sorted(bars) == ["pool-a", "pool-b"]
    assert [candle.ts for candle in bars["pool-b"]] == [START, START + STEP]
    assert store.last_bar_ts(created.id)["pool-a"] == START + 2 * STEP


def test_replacing_the_derived_rows_leaves_no_stale_row(store: PaperStore) -> None:
    # given
    created = session()
    store.create(created)
    store.replace_derived(
        created.id,
        trades=[{"pool_id": "pool-a", "pnl_usd": 1.0}, {"pool_id": "pool-b", "pnl_usd": 2.0}],
        equity=[
            {"ts": START, "cash_usd": 1.0, "position_usd": 0.0, "equity_usd": 1.0},
            {"ts": START + STEP, "cash_usd": 2.0, "position_usd": 0.0, "equity_usd": 2.0},
        ],
        risk_events=[{"seq": 0, "rule": "dailyLoss"}],
    )

    # when
    store.replace_derived(
        created.id,
        trades=[{"pool_id": "pool-a", "pnl_usd": 5.0}],
        equity=[{"ts": START, "cash_usd": 1.0, "position_usd": 0.0, "equity_usd": 1.0}],
        risk_events=[],
    )

    # then
    assert [trade["pnl_usd"] for trade in store.read_trades(created.id)] == [5.0]
    assert len(store.read_equity(created.id)) == 1
    assert store.read_risk_events(created.id) == []


def test_lifecycle_events_keep_their_order(store: PaperStore) -> None:
    # given
    created = session()
    store.create(created)

    # when
    store.append_events(
        created.id,
        [
            {
                "ts": START,
                "kind": "system",
                "message": "created",
                "detail": None,
                "severity": "info",
            },
        ],
    )
    store.append_events(
        created.id,
        [
            {
                "ts": START + STEP,
                "kind": "tick",
                "message": "ticked",
                "detail": "5 bars",
                "severity": "info",
            }
        ],
    )

    # then
    events = store.read_events(created.id)
    assert [event["kind"] for event in events] == ["system", "tick"]
    assert events[1]["detail"] == "5 bars"


def test_the_replay_row_is_upserted_not_duplicated(store: PaperStore) -> None:
    # given
    created = session()
    store.create(created)
    store.save_replay(
        created.id,
        verified=False,
        bars=10,
        trades=1,
        first_difference="trade 0 differs",
        checked_at=START,
    )

    # when
    store.save_replay(
        created.id, verified=True, bars=12, trades=2, first_difference=None, checked_at=START + 60
    )

    # then
    replay = store.get_replay(created.id)
    assert replay is not None
    assert replay["verified"] is True
    assert replay["bars"] == 12
    assert replay["first_difference"] is None


def test_a_failed_tick_rolls_back_its_bars(store: PaperStore) -> None:
    # given
    created = session()
    store.create(created)

    # when
    with pytest.raises(RuntimeError), store.transaction():
        store.append_bars(created.id, "pool-a", [bar(START)])
        raise RuntimeError("the fold failed")

    # then
    assert store.bar_count(created.id) == 0


def test_the_status_transition_clears_a_cleared_error(store: PaperStore) -> None:
    # given
    created = session()
    store.create(created)
    store.set_status(created.id, PaperStatus.ERROR, error="the feed dropped")

    # when
    store.set_status(created.id, PaperStatus.RUNNING)

    # then
    read = store.get(created.id)
    assert read is not None
    assert read.status is PaperStatus.RUNNING
    assert read.error is None


def test_a_paused_session_is_still_current_but_may_not_enter(store: PaperStore) -> None:
    # given
    created = session(status=PaperStatus.PAUSED)
    store.create(created)

    # when
    current = store.current()

    # then
    assert current is not None
    assert current.is_live() is True
    assert current.may_enter() is False


def test_the_fold_reads_the_same_bars_it_stored(store: PaperStore) -> None:
    # given
    created = session()
    store.create(created)
    stored = [bar(START + index * STEP, price=100.0 + index) for index in range(3)]

    # when
    store.append_bars(created.id, "pool-a", stored)
    read = store.read_bars(created.id)["pool-a"]

    # then
    assert read == stored
    assert Timeframe.M15.seconds == STEP
