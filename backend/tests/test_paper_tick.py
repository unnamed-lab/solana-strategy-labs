"""The paper fold and one tick of it.

The claims under test are the ones the demo rests on: the fold is deterministic,
a tick writes what the fold produced, a second tick over the same bars changes
nothing, and a killed session flattens at the next open rather than at the price
it had when the button was pressed.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import pytest

from helpers import bar as helper_bar
from helpers import simple_strategy, trending_bars
from strategy_lab.engine.allocate import AllocationConfig
from strategy_lab.engine.costs import CostModel
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import Candle, Timeframe
from strategy_lab.paper import PaperConfig, PaperSession, PaperStatus, PaperStore
from strategy_lab.paper.fold import fold_session
from strategy_lab.paper.models import session_id
from strategy_lab.paper.service import create_session, kill_session, pause_session, verify_session
from strategy_lab.paper.tick import feed_status, next_bar_at, state_for_report, tick_session
from strategy_lab.risk.config import RiskConfig, RiskState
from strategy_lab.store import connect
from strategy_lab.worker import tick_all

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


def test_appending_one_candle_preserves_all_prior_trades_and_marks() -> None:
    created = session()
    data = bars()
    prefixes = [fold_session(created, {"pool-a": data[:i]}) for i in range(1, len(data) + 1)]
    assert any(fold.positions for fold in prefixes) and prefixes[-1].trades
    for before, after in pairwise(prefixes):
        assert after.trades[: len(before.trades)] == before.trades
        assert after.equity[:-1] == before.equity
        assert after.risk_events[: len(before.risk_events)] == before.risk_events


def test_closed_trade_survives_append_retry_and_a_second_position(
    store: PaperStore, connection: sqlite3.Connection
) -> None:
    # given: synthetic closes at +3600 and +4500 used to force two different sales
    created = session()
    sid = created.id
    store.create(created)
    data = bars()
    for n in (5, 6):
        store.append_bars(sid, "pool-a", data[:n])
        tick_session(store, created, now=START + n * STEP + 15)
        assert store.read_trades(sid) == []
        (position,) = store.read_positions(sid)
        assert position["entry_ts"] == START + 2 * STEP
        assert position["entry_price"] == pytest.approx(10.005101)
        assert position["quantity"] == pytest.approx(100.948506167)
        assert store.read_equity(sid)[-1]["cash_usd"] == pytest.approx(8986.95)

    store.append_bars(sid, "pool-a", data[6:7])
    tick_session(store, created, now=START + 7 * STEP + 15)
    (trade,) = store.read_trades(sid)
    assert trade["exit_reason"] == "signal"
    assert trade["entry_ts"] == data[2].ts
    assert trade["exit_ts"] == data[6].ts
    assert trade["exit_price"] == pytest.approx(11.993854634)
    assert trade["entry_price"] == position["entry_price"]
    assert trade["quantity"] == position["quantity"]
    assert trade["fees_usd"] == pytest.approx(6.7022851255)
    assert trade["slippage_usd"] == pytest.approx(1.1353038323)
    assert trade["pnl_usd"] == pytest.approx(194.059423376)
    marks = store.read_equity(sid)
    assert marks[-1]["equity_usd"] == pytest.approx(10_000 + trade["pnl_usd"])
    assert marks[-1]["cash_usd"] == marks[-1]["equity_usd"]
    assert store.read_positions(sid) == []
    connection.executescript("""
        CREATE TEMP TRIGGER keep_trade BEFORE DELETE ON paper_trades
        BEGIN SELECT RAISE(ABORT, 'deleted a closed trade'); END;
        CREATE TEMP TRIGGER fixed_trade BEFORE UPDATE ON paper_trades
        BEGIN SELECT RAISE(ABORT, 'updated a closed trade'); END;
        CREATE TEMP TRIGGER keep_mark BEFORE DELETE ON paper_equity
        BEGIN SELECT RAISE(ABORT, 'deleted a published mark'); END;
    """)

    # when: one ordinary append, a duplicate, then a distinct entry and exit
    assert store.append_bars(sid, "pool-a", data[7:8]) == 1
    tick_session(store, created, now=START + 8 * STEP + 15, new_bars=1)
    assert store.append_bars(sid, "pool-a", data[:8]) == 0
    tick_session(store, created, now=START + 8 * STEP + 16)
    assert store.read_trades(sid) == [trade]
    assert store.read_equity(sid) == [*marks, {**marks[-1], "ts": data[7].ts}]

    for i, close in enumerate((11.0, 13.0, 9.0), start=8):
        bar = helper_bar(START + i * STEP, close, close, close, close)
        store.append_bars(sid, "pool-a", [bar])
        tick_session(store, created, now=bar.ts + STEP + 15, new_bars=1)
        if i == 9:
            assert store.read_positions(sid)[0]["entry_ts"] == bar.ts
            assert store.read_trades(sid) == [trade]

    # then: the original execution and the entire prior account curve survive
    first, second = store.read_trades(sid)
    assert first == trade
    assert second["entry_ts"] == START + 9 * STEP
    assert store.read_equity(sid)[:7] == marks
    assert store.read_equity(sid)[-1]["cash_usd"] == pytest.approx(
        10_000 + first["pnl_usd"] + second["pnl_usd"]
    )


def test_restart_after_staging_does_not_reuse_verification(tmp_path: Path) -> None:
    # given: a verified closed trade, interrupted after staging the next candle
    path = tmp_path / "session.sqlite"
    created = session()
    sid = created.id
    data = bars()
    now = START + 7 * STEP + 15
    with closing(connect(path)) as db:
        store = PaperStore(db)
        store.create(created)
        store.append_bars(sid, "pool-a", data[:7])
        tick_session(store, created, now=now)
        original = store.read_trades(sid)
        assert original and verify_session(store, created, now=now).verified
        assert store.append_bars(sid, "pool-a", data[7:8]) == 1

    # when: the worker starts again and the provider repeats the whole batch
    with closing(connect(path)) as db:
        store = PaperStore(db)
        restored = store.get(sid)
        assert restored is not None
        badge = store.get_replay(sid)
        assert badge is not None and not badge["verified"]
        assert store.append_bars(sid, "pool-a", data[:8]) == 0
        tick_session(store, restored, now=now + STEP)

        # then: publish once and require a new verification
        assert store.read_trades(sid) == original
        assert len(store.read_equity(sid)) == 8
        assert store.get_replay(sid) == badge
        assert verify_session(store, restored, now=now + STEP).verified


def test_conflicting_candle_is_reported_once_and_does_not_reprice_the_exit(
    tmp_path: Path,
) -> None:
    # given
    created = session()
    sid = created.id
    data = bars()[:7]
    now = START + 7 * STEP + 15
    path = tmp_path / "correction.sqlite"
    with closing(connect(path)) as db:
        store = PaperStore(db)
        store.create(created)
        store.append_bars(sid, "pool-a", data)
        tick_session(store, created, now=now)
        original = store.read_trades(sid)
        assert original and verify_session(store, created, now=now).verified

    # when: a corrected exit open is delivered twice, mixed with exact duplicates
    changed = replace(data[6], o=10.0)
    for observed in (now + 1, now + 2):
        with closing(connect(path)) as db:
            store = PaperStore(db)
            batch = [changed, data[5], changed]
            assert store.append_bars(sid, "pool-a", batch, observed_at=observed) == 0
            tick_session(store, created, now=observed)

            # then
            assert store.read_bars(sid)["pool-a"] == data
            assert store.read_trades(sid) == original
            assert verify_session(store, created, now=observed).verified
            (notice,) = store.read_events(sid)
            assert notice["kind"] == "feed" and notice["severity"] == "warning"
            assert notice["ts"] == now + 1
            assert str(changed.ts) in notice["detail"] and "pool-a" in notice["detail"]


def test_failed_account_publication_rolls_back_a_new_exit(tmp_path: Path) -> None:
    # given: fail on the heartbeat, after the exit, mark and position writes
    created = session()
    sid = created.id
    now = START + 6 * STEP + 15
    path = tmp_path / "interrupted.sqlite"
    with closing(connect(path)) as db:
        store = PaperStore(db)
        store.create(created)
        store.append_bars(sid, "pool-a", bars()[:6])
        last = tick_session(store, created, now=now)
        store.append_bars(sid, "pool-a", bars()[6:7])
        db.execute("""
            CREATE TEMP TRIGGER reject_tick BEFORE UPDATE OF last_tick_at ON paper_sessions
            BEGIN SELECT RAISE(ABORT, 'heartbeat failed'); END
        """)

        # when
        with pytest.raises(sqlite3.IntegrityError, match="heartbeat failed"):
            tick_session(store, created, now=now + STEP, feed_error="synthetic timeout")

    # then: reopen the committed state and catch up to the uninterrupted reference
    with closing(connect(path)) as db:
        store = PaperStore(db)
        restored = store.get(sid)
        assert restored == last.session
        assert store.read_positions(sid) == list(last.fold.positions)
        assert store.read_equity(sid) == list(last.fold.equity)
        assert store.read_trades(sid) == store.read_events(sid) == []
        tick_session(store, restored, now=now + STEP)
        uninterrupted = fold_session(created, {"pool-a": bars()[:7]})
        assert len(uninterrupted.trades) == 1
        assert store.read_trades(sid) == list(uninterrupted.trades)
        assert store.read_positions(sid) == []
        assert store.read_equity(sid) == list(uninterrupted.equity)
        assert store.read_risk_events(sid) == list(uninterrupted.risk_events)


def test_old_paper_folds_are_not_rewritten_under_new_semantics() -> None:
    current = session()
    doc = current.config.document()
    assert doc.pop("engine_version") == "0.9.0"
    old = replace(current, config=PaperConfig.from_document(doc))
    with pytest.raises(ValueError, match="original engine"):
        fold_session(old, {"pool-a": bars()})


def test_worker_with_an_old_running_snapshot_cannot_publish_through_a_pause(
    store: PaperStore,
) -> None:
    # given: the pause arrives while the worker is obtaining the next candle
    created = session()
    store.create(created)
    store.append_bars(created.id, "pool-a", bars()[:6])
    now = START + 6 * STEP + 15
    running = tick_session(store, created, now=now).session
    paused = pause_session(store, running, now=now + 1)
    store.append_bars(created.id, "pool-a", bars()[6:7])

    # when
    report = tick_session(store, running, now=now + STEP)

    # then
    assert not report.write and report.session == paused
    assert store.read_trades(created.id) == []
    assert store.read_positions(created.id)[0]["entry_ts"] == START + 2 * STEP
    assert store.get(created.id) == paused


@pytest.mark.parametrize("change", ["append", "trade"])
def test_verification_cannot_certify_an_older_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    # given: a second connection changes the state between the verifier's read and write
    path = tmp_path / "verify.sqlite"
    created = session()
    now = START + 7 * STEP + 15
    with closing(connect(path)) as db, closing(connect(path)) as other:
        store = PaperStore(db)
        store.create(created)
        store.append_bars(created.id, "pool-a", bars()[:7])
        tick_session(store, created, now=now)
        read = store.read_bars

        def read_then_change(sid: str) -> dict[str, list[Candle]]:
            snapshot = read(sid)
            if change == "append":
                PaperStore(other).append_bars(sid, "pool-a", bars()[7:8])
            else:
                other.execute(
                    "UPDATE paper_trades SET payload_json = ? WHERE session_id = ?",
                    ('{"pnl_usd": 0}', sid),
                )
            return snapshot

        monkeypatch.setattr(store, "read_bars", read_then_change)
        # when
        report = verify_session(store, created, now=now + STEP)

        # then
        assert not report.verified
        badge = store.get_replay(created.id)
        assert badge is None or not badge["verified"]


@pytest.mark.parametrize("status", [PaperStatus.PAUSED, PaperStatus.KILLED])
async def test_stale_worker_failure_cannot_undo_a_control(
    store: PaperStore, cache: CandleCache, monkeypatch: pytest.MonkeyPatch, status: PaperStatus
) -> None:
    # given: a control commits while a worker is computing a result that will fail
    created = session()
    seeded(store, created)
    control = pause_session if status is PaperStatus.PAUSED else kill_session

    def interrupted(sid: str) -> dict[str, list[Candle]]:
        control(store, created, now=START + 1)
        raise ValueError("interrupted fold")

    monkeypatch.setattr(store, "read_bars", interrupted)

    # when
    await tick_all(store=store, cache=cache, client=None, now=START)

    # then
    current = store.get(created.id)
    assert current is not None and current.status is status
    assert len(store.read_events(created.id)) == 1


def test_initial_snapshot_failure_leaves_no_session(
    connection: sqlite3.Connection, store: PaperStore, cache: CandleCache
) -> None:
    # given: an interrupted initial snapshot must not occupy the owner's slot
    cfg = config()
    cache.upsert_candles("pool-a", Timeframe.M15, bars())
    connection.execute("""
        CREATE TEMP TRIGGER reject_snapshot BEFORE INSERT ON paper_bars
        BEGIN SELECT RAISE(ABORT, 'snapshot failed'); END
    """)

    # when
    with pytest.raises(sqlite3.IntegrityError, match="snapshot failed"):
        create_session(
            store=store,
            cache=cache,
            strategy=cfg.strategy,
            risk=cfg.risk,
            costs=cfg.costs,
            allocation=cfg.allocation,
            initial_equity_usd=cfg.initial_equity_usd,
            pool_ids=list(cfg.pools),
            symbols=cfg.symbols,
            now=START + 20 * STEP + 15,
            nonce="interrupt",
            owner="synthetic-owner",
        )

    # then
    assert store.recent() == []


def test_paper_tick_rejects_backfill_that_would_rewrite_history(store: PaperStore) -> None:
    created = session()
    store.create(created)
    store.append_bars(created.id, "pool-a", bars()[1:])
    tick_session(store, created, now=START + 21 * STEP)
    original = store.read_equity(created.id)
    store.append_bars(created.id, "pool-a", bars()[:1])
    with pytest.raises(ValueError, match="history"):
        tick_session(store, created, now=START + 22 * STEP)
    assert store.read_equity(created.id) == original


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
    # the missing source produces no new bars and cannot erase published trades
    assert first.fold.trades != ()
    assert report.fold.bars == 0
    assert report.stale and not report.write
    assert store.read_trades(created.id) == list(first.fold.trades)
    assert store.read_equity(created.id) == list(first.fold.equity)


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
