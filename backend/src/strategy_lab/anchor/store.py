"""Where a run's anchor lives: one signature and the memo it carried.

A run can be anchored once per cluster. The row is written only after the node
has confirmed the transaction and its memo matched the run, so a stored anchor is
a fact rather than an intention.

The signature is a public transaction id. No key, no signed transaction and no
wallet address beyond the one that signed is stored here.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

__all__ = ["AnchorStore", "AnchoredRun"]


@dataclass(frozen=True, slots=True)
class AnchoredRun:
    run_id: str
    cluster: str
    signature: str
    memo: str
    address: str | None
    anchored_at: int


class AnchorStore:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._db = connection

    def save(
        self,
        *,
        run_id: str,
        cluster: str,
        signature: str,
        memo: str,
        address: str | None,
        now: int,
    ) -> AnchoredRun | None:
        """Store an anchor once. None means this run was already anchored here.

        An anchor is a public statement attributed to a wallet, so it is written
        once per run and cluster: overwriting it would let a second caller take
        the attribution and erase the first timestamp, and the verify page would
        still say `match: true` because it checks the run rather than the payer.
        """
        inserted = self._db.execute(
            """
            INSERT INTO anchors (run_id, cluster, signature, memo, address, anchored_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT (run_id, cluster) DO NOTHING
            """,
            (run_id, cluster, signature, memo, address, now),
        )
        if inserted.rowcount != 1:
            return None
        return AnchoredRun(
            run_id=run_id,
            cluster=cluster,
            signature=signature,
            memo=memo,
            address=address,
            anchored_at=now,
        )

    def get(self, run_id: str, *, cluster: str) -> AnchoredRun | None:
        row = self._db.execute(
            "SELECT * FROM anchors WHERE run_id = ? AND cluster = ?", (run_id, cluster)
        ).fetchone()
        return None if row is None else self._row(row)

    def by_signature(self, signature: str, *, cluster: str) -> AnchoredRun | None:
        row = self._db.execute(
            "SELECT * FROM anchors WHERE signature = ? AND cluster = ?", (signature, cluster)
        ).fetchone()
        return None if row is None else self._row(row)

    def recent(self, *, limit: int = 20) -> list[AnchoredRun]:
        rows = self._db.execute(
            "SELECT * FROM anchors ORDER BY anchored_at DESC, run_id LIMIT ?", (limit,)
        ).fetchall()
        return [self._row(row) for row in rows]

    @staticmethod
    def _row(row: sqlite3.Row) -> AnchoredRun:
        return AnchoredRun(
            run_id=str(row["run_id"]),
            cluster=str(row["cluster"]),
            signature=str(row["signature"]),
            memo=str(row["memo"]),
            address=None if row["address"] is None else str(row["address"]),
            anchored_at=int(row["anchored_at"]),
        )
