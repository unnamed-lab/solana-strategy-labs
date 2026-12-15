"""The run registry: one row per backtest, with its manifest and its result.

The `runs` table already carried the columns; this module is the only writer and
the only reader, so a run and its trades cannot drift apart. A run is written in
one transaction, because a half-saved run is a result nobody can reproduce.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING, Any

from strategy_lab.engine.manifest import Manifest
from strategy_lab.engine.replaystore import ReplayStore, prepare_artifact
from strategy_lab.ingest.models import Candle

if TYPE_CHECKING:
    from strategy_lab.engine.replay_inputs import ReplayInputs

__all__ = ["RunExists", "RunRow", "RunStore", "StoredRun"]


class RunExists(RuntimeError):
    """A run id that is already taken. Ids are never overwritten."""


@dataclass(frozen=True, slots=True)
class StoredRun:
    run_id: str
    manifest: Manifest
    result: dict[str, Any]
    status: str
    risk_events: tuple[dict[str, Any], ...] = ()
    label: str | None = None


@dataclass(frozen=True, slots=True)
class RunRow:
    """One row of the runs list, without deserialising the whole result.

    The list needs a handful of numbers out of a result that carries thousands of
    equity points, so they are pulled out in SQL and the split table is parsed on
    its own. Everything else stays in `result_json` for the detail route.
    """

    run_id: str
    started_at: int
    status: str
    result_hash: str | None
    universe_hash: str
    manifest_json: str
    total_return: float | None
    max_drawdown_fraction: float | None
    liquidation_count: int | None
    splits_json: str | None
    label: str | None = None
    anchor_signature: str | None = None


class RunStore:
    def __init__(self, connection: sqlite3.Connection, *, job: str | None = None) -> None:
        self._db = connection
        self._job = job

    def save(
        self,
        run_id: str,
        manifest: Manifest,
        result: dict[str, Any],
        *,
        owner: str | None = None,
        label: str | None = None,
        risk_events: Sequence[Mapping[str, Any]] = (),
        replay_trace: dict[str, Any] | None = None,
        replay_source: ReplayInputs | None = None,
        replay_unavailable_reason: str | None = None,
        dataset_candles: Mapping[str, Sequence[Candle]] | None = None,
    ) -> None:
        """Write a finished run, its trades, its equity and its risk log at once.

        The risk log is stored beside the run rather than inside `result_json`
        because the result document is a fixed contract with the dashboard, and a
        halt that suppressed an entry is provenance the screen reads from its own
        route. It is written in the same transaction: a run whose halts were lost
        would replay as a different run.
        """
        artifact = (
            prepare_artifact(
                run_id,
                manifest,
                result,
                risk_events,
                trace=replay_trace,
                inputs=replay_source,
                unavailable_reason=replay_unavailable_reason,
            )
            if replay_trace is not None
            or replay_source is not None
            or replay_unavailable_reason is not None
            else None
        )
        try:
            self._db.execute("BEGIN")
            self._db.execute(
                """
                INSERT INTO runs (
                    id, owner, label, strategy_hash, universe_hash, manifest_json,
                    status, result_hash, started_at, finished_at, result_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    owner,
                    label,
                    manifest.strategy_hash,
                    manifest.universe_hash,
                    manifest.stored_json(),
                    "complete",
                    manifest.result_hash,
                    manifest.started_at,
                    manifest.finished_at,
                    # allow_nan=False: a stored Infinity would break SQLite's
                    # json_extract for every later read of the runs list, so a
                    # non-finite value must fail here rather than poison a row.
                    json.dumps(result, sort_keys=True, ensure_ascii=True, allow_nan=False),
                ),
            )
            for pool_id, bars in (dataset_candles or {}).items():
                self._db.execute(
                    "INSERT INTO run_dataset_candles (run_id, pool_id, tf, payload_json) "
                    "VALUES (?, ?, ?, ?)",
                    (
                        run_id,
                        pool_id,
                        manifest.base_timeframe,
                        json.dumps([asdict(bar) for bar in bars], sort_keys=True, allow_nan=False),
                    ),
                )
            # Psycopg pipelines each batch. Keep it in the job's single transaction.
            self._db.executemany(
                "INSERT INTO trades (run_id, seq, pool_id, payload_json) VALUES (?, ?, ?, ?)",
                (
                    (
                        run_id,
                        seq,
                        str(trade.get("pool_id", "")),
                        json.dumps(trade, sort_keys=True, ensure_ascii=True),
                    )
                    for seq, trade in enumerate(result.get("trades", []))
                ),
            )
            self._db.executemany(
                "INSERT INTO equity_points (run_id, ts, equity) VALUES (?, ?, ?)",
                (
                    (run_id, int(point["ts"]), float(point["equity_usd"]))
                    for point in result.get("equity", [])
                ),
            )
            self._db.executemany(
                "INSERT INTO risk_events (run_id, seq, payload_json) VALUES (?, ?, ?)",
                (
                    (
                        run_id,
                        seq,
                        json.dumps(dict(event), sort_keys=True, ensure_ascii=True, allow_nan=False),
                    )
                    for seq, event in enumerate(risk_events)
                ),
            )
            self._db.executemany(
                "INSERT INTO intents (run_id, seq, intent_id, stage, payload_json) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    (
                        run_id,
                        seq,
                        str(intent.get("intent_id", "")),
                        str(intent.get("stage", "")),
                        json.dumps(intent, sort_keys=True, ensure_ascii=True),
                    )
                    for seq, intent in enumerate(result.get("intents", []))
                ),
            )
            if artifact is not None:
                ReplayStore(self._db).save(run_id, artifact)
            if self._job is not None:
                import time

                linked = self._db.execute(
                    "UPDATE backtest_jobs SET state='complete',run_id=? "
                    "WHERE id=? AND owner=? AND state='running' AND deadline>?",
                    (run_id, self._job, owner, int(time.time())),
                )
                if linked.rowcount != 1:
                    raise ValueError("This run no longer holds an execution slot")
            self._db.execute("COMMIT")
        except sqlite3.IntegrityError as exc:
            self._rollback()
            raise RunExists(f"run {run_id} already exists") from exc
        except Exception:
            self._rollback()
            raise

    def _rollback(self) -> None:
        try:
            self._db.execute("ROLLBACK")
        except sqlite3.OperationalError:
            return

    def get(self, run_id: str) -> StoredRun | None:
        row = self._db.execute(
            "SELECT id, label, manifest_json, result_json, status FROM runs WHERE id = ?",
            (run_id,),
        ).fetchone()
        if row is None:
            return None
        manifest = Manifest.from_json(str(row["manifest_json"]))
        raw_result = row["result_json"]
        if raw_result is None:
            raise ValueError(f"run {run_id} has no stored result")
        result = json.loads(str(raw_result))
        if not isinstance(result, dict):
            raise ValueError(f"run {run_id} has a malformed result")
        events = tuple(
            json.loads(str(event_row["payload_json"]))
            for event_row in self._db.execute(
                "SELECT payload_json FROM risk_events WHERE run_id = ? ORDER BY seq",
                (run_id,),
            ).fetchall()
        )
        return StoredRun(
            run_id=str(row["id"]),
            manifest=manifest,
            result=result,
            status=str(row["status"]),
            risk_events=events,
            label=None if row["label"] is None else str(row["label"]),
        )

    def dataset_candles(self, run_id: str, pool_id: str) -> list[Candle] | None:
        row = self._db.execute(
            "SELECT payload_json FROM run_dataset_candles WHERE run_id = ? AND pool_id = ?",
            (run_id, pool_id),
        ).fetchone()
        if row is None:
            return None
        return [Candle(**item) for item in json.loads(str(row["payload_json"]))]

    def recent(self, *, limit: int = 20) -> list[tuple[str, int, str, str | None]]:
        """Newest first, for `runs list` and the dashboard."""
        rows = self._db.execute(
            """
            SELECT id, started_at, status, result_hash
            FROM runs
            ORDER BY started_at DESC, id
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [
            (
                str(row["id"]),
                int(row["started_at"]),
                str(row["status"]),
                None if row["result_hash"] is None else str(row["result_hash"]),
            )
            for row in rows
        ]

    def find_by_result_hash_prefix(self, prefix: str) -> list[tuple[str, str, int]]:
        """Runs whose result hash starts with a memo's prefix. (id, hash, started_at)."""
        if len(prefix) < 8:
            raise ValueError("a hash prefix shorter than 8 characters is not a lookup")
        rows = self._db.execute(
            """
            SELECT id, result_hash, started_at FROM runs
            WHERE result_hash LIKE ? || '%'
            ORDER BY started_at DESC, id
            """,
            (prefix,),
        ).fetchall()
        return [(str(row["id"]), str(row["result_hash"]), int(row["started_at"])) for row in rows]

    def list_rows(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        owner_filter: str | None = None,
        public_run_ids: Sequence[str] = (),
        include_unowned: bool = True,
        include_all: bool = False,
    ) -> list[RunRow]:
        """Newest first, with just the numbers a run summary shows."""
        rows = self._db.execute(
            """
            SELECT
                r.id,
                r.label,
                r.started_at,
                r.status,
                r.result_hash,
                r.universe_hash,
                r.manifest_json,
                json_extract(r.result_json, '$.metrics.total_return') AS total_return,
                json_extract(r.result_json, '$.metrics.max_drawdown_fraction')
                    AS max_drawdown_fraction,
                json_extract(r.result_json, '$.metrics.liquidation_count') AS liquidation_count,
                json_extract(r.result_json, '$.splits') AS splits_json,
                (
                    SELECT a.signature
                    FROM anchors a
                    WHERE a.run_id = r.id
                    ORDER BY a.anchored_at DESC, a.cluster
                    LIMIT 1
                ) AS anchor_signature
            FROM runs r
            WHERE (? = 1) OR (? = 1 AND r.owner IS NULL) OR r.owner = ?
                OR r.id IN (SELECT value FROM json_each(?))
            ORDER BY r.started_at DESC, r.id
            LIMIT ? OFFSET ?
            """,
            (
                int(include_all),
                int(include_unowned),
                owner_filter,
                json.dumps(list(public_run_ids)),
                limit,
                offset,
            ),
        ).fetchall()
        return [
            RunRow(
                run_id=str(row["id"]),
                started_at=int(row["started_at"]),
                status=str(row["status"]),
                result_hash=None if row["result_hash"] is None else str(row["result_hash"]),
                universe_hash=str(row["universe_hash"]),
                manifest_json=str(row["manifest_json"]),
                total_return=_optional_float(row["total_return"]),
                max_drawdown_fraction=_optional_float(row["max_drawdown_fraction"]),
                liquidation_count=(
                    None if row["liquidation_count"] is None else int(row["liquidation_count"])
                ),
                splits_json=None if row["splits_json"] is None else str(row["splits_json"]),
                label=None if row["label"] is None else str(row["label"]),
                anchor_signature=(
                    None if row["anchor_signature"] is None else str(row["anchor_signature"])
                ),
            )
            for row in rows
        ]


def _optional_float(value: object) -> float | None:
    return None if value is None else float(str(value))
