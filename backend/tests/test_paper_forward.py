"""Offline forward-paper checks. Prices and stored provider evidence are synthetic."""

from __future__ import annotations

import hashlib
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from threading import Barrier
from typing import Any

import pytest

from forward_fixture import END, MARKET, NOW, OTHER, OWNER, POOL, WALLET, document, seed
from helpers import bar as helper_bar
from helpers import simple_strategy, trending_bars
from strategy_lab.engine.allocate import AllocationConfig
from strategy_lab.engine.costs import CostModel
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import Candle, Timeframe
from strategy_lab.ingest.provenance import record_candle_provenance
from strategy_lab.paper import PaperConfig, PaperSession, PaperStatus, PaperStore
from strategy_lab.paper import service as paper
from strategy_lab.paper.models import Receipt
from strategy_lab.paper.tick import tick_session
from strategy_lab.paper_schema import install_paper_schema, rollback_paper_schema
from strategy_lab.risk.config import RiskConfig
from strategy_lab.store import SCHEMA_SQL, connect
from strategy_lab.strategy.saved import SavedStrategy, SavedStrategyStore

STEP = 900
START = 19_600 * 86_400


def legacy_session() -> PaperSession:
    strategy = simple_strategy()
    config = PaperConfig(
        strategy=strategy,
        risk=RiskConfig(max_symbol_notional_pct=100.0),
        costs=CostModel(),
        allocation=AllocationConfig(),
        initial_equity_usd=10_000.0,
        pools=("pool-a",),
        symbols={"pool-a": "SYM0"},
    )
    return PaperSession(
        id="paper_migration_test",
        status=PaperStatus.RUNNING,
        config=config,
        created_at=START,
        started_at=START,
        last_tick_at=None,
        paused_at=None,
        killed_at=None,
        kill_at_ts=None,
    )


def legacy_bars() -> list[Candle]:
    return [
        helper_bar(row.ts + START, row.o, row.h, row.l, row.c, row.v) for row in trending_bars()
    ]


def test_forward_upgrade_preserves_the_v4_experiment(tmp_path: Path) -> None:
    # given: only the v4 schema and a published trade
    # Pin the source DDL at 970116c so a later schema change cannot silently
    # upgrade the input to this migration test along with the implementation.
    assert hashlib.sha256(SCHEMA_SQL.encode()).hexdigest() == (
        "76aebb33a7dbcdbaeff91e351d7041186d7c04c11f2d1577c3709d38fc72b7aa"
    )
    path = tmp_path / "v4.sqlite"
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        db.row_factory = sqlite3.Row
        db.executescript(SCHEMA_SQL)
        db.execute("INSERT INTO schema_meta VALUES ('version', '4')")
        legacy = legacy_session()
        store = PaperStore(db)
        store.create(legacy)
        store.append_bars(legacy.id, "pool-a", legacy_bars()[:7])
        tick_session(store, legacy, now=START + 7 * STEP + 15)
        original = store.read_trades(legacy.id)
        assert original

    # when: run the additive migration twice, including on restart
    for _ in range(2):
        with closing(connect(path)) as db:
            # then: the old rows are untouched and have no invented ledger
            assert dict(db.execute("SELECT key,value FROM schema_meta")).get("paper") == "2"
            assert PaperStore(db).read_trades(legacy.id) == original
            assert PaperStore(db).current() == PaperStore(db).get(legacy.id)
            assert db.execute("SELECT count(*) FROM paper_forward").fetchone()[0] == 0
            assert db.execute("PRAGMA foreign_key_check").fetchone() is None


def test_unknown_forward_schema_cannot_be_silently_downgraded(tmp_path: Path) -> None:
    # given
    path = tmp_path / "future.sqlite"
    with closing(connect(path)) as db:
        db.execute("INSERT OR REPLACE INTO schema_meta VALUES ('paper','999')")
    # when, then
    with pytest.raises(ValueError, match="paper schema"), closing(connect(path)):
        pass


def test_failed_paper_install_rolls_back_and_reopens_cleanly(tmp_path: Path) -> None:
    # given a v4 database with a conflicting object where the extension belongs
    path = tmp_path / "conflict.sqlite"
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        db.row_factory = sqlite3.Row
        db.executescript(SCHEMA_SQL)
        db.execute("CREATE TABLE paper_owner_history (note TEXT)")
    # when the installer meets it, the connection is refused and closed
    with pytest.raises(sqlite3.Error), closing(connect(path)):
        pass
    # then no marker or partial extension table survives the failed install
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        assert db.execute("SELECT value FROM schema_meta WHERE key='paper'").fetchone() is None
        assert (
            db.execute("SELECT 1 FROM sqlite_master WHERE name='paper_forward'").fetchone() is None
        )
        db.execute("DROP TABLE paper_owner_history")
    # and removing the conflict lets a fresh connection install and reopen
    with closing(connect(path)) as db:
        assert db.execute("SELECT value FROM schema_meta WHERE key='paper'").fetchone()[0] == "2"
        assert PaperStore(db).recent() == []


def test_rollback_cannot_race_a_new_session_between_preflight_and_ddl(
    tmp_path: Path, connection: sqlite3.Connection
) -> None:
    # given: another writer tries to reserve the database at the empty check
    attempts: list[str] = []
    with closing(connect(tmp_path / "test.sqlite", initialise=False)) as other:
        other.execute("PRAGMA busy_timeout=0")

        def writer(statement: str) -> None:
            if "FROM paper_forward LIMIT" in statement:
                try:
                    other.execute("BEGIN IMMEDIATE")
                except sqlite3.OperationalError as exc:
                    attempts.append(str(exc))
                else:
                    attempts.append("admitted")
                    other.rollback()

        connection.set_trace_callback(writer)
        try:
            rollback_paper_schema(connection)
        finally:
            connection.set_trace_callback(None)
    # then: no concurrent writer could have populated the extension before DROP
    assert attempts == ["database is locked"]


def test_schema_rollback_is_safe_only_before_forward_records(
    connection: sqlite3.Connection,
) -> None:
    # given one legacy session whose booked rows predate the forward extension
    assert (
        connection.execute("SELECT value FROM schema_meta WHERE key='paper'").fetchone()[0] == "2"
    )
    legacy = legacy_session()
    PaperStore(connection).create(legacy)
    connection.execute(
        "INSERT INTO paper_trades(session_id,seq,payload_json) VALUES (?,?,?)",
        (legacy.id, 0, '{"entry_fee_usd":3.25,"realised_usd":-4.5}'),
    )
    connection.execute(
        "INSERT INTO paper_events(session_id,seq,ts,kind,message,severity) "
        "VALUES (?,0,1,'closed','legacy row','info')",
        (legacy.id,),
    )
    # when
    rollback_paper_schema(connection)
    # then old experiment tables remain and only the extension is removed
    assert (
        connection.execute("SELECT value FROM schema_meta WHERE key='version'").fetchone()[0] == "4"
    )
    assert connection.execute("SELECT 1 FROM sqlite_master WHERE name='paper_sessions'").fetchone()
    assert (
        connection.execute("SELECT 1 FROM sqlite_master WHERE name='paper_forward'").fetchone()
        is None
    )
    assert connection.execute("SELECT value FROM schema_meta WHERE key='paper'").fetchone() is None
    assert PaperStore(connection).read_trades(legacy.id) == [
        {"entry_fee_usd": 3.25, "realised_usd": -4.5}
    ]
    assert PaperStore(connection).read_events(legacy.id) == [
        {
            "ts": 1,
            "kind": "closed",
            "message": "legacy row",
            "detail": None,
            "severity": "info",
        }
    ]
    install_paper_schema(connection)
    saved = seed(connection)
    sid = service(connection).start(request(saved), key="start", now=NOW).session_id
    with pytest.raises(ValueError, match="after forward sessions exist"):
        rollback_paper_schema(connection)
    assert PaperStore(connection).get(sid) is None
    assert PaperStore(connection).forward(OWNER, sid) is not None


@pytest.fixture
def saved(connection: sqlite3.Connection) -> SavedStrategy:
    return seed(connection)


def service(db: sqlite3.Connection, wallet: str = WALLET) -> paper.ForwardSessions:
    return paper.ForwardSessions(db, wallet=wallet, market=paper.SpotMarket.model_validate(MARKET))


def request(saved: SavedStrategy, **changes: Any) -> paper.ForwardStart:
    return paper.ForwardStart.model_validate(
        dict(saved_id=saved.id, revision=saved.revision, pool_id=POOL, initial_equity_usd=1234.5)
        | changes
    )


def test_saved_revision_starts_flat_and_survives_draft_deletion(
    tmp_path: Path, connection: sqlite3.Connection, saved: SavedStrategy
) -> None:
    # given a day containing historical entry and exit signals and one forming bar
    sessions = service(connection)
    receipt = sessions.start(request(saved), key="first", now=NOW)
    first = sessions.get(receipt.session_id)
    assert first is not None
    assert (receipt.status, receipt.revision) == (PaperStatus.RUNNING, 1)
    assert first.session.owner == OWNER
    assert first.account.cash_usd == first.account.equity_usd == first.account.peak_usd == 1234.5
    assert first.account.realised_usd == first.account.fees_usd == 0
    assert first.account.pending is None and first.last_processed_ts is None
    assert first.last_data_at == END + 15
    cfg = first.session.config
    assert cfg.forward is not None
    assert cfg.forward.saved_id == saved.id and cfg.forward.saved_revision == 1
    assert cfg.forward.strategy_hash == saved.strategy_hash == cfg.strategy.strategy_hash()
    assert cfg.forward.first_open_ts == END + STEP
    assert cfg.forward.execution == "prior-bar/v1"
    assert cfg.forward.valuation == "mark-last-close/v1"
    assert cfg.risk.max_positions == cfg.risk.max_leverage == 1
    assert cfg.risk.quantity_increment == 1e-6 and cfg.costs.fee_bps == 25.0
    assert cfg.pools == (POOL,) and cfg.forward.market.base_mint == MARKET["base_mint"]

    # when: the saved strategy changes and is deleted
    drafts = SavedStrategyStore(connection)
    drafts.update(OWNER, saved.id, expected_revision=1, document=document() | {"name": "edited"})
    drafts.delete(OWNER, saved.id, expected_revision=2)
    with closing(connect(tmp_path / "test.sqlite")) as db:
        # then: the snapshot and first receipt can still be recovered
        reopened = service(db)
        assert reopened.start(request(saved), key="first", now=NOW + 86_400) == receipt
        assert reopened.get(receipt.session_id) == first
        store = PaperStore(db)
        assert store.read_positions(receipt.session_id) == []
        assert store.read_trades(receipt.session_id) == []
        assert store.read_equity(receipt.session_id) == []
        series = store.read_bars(receipt.session_id)[POOL]
        assert len(series) == 96 and series[-1].ts == END - STEP
        evidence = db.execute(
            "SELECT o.ts, o.observed_at, o.candle_hash = p.candle_hash FROM paper_observations o "
            "JOIN candle_provenance p USING(pool_id,ts) WHERE o.session_id=? ORDER BY o.ts",
            (receipt.session_id,),
        ).fetchall()
        assert [tuple(row) for row in evidence] == [(bar.ts, END + 15, 1) for bar in series]


def test_forward_sessions_are_private_and_invisible_to_experimental_discovery(
    connection: sqlite3.Connection, saved: SavedStrategy
) -> None:
    # given
    legacy = PaperStore(connection)
    older = legacy_session()
    legacy.create(older)
    owner = service(connection)
    # when
    sid = owner.start(request(saved), key="start", now=NOW).session_id
    # then
    assert legacy.get(sid) is None and legacy.live_for_owner(OWNER) is None
    assert legacy.current() == older
    assert legacy.recent() == legacy.recent(status=PaperStatus.RUNNING) == [older]
    assert owner.get(older.id) is None and service(connection, OTHER).get(sid) is None
    with pytest.raises(paper.ForwardError, match="unavailable"):
        service(connection, OTHER).events(sid)
    assert [event["kind"] for event in owner.events(sid)] == ["created", "started"]
    assert owner.events(sid, after=0, limit=1) == [owner.events(sid)[1]]


@pytest.mark.parametrize("amount", [0, -1, 10_000_001, float("nan"), float("inf"), True])
def test_bad_virtual_cash_is_refused(saved: SavedStrategy, amount: float) -> None:
    with pytest.raises(ValueError, match="initial_equity_usd"):
        request(saved, initial_equity_usd=amount)


@pytest.mark.parametrize(
    "change",
    [
        {"shortEntry": document()["entry"]},
        {"baseTimeframe": "1h"},
        {"sizing": {"type": "fixedUsd", "usd": 1}},
        {"sizing": {"type": "riskPct", "pct": 0.26}},
        {"stops": {"stopLoss": {"type": "percent", "pct": 100}}},
        {"stops": {"stopLoss": {"type": "atr", "tf": "15m", "period": 120, "mult": 2}}},
    ],
)
def test_unsupported_or_cold_strategy_cannot_start(
    connection: sqlite3.Connection, saved: SavedStrategy, change: dict[str, Any]
) -> None:
    draft = SavedStrategyStore(connection).create(OWNER, document() | change, now=END)
    with pytest.raises(paper.ForwardError, match="strategy"):
        service(connection).start(request(draft), key="invalid", now=NOW)
    assert connection.execute("SELECT count(*) FROM paper_sessions").fetchone()[0] == 0


def test_ownership_revision_and_market_must_all_match(
    connection: sqlite3.Connection, saved: SavedStrategy
) -> None:
    sessions = service(connection)
    with pytest.raises(paper.ForwardError, match="signed-in"):
        service(connection, "guest:someone")
    with pytest.raises(paper.ForwardError, match="unavailable"):
        service(connection, OTHER).start(request(saved), key="start", now=NOW)
    with pytest.raises(paper.ForwardError, match="revision"):
        sessions.start(request(saved, revision=2), key="start", now=NOW)
    with pytest.raises(paper.ForwardError, match="market"):
        paper.ForwardSessions(connection, wallet=WALLET).start(request(saved), key="a", now=NOW)
    with pytest.raises(paper.ForwardError, match="market"):
        sessions.start(request(saved, pool_id=OTHER), key="start", now=NOW)
    connection.execute("UPDATE pools SET base_token = ?", (OTHER,))
    with pytest.raises(paper.ForwardError, match="market"):
        sessions.start(request(saved), key="start", now=NOW)
    draft = SavedStrategyStore(connection).update(
        OWNER, saved.id, expected_revision=1, archived=True
    )
    with pytest.raises(paper.ForwardError, match="unavailable"):
        sessions.start(request(draft), key="start", now=NOW)
    assert connection.execute("SELECT count(*) FROM paper_commands").fetchone()[0] == 0


@pytest.mark.parametrize("observed_at", [END + 14, NOW + 1])
def test_premature_or_future_provenance_rejects_start(
    connection: sqlite3.Connection, observed_at: int
) -> None:
    draft = seed(connection, observed_at=observed_at)
    with pytest.raises(paper.ForwardError, match="observation"):
        service(connection).start(request(draft), key="start", now=NOW)


def test_missing_coverage_or_source_rejects_start(
    connection: sqlite3.Connection, saved: SavedStrategy
) -> None:
    with pytest.raises(paper.ForwardError, match="warm-up"):
        service(connection).start(request(saved), key="start", now=NOW + STEP)
    connection.execute("DELETE FROM fetch_log")
    with pytest.raises(paper.ForwardError, match="warm-up"):
        service(connection).start(request(saved), key="start", now=NOW)


@pytest.mark.parametrize("tamper", ["source", "hash", "candle"])
def test_tampered_cache_evidence_cannot_be_pinned(
    connection: sqlite3.Connection, saved: SavedStrategy, tamper: str
) -> None:
    # given matching cache rows and CoinGecko fingerprints before an alteration
    if tamper == "source":
        connection.execute(
            "UPDATE candle_provenance SET source='fixture' WHERE pool_id=? AND ts=?",
            (POOL, END - 10 * STEP),
        )
    elif tamper == "hash":
        connection.execute(
            "UPDATE candle_provenance SET candle_hash=? WHERE pool_id=? AND ts=?",
            ("0" * 64, POOL, END - 10 * STEP),
        )
    else:
        connection.execute(
            "UPDATE candles SET c=c+0.01 WHERE pool_id=? AND tf=? AND ts=?",
            (POOL, "15m", END - 10 * STEP),
        )
    # when, then
    with pytest.raises(paper.ForwardError, match="warm-up"):
        service(connection).start(request(saved), key="tampered", now=NOW)
    assert connection.execute("SELECT count(*) FROM paper_sessions").fetchone()[0] == 0


def test_idempotency_keys_are_scoped_to_authenticated_owners(
    connection: sqlite3.Connection, saved: SavedStrategy
) -> None:
    # given a completed receipt for one owner
    owner_a = service(connection)
    receipt_a = owner_a.start(request(saved), key="shared", now=NOW)
    owner_a.control(receipt_a.session_id, "stop", revision=1, key="stop-a", now=NOW + 1)
    saved_b = SavedStrategyStore(connection).create(f"wallet:{OTHER}", document(), now=END)
    # when
    owner_b = service(connection, OTHER)
    receipt_b = owner_b.start(request(saved_b), key="shared", now=NOW)
    # then a repeated key never reveals or controls another owner's session
    assert receipt_b.session_id != receipt_a.session_id
    assert owner_b.get(receipt_a.session_id) is None
    assert owner_a.get(receipt_b.session_id) is None
    assert owner_a.start(request(saved), key="shared", now=NOW + 5) == receipt_a


def test_controls_are_versioned_and_retries_return_first_receipt(
    connection: sqlite3.Connection, saved: SavedStrategy, tmp_path: Path
) -> None:
    # given
    sessions = service(connection)
    sid = sessions.start(request(saved), now=NOW, key="start").session_id
    with pytest.raises(paper.ForwardError, match="different inputs"):
        sessions.start(request(saved, initial_equity_usd=20), now=NOW, key="start")
    with pytest.raises(paper.ForwardError, match="unavailable"):
        service(connection, OTHER).control(sid, "pause", revision=1, key="pause", now=NOW)
    paused = sessions.control(sid, "pause", revision=1, key="pause", now=NOW + 1)
    assert paused.status == PaperStatus.PAUSED and paused.revision == 2
    with pytest.raises(paper.ForwardError, match="active"):
        sessions.start(request(saved), now=NOW + 1, key="other")
    with pytest.raises(paper.ForwardError, match="revision"):
        sessions.control(sid, "resume", revision=1, key="resume", now=NOW + 2)
    with pytest.raises(paper.ForwardError, match="different inputs"):
        sessions.control(sid, "stop", revision=2, key="pause", now=NOW + 2)
    with pytest.raises(paper.ForwardError, match="reconcile"):
        sessions.control(sid, "resume", revision=2, key="resume", now=NOW + STEP)
    # when
    resumed = sessions.control(sid, "resume", revision=2, key="resume", now=NOW + 3)
    assert resumed.status == PaperStatus.RUNNING and resumed.revision == 3
    stopped = sessions.control(sid, "stop", revision=3, key="stop", now=NOW + 4)
    assert stopped.status == PaperStatus.STOPPED and stopped.revision == 4
    # then
    with closing(connect(tmp_path / "test.sqlite")) as db:
        reopened = service(db)
        assert reopened.control(sid, "pause", revision=1, key="pause", now=NOW + 5) == paused
        state = reopened.get(sid)
        assert state and state.session.status == PaperStatus.STOPPED
        assert state.session.paused_at is None and state.resumed_at == NOW + 3
        assert state.stopped_at == NOW + 4 and state.stop_reason == "user"
        with pytest.raises(paper.ForwardError, match="cannot"):
            reopened.control(sid, "resume", revision=4, key="restart", now=NOW + 6)
        events = reopened.events(sid)
        assert [event["kind"] for event in events] == [
            "created",
            "started",
            "paused",
            "resumed",
            "stopped",
        ]
        assert len({event["event_id"] for event in events}) == 5
        assert reopened.start(request(saved), key="other", now=NOW + 7).session_id != sid


def test_stop_retains_exposure_and_owner_slot_until_an_executable_exit(
    connection: sqlite3.Connection, saved: SavedStrategy
) -> None:
    # given an unresolved inventory projection
    sessions = service(connection)
    sid = sessions.start(request(saved), now=NOW, key="start").session_id
    connection.execute("INSERT INTO paper_positions VALUES (?,0,?)", (sid, '{"quantity":1.5}'))
    # when
    stopping = sessions.control(sid, "stop", revision=1, key="exit", now=NOW + 1)
    # then
    assert stopping.status == PaperStatus.STOPPING
    state = sessions.get(sid)
    assert state and state.stopped_at is None and state.session.kill_at_ts == END + STEP
    assert sessions.store.read_positions(sid) == [{"quantity": 1.5}]
    assert sessions.store.read_trades(sid) == []
    with pytest.raises(paper.ForwardError, match="active"):
        sessions.start(request(saved), now=NOW + 2, key="new")


def test_last_write_failure_rolls_back_session_and_control(
    connection: sqlite3.Connection, saved: SavedStrategy
) -> None:
    # given
    sessions = service(connection)
    connection.execute(
        "CREATE TEMP TRIGGER fail_receipt BEFORE INSERT ON paper_commands "
        "BEGIN SELECT RAISE(ABORT, 'interrupted'); END"
    )
    # when
    with pytest.raises(sqlite3.IntegrityError, match="interrupted"):
        sessions.start(request(saved), now=NOW, key="start")
    # then
    counts = connection.execute(
        "SELECT (SELECT count(*) FROM paper_sessions), (SELECT count(*) FROM paper_bars), "
        "(SELECT count(*) FROM paper_observations), (SELECT count(*) FROM paper_events), "
        "(SELECT count(*) FROM paper_event_keys), (SELECT count(*) FROM paper_forward)"
    ).fetchone()
    assert tuple(counts) == (0, 0, 0, 0, 0, 0)
    connection.execute("DROP TRIGGER fail_receipt")
    sid = sessions.start(request(saved), now=NOW, key="start").session_id
    before = sessions.get(sid)
    connection.execute(
        "CREATE TEMP TRIGGER fail_journal BEFORE INSERT ON paper_event_keys "
        "BEGIN SELECT RAISE(ABORT, 'interrupted'); END"
    )
    with pytest.raises(sqlite3.IntegrityError, match="interrupted"):
        sessions.control(sid, "pause", revision=1, key="pause", now=NOW + 1)
    assert sessions.get(sid) == before
    assert connection.execute("SELECT count(*) FROM paper_events").fetchone()[0] == 2
    assert connection.execute("SELECT count(*) FROM paper_commands").fetchone()[0] == 1


@pytest.mark.parametrize("same_key", [False, True])
def test_two_connections_start_exactly_one_session(
    tmp_path: Path, saved: SavedStrategy, connection: sqlite3.Connection, same_key: bool
) -> None:
    # given two independent writers
    barrier = Barrier(2, timeout=10)

    def start(key: str) -> str:
        with closing(connect(tmp_path / "test.sqlite", initialise=False)) as db:
            barrier.wait()
            try:
                return service(db).start(request(saved), now=NOW, key=key).session_id
            except paper.ForwardError as exc:
                assert exc.status == 409
                return "conflict"

    # when
    with ThreadPoolExecutor(2) as pool:
        ids = list(pool.map(start, ["one", "one" if same_key else "two"]))
    # then
    assert ids.count("conflict") == (0 if same_key else 1)
    assert len(set(ids) - {"conflict"}) == 1
    assert connection.execute("SELECT count(*) FROM paper_sessions").fetchone()[0] == 1
    assert connection.execute("SELECT count(*) FROM paper_event_keys").fetchone()[0] == 2


@pytest.mark.parametrize(
    ("action_a", "action_b", "same_key"),
    [("pause", "pause", True), ("pause", "stop", False)],
)
def test_two_connections_cannot_apply_conflicting_controls_to_one_revision(
    tmp_path: Path,
    connection: sqlite3.Connection,
    saved: SavedStrategy,
    action_a: str,
    action_b: str,
    same_key: bool,
) -> None:
    # given a single session and two requests based on the same revision
    sid = service(connection).start(request(saved), key="start", now=NOW).session_id
    barrier = Barrier(2, timeout=10)

    def control(action: str, key: str) -> Receipt | str:
        with closing(connect(tmp_path / "test.sqlite", initialise=False)) as db:
            barrier.wait()
            try:
                return service(db).control(sid, action, revision=1, key=key, now=NOW + 1)
            except paper.ForwardError as exc:
                assert exc.status == 409
                return "conflict"

    # when two independent connections commit at once
    key_a = "shared" if same_key else "pause"
    key_b = "shared" if same_key else "stop"
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(control, (action_a, action_b), (key_a, key_b)))

    # then only one semantic transition is journalled; same-key retries agree
    state = service(connection).get(sid)
    assert state is not None and state.revision == 2
    assert state.session.status in {PaperStatus.PAUSED, PaperStatus.STOPPED}
    assert connection.execute("SELECT count(*) FROM paper_event_keys").fetchone()[0] == 3
    assert connection.execute("SELECT count(*) FROM paper_commands").fetchone()[0] == 2
    winner = Receipt(sid, state.session.status, 2)
    assert results.count(winner) == (2 if same_key else 1)
    assert results.count("conflict") == (0 if same_key else 1)
    action, key = ((action_a, key_a), (action_b, key_b))[results.index(winner)]
    assert service(connection).control(sid, action, revision=1, key=key, now=NOW + 2) == winner
    assert service(connection).events(sid)[-1]["kind"] == state.session.status.value


def test_request_connection_cannot_replace_forward_history(
    connection: sqlite3.Connection, saved: SavedStrategy
) -> None:
    # given a committed session and a fresh API connection without schema setup
    sid = service(connection).start(request(saved), now=NOW, key="start").session_id
    database = connection.execute("PRAGMA database_list").fetchone()["file"]
    with closing(connect(database, initialise=False)) as other:
        # when SQLite would implicitly delete the original row to resolve a conflict
        with pytest.raises(sqlite3.IntegrityError, match="immutable"):
            other.execute(
                "INSERT OR REPLACE INTO paper_events "
                "SELECT session_id,seq,ts,kind,message,'{}',severity FROM paper_events "
                "WHERE session_id=? AND seq=0",
                (sid,),
            )
        # then the journal is still readable by the original owner
        assert service(connection).events(sid, after=-1)


def test_duplicate_fill_cannot_leave_an_unkeyed_event_or_mutate_evidence(
    connection: sqlite3.Connection, saved: SavedStrategy
) -> None:
    # given
    sessions = service(connection)
    sid = sessions.start(request(saved), now=NOW, key="start").session_id

    def record(observed: int, price: float, ordinal: int = 0) -> None:
        sessions.store.journal(
            sid,
            recorded_at=observed,
            kind="fill",
            phase="open",
            market_ts=END + STEP,
            candle_ts=END + STEP,
            order_id="order",
            fill_id="fill",
            position_id="pos",
            ordinal=ordinal,
            payload={"price": price, "fee": 0.5},
        )

    # when
    record(NOW + 2 * STEP, 12.0)
    with pytest.raises(sqlite3.IntegrityError):
        record(NOW + 3 * STEP, 13.0)
    with pytest.raises(sqlite3.IntegrityError):
        record(NOW + 3 * STEP, 13.0, 1)
    # then
    assert connection.execute("SELECT count(*) FROM paper_events").fetchone()[0] == 3
    event = sessions.events(sid, after=1)[0]
    assert event["payload"] == {"price": 12.0, "fee": 0.5}
    assert event["recorded_at"] == NOW + 2 * STEP and event["market_ts"] == END + STEP
    assert (event["position_id"], event["order_id"], event["fill_id"]) == (
        "pos",
        "order",
        "fill",
    )
    assert event["request_key"] is None
    for statement in (
        "UPDATE paper_sessions SET owner='other'",
        "UPDATE paper_sessions SET config_json='{}'",
        "UPDATE paper_forward SET config_hash=lower(hex(zeroblob(32)))",
        "DELETE FROM paper_event_keys",
        "UPDATE paper_events SET detail='{}'",
        "INSERT OR REPLACE INTO paper_events SELECT session_id,seq,ts,kind,message,'{}',severity "
        "FROM paper_events WHERE seq=2",
        "DELETE FROM paper_observations",
        "UPDATE paper_bars SET c=1",
        "DELETE FROM paper_commands",
    ):
        with pytest.raises(sqlite3.IntegrityError, match="immutable"):
            connection.execute(statement)


def test_fill_identity_is_scoped_to_its_session(
    connection: sqlite3.Connection, saved: SavedStrategy
) -> None:
    # given two owners with one session each and the same semantic fill id
    sessions_a = service(connection)
    sid_a = sessions_a.start(request(saved), now=NOW, key="start-a").session_id
    saved_b = SavedStrategyStore(connection).create(f"wallet:{OTHER}", document(), now=END)
    sessions_b = service(connection, OTHER)
    sid_b = sessions_b.start(request(saved_b), now=NOW, key="start-b").session_id

    def record(sessions: paper.ForwardSessions, sid: str) -> None:
        sessions.store.journal(
            sid,
            recorded_at=NOW + 2 * STEP,
            kind="fill",
            phase="open",
            market_ts=END + STEP,
            candle_ts=END + STEP,
            order_id="order",
            fill_id="fill",
            position_id="pos",
            payload={"price": 12.0},
        )

    # when both sessions journal it, and the first tries to repeat it
    record(sessions_a, sid_a)
    record(sessions_b, sid_b)
    with pytest.raises(sqlite3.IntegrityError):
        record(sessions_a, sid_a)
    # then each session holds its own fill exactly once
    assert [e["fill_id"] for e in sessions_a.events(sid_a) if e["fill_id"]] == ["fill"]
    assert [e["fill_id"] for e in sessions_b.events(sid_b) if e["fill_id"]] == ["fill"]


def test_forward_correction_is_journalled_once(
    connection: sqlite3.Connection, saved: SavedStrategy
) -> None:
    # given accepted warm-up bars copied into the session
    sessions = service(connection)
    sid = sessions.start(request(saved), now=NOW, key="start").session_id
    original = sessions.store.read_bars(sid)[POOL][0]
    mutated = replace(original, c=original.c + 1.0)
    # when a conflicting duplicate arrives twice
    sessions.store.append_bars(sid, POOL, [mutated], observed_at=NOW + STEP)
    sessions.store.append_bars(sid, POOL, [mutated], observed_at=NOW + 2 * STEP)
    # then one keyed correction is visible and the accepted bar is retained
    corrections = [e for e in sessions.events(sid) if e["kind"] == "feed"]
    assert len(corrections) == 1
    assert corrections[0]["candle_ts"] == original.ts
    assert corrections[0]["payload"]["accepted_hash"] != corrections[0]["payload"]["observed_hash"]
    assert sessions.store.read_bars(sid)[POOL][0] == original


def post_bars(count: int = 30) -> list[Candle]:
    source = trending_bars()
    return [replace(source[i % len(source)], ts=END + STEP * (i + 1)) for i in range(count)]


def test_processing_trades_only_after_start_and_journals_fills(
    connection: sqlite3.Connection, saved: SavedStrategy
) -> None:
    # given settled post-start bars in the cache with CoinGecko provenance
    bars = post_bars(20)
    with sessions_store(connection).transaction():
        CandleCache(connection).upsert_candles(POOL, Timeframe.M15, bars)
        record_candle_provenance(
            connection, POOL, Timeframe.M15, bars, source="coingecko", observed_at=NOW + 30 * STEP
        )
    sessions = service(connection)
    sid = sessions.start(request(saved), now=NOW, key="start").session_id
    # when the cache is advanced
    state = sessions.advance_from_cache(sid, now=NOW + 30 * STEP)
    # then warm-up produced no trade and the cursor reflects post-start bars only
    trades = sessions.store.read_trades(sid)
    assert trades and trades[0]["entry_ts"] == END + 3 * STEP
    assert trades[0]["exit_ts"] == END + 7 * STEP
    assert state.last_processed_ts == END + 20 * STEP
    assert state.account.realised_usd == pytest.approx(sum(t["pnl_usd"] for t in trades))
    assert state.account.fees_usd > 0
    equity = sessions.store.read_equity(sid)
    assert equity and equity[0]["ts"] == END + STEP
    fills = [e for e in sessions.events(sid, limit=100) if e["kind"] == "fill"]
    assert [e["fill_id"] for e in fills] == ["fill-0-open", "fill-0-close"]
    assert (
        connection.execute(
            "SELECT count(*) FROM paper_observations WHERE session_id=?", (sid,)
        ).fetchone()[0]
        == 96 + 20
    )


def sessions_store(db: sqlite3.Connection) -> PaperStore:
    return PaperStore(db)


def test_advance_retry_changes_nothing(
    connection: sqlite3.Connection, saved: SavedStrategy
) -> None:
    # given one processed batch
    sessions = service(connection)
    sid = sessions.start(request(saved), now=NOW, key="start").session_id
    bars = post_bars(8)
    first = sessions.advance(sid, now=END + 9 * STEP + 15, candles=bars)
    event_count = connection.execute(
        "SELECT count(*) FROM paper_events WHERE session_id=?", (sid,)
    ).fetchone()[0]
    # when the same bars are processed again
    second = sessions.advance(sid, now=END + 9 * STEP + 15, candles=bars)
    # then state, trades and journal are unchanged
    assert second == first
    assert len(sessions.store.read_trades(sid)) == 1
    assert (
        connection.execute(
            "SELECT count(*) FROM paper_events WHERE session_id=?", (sid,)
        ).fetchone()[0]
        == event_count
    )


def test_pause_blocks_entries_but_exits_still_fill(
    connection: sqlite3.Connection, saved: SavedStrategy
) -> None:
    # given a filled position, then a pause before the exit signal
    sessions = service(connection)
    sid = sessions.start(request(saved), now=NOW, key="start").session_id
    bars = post_bars(30)
    sessions.advance(sid, now=END + 4 * STEP + 15, candles=bars[:3])
    assert sessions.store.read_positions(sid)
    sessions.control(sid, "pause", revision=1, key="pause", now=END + 4 * STEP + 15)
    # when the exit bar and a second entry cycle pass while paused
    sessions.advance(sid, now=END + 9 * STEP + 15, candles=bars[3:8])
    sessions.advance(sid, now=END + 26 * STEP + 15, candles=bars[8:25])
    # then the exit filled, no new entry did, and nothing is pending
    assert len(sessions.store.read_trades(sid)) == 1
    paused = sessions.get(sid)
    assert paused is not None and paused.account.pending is None
    # when the session resumes on current data and processing continues
    sessions.control(sid, "resume", revision=2, key="resume", now=END + 26 * STEP + 10)
    sessions.advance(sid, now=END + 32 * STEP, candles=bars[25:])
    # then the next eligible cycle trades again
    assert len(sessions.store.read_trades(sid)) == 2


def test_gap_drops_pending_entry_and_records_suspension(
    connection: sqlite3.Connection, saved: SavedStrategy
) -> None:
    # given an armed entry whose fill bar never arrives
    sessions = service(connection)
    sid = sessions.start(request(saved), now=NOW, key="start").session_id
    bars = post_bars(10)
    armed = sessions.advance(sid, now=END + 3 * STEP + 15, candles=bars[:2])
    assert armed.account.pending == "entry"
    # when the next bars jump over the fill bar
    sessions.advance(sid, now=END + 7 * STEP + 15, candles=bars[4:6])
    # then the suspension is journalled and no fill happened at the gap bar
    suspensions = [e for e in sessions.events(sid, limit=100) if e["kind"] == "entries_suspended"]
    assert suspensions and suspensions[0]["payload"]["reason"] == "gap"
    # then the pre-gap pending entry never filled at the gap bar, while the
    # first eligible close after it filled at the following open
    assert sessions.store.read_trades(sid) == []
    positions = sessions.store.read_positions(sid)
    assert positions and positions[0]["entry_ts"] == END + 6 * STEP


def test_stop_stays_stopping_until_flat_then_frees_the_slot(
    connection: sqlite3.Connection, saved: SavedStrategy
) -> None:
    # given an open position
    sessions = service(connection)
    sid = sessions.start(request(saved), now=NOW, key="start").session_id
    bars = post_bars(10)
    sessions.advance(sid, now=END + 4 * STEP + 15, candles=bars[:3])
    # when stop is requested with exposure held
    receipt = sessions.control(sid, "stop", revision=1, key="stop", now=END + 4 * STEP + 15)
    assert receipt.status is PaperStatus.STOPPING
    with pytest.raises(paper.ForwardError, match="active paper session"):
        sessions.start(request(saved), now=NOW + 1, key="second")
    # when the exit bar processes
    stopped = sessions.advance(sid, now=END + 9 * STEP + 15, candles=bars[3:8])
    # then the session is stopped, flat and the owner slot is free
    assert stopped.session.status is PaperStatus.STOPPED
    assert stopped.account.pending is None
    assert sessions.start(request(saved), now=NOW + 2, key="second").session_id != sid


def test_processing_fault_rolls_back_bars_journal_and_cursor(
    connection: sqlite3.Connection, saved: SavedStrategy
) -> None:
    # given a failure injected at the cursor/account write
    sessions = service(connection)
    sid = sessions.start(request(saved), now=NOW, key="start").session_id
    connection.execute(
        "CREATE TEMP TRIGGER fail_forward BEFORE UPDATE ON paper_forward "
        "BEGIN SELECT RAISE(ABORT, 'interrupted'); END"
    )
    # when processing is attempted
    with pytest.raises(sqlite3.IntegrityError, match="interrupted"):
        sessions.advance(sid, now=END + 4 * STEP + 15, candles=post_bars(3))
    # then no bar, event or cursor survived the failed transaction
    assert (
        connection.execute("SELECT count(*) FROM paper_bars WHERE session_id=?", (sid,)).fetchone()[
            0
        ]
        == 96
    )
    assert (
        connection.execute(
            "SELECT count(*) FROM paper_events WHERE session_id=?", (sid,)
        ).fetchone()[0]
        == 2
    )
    state = sessions.get(sid)
    assert state is not None and state.last_processed_ts is None
    connection.execute("DROP TRIGGER fail_forward")
    assert (
        sessions.advance(sid, now=END + 4 * STEP + 15, candles=post_bars(3)).last_processed_ts
        == END + 3 * STEP
    )
