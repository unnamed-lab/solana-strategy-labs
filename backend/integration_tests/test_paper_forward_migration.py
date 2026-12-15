"""Explicit restore drill. Requires a fresh local database named paper_migration."""

from __future__ import annotations

import json
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import psycopg
import pytest
from psycopg.conninfo import conninfo_to_dict
from pydantic import SecretStr

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))

from forward_fixture import END, MARKET, NOW, OWNER, POOL, STEP, WALLET, seed
from strategy_lab.migrate import _V4, migrate
from strategy_lab.paper.forward import ForwardSessions, ForwardStart, SpotMarket
from strategy_lab.paper.store import PaperStore
from strategy_lab.store import ACCESS_SCHEMA, connect
from strategy_lab.upgrade import install_paper, rollback_paper


def test_v4_import_upgrade_restore_and_guarded_rollback(tmp_path: Path) -> None:
    # given a complete synthetic v4 backup with legacy execution rows
    url = os.environ.get("LAB_TEST_PAPER_MIGRATION_URL")
    if not url:
        pytest.skip("Set LAB_TEST_PAPER_MIGRATION_URL to a disposable local database")
    target = conninfo_to_dict(url)
    if (
        target.get("host") not in {"127.0.0.1", "localhost", "::1"}
        or target.get("dbname") != "paper_migration"
    ):
        pytest.fail("The paper migration drill only accepts localhost/paper_migration")

    backup = tmp_path / "legacy-v4.sqlite"
    with closing(sqlite3.connect(backup, isolation_level=None)) as source:
        source.executescript(_V4)
        source.executescript(ACCESS_SCHEMA)
        source.execute("INSERT INTO schema_meta(key,value) VALUES ('version','4')")
        source.execute("ALTER TABLE paper_sessions DROP COLUMN owner")
        source.execute("ALTER TABLE runs DROP COLUMN label")
        source.execute("ALTER TABLE auth_sessions DROP COLUMN csrf_hash")
        source.execute("ALTER TABLE saved_strategies DROP COLUMN builder_json")
        source.execute(
            "INSERT INTO paper_sessions(id,status,config_json,strategy_name,"
            "strategy_version,created_at,started_at) VALUES (?,?,?,?,?,?,?)",
            (
                "legacy-session",
                "killed",
                json.dumps({"schema": "paper/v1"}),
                "legacy strategy",
                "1.0.0",
                1_700_000_000,
                1_700_000_000,
            ),
        )
        source.execute(
            "INSERT INTO paper_trades(session_id,seq,payload_json) VALUES (?,?,?)",
            ("legacy-session", 0, json.dumps({"entry_fee_usd": 3.25, "realised_usd": -4.5})),
        )
        source.execute(
            "INSERT INTO paper_events(session_id,seq,ts,kind,message,severity) "
            "VALUES (?,?,?,?,?,?)",
            ("legacy-session", 0, 1_700_000_001, "created", "old record", "info"),
        )
        source.execute(
            "INSERT INTO runs(id,strategy_hash,universe_hash,manifest_json,status,started_at) "
            "VALUES (?,?,?,?,?,?)",
            ("legacy-run", "a" * 64, "b" * 64, "{}", "complete", 1_700_000_000),
        )
        source.execute(
            "INSERT INTO saved_strategies(id,owner,document_json,strategy_hash,revision,"
            "created_at,updated_at) VALUES (?,?,?,?,?,?,?)",
            ("legacy-draft", "wallet:test", "{}", "c" * 64, 1, 1_700_000_000, 1_700_000_000),
        )

    # when: the verified backup is imported into the disposable PostgreSQL target
    with psycopg.connect(url, autocommit=True) as db:
        assert db.execute("SELECT to_regnamespace('strategy_lab')").fetchone() == (None,)
        with closing(sqlite3.connect(backup, uri=True)) as source:
            counts = migrate(source, db, market_only=False)
        db.execute("SET search_path TO strategy_lab, pg_catalog")

        # then: the old execution is unchanged and the new schema upgrades idempotently
        assert counts["paper_sessions"] == 1
        assert counts["paper_trades"] == 1
        assert db.execute("SELECT label FROM runs WHERE id='legacy-run'").fetchone() == (None,)
        assert db.execute(
            "SELECT builder_json FROM saved_strategies WHERE id='legacy-draft'"
        ).fetchone() == (None,)
        assert db.execute("SELECT value FROM schema_meta WHERE key='paper'").fetchone() == ("2",)
        assert json.loads(
            db.execute(
                "SELECT payload_json FROM paper_trades WHERE session_id='legacy-session'"
            ).fetchone()[0]
        ) == {"entry_fee_usd": 3.25, "realised_usd": -4.5}
        assert db.execute(
            "SELECT kind FROM paper_events WHERE session_id='legacy-session'"
        ).fetchone() == ("created",)
        with db.transaction():
            install_paper(db)
            rollback_paper(db)
        assert db.execute("SELECT 1 FROM paper_sessions WHERE id='legacy-session'").fetchone()
        assert db.execute("SELECT to_regclass('paper_forward')").fetchone() == (None,)
        assert db.execute(
            "SELECT payload_json FROM paper_trades WHERE session_id='legacy-session'"
        ).fetchone() == (json.dumps({"entry_fee_usd": 3.25, "realised_usd": -4.5}),)
        assert db.execute(
            "SELECT message FROM paper_events WHERE session_id='legacy-session'"
        ).fetchone() == ("old record",)

        # A forward execution retains its schema and rejects edits to booked events.
        with db.transaction():
            install_paper(db)
            db.execute(
                "INSERT INTO paper_sessions(id,owner,status,config_json,strategy_name,"
                "strategy_version,created_at,started_at) VALUES ('forward-session','wallet:test',"
                "'running','{\"schema\":\"paper/v2\"}','frozen','1.0.0',1,1)"
            )
            db.execute(
                "INSERT INTO paper_forward(session_id,config_hash,revision,active_owner,"
                "last_data_at,data_status,account_json) "
                "VALUES ('forward-session', repeat('a',64), 1, 'wallet:test', 2, 'current', '{}')"
            )
            db.execute(
                "INSERT INTO paper_events(session_id,seq,ts,kind,message,severity) "
                "VALUES ('forward-session',0,2,'fill','fill','info')"
            )
            db.execute(
                "INSERT INTO paper_event_keys(session_id,seq,event_id,phase,fill_id) "
                "VALUES ('forward-session',0,repeat('b',64),'open','fill-1')"
            )
            with pytest.raises(psycopg.errors.CheckViolation), db.transaction():
                db.execute(
                    "UPDATE paper_events SET message='changed' "
                    "WHERE session_id='forward-session' AND seq=0"
                )
            with pytest.raises(ValueError, match="after forward sessions exist"):
                rollback_paper(db)
            assert db.execute(
                "SELECT count(*) FROM paper_forward WHERE session_id='forward-session'"
            ).fetchone() == (1,)


def test_populated_forward_backup_restores_and_reopens(tmp_path: Path) -> None:
    # given a SQLite backup holding a real forward session, fill and trade
    url = os.environ.get("LAB_TEST_PAPER_MIGRATION_RESTORE_URL")
    if not url:
        pytest.skip("Set LAB_TEST_PAPER_MIGRATION_RESTORE_URL to a disposable local database")
    target = conninfo_to_dict(url)
    if (
        target.get("host") not in {"127.0.0.1", "localhost", "::1"}
        or target.get("dbname") != "paper_migration_restore"
    ):
        pytest.fail("The paper restore drill only accepts localhost/paper_migration_restore")

    backup = tmp_path / "forward.sqlite"
    market = SpotMarket.model_validate(MARKET)
    with closing(connect(backup)) as source:
        saved = seed(source)
        sessions = ForwardSessions(source, wallet=WALLET, market=market)
        sid = sessions.start(
            ForwardStart(
                saved_id=saved.id,
                revision=saved.revision,
                pool_id=POOL,
                initial_equity_usd=1234.5,
            ),
            key="start",
            now=NOW,
        ).session_id
        store = PaperStore(source)
        store.journal(
            sid,
            recorded_at=NOW + STEP,
            kind="fill",
            phase="open",
            market_ts=END + STEP,
            candle_ts=END + STEP,
            order_id="order-1",
            fill_id="fill-1",
            position_id="pos-1",
            payload={"price": 12.0, "fee": 0.5},
        )
        source.execute(
            "INSERT INTO paper_trades(session_id,seq,payload_json) VALUES (?,?,?)",
            (sid, 0, json.dumps({"entry_fee_usd": 0.5, "realised_usd": 3.25})),
        )
        config_hash = source.execute(
            "SELECT config_hash FROM paper_forward WHERE session_id=?", (sid,)
        ).fetchone()[0]

    # when the populated backup is imported into the disposable target
    with (
        closing(sqlite3.connect(backup.resolve().as_uri() + "?mode=ro", uri=True)) as source,
        psycopg.connect(url, autocommit=True) as db,
    ):
        assert db.execute("SELECT to_regnamespace('strategy_lab')").fetchone() == (None,)
        counts = migrate(source, db, market_only=False)

    # then the session, its journal identities and its booked trade survive
    assert counts["paper_forward"] == 1
    assert counts["paper_observations"] == 96
    assert counts["paper_trades"] == 1
    with closing(connect((SecretStr(url), 2))) as restored:
        state = ForwardSessions(restored, wallet=WALLET, market=market).get(sid)
        assert state is not None
        assert state.account.cash_usd == 1234.5
        assert state.session.owner == OWNER
        events = ForwardSessions(restored, wallet=WALLET, market=market).events(sid)
        fill = next(event for event in events if event["fill_id"] == "fill-1")
        assert fill["payload"] == {"price": 12.0, "fee": 0.5}
        assert PaperStore(restored).read_trades(sid) == [
            {"entry_fee_usd": 0.5, "realised_usd": 3.25}
        ]
        restored.execute("SELECT config_hash FROM paper_forward WHERE session_id=?", (sid,))
    from strategy_lab.postgres import close_pools

    close_pools()
    with psycopg.connect(url, autocommit=True) as db:
        db.execute("SET search_path TO strategy_lab, pg_catalog")
        assert db.execute(
            "SELECT config_hash FROM paper_forward WHERE session_id=%s", (sid,)
        ).fetchone() == (config_hash,)
        with pytest.raises(ValueError, match="after forward sessions exist"):
            rollback_paper(db)
        with pytest.raises(psycopg.errors.CheckViolation), db.transaction():
            db.execute(
                "UPDATE paper_trades SET payload_json='{}' WHERE session_id=%s AND seq=0", (sid,)
            )
        assert db.execute(
            "SELECT count(*) FROM paper_forward WHERE session_id=%s", (sid,)
        ).fetchone() == (1,)
