"""Additive paper schema shared by SQLite startup and the PostgreSQL operator."""

import sqlite3
from contextlib import suppress

# Keep the original v4 tables importable by column name. A forward session has
# one projection and an immutable extension of each existing paper_events row.
PAPER_SCHEMA = """
CREATE TABLE IF NOT EXISTS paper_forward (
    session_id TEXT PRIMARY KEY REFERENCES paper_sessions(id),
    config_hash TEXT NOT NULL CHECK(length(config_hash) = 64),
    revision BIGINT NOT NULL CHECK(revision > 0),
    active_owner TEXT UNIQUE,
    last_processed_ts BIGINT,
    last_data_at BIGINT NOT NULL,
    resumed_at BIGINT,
    stopped_at BIGINT,
    stop_reason TEXT,
    data_status TEXT NOT NULL,
    account_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS paper_owner_history ON paper_sessions(owner, started_at DESC, id);
CREATE TABLE IF NOT EXISTS paper_observations (
    session_id TEXT NOT NULL REFERENCES paper_forward(session_id),
    pool_id TEXT NOT NULL,
    ts BIGINT NOT NULL,
    observed_at BIGINT NOT NULL,
    candle_hash TEXT NOT NULL CHECK(length(candle_hash) = 64),
    PRIMARY KEY(session_id, pool_id, ts),
    FOREIGN KEY(session_id, pool_id, ts) REFERENCES paper_bars(session_id, pool_id, ts)
);
CREATE TABLE IF NOT EXISTS paper_event_keys (
    session_id TEXT NOT NULL REFERENCES paper_forward(session_id),
    seq BIGINT NOT NULL CHECK(seq >= 0),
    event_id TEXT NOT NULL UNIQUE,
    request_key TEXT,
    candle_ts BIGINT,
    market_ts BIGINT,
    phase TEXT NOT NULL,
    order_id TEXT,
    fill_id TEXT,
    position_id TEXT,
    trade_id TEXT,
    PRIMARY KEY(session_id, seq),
    FOREIGN KEY(session_id, seq) REFERENCES paper_events(session_id, seq)
);
CREATE UNIQUE INDEX IF NOT EXISTS paper_fills_unique
    ON paper_event_keys(session_id, fill_id) WHERE fill_id IS NOT NULL;
CREATE TABLE IF NOT EXISTS paper_commands (
    owner TEXT NOT NULL,
    request_key TEXT NOT NULL,
    digest TEXT NOT NULL CHECK(length(digest) = 64),
    session_id TEXT NOT NULL REFERENCES paper_forward(session_id),
    result_status TEXT NOT NULL,
    revision BIGINT NOT NULL,
    PRIMARY KEY(owner, request_key)
);
INSERT INTO schema_meta(key, value) VALUES ('paper', '2') ON CONFLICT(key) DO NOTHING;
"""

HISTORY_TABLES = (
    "paper_observations",
    "paper_events",
    "paper_event_keys",
    "paper_bars",
    "paper_equity",
    "paper_risk_events",
    "paper_trades",
    "paper_commands",
)


def install_paper_schema(db: sqlite3.Connection) -> None:
    marker = db.execute("SELECT value FROM schema_meta WHERE key='paper'").fetchone()
    if marker is not None:
        if marker[0] != "2":
            raise ValueError("Unsupported paper schema. Use the matching application version.")
        return
    guards = """
        CREATE TRIGGER IF NOT EXISTS paper_snapshot_fixed
        BEFORE UPDATE OF config_json, owner, created_at, started_at, strategy_name,
                         strategy_version ON paper_sessions
        WHEN EXISTS (SELECT 1 FROM paper_forward WHERE session_id = OLD.id)
        BEGIN SELECT RAISE(ABORT, 'immutable paper snapshot'); END;
        CREATE TRIGGER IF NOT EXISTS paper_forward_inputs_fixed
        BEFORE UPDATE OF session_id, config_hash ON paper_forward
        BEGIN SELECT RAISE(ABORT, 'immutable paper snapshot'); END;
    """
    # Only static migration identifiers are interpolated. v1 has no companion row.
    for table in HISTORY_TABLES:
        for action in ("UPDATE", "DELETE"):
            guards += f"""
                CREATE TRIGGER IF NOT EXISTS protect_{table}_{action}
                BEFORE {action} ON {table}
                WHEN EXISTS (SELECT 1 FROM paper_forward WHERE session_id = OLD.session_id)
                BEGIN SELECT RAISE(ABORT, 'immutable paper history'); END;
            """  # noqa: S608 - fixed DDL identifiers only
    db.executescript("BEGIN IMMEDIATE;" + PAPER_SCHEMA + guards + "COMMIT;")


def rollback_paper_schema(db: sqlite3.Connection) -> None:
    """Remove the additive extension only before it has accepted a session."""
    if db.in_transaction:
        raise ValueError("Paper migration rollback requires its own transaction")
    drops = ["DROP TRIGGER IF EXISTS paper_snapshot_fixed"]
    drops.extend(
        f"DROP TRIGGER IF EXISTS protect_{table}_{action}"
        for table in HISTORY_TABLES
        for action in ("UPDATE", "DELETE")
    )
    drops.extend(
        [
            "DROP TRIGGER IF EXISTS paper_forward_inputs_fixed",
            "DROP INDEX IF EXISTS paper_fills_unique",
            "DROP INDEX IF EXISTS paper_owner_history",
            "DROP TABLE paper_commands",
            "DROP TABLE paper_event_keys",
            "DROP TABLE paper_observations",
            "DROP TABLE paper_forward",
            "DELETE FROM schema_meta WHERE key='paper'",
        ]
    )
    # Hold the write lock across the empty check and the drops. Checking first
    # and locking later would let a new forward session slip in between them.
    db.execute("BEGIN IMMEDIATE")
    try:
        marker = db.execute("SELECT value FROM schema_meta WHERE key='paper'").fetchone()
        if marker is None or marker[0] != "2":
            raise ValueError("Expected paper schema version 2")
        if db.execute("SELECT 1 FROM paper_forward LIMIT 1").fetchone() is not None:
            raise ValueError("Cannot roll back paper schema after forward sessions exist")
        for statement in drops:
            db.execute(statement)
        db.execute("COMMIT")
    except BaseException:
        with suppress(sqlite3.Error):
            db.execute("ROLLBACK")
        raise
