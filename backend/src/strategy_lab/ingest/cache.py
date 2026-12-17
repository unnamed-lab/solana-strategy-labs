"""Local candle cache.

Closed historical candles are immutable, so an insert never overwrites an
existing bar. That makes ingestion idempotent and keeps a re-run honest: the
same request against the same cache produces the same bytes.
"""

from __future__ import annotations

import json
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
from strategy_lab.ingest.universes import Universe, UniverseCriteria


class CandleCache:
    def __init__(
        self, connection: sqlite3.Connection, *, clock: Callable[[], float] = time.time
    ) -> None:
        self._db = connection
        self._clock = clock

    def _now(self) -> int:
        return int(self._clock())

    # Pools -----------------------------------------------------------------

    _EXTRA_FIELDS = (
        "api_pool_id",
        "name",
        "base_symbol",
        "quote_symbol",
        "reserve_usd",
        "volume_h24_usd",
    )

    def upsert_pool(self, meta: PoolMeta) -> None:
        row = self._db.execute(
            "SELECT meta_json FROM pools WHERE pool_id = ?", (meta.pool_id,)
        ).fetchone()
        meta_json = self._merge_meta(None if row is None else str(row["meta_json"]), meta)
        self._db.execute(
            """
            INSERT INTO pools (pool_id, network, address, dex, base_token, quote_token,
                               created_at, meta_json, fetched_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (pool_id) DO UPDATE SET
              dex = COALESCE(excluded.dex, pools.dex),
              base_token = COALESCE(excluded.base_token, pools.base_token),
              quote_token = COALESCE(excluded.quote_token, pools.quote_token),
              created_at = COALESCE(excluded.created_at, pools.created_at),
              meta_json = excluded.meta_json,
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
                meta_json,
                self._now(),
            ),
        )

    @classmethod
    def _merge_meta(cls, existing: str | None, meta: PoolMeta) -> str:
        """Fold discovery facts into the stored blob, keeping peaks, not dips."""
        payload: dict[str, object] = {}
        if existing:
            try:
                loaded = json.loads(existing)
            except json.JSONDecodeError:
                loaded = None
            if isinstance(loaded, dict):
                payload = {str(key): value for key, value in loaded.items()}

        for field in cls._EXTRA_FIELDS:
            value = getattr(meta, field)
            if value is None:
                continue
            if field in {"reserve_usd", "volume_h24_usd"}:
                previous = payload.get(field)
                if isinstance(previous, int | float) and not isinstance(previous, bool):
                    value = max(float(previous), float(value))
            payload[field] = value
        return json.dumps(payload, sort_keys=True, separators=(",", ":"))

    def get_pool(self, pool_id: str) -> PoolMeta | None:
        row = self._db.execute("SELECT * FROM pools WHERE pool_id = ?", (pool_id,)).fetchone()
        if row is None:
            return None
        return self._pool_from_row(row)

    def get_pools(self, pool_ids: list[str]) -> dict[str, PoolMeta]:
        """Batch form of get_pool for one listing page: one query per chunk of 500."""
        found: dict[str, PoolMeta] = {}
        for start in range(0, len(pool_ids), 500):
            chunk = pool_ids[start : start + 500]
            placeholders = ", ".join("?" for _ in chunk)
            # Placeholders are literal ? tokens only; ids stay bound parameters.
            sql = f"SELECT * FROM pools WHERE pool_id IN ({placeholders})"  # noqa: S608
            rows = self._db.execute(sql, chunk).fetchall()
            for row in rows:
                meta = self._pool_from_row(row)
                found[meta.pool_id] = meta
        return found

    def iter_pools(self) -> list[PoolMeta]:
        rows = self._db.execute("SELECT * FROM pools ORDER BY pool_id").fetchall()
        return [self._pool_from_row(row) for row in rows]

    def pool_ids(self) -> list[str]:
        rows = self._db.execute("SELECT pool_id FROM pools ORDER BY pool_id").fetchall()
        return [str(row["pool_id"]) for row in rows]

    @classmethod
    def _pool_from_row(cls, row: sqlite3.Row) -> PoolMeta:
        extra: dict[str, object] = {}
        raw = row["meta_json"]
        if raw:
            try:
                loaded = json.loads(str(raw))
            except json.JSONDecodeError:
                loaded = None
            if isinstance(loaded, dict):
                extra = loaded

        def number(name: str) -> float | None:
            value = extra.get(name)
            if isinstance(value, int | float) and not isinstance(value, bool):
                return float(value)
            return None

        def text(name: str) -> str | None:
            value = extra.get(name)
            return str(value) if isinstance(value, str) else None

        return PoolMeta(
            pool_id=str(row["pool_id"]),
            network=str(row["network"]),
            address=str(row["address"]),
            dex=row["dex"],
            base_token=row["base_token"],
            quote_token=row["quote_token"],
            created_at=row["created_at"],
            name=text("name"),
            base_symbol=text("base_symbol"),
            quote_symbol=text("quote_symbol"),
            reserve_usd=number("reserve_usd"),
            volume_h24_usd=number("volume_h24_usd"),
        )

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

    def read_coin_candles(
        self,
        coin_id: str,
        timeframe: Timeframe,
        *,
        start: int | None = None,
        end: int | None = None,
    ) -> list[Candle]:
        """Stored coin OHLC as engine candles. Volume is the internal zero
        sentinel: coin candles carry no volume, and only reference-price
        execution may consume them."""
        has_table = self._db.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'market_candles'"
        ).fetchone()
        if has_table is None:
            return []
        query = "SELECT ts, o, h, l, c FROM market_candles WHERE asset_id = ? AND timeframe = ?"
        params: list[object] = [f"coingecko:crypto:{coin_id}", timeframe.value]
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
                v=0.0,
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

    def last_bar_ts(self, timeframe: Timeframe) -> dict[str, int]:
        """The newest cached bar per pool, for the alive and dead split."""
        rows = self._db.execute(
            "SELECT pool_id, MAX(ts) AS last_ts FROM candles WHERE tf = ? GROUP BY pool_id",
            (timeframe.value,),
        ).fetchall()
        return {str(row["pool_id"]): int(row["last_ts"]) for row in rows}

    # Universes -------------------------------------------------------------

    def save_universe(self, universe: Universe) -> None:
        """Freeze a universe. An existing id is never rewritten."""
        self._db.execute(
            """
            INSERT INTO universes (id, criteria_json, pool_ids_json, universe_hash, created_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (id) DO NOTHING
            """,
            (
                universe.id,
                universe.criteria.canonical(),
                json.dumps(list(universe.pool_ids)),
                universe.universe_hash,
                universe.created_at,
            ),
        )

    def get_universe(self, universe_id: str) -> Universe | None:
        row = self._db.execute("SELECT * FROM universes WHERE id = ?", (universe_id,)).fetchone()
        if row is None:
            return None
        criteria = UniverseCriteria.model_validate_json(str(row["criteria_json"]))
        return Universe(
            id=str(row["id"]),
            criteria=criteria,
            pool_ids=tuple(str(pool_id) for pool_id in json.loads(str(row["pool_ids_json"]))),
            universe_hash=str(row["universe_hash"]),
            created_at=int(row["created_at"]),
        )

    def list_universes(self, *, limit: int = 50) -> list[Universe]:
        """Newest first, for the universe picker."""
        rows = self._db.execute(
            "SELECT id FROM universes ORDER BY created_at DESC, id LIMIT ?",
            (limit,),
        ).fetchall()
        universes = []
        for row in rows:
            universe = self.get_universe(str(row["id"]))
            if universe is not None:
                universes.append(universe)
        return universes

    def latest_universe(self) -> Universe | None:
        rows = self.list_universes(limit=1)
        return rows[0] if rows else None

    def universe_id_by_pool_set(self) -> dict[frozenset[str], str]:
        """The universe whose pool set a run covered, where that set is unique.

        A run hashes its pools its own way, so its `universe_hash` is not the
        frozen universe's hash. The pool set is the honest link: it is unique
        here or the run is not linked at all, because naming one of two identical
        universes would be a guess.
        """
        rows = self._db.execute("SELECT id, pool_ids_json FROM universes").fetchall()
        seen: dict[frozenset[str], str | None] = {}
        for row in rows:
            pools = frozenset(str(pool_id) for pool_id in json.loads(str(row["pool_ids_json"])))
            seen[pools] = None if pools in seen else str(row["id"])
        return {pools: universe_id for pools, universe_id in seen.items() if universe_id}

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
            "SELECT from_ts, to_ts FROM fetch_log WHERE pool_id = ? AND tf = ? "
            "AND source != 'fixture' ORDER BY from_ts",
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
