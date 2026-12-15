"""The paper session registry: the inputs, the bar snapshot and the derived rows.

Three rules hold this together.

A session's bars are a snapshot taken at ingest, in `paper_bars`, so re-seeding
the shared cache cannot rewrite a session's history after the fact. A bar is
keyed `(session_id, pool_id, ts)`, which makes a duplicate a no-op rather than a
bug, and a tick that runs twice therefore changes nothing.

Trades, equity and risk decisions are append-only. The full fold must agree
with everything already published. Only the open inventory is a projection
that can change as the next bar arrives.

Nothing here computes a result. The fold lives in `paper/fold.py`; this module
moves typed rows in and out of SQLite and refuses to guess.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from typing import Any

from strategy_lab.ingest.client import candle_checksum
from strategy_lab.ingest.models import Candle
from strategy_lab.paper.models import (
    ForwardState,
    PaperAccount,
    PaperConfig,
    PaperSession,
    PaperStatus,
    Receipt,
)

__all__ = ["PaperExists", "PaperStore"]


class PaperExists(RuntimeError):
    """A session id that is already taken. Ids are never reused."""


def _prefix_length(
    previous: Sequence[Mapping[str, Any]], current: Sequence[Mapping[str, Any]]
) -> int:
    # Late bars may change an earlier allocation. Refuse the whole publication.
    if tuple(previous) != tuple(current[: len(previous)]):
        raise ValueError("Paper history changed; preserve the session and start a new one")
    return len(previous)


class PaperStore:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._db = connection

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """Serialise local writers and support atomic steps inside a larger tick."""
        nested = self._db.in_transaction
        self._db.execute("SAVEPOINT paper_write" if nested else "BEGIN IMMEDIATE")
        try:
            yield
            self._db.execute("RELEASE paper_write" if nested else "COMMIT")
        except BaseException:
            if nested:
                self._db.execute("ROLLBACK TO paper_write")
                self._db.execute("RELEASE paper_write")
            else:
                self._db.execute("ROLLBACK")
            raise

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
            "SELECT * FROM paper_sessions WHERE id = ? "
            "AND COALESCE(json_extract(config_json, '$.schema'), 'paper/v1') = 'paper/v1'",
            (session_id,),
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
              AND COALESCE(json_extract(config_json, '$.schema'), 'paper/v1') = 'paper/v1'
            ORDER BY started_at DESC, id
            LIMIT 1
            """
        ).fetchone()
        return None if row is None else self._session(row)

    def recent(self, *, limit: int = 20, status: PaperStatus | None = None) -> list[PaperSession]:
        if status is None:
            rows = self._db.execute(
                "SELECT * FROM paper_sessions "
                "WHERE COALESCE(json_extract(config_json, '$.schema'), 'paper/v1') = 'paper/v1' "
                "ORDER BY started_at DESC, id LIMIT ?",
                (limit,),
            ).fetchall()
        else:
            rows = self._db.execute(
                "SELECT * FROM paper_sessions WHERE status = ? "
                "AND COALESCE(json_extract(config_json, '$.schema'), 'paper/v1') = 'paper/v1' "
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
              AND COALESCE(json_extract(config_json, '$.schema'), 'paper/v1') = 'paper/v1'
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

    # Forward accounts and append-only journal ------------------------------

    def forward(self, owner: str, session_id: str) -> ForwardState | None:
        row = self._db.execute(
            "SELECT s.*, f.* FROM paper_sessions s JOIN paper_forward f ON s.id=f.session_id "
            "WHERE s.id=? AND s.owner=?",
            (session_id, owner),
        ).fetchone()
        if row is None:
            return None
        session = self._session(row)
        if session.config.forward is None or session.config.hash() != row["config_hash"]:
            raise ValueError("Forward snapshot failed its integrity check")
        return ForwardState(
            session=session,
            revision=row["revision"],
            account=PaperAccount.model_validate_json(row["account_json"]),
            last_processed_ts=row["last_processed_ts"],
            last_data_at=row["last_data_at"],
            data_status=row["data_status"],
            resumed_at=row["resumed_at"],
            stopped_at=row["stopped_at"],
            stop_reason=row["stop_reason"],
        )

    def forward_sessions(self, owner: str, *, limit: int = 20) -> list[ForwardState]:
        rows = self._db.execute(
            "SELECT s.id FROM paper_sessions s JOIN paper_forward f ON f.session_id = s.id "
            "WHERE s.owner = ? ORDER BY s.started_at DESC, s.id LIMIT ?",
            (owner, limit),
        ).fetchall()
        states = [self.forward(owner, str(row["id"])) for row in rows]
        return [state for state in states if state is not None]

    def create_forward(
        self,
        session: PaperSession,
        bars: Sequence[Candle],
        observations: Sequence[tuple[int, int, str]],
    ) -> None:
        if not session.owner or not session.config.forward or not self._db.in_transaction:
            raise ValueError("Expected an owned forward session inside a transaction")
        cash = session.config.initial_equity_usd
        account = PaperAccount(cash_usd=cash, equity_usd=cash, peak_usd=cash)
        self.create(session)
        self._db.execute(
            "INSERT INTO paper_forward(session_id,config_hash,revision,active_owner,"
            "last_data_at,data_status,account_json) VALUES (?,?,1,?,?,'current',?)",
            (
                session.id,
                session.config.hash(),
                session.owner,
                observations[-1][1],
                account.model_dump_json(),
            ),
        )
        pool = session.config.pools[0]
        self.append_bars(session.id, pool, bars)
        self._db.executemany(
            "INSERT INTO paper_observations(session_id,pool_id,ts,observed_at,candle_hash) "
            "VALUES (?,?,?,?,?)",
            [(session.id, pool, *row) for row in observations],
        )

    def command(self, owner: str, key: str) -> tuple[str, Receipt] | None:
        row = self._db.execute(
            "SELECT digest,session_id,result_status,revision FROM paper_commands "
            "WHERE owner=? AND request_key=?",
            (owner, key),
        ).fetchone()
        if row is None:
            return None
        return row[0], Receipt(row[1], PaperStatus(row[2]), row[3])

    def save_command(self, owner: str, key: str, digest: str, result: Receipt) -> None:
        self._db.execute(
            "INSERT INTO paper_commands(owner,request_key,digest,session_id,"
            "result_status,revision) VALUES (?,?,?,?,?,?)",
            (owner, key, digest, result.session_id, result.status.value, result.revision),
        )

    def journal(
        self,
        session_id: str,
        *,
        recorded_at: int,
        kind: str,
        payload: Mapping[str, Any],
        phase: str = "control",
        request_key: str | None = None,
        candle_ts: int | None = None,
        market_ts: int | None = None,
        ordinal: int = 0,
        order_id: str | None = None,
        fill_id: str | None = None,
        position_id: str | None = None,
        trade_id: str | None = None,
    ) -> None:
        """A semantic key cannot change with arrival time, pagination or retry."""
        identity = (session_id, request_key, candle_ts, phase, kind, ordinal)
        event_id = hashlib.sha256(json.dumps(identity, separators=(",", ":")).encode()).hexdigest()
        detail = json.dumps(payload, allow_nan=False, sort_keys=True, separators=(",", ":"))
        with self.transaction():
            row = self._db.execute(
                "INSERT INTO paper_events(session_id,seq,ts,kind,message,detail,severity) "
                "SELECT ?,COALESCE(MAX(seq),-1)+1,?,?,?,?, 'info' FROM paper_events "
                "WHERE session_id=? RETURNING seq",
                (session_id, recorded_at, kind, kind, detail, session_id),
            ).fetchone()
            self._db.execute(
                "INSERT INTO paper_event_keys(session_id,seq,event_id,request_key,candle_ts,"
                "market_ts,phase,order_id,fill_id,position_id,trade_id) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (
                    session_id,
                    row[0],
                    event_id,
                    request_key,
                    candle_ts,
                    market_ts,
                    phase,
                    order_id,
                    fill_id,
                    position_id,
                    trade_id,
                ),
            )

    def journal_page(
        self, owner: str, session_id: str, *, after: int, limit: int
    ) -> list[dict[str, Any]]:
        if not 1 <= limit <= 100 or after < -1:
            raise ValueError("Invalid event page")
        rows = self._db.execute(
            "SELECT k.*,e.ts AS recorded_at,e.kind,e.detail FROM paper_event_keys k "
            "JOIN paper_events e ON k.session_id=e.session_id AND k.seq=e.seq "
            "JOIN paper_sessions s ON s.id=k.session_id "
            "WHERE s.owner=? AND s.id=? AND k.seq>? ORDER BY k.seq LIMIT ?",
            (owner, session_id, after, limit),
        )
        events = [dict(row) for row in rows]
        for event in events:
            event["payload"] = json.loads(event.pop("detail"))
        return events

    # Bars ------------------------------------------------------------------

    def append_bars(
        self,
        session_id: str,
        pool_id: str,
        candles: Sequence[Candle],
        *,
        observed_at: int | None = None,
    ) -> int:
        """Stage new bars without ever replacing the first accepted observation."""
        if not candles:
            return 0
        with self.transaction():
            before = self._db.total_changes
            self._db.executemany(
                """
                INSERT INTO paper_bars (session_id, pool_id, ts, o, h, l, c, v, flags)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (session_id, pool_id, ts) DO NOTHING
                """,
                [(session_id, pool_id, c.ts, c.o, c.h, c.l, c.c, c.v, c.flags) for c in candles],
            )
            added = self._db.total_changes - before
            if added:
                # The worker may stop before it publishes the corresponding fold.
                self.invalidate_replay(session_id)
            if added < len(candles):
                self._record_corrections(session_id, pool_id, candles, observed_at)
            return added

    def _record_corrections(
        self, session_id: str, pool_id: str, candles: Sequence[Candle], observed_at: int | None
    ) -> None:
        rows = self._db.execute(
            "SELECT ts, o, h, l, c, v, flags FROM paper_bars "
            "WHERE session_id = ? AND pool_id = ? AND ts BETWEEN ? AND ?",
            (session_id, pool_id, min(c.ts for c in candles), max(c.ts for c in candles)),
        )
        accepted = {row["ts"]: Candle(**dict(row)) for row in rows}
        try:
            is_forward = (
                self._db.execute(
                    "SELECT 1 FROM paper_forward WHERE session_id = ?", (session_id,)
                ).fetchone()
                is not None
            )
        except sqlite3.Error:
            is_forward = False
        for candle in candles:
            original = accepted[candle.ts]
            if candle == original:
                continue
            detail = json.dumps(
                {
                    "pool_id": pool_id,
                    "candle_ts": candle.ts,
                    "accepted_hash": candle_checksum([original]),
                    "observed_hash": candle_checksum([candle]),
                },
                sort_keys=True,
            )
            payload: dict[str, Any] = json.loads(detail)
            journal_detail = json.dumps(
                payload, allow_nan=False, sort_keys=True, separators=(",", ":")
            )
            seen = self._db.execute(
                "SELECT 1 FROM paper_events WHERE session_id = ? AND kind = 'feed' "
                "AND detail IN (?, ?) LIMIT 1",
                (session_id, detail, journal_detail),
            ).fetchone()
            if seen is not None:
                continue
            if is_forward:
                self.journal(
                    session_id,
                    recorded_at=candle.ts if observed_at is None else observed_at,
                    kind="feed",
                    payload=payload,
                    phase="observation",
                    request_key=str(payload["observed_hash"]),
                    candle_ts=candle.ts,
                    market_ts=observed_at,
                )
            else:
                self.append_events(
                    session_id,
                    [
                        {
                            "ts": candle.ts if observed_at is None else observed_at,
                            "kind": "feed",
                            "message": "Candle correction ignored. Original observation retained.",
                            "detail": detail,
                            "severity": "warning",
                        }
                    ],
                )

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

    def publish_derived(
        self,
        session_id: str,
        *,
        trades: Sequence[Mapping[str, Any]],
        equity: Sequence[Mapping[str, Any]],
        risk_events: Sequence[Mapping[str, Any]],
        positions: Sequence[Mapping[str, Any]] = (),
    ) -> None:
        """Append a checked fold and replace only its current position snapshot."""
        with self.transaction():
            trade_count = _prefix_length(self.read_trades(session_id), trades)
            mark_count = _prefix_length(self.read_equity(session_id), equity)
            risk_count = _prefix_length(self.read_risk_events(session_id), risk_events)
            self._db.executemany(
                "INSERT INTO paper_trades (session_id, seq, payload_json) VALUES (?, ?, ?)",
                [
                    (session_id, seq, json.dumps(dict(trade), sort_keys=True))
                    for seq, trade in enumerate(trades[trade_count:], start=trade_count)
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
                    for point in equity[mark_count:]
                ],
            )
            self._db.executemany(
                "INSERT INTO paper_risk_events (session_id, seq, payload_json) VALUES (?, ?, ?)",
                [
                    (session_id, seq, json.dumps(dict(event), sort_keys=True))
                    for seq, event in enumerate(risk_events[risk_count:], start=risk_count)
                ],
            )
            if self.read_positions(session_id) != list(positions):
                self._db.execute("DELETE FROM paper_positions WHERE session_id = ?", (session_id,))
                self._db.executemany(
                    "INSERT INTO paper_positions (session_id, seq, payload_json) VALUES (?, ?, ?)",
                    [
                        (session_id, seq, json.dumps(dict(position), sort_keys=True))
                        for seq, position in enumerate(positions)
                    ],
                )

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
