"""The paper session registry: the inputs, the bar snapshot and the derived rows.

Three rules hold this together.

A session's bars are a snapshot taken at ingest, in `paper_bars`, so re-seeding
the shared cache cannot rewrite a session's history after the fact. A bar is
keyed `(session_id, pool_id, ts)`, which makes a duplicate a no-op rather than a
bug, and a tick that runs twice therefore changes nothing.

The derived rows (trades, equity, the risk log) are replaced wholesale on every
tick, inside a savepoint with the session row that describes them. Recomputing a
pure fold is cheaper than reconciling a delta, and it means the stored rows and
the fold that produced them cannot disagree halfway.

Nothing here computes a result. The fold lives in `paper/fold.py`; this module
moves typed rows in and out of SQLite and refuses to guess.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from typing import Any

from strategy_lab.ingest.models import Candle
from strategy_lab.paper.models import PaperConfig, PaperSession, PaperStatus

__all__ = ["PaperExists", "PaperStore"]


class PaperExists(RuntimeError):
    """A session id that is already taken. Ids are never reused."""


class PaperStore:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._db = connection

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """One transaction for a whole tick: bars, derived rows and the session."""
        self._db.execute("BEGIN")
        try:
            yield
        except Exception:
            self._db.execute("ROLLBACK")
            raise
        self._db.execute("COMMIT")

    # Sessions --------------------------------------------------------------

    def create(self, session: PaperSession) -> None:
        try:
            self._db.execute(
                """
                INSERT INTO paper_sessions (
                    id, owner, status, config_json, strategy_name, strategy_version,
                    created_at, started_at, last_tick_at, paused_at, killed_at,
                    kill_at_ts, error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session.id,
                    session.owner,
                    session.status.value,
                    json.dumps(session.config.document(), sort_keys=True),
                    session.strategy_name,
                    session.strategy_version,
                    session.created_at,
                    session.started_at,
                    session.last_tick_at,
                    session.paused_at,
                    session.killed_at,
                    session.kill_at_ts,
                    session.error,
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise PaperExists(f"paper session {session.id} already exists") from exc

    def get(self, session_id: str) -> PaperSession | None:
        row = self._db.execute(
            "SELECT * FROM paper_sessions WHERE id = ?", (session_id,)
        ).fetchone()
        return None if row is None else self._session(row)

    def current(self) -> PaperSession | None:
        """The session a screen should show.

        A killed session stays current, because the screen that was watching it
        must show the flatten and the replay badge rather than flip to an empty
        state the moment the operator presses stop. A later session supersedes it
        by `started_at`.
        """
        row = self._db.execute(
            """
            SELECT * FROM paper_sessions
            WHERE status IN ('starting', 'running', 'paused', 'killed')
            ORDER BY started_at DESC, id
            LIMIT 1
            """
        ).fetchone()
        return None if row is None else self._session(row)

    def recent(self, *, limit: int = 20, status: PaperStatus | None = None) -> list[PaperSession]:
        if status is None:
            rows = self._db.execute(
                "SELECT * FROM paper_sessions ORDER BY started_at DESC, id LIMIT ?",
                (limit,),
            ).fetchall()
        else:
            rows = self._db.execute(
                "SELECT * FROM paper_sessions WHERE status = ? "
                "ORDER BY started_at DESC, id LIMIT ?",
                (status.value, limit),
            ).fetchall()
        return [self._session(row) for row in rows]

    def set_status(
        self,
        session_id: str,
        status: PaperStatus,
        *,
        error: str | None = None,
        paused_at: int | None = None,
        killed_at: int | None = None,
        kill_at_ts: int | None = None,
    ) -> None:
        """Set the status and only the timestamps this transition introduced.

        `error` is written every time, including as NULL, because a session that
        recovered must not keep the message from the failure it recovered from.
        """
        self._db.execute(
            """
            UPDATE paper_sessions SET
                status = ?,
                error = ?,
                paused_at = COALESCE(?, paused_at),
                killed_at = COALESCE(?, killed_at),
                kill_at_ts = COALESCE(?, kill_at_ts)
            WHERE id = ?
            """,
            (
                status.value,
                error,
                paused_at,
                killed_at,
                kill_at_ts,
                session_id,
            ),
        )

    def clear_pause(self, session_id: str) -> None:
        """A resume is the one transition that has to write a NULL."""
        self._db.execute("UPDATE paper_sessions SET paused_at = NULL WHERE id = ?", (session_id,))

    def live_for_owner(self, owner: str) -> PaperSession | None:
        """The live session this address already has, if any."""
        row = self._db.execute(
            """
            SELECT * FROM paper_sessions
            WHERE owner = ? AND status IN ('starting', 'running', 'paused')
            ORDER BY started_at DESC, id
            LIMIT 1
            """,
            (owner,),
        ).fetchone()
        return None if row is None else self._session(row)

    def touch(self, session_id: str, *, now: int) -> None:
        self._db.execute(
            "UPDATE paper_sessions SET last_tick_at = ? WHERE id = ?", (now, session_id)
        )

    # Bars ------------------------------------------------------------------

    def append_bars(self, session_id: str, pool_id: str, candles: Sequence[Candle]) -> int:
        """Store the bars the session does not have yet. Returns how many were new."""
        if not candles:
            return 0
        before = self._db.total_changes
        self._db.executemany(
            """
            INSERT INTO paper_bars (session_id, pool_id, ts, o, h, l, c, v, flags)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (session_id, pool_id, ts) DO NOTHING
            """,
            [
                (
                    session_id,
                    pool_id,
                    candle.ts,
                    candle.o,
                    candle.h,
                    candle.l,
                    candle.c,
                    candle.v,
                    candle.flags,
                )
                for candle in candles
            ],
        )
        return self._db.total_changes - before

    def read_bars(self, session_id: str) -> dict[str, list[Candle]]:
        rows = self._db.execute(
            """
            SELECT pool_id, ts, o, h, l, c, v, flags
            FROM paper_bars WHERE session_id = ?
            ORDER BY pool_id, ts
            """,
            (session_id,),
        ).fetchall()
        bars: dict[str, list[Candle]] = {}
        for row in rows:
            bars.setdefault(str(row["pool_id"]), []).append(
                Candle(
                    ts=int(row["ts"]),
                    o=float(row["o"]),
                    h=float(row["h"]),
                    l=float(row["l"]),
                    c=float(row["c"]),
                    v=float(row["v"]),
                    flags=int(row["flags"]),
                )
            )
        return bars

    def bar_count(self, session_id: str) -> int:
        row = self._db.execute(
            "SELECT COUNT(*) AS n FROM paper_bars WHERE session_id = ?", (session_id,)
        ).fetchone()
        return int(row["n"]) if row is not None else 0

    def last_bar_ts(self, session_id: str) -> dict[str, int]:
        rows = self._db.execute(
            "SELECT pool_id, MAX(ts) AS last_ts FROM paper_bars "
            "WHERE session_id = ? GROUP BY pool_id",
            (session_id,),
        ).fetchall()
        return {str(row["pool_id"]): int(row["last_ts"]) for row in rows}

    # Derived rows ----------------------------------------------------------

    def replace_derived(
        self,
        session_id: str,
        *,
        trades: Sequence[Mapping[str, Any]],
        equity: Sequence[Mapping[str, Any]],
        risk_events: Sequence[Mapping[str, Any]],
        positions: Sequence[Mapping[str, Any]] = (),
    ) -> None:
        """Rewrite what the fold produced, as one unit.

        A savepoint rather than a transaction, so this works inside a tick's
        transaction and on its own without changing which statements commit.
        """
        self._db.execute("SAVEPOINT replace_derived")
        try:
            self._db.execute("DELETE FROM paper_trades WHERE session_id = ?", (session_id,))
            self._db.execute("DELETE FROM paper_equity WHERE session_id = ?", (session_id,))
            self._db.execute("DELETE FROM paper_risk_events WHERE session_id = ?", (session_id,))
            self._db.execute("DELETE FROM paper_positions WHERE session_id = ?", (session_id,))
            self._db.executemany(
                "INSERT INTO paper_trades (session_id, seq, payload_json) VALUES (?, ?, ?)",
                [
                    (session_id, seq, json.dumps(dict(trade), sort_keys=True))
                    for seq, trade in enumerate(trades)
                ],
            )
            self._db.executemany(
                "INSERT INTO paper_equity (session_id, ts, cash_usd, position_usd, equity_usd) "
                "VALUES (?, ?, ?, ?, ?)",
                [
                    (
                        session_id,
                        int(point["ts"]),
                        float(point["cash_usd"]),
                        float(point["position_usd"]),
                        float(point["equity_usd"]),
                    )
                    for point in equity
                ],
            )
            self._db.executemany(
                "INSERT INTO paper_risk_events (session_id, seq, payload_json) VALUES (?, ?, ?)",
                [
                    (session_id, seq, json.dumps(dict(event), sort_keys=True))
                    for seq, event in enumerate(risk_events)
                ],
            )
            self._db.executemany(
                "INSERT INTO paper_positions (session_id, seq, payload_json) VALUES (?, ?, ?)",
                [
                    (session_id, seq, json.dumps(dict(position), sort_keys=True))
                    for seq, position in enumerate(positions)
                ],
            )
        except Exception:
            self._db.execute("ROLLBACK TO replace_derived")
            self._db.execute("RELEASE replace_derived")
            raise
        self._db.execute("RELEASE replace_derived")

    def read_trades(self, session_id: str) -> list[dict[str, Any]]:
        rows = self._db.execute(
            "SELECT payload_json FROM paper_trades WHERE session_id = ? ORDER BY seq",
            (session_id,),
        ).fetchall()
        return [json.loads(str(row["payload_json"])) for row in rows]

    def read_equity(self, session_id: str) -> list[dict[str, Any]]:
        rows = self._db.execute(
            "SELECT ts, cash_usd, position_usd, equity_usd FROM paper_equity "
            "WHERE session_id = ? ORDER BY ts",
            (session_id,),
        ).fetchall()
        return [
            {
                "ts": int(row["ts"]),
                "cash_usd": float(row["cash_usd"]),
                "position_usd": float(row["position_usd"]),
                "equity_usd": float(row["equity_usd"]),
            }
            for row in rows
        ]

    def read_positions(self, session_id: str) -> list[dict[str, Any]]:
        rows = self._db.execute(
            "SELECT payload_json FROM paper_positions WHERE session_id = ? ORDER BY seq",
            (session_id,),
        ).fetchall()
        return [json.loads(str(row["payload_json"])) for row in rows]

    def read_risk_events(self, session_id: str) -> list[dict[str, Any]]:
        rows = self._db.execute(
            "SELECT payload_json FROM paper_risk_events WHERE session_id = ? ORDER BY seq",
            (session_id,),
        ).fetchall()
        return [json.loads(str(row["payload_json"])) for row in rows]

    # Lifecycle events ------------------------------------------------------

    def append_events(self, session_id: str, events: Sequence[Mapping[str, Any]]) -> None:
        """Append lifecycle rows. They describe ticks and states, not the strategy."""
        if not events:
            return
        row = self._db.execute(
            "SELECT COALESCE(MAX(seq), -1) AS last FROM paper_events WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        start = 0 if row is None else int(row["last"]) + 1
        self._db.executemany(
            "INSERT INTO paper_events (session_id, seq, ts, kind, message, detail, severity) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    session_id,
                    start + offset,
                    int(event["ts"]),
                    str(event["kind"]),
                    str(event["message"]),
                    None if event.get("detail") is None else str(event["detail"]),
                    str(event["severity"]),
                )
                for offset, event in enumerate(events)
            ],
        )

    def read_events(self, session_id: str, *, limit: int = 500) -> list[dict[str, Any]]:
        rows = self._db.execute(
            "SELECT ts, kind, message, detail, severity FROM paper_events "
            "WHERE session_id = ? ORDER BY seq DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
        return [
            {
                "ts": int(row["ts"]),
                "kind": str(row["kind"]),
                "message": str(row["message"]),
                "detail": None if row["detail"] is None else str(row["detail"]),
                "severity": str(row["severity"]),
            }
            for row in reversed(rows)
        ]

    # Replay ----------------------------------------------------------------

    def save_replay(
        self,
        session_id: str,
        *,
        verified: bool,
        bars: int,
        trades: int,
        first_difference: str | None,
        checked_at: int,
    ) -> None:
        self._db.execute(
            """
            INSERT INTO paper_replay (
                session_id, verified, bars, trades, first_difference, checked_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT (session_id) DO UPDATE SET
                verified = excluded.verified,
                bars = excluded.bars,
                trades = excluded.trades,
                first_difference = excluded.first_difference,
                checked_at = excluded.checked_at
            """,
            (session_id, int(verified), bars, trades, first_difference, checked_at),
        )

    def invalidate_replay(self, session_id: str) -> None:
        """A new bar makes an old verification a statement about different data."""
        self._db.execute("UPDATE paper_replay SET verified = 0 WHERE session_id = ?", (session_id,))

    def get_replay(self, session_id: str) -> dict[str, Any] | None:
        row = self._db.execute(
            "SELECT verified, bars, trades, first_difference, checked_at "
            "FROM paper_replay WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        if row is None:
            return None
        return {
            "verified": bool(row["verified"]),
            "bars": int(row["bars"]),
            "trades": int(row["trades"]),
            "first_difference": (
                None if row["first_difference"] is None else str(row["first_difference"])
            ),
            "checked_at": int(row["checked_at"]),
        }

    # Row mapping -----------------------------------------------------------

    @staticmethod
    def _session(row: sqlite3.Row) -> PaperSession:
        return PaperSession(
            id=str(row["id"]),
            status=PaperStatus(str(row["status"])),
            config=PaperConfig.from_document(json.loads(str(row["config_json"]))),
            created_at=int(row["created_at"]),
            started_at=int(row["started_at"]),
            last_tick_at=None if row["last_tick_at"] is None else int(row["last_tick_at"]),
            paused_at=None if row["paused_at"] is None else int(row["paused_at"]),
            killed_at=None if row["killed_at"] is None else int(row["killed_at"]),
            kill_at_ts=None if row["kill_at_ts"] is None else int(row["kill_at_ts"]),
            error=None if row["error"] is None else str(row["error"]),
            owner=None if row["owner"] is None else str(row["owner"]),
        )
