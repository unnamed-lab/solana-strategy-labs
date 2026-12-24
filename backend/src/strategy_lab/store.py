"""SQLite schema and connection handling.

One database holds the cache, the run registry, the API ledger and the paper
sessions. Every table that records an outcome also records the inputs that
produced it, so a result can always be recomputed rather than trusted.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import cast

from pydantic import SecretStr

from strategy_lab.paper_schema import install_paper_schema

SCHEMA_VERSION = 4

ACCESS_SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (address TEXT PRIMARY KEY, created_at BIGINT NOT NULL);
CREATE TABLE IF NOT EXISTS judge_grants (
    address TEXT PRIMARY KEY REFERENCES accounts(address), expires_at BIGINT NOT NULL
);
CREATE TABLE IF NOT EXISTS basic_claims (
    address TEXT PRIMARY KEY REFERENCES accounts(address),
    post_url TEXT NOT NULL,
    x_handle TEXT NOT NULL,
    created_at BIGINT NOT NULL,
    expires_at BIGINT NOT NULL
);
CREATE TABLE IF NOT EXISTS request_usage (
    bucket TEXT PRIMARY KEY, window_start BIGINT NOT NULL, hits BIGINT NOT NULL
);
CREATE INDEX IF NOT EXISTS usage_age ON request_usage(window_start);
CREATE TABLE IF NOT EXISTS backtest_jobs (
    id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES accounts(address),
    digest TEXT NOT NULL, started_at BIGINT NOT NULL, deadline BIGINT NOT NULL,
    work BIGINT NOT NULL, state TEXT NOT NULL CHECK(state IN ('running','complete','failed')),
    run_id TEXT UNIQUE REFERENCES runs(id), CHECK((state='complete') = (run_id IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS job_owner ON backtest_jobs(owner, started_at);
CREATE INDEX IF NOT EXISTS job_status ON backtest_jobs(state, deadline);
CREATE INDEX IF NOT EXISTS job_time ON backtest_jobs(started_at);
"""

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS schema_meta (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pools (
  pool_id     TEXT PRIMARY KEY,
  network     TEXT NOT NULL,
  address     TEXT NOT NULL,
  dex         TEXT,
  base_token  TEXT,
  quote_token TEXT,
  created_at  INTEGER,
  meta_json   TEXT NOT NULL DEFAULT '{}',
  fetched_at  INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS candles (
  pool_id TEXT    NOT NULL,
  tf      TEXT    NOT NULL,
  ts      INTEGER NOT NULL,
  o       REAL    NOT NULL,
  h       REAL    NOT NULL,
  l       REAL    NOT NULL,
  c       REAL    NOT NULL,
  v       REAL    NOT NULL,
  flags   INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (pool_id, tf, ts)
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS candle_provenance (
  pool_id     TEXT NOT NULL,
  tf          TEXT NOT NULL,
  ts          INTEGER NOT NULL,
  source      TEXT NOT NULL CHECK (source IN ('coingecko', 'fixture')),
  candle_hash TEXT NOT NULL CHECK (length(candle_hash) = 64),
  observed_at INTEGER NOT NULL,
  PRIMARY KEY (pool_id, tf, ts),
  FOREIGN KEY (pool_id, tf, ts) REFERENCES candles(pool_id, tf, ts)
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS fetch_log (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  pool_id   TEXT    NOT NULL,
  tf        TEXT    NOT NULL,
  from_ts   INTEGER NOT NULL,
  to_ts     INTEGER NOT NULL,
  rows      INTEGER NOT NULL,
  source    TEXT    NOT NULL DEFAULT 'rest',
  fetched_at INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS fetch_log_pool_tf ON fetch_log (pool_id, tf, from_ts);

CREATE TABLE IF NOT EXISTS api_ledger (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  ts          INTEGER NOT NULL,
  endpoint    TEXT    NOT NULL,
  params_hash TEXT    NOT NULL,
  status      TEXT    NOT NULL,
  source      TEXT    NOT NULL DEFAULT 'rest'
);

CREATE INDEX IF NOT EXISTS api_ledger_ts ON api_ledger (ts);

CREATE TABLE IF NOT EXISTS budget_notes (
  id     INTEGER PRIMARY KEY AUTOINCREMENT,
  ts     INTEGER NOT NULL,
  calls  INTEGER NOT NULL,
  reason TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS universes (
  id            TEXT PRIMARY KEY,
  criteria_json TEXT NOT NULL,
  pool_ids_json TEXT NOT NULL,
  universe_hash TEXT NOT NULL,
  created_at    INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS runs (
  id             TEXT PRIMARY KEY,
  owner          TEXT,
  label          TEXT,
  strategy_hash  TEXT NOT NULL,
  universe_hash  TEXT NOT NULL,
  manifest_json  TEXT NOT NULL,
  status         TEXT NOT NULL,
  result_hash    TEXT,
  started_at     INTEGER NOT NULL,
  finished_at    INTEGER,
  result_json    TEXT
);

CREATE TABLE IF NOT EXISTS trades (
  run_id TEXT    NOT NULL,
  seq    INTEGER NOT NULL,
  pool_id TEXT   NOT NULL,
  payload_json TEXT NOT NULL,
  PRIMARY KEY (run_id, seq)
);

CREATE TABLE IF NOT EXISTS run_dataset_candles (
  run_id TEXT NOT NULL REFERENCES runs(id),
  pool_id TEXT NOT NULL,
  tf TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  PRIMARY KEY (run_id, pool_id)
);
CREATE TRIGGER IF NOT EXISTS run_dataset_no_update BEFORE UPDATE ON run_dataset_candles
BEGIN SELECT RAISE(ABORT, 'run datasets are immutable'); END;
CREATE TRIGGER IF NOT EXISTS run_dataset_no_delete BEFORE DELETE ON run_dataset_candles
BEGIN SELECT RAISE(ABORT, 'run datasets are immutable'); END;

CREATE TABLE IF NOT EXISTS equity_points (
  run_id TEXT    NOT NULL,
  ts     INTEGER NOT NULL,
  equity REAL    NOT NULL,
  PRIMARY KEY (run_id, ts)
);

CREATE TABLE IF NOT EXISTS risk_events (
  run_id TEXT    NOT NULL,
  seq    INTEGER NOT NULL,
  payload_json TEXT NOT NULL,
  PRIMARY KEY (run_id, seq)
);

CREATE TABLE IF NOT EXISTS intents (
  run_id TEXT    NOT NULL,
  seq    INTEGER NOT NULL,
  intent_id TEXT NOT NULL,
  stage  TEXT    NOT NULL,
  payload_json TEXT NOT NULL,
  PRIMARY KEY (run_id, seq)
);

CREATE INDEX IF NOT EXISTS intents_by_intent ON intents (run_id, intent_id);

CREATE TABLE IF NOT EXISTS replay_artifacts (
  run_id          TEXT PRIMARY KEY REFERENCES runs(id),
  artifact_hash   TEXT NOT NULL,
  descriptor_json TEXT NOT NULL,
  CHECK (length(CAST(descriptor_json AS BLOB)) <= 8388608)
);

CREATE TABLE IF NOT EXISTS replay_chunks (
  run_id       TEXT NOT NULL REFERENCES replay_artifacts(run_id),
  chunk_index  INTEGER NOT NULL,
  start_frame  INTEGER NOT NULL,
  end_frame    INTEGER NOT NULL,
  payload_json TEXT NOT NULL,
  PRIMARY KEY (run_id, chunk_index),
  UNIQUE (run_id, start_frame),
  CHECK (end_frame > start_frame AND end_frame - start_frame <= 256),
  CHECK (length(CAST(payload_json AS BLOB)) <= 1048576)
);

CREATE TRIGGER IF NOT EXISTS replay_artifacts_no_update BEFORE UPDATE ON replay_artifacts
BEGIN SELECT RAISE(ABORT, 'replay artifacts are immutable'); END;
CREATE TRIGGER IF NOT EXISTS replay_artifacts_no_delete BEFORE DELETE ON replay_artifacts
BEGIN SELECT RAISE(ABORT, 'replay artifacts are immutable'); END;
CREATE TRIGGER IF NOT EXISTS replay_chunks_no_update BEFORE UPDATE ON replay_chunks
BEGIN SELECT RAISE(ABORT, 'replay chunks are immutable'); END;
CREATE TRIGGER IF NOT EXISTS replay_chunks_no_delete BEFORE DELETE ON replay_chunks
BEGIN SELECT RAISE(ABORT, 'replay chunks are immutable'); END;

CREATE TABLE IF NOT EXISTS anchors (
  run_id      TEXT NOT NULL,
  cluster     TEXT NOT NULL,
  signature   TEXT NOT NULL,
  memo        TEXT NOT NULL,
  address     TEXT,
  anchored_at INTEGER NOT NULL,
  PRIMARY KEY (run_id, cluster),
  UNIQUE (signature, cluster)
);

CREATE TABLE IF NOT EXISTS auth_nonces (
  nonce      TEXT PRIMARY KEY,
  address    TEXT NOT NULL,
  message    TEXT NOT NULL,
  issued_at  INTEGER NOT NULL,
  expires_at INTEGER NOT NULL,
  used_at    INTEGER
);

CREATE TABLE IF NOT EXISTS auth_sessions (
  token_hash TEXT PRIMARY KEY,
  address    TEXT NOT NULL,
  created_at INTEGER NOT NULL,
  expires_at INTEGER NOT NULL,
  csrf_hash  TEXT
);

CREATE TABLE IF NOT EXISTS strategy_guest_sessions (
  token_hash TEXT PRIMARY KEY,
  csrf_hash  TEXT NOT NULL,
  created_at INTEGER NOT NULL,
  expires_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS saved_strategies (
  id            TEXT PRIMARY KEY,
  owner         TEXT NOT NULL,
  document_json TEXT NOT NULL CHECK (length(CAST(document_json AS BLOB)) <= 262144),
  strategy_hash TEXT NOT NULL,
  revision      INTEGER NOT NULL CHECK (revision >= 1),
  created_at    INTEGER NOT NULL,
  updated_at    INTEGER NOT NULL,
  archived_at   INTEGER,
  builder_json  TEXT CHECK (builder_json IS NULL OR length(CAST(builder_json AS BLOB)) <= 32768)
);

CREATE INDEX IF NOT EXISTS saved_strategies_owner_updated
  ON saved_strategies (owner, updated_at DESC, id);

CREATE TABLE IF NOT EXISTS paper_sessions (
  id               TEXT PRIMARY KEY,
  owner            TEXT,
  status           TEXT NOT NULL,
  config_json      TEXT NOT NULL,
  strategy_name    TEXT NOT NULL,
  strategy_version TEXT NOT NULL,
  created_at       INTEGER NOT NULL,
  started_at       INTEGER NOT NULL,
  last_tick_at     INTEGER,
  paused_at        INTEGER,
  killed_at        INTEGER,
  kill_at_ts       INTEGER,
  error            TEXT
);

CREATE TABLE IF NOT EXISTS paper_bars (
  session_id TEXT    NOT NULL,
  pool_id    TEXT    NOT NULL,
  ts         INTEGER NOT NULL,
  o          REAL    NOT NULL,
  h          REAL    NOT NULL,
  l          REAL    NOT NULL,
  c          REAL    NOT NULL,
  v          REAL    NOT NULL,
  flags      INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (session_id, pool_id, ts)
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS paper_positions (
  session_id   TEXT    NOT NULL,
  seq          INTEGER NOT NULL,
  payload_json TEXT    NOT NULL,
  PRIMARY KEY (session_id, seq)
);

CREATE TABLE IF NOT EXISTS paper_trades (
  session_id   TEXT    NOT NULL,
  seq          INTEGER NOT NULL,
  payload_json TEXT    NOT NULL,
  PRIMARY KEY (session_id, seq)
);

CREATE TABLE IF NOT EXISTS paper_equity (
  session_id TEXT    NOT NULL,
  ts         INTEGER NOT NULL,
  cash_usd   REAL    NOT NULL,
  position_usd REAL  NOT NULL,
  equity_usd REAL    NOT NULL,
  PRIMARY KEY (session_id, ts)
);

CREATE TABLE IF NOT EXISTS paper_risk_events (
  session_id   TEXT    NOT NULL,
  seq          INTEGER NOT NULL,
  payload_json TEXT    NOT NULL,
  PRIMARY KEY (session_id, seq)
);

CREATE TABLE IF NOT EXISTS paper_events (
  session_id TEXT    NOT NULL,
  seq        INTEGER NOT NULL,
  ts         INTEGER NOT NULL,
  kind       TEXT    NOT NULL,
  message    TEXT    NOT NULL,
  detail     TEXT,
  severity   TEXT    NOT NULL,
  PRIMARY KEY (session_id, seq)
);

CREATE TABLE IF NOT EXISTS paper_replay (
  session_id       TEXT PRIMARY KEY,
  verified         INTEGER NOT NULL,
  bars             INTEGER NOT NULL,
  trades           INTEGER NOT NULL,
  first_difference TEXT,
  checked_at       INTEGER NOT NULL
);
"""


def _migrate(connection: sqlite3.Connection) -> None:
    """Add columns to tables that already exist.

    `CREATE TABLE IF NOT EXISTS` cannot widen a table that is already there, so a
    column added after the first deployment needs its own statement. Literal SQL
    on purpose: a migration that takes a table name from a variable is a migration
    that can be pointed at the wrong table.
    """
    columns = {
        str(row["name"])
        for row in connection.execute("SELECT name FROM pragma_table_info('paper_sessions')")
    }
    if "owner" not in columns:
        connection.execute("ALTER TABLE paper_sessions ADD COLUMN owner TEXT")

    run_columns = {
        str(row["name"]) for row in connection.execute("SELECT name FROM pragma_table_info('runs')")
    }
    if "label" not in run_columns:
        connection.execute("ALTER TABLE runs ADD COLUMN label TEXT")

    auth_columns = {
        str(row["name"])
        for row in connection.execute("SELECT name FROM pragma_table_info('auth_sessions')")
    }
    if "csrf_hash" not in auth_columns:
        connection.execute("ALTER TABLE auth_sessions ADD COLUMN csrf_hash TEXT")

    saved_columns = {
        str(row["name"])
        for row in connection.execute("SELECT name FROM pragma_table_info('saved_strategies')")
    }
    if "builder_json" not in saved_columns:
        connection.execute(
            "ALTER TABLE saved_strategies ADD COLUMN builder_json TEXT "
            "CHECK (builder_json IS NULL OR length(CAST(builder_json AS BLOB)) <= 32768)"
        )


def connect(
    path: Path | str | tuple[SecretStr, int],
    *,
    read_only: bool = False,
    check_same_thread: bool = True,
    initialise: bool = True,
) -> sqlite3.Connection:
    """Open the database, creating parent directories and applying the schema.

    `check_same_thread=False` is for the API, where one request may touch its
    connection from the dependency runner and then from the endpoint worker. The
    two calls never overlap, so nothing is shared concurrently; one connection per
    request is what keeps that true.
    """
    if isinstance(path, tuple):
        from strategy_lab.postgres import PgSession

        # The stores use the sqlite3 DB-API subset implemented by PgSession.
        return cast(sqlite3.Connection, PgSession(*path, read_only=read_only))
    existing = read_only or not initialise
    if existing and not Path(path).is_file():
        raise FileNotFoundError("The configured database does not exist")
    if not existing and str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)

    # A read-only connection really is read-only: no schema script, no pragma that
    # writes, and SQLite refuses an insert. The health probe uses it so a liveness
    # check cannot create or migrate the database it is checking.
    mode = "ro" if read_only else "rw"
    connection = sqlite3.connect(
        f"{Path(path).resolve().as_uri()}?mode={mode}" if existing else str(path),
        uri=existing,
        isolation_level=None,
        check_same_thread=check_same_thread,
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA busy_timeout = 5000")
    # REPLACE resolves conflicts by deleting rows. Recursive triggers make the
    # immutable-history guards see those implicit deletes instead of letting
    # them bypass BEFORE DELETE triggers on a fresh request connection.
    connection.execute("PRAGMA recursive_triggers = ON")
    if read_only:
        return connection
    connection.execute("PRAGMA foreign_keys = ON")
    if not initialise:
        return connection
    connection.execute("PRAGMA journal_mode = WAL")
    connection.executescript(SCHEMA_SQL)
    connection.executescript(ACCESS_SCHEMA)
    _migrate(connection)
    try:
        install_paper_schema(connection)
    except (ValueError, sqlite3.Error):
        connection.close()
        raise
    connection.execute(
        "INSERT INTO schema_meta (key, value) VALUES ('version', ?) "
        "ON CONFLICT (key) DO UPDATE SET value = excluded.value",
        (str(SCHEMA_VERSION),),
    )
    return connection
