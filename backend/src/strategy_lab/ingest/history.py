"""Bounded, cache-only chart history. This module never creates or fetches data.

The strategy timeframe enum deliberately stays unchanged: 30m is a chart-only
view over complete pairs of cached 15m bars, not a new execution timeframe.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from strategy_lab.ingest.models import Candle
from strategy_lab.ingest.provenance import (
    CandleSource,
    combined_source,
    verified_candle_source,
)
from strategy_lab.resample import resample
from strategy_lab.timeframes import Timeframe

MAX_HISTORY_LIMIT = 5_000
MAX_SOURCE_ROWS = 100_000
MAX_TIMESTAMP = 253_402_300_799
CLOSE_GRACE_SECONDS = 15
CHART_TIMEFRAMES = (*tuple(tf.value for tf in Timeframe), "30m")


class HistoryScanLimit(ValueError):
    """A sparse or very fine series needs a narrower request to stay bounded."""


@dataclass(frozen=True, slots=True)
class HistoryPage:
    candles: tuple[Candle, ...]
    source_timeframe: str | None
    derived: bool
    has_more: bool
    source: CandleSource = "unknown"

    @property
    def provider(self) -> str:
        return "coingecko" if self.source == "coingecko" else "unknown"

    @property
    def oldest_ts(self) -> int | None:
        return self.candles[0].ts if self.candles else None


def chart_seconds(timeframe: str) -> int:
    return 1_800 if timeframe == "30m" else Timeframe.parse(timeframe).seconds


class MarketHistory:
    """Indexed backwards reads with at most one look-behind output bar.

    Native reads materialise at most limit + 1 rows. Derived reads stream at
    most MAX_SOURCE_ROWS source rows and retain only one bucket at a time.
    Exceeding that budget is a refusal, never a misleading end-of-history flag.
    """

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._db = connection

    def page(
        self,
        pool_id: str,
        timeframe: str,
        *,
        now: int,
        start: int | None = None,
        end: int | None = None,
        limit: int = MAX_HISTORY_LIMIT,
    ) -> HistoryPage:
        target_seconds = chart_seconds(timeframe)
        if not 1 <= limit <= MAX_HISTORY_LIMIT:
            raise ValueError(f"limit must be between 1 and {MAX_HISTORY_LIMIT}")
        for bound in (start, end):
            if bound is not None and not 0 <= bound <= MAX_TIMESTAMP:
                raise ValueError(
                    "History bounds must be non-negative epoch seconds within year 9999"
                )
        if start is not None and end is not None and start >= end:
            raise ValueError("start must be before end")

        lower = start or 0
        upper = min(
            end if end is not None else MAX_TIMESTAMP,
            now - target_seconds - CLOSE_GRACE_SECONDS + 1,
        )
        if upper <= lower:
            return HistoryPage((), None, False, False)
        if timeframe != "30m":
            native = Timeframe.parse(timeframe)
            if self._has_rows(pool_id, native, lower, upper):
                rows = self._rows(pool_id, native, lower, upper, limit + 1).fetchall()
                candles = tuple(_candle(row) for row in reversed(rows[:limit]))
                return HistoryPage(
                    candles,
                    native.value,
                    False,
                    len(rows) > limit,
                    combined_source(_source(pool_id, native, row) for row in rows[:limit]),
                )

        # Bounds select target opening timestamps, just like native cache reads.
        # Read the whole selected bucket, even when end lies inside its interval.
        lower = _ceil_to(lower, target_seconds)
        upper = min(
            _ceil_to(end, target_seconds) if end is not None else MAX_TIMESTAMP,
            ((now - CLOSE_GRACE_SECONDS) // target_seconds) * target_seconds,
        )
        candidates = (
            (Timeframe.M15,)
            if timeframe == "30m"
            else tuple(tf for tf in Timeframe if tf.seconds < target_seconds)
        )
        source = next(
            (
                tf
                for tf in sorted(candidates, key=lambda tf: tf.seconds)
                if target_seconds % tf.seconds == 0 and self._has_rows(pool_id, tf, lower, upper)
            ),
            None,
        )
        if source is None:
            return HistoryPage((), None, False, False)
        return self._derived_page(pool_id, source, timeframe, lower, upper, limit)

    def _has_rows(self, pool_id: str, tf: Timeframe, lower: int, upper: int) -> bool:
        return (
            self._db.execute(
                "SELECT 1 FROM candles WHERE pool_id = ? AND tf = ? AND ts >= ? AND ts < ? LIMIT 1",
                (pool_id, tf.value, lower, upper),
            ).fetchone()
            is not None
        )

    def _rows(
        self, pool_id: str, tf: Timeframe, lower: int, upper: int, limit: int
    ) -> sqlite3.Cursor:
        return self._db.execute(
            "SELECT c.ts AS ts, c.o, c.h, c.l, c.c, c.v, c.flags, p.source, p.candle_hash "
            "FROM candles c LEFT JOIN candle_provenance p "
            "ON p.pool_id = c.pool_id AND p.tf = c.tf AND p.ts = c.ts "
            "WHERE c.pool_id = ? AND c.tf = ? AND c.ts >= ? AND c.ts < ? "
            "ORDER BY ts DESC LIMIT ?",
            (pool_id, tf.value, lower, upper, limit),
        )

    def _derived_page(
        self, pool_id: str, source: Timeframe, target: str, lower: int, upper: int, limit: int
    ) -> HistoryPage:
        step = chart_seconds(target)
        group: list[Candle] = []
        group_sources: list[CandleSource] = []
        descending: list[Candle] = []
        descending_sources: list[CandleSource] = []
        cursor = self._rows(pool_id, source, lower, upper, MAX_SOURCE_ROWS + 1)
        try:
            for count, row in enumerate(cursor):
                bar = _candle(row)
                bucket = bar.ts - bar.ts % step
                if group and group[0].ts - group[0].ts % step != bucket:
                    complete = _complete_bucket(group, source, target)
                    if complete is not None:
                        descending.append(complete)
                        descending_sources.append(combined_source(group_sources))
                    group = []
                    group_sources = []
                    if len(descending) > limit:
                        break
                if count == MAX_SOURCE_ROWS:
                    raise HistoryScanLimit(
                        "Chart history exceeded its source-row budget. "
                        "Reduce limit or narrow start/end, or seed the native timeframe."
                    )
                group.append(bar)
                group_sources.append(_source(pool_id, source, row))
            else:
                complete = _complete_bucket(group, source, target)
                if complete is not None:
                    descending.append(complete)
                    descending_sources.append(combined_source(group_sources))
        finally:
            cursor.close()
        return HistoryPage(
            tuple(reversed(descending[:limit])),
            source.value,
            True,
            len(descending) > limit,
            combined_source(descending_sources[:limit]),
        )


def _ceil_to(timestamp: int, seconds: int) -> int:
    return ((timestamp + seconds - 1) // seconds) * seconds


def _candle(row: sqlite3.Row) -> Candle:
    return Candle(
        ts=int(row["ts"]),
        o=float(row["o"]),
        h=float(row["h"]),
        l=float(row["l"]),
        c=float(row["c"]),
        v=float(row["v"]),
        flags=int(row["flags"]),
    )


def _source(pool_id: str, timeframe: Timeframe, row: sqlite3.Row) -> CandleSource:
    return verified_candle_source(
        pool_id,
        timeframe.value,
        _candle(row),
        source=row["source"],
        candle_hash=row["candle_hash"],
    )


def _complete_bucket(group: list[Candle], source: Timeframe, target: str) -> Candle | None:
    step = chart_seconds(target)
    if len(group) != step // source.seconds:
        return None
    ordered = list(reversed(group))
    start = ordered[0].ts
    if start % step or any(
        bar.ts != start + index * source.seconds for index, bar in enumerate(ordered)
    ):
        return None
    if target != "30m":
        return resample(ordered, source, Timeframe.parse(target)).candles[0]
    # The shared resampler accepts execution timeframes only. Keep this one
    # chart-only pair here rather than widening the engine's timeframe contract.
    first, last = ordered
    return Candle(
        ts=start,
        o=first.o,
        h=max(first.h, last.h),
        l=min(first.l, last.l),
        c=last.c,
        v=first.v + last.v,
        flags=first.flags | last.flags,
    )
