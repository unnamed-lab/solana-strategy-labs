"""Apply the additive access schema, as the migration owner, once before boot."""

import psycopg
from psycopg import sql

from strategy_lab.config import get_settings
from strategy_lab.paper_schema import HISTORY_TABLES, PAPER_SCHEMA
from strategy_lab.store import ACCESS_SCHEMA


def install_paper(db: psycopg.Connection[tuple[object, ...]]) -> None:
    marker = db.execute("SELECT value FROM schema_meta WHERE key='paper'").fetchone()
    if marker and marker[0] != "2":
        raise ValueError("Unsupported paper schema")
    db.execute(sql.SQL(PAPER_SCHEMA))
    db.execute("""
        CREATE OR REPLACE FUNCTION protect_forward() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF EXISTS (SELECT 1 FROM strategy_lab.paper_forward
                       WHERE session_id = to_jsonb(OLD) ->> TG_ARGV[0]) THEN
                RAISE EXCEPTION 'immutable paper history' USING ERRCODE = '23514';
            END IF;
            IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
            RETURN NEW;
        END; $$;
        CREATE OR REPLACE TRIGGER paper_snapshot_fixed BEFORE UPDATE OF config_json, owner,
            created_at, started_at, strategy_name, strategy_version ON paper_sessions
            FOR EACH ROW EXECUTE FUNCTION protect_forward('id');
        CREATE OR REPLACE TRIGGER paper_forward_inputs_fixed BEFORE UPDATE OF session_id,
            config_hash ON paper_forward
            FOR EACH ROW EXECUTE FUNCTION protect_forward('session_id');
        CREATE UNIQUE INDEX IF NOT EXISTS paper_fills_unique
            ON paper_event_keys(session_id, fill_id) WHERE fill_id IS NOT NULL;
    """)
    for table in HISTORY_TABLES:
        db.execute(
            sql.SQL(
                "CREATE OR REPLACE TRIGGER protect_paper_history BEFORE UPDATE OR DELETE ON {} "
                "FOR EACH ROW EXECUTE FUNCTION protect_forward('session_id')"
            ).format(sql.Identifier(table))
        )


def rollback_paper(db: psycopg.Connection[tuple[object, ...]]) -> None:
    """Remove only an empty extension; a recorded simulation is never downgraded."""
    with db.transaction():
        marker = db.execute("SELECT value FROM schema_meta WHERE key='paper'").fetchone()
        if marker is None or marker[0] != "2":
            raise ValueError("Expected paper schema version 2")
        # Hold the table lock across the empty check and the drops, so a session
        # committed by another writer cannot slip in between them.
        db.execute("LOCK TABLE paper_forward IN ACCESS EXCLUSIVE MODE")
        if db.execute("SELECT 1 FROM paper_forward LIMIT 1").fetchone() is not None:
            raise ValueError("Cannot roll back paper schema after forward sessions exist")
        db.execute("DROP TRIGGER IF EXISTS paper_snapshot_fixed ON paper_sessions")
        db.execute("DROP TRIGGER IF EXISTS paper_forward_inputs_fixed ON paper_forward")
        for table in HISTORY_TABLES:
            db.execute(
                sql.SQL("DROP TRIGGER IF EXISTS protect_paper_history ON {}").format(
                    sql.Identifier(table)
                )
            )
        db.execute("DROP INDEX IF EXISTS strategy_lab.paper_fills_unique")
        db.execute("DROP INDEX IF EXISTS strategy_lab.paper_owner_history")
        for table in ("paper_commands", "paper_event_keys", "paper_observations", "paper_forward"):
            db.execute(sql.SQL("DROP TABLE {} CASCADE").format(sql.Identifier(table)))
        db.execute("DROP FUNCTION IF EXISTS protect_forward()")
        db.execute("DELETE FROM schema_meta WHERE key='paper'")


def postgres_marker_next(current: tuple[str] | None) -> str | None:
    """Next postgres schema marker, or None when already current.

    Marker 3 adds the additive access schema of its day (`basic_claims`):
    applying `ACCESS_SCHEMA` is idempotent, so marker 2 installs simply
    gain any missing tables before the marker advances.
    """
    if current == ("3",):
        return None
    if current in (("1",), ("2",)):
        return "3"
    raise ValueError("Expected bootstrap version 1, access version 2, or current version 3")


def main() -> None:
    url = get_settings().database_url
    if url is None:
        raise SystemExit("PostgreSQL DATABASE_URL required")
    try:
        with psycopg.connect(url.get_secret_value(), connect_timeout=5) as db:
            db.execute("SET LOCAL search_path TO strategy_lab, pg_catalog")
            db.execute("SET LOCAL lock_timeout = '5s'")
            current = db.execute(
                "SELECT value FROM schema_meta WHERE key='postgres' FOR UPDATE"
            ).fetchone()
            try:
                nxt = postgres_marker_next(current)
            except ValueError:
                raise SystemExit(
                    "Expected bootstrap version 1, access version 2, or current version 3"
                ) from None
            install_paper(db)
            if nxt is None:
                return
            db.execute(sql.SQL(ACCESS_SCHEMA))
            if current == ("1",):
                db.execute("""INSERT INTO accounts SELECT owner, min(started_at) FROM runs
                           WHERE owner IS NOT NULL AND owner NOT LIKE 'guest:%' GROUP BY owner
                           ON CONFLICT DO NOTHING""")
                db.execute("""INSERT INTO accounts SELECT substr(owner,8),min(created_at)
                           FROM saved_strategies WHERE owner LIKE 'wallet:%' GROUP BY owner
                           ON CONFLICT(address) DO UPDATE SET created_at =
                           LEAST(accounts.created_at, EXCLUDED.created_at)""")
            db.execute("UPDATE schema_meta SET value=%s WHERE key='postgres'", (nxt,))
    except psycopg.Error as exc:
        raise SystemExit(f"Access migration refused: {type(exc).__name__}") from None


if __name__ == "__main__":
    main()
