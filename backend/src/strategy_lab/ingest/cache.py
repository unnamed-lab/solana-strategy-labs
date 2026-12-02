"""Local candle cache.

Closed historical candles are immutable, so an insert never overwrites an
existing bar. That makes ingestion idempotent and keeps a re-run honest: the
same request against the same cache produces the same bytes.
"""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable, Sequence
from itertools import pairwise

from strategy_lab.ingest.models import (
    Candle,
    CandleFlag,
    Interval,
    PoolMeta,
    PoolQuality,
    Timeframe,
)
from strategy_lab.ingest.ranges import subtract


class CandleCache:
    def __init__(
        self, connection: sqlite3.Connection, *, clock: Callable[[], float] = time.time
    ) -> None:
        self._db = connection
        self._clock = clock

    def _now(self) -> int:
        return int(self._clock())

    # Pools -----------------------------------------------------------------

    def upsert_pool(self, meta: PoolMeta) -> None:
        self._db.execute(
            """
            INSERT INTO pools (pool_id, network, address, dex, base_token, quote_token,
                               created_at, fetched_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (pool_id) DO UPDATE SET
              dex = COALESCE(excluded.dex, pools.dex),
              base_token = COALESCE(excluded.base_token, pools.base_token),
              quote_token = COALESCE(excluded.quote_token, pools.quote_token),
              created_at = COALESCE(excluded.created_at, pools.created_at),
              fetched_at = excluded.fetched_at
            """,
            (
                meta.pool_id,
                meta.network,
                meta.address,
                meta.dex,
                meta.base_token,
                meta.quote_token,
                meta.created_at,
                self._now(),
            ),
        )

    def get_pool(self, pool_id: str) -> PoolMeta | None:
        row = self._db.execute("SELECT * FROM pools WHERE pool_id = ?", (pool_id,)).fetchone()
        if row is None:
            return None
        return PoolMeta(
            pool_id=row["pool_id"],
            network=row["network"],
            address=row["address"],
            dex=row["dex"],
            base_token=row["base_token"],
            quote_token=row["quote_token"],
            created_at=row["created_at"],
        )

    def pool_ids(self) -> list[str]:
        rows = self._db.execute("SELECT pool_id FROM pools ORDER BY pool_id").fetchall()
        return [str(row["pool_id"]) for row in rows]

    # Candles ---------------------------------------------------------------

    def upsert_candles(self, pool_id: str, timeframe: Timeframe, candles: Sequence[Candle]) -> int:
        """Insert new bars. Returns how many were actually new."""
        if not candles:
            return 0
        before = self._db.total_changes
        self._db.executemany(
            """
            INSERT INTO candles (pool_id, tf, ts, o, h, l, c, v, flags)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (pool_id, tf, ts) DO NOTHING
            """,
            [
                (
                    pool_id,
                    timeframe.value,
                    bar.ts,
                    bar.o,
                    bar.h,
                    bar.l,
                    bar.c,
                    bar.v,
                    bar.flags,
                )
                for bar in candles
            ],
        )
        return self._db.total_changes - before

    def read_candles(
        self,
        pool_id: str,
        timeframe: Timeframe,
        *,
        start: int | None = None,
        end: int | None = None,
    ) -> list[Candle]:
        query = "SELECT ts, o, h, l, c, v, flags FROM candles WHERE pool_id = ? AND tf = ?"
        params: list[object] = [pool_id, timeframe.value]
        if start is not None:
            query += " AND ts >= ?"
            params.append(start)
        if end is not None:
            query += " AND ts < ?"
            params.append(end)
        query += " ORDER BY ts"
        rows = self._db.execute(query, params).fetchall()
        return [
            Candle(
                ts=int(row["ts"]),
                o=float(row["o"]),
                h=float(row["h"]),
                l=float(row["l"]),
                c=float(row["c"]),
                v=float(row["v"]),
                flags=int(row["flags"]),
            )
            for row in rows
        ]

    def row_count(self, pool_id: str | None = None, timeframe: Timeframe | None = None) -> int:
        query = "SELECT COUNT(*) AS n FROM candles WHERE 1 = 1"
        params: list[object] = []
        if pool_id is not None:
            query += " AND pool_id = ?"
            params.append(pool_id)
        if timeframe is not None:
            query += " AND tf = ?"
            params.append(timeframe.value)
        return int(self._db.execute(query, params).fetchone()["n"])

    # Coverage --------------------------------------------------------------

    def record_fetch(
        self,
        pool_id: str,
        timeframe: Timeframe,
        interval: Interval,
        *,
        rows: int,
        source: str = "rest",
    ) -> None:
        self._db.execute(
            """
            INSERT INTO fetch_log (pool_id, tf, from_ts, to_ts, rows, source, fetched_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (pool_id, timeframe.value, interval.start, interval.end, rows, source, self._now()),
        )

    def coverage(self, pool_id: str, timeframe: Timeframe) -> list[Interval]:
        rows = self._db.execute(
            "SELECT from_ts, to_ts FROM fetch_log WHERE pool_id = ? AND tf = ? ORDER BY from_ts",
            (pool_id, timeframe.value),
        ).fetchall()
        return [Interval(int(row["from_ts"]), int(row["to_ts"])) for row in rows]

    def missing(self, pool_id: str, timeframe: Timeframe, requested: Interval) -> list[Interval]:
        return subtract(requested, self.coverage(pool_id, timeframe))

    # Quality ---------------------------------------------------------------

    def quality(self, pool_id: str, timeframe: Timeframe) -> PoolQuality:
        candles = self.read_candles(pool_id, timeframe)
        step = timeframe.seconds
        gaps = sum(1 for bar in candles if bar.flags & int(CandleFlag.GAP_BEFORE))
        missing = 0
        for previous, current in pairwise(candles):
            delta = current.ts - previous.ts
            if delta > step:
                missing += delta // step - 1

        first_ts = candles[0].ts if candles else None
        last_ts = candles[-1].ts if candles else None
        expected = 0
        if first_ts is not None and last_ts is not None:
            expected = (last_ts - first_ts) // step + 1

        return PoolQuality(
            pool_id=pool_id,
            timeframe=timeframe,
            rows=len(candles),
            first_ts=first_ts,
            last_ts=last_ts,
            expected_rows=expected,
            gaps=gaps,
            missing_bars=missing,
            flagged_bars=sum(1 for bar in candles if bar.flags),
            zero_volume_bars=sum(1 for bar in candles if bar.flags & int(CandleFlag.ZERO_VOLUME)),
        )
