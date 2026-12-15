"""Capture exact, checksum-bound inputs without ingestion or flag repair.

New runs pass the same immutable candles the engine consumed. A future operator
preparation command can use the bounded SQLite reader, but a replay GET never
loads the shared candle cache or executes an engine.
"""

from __future__ import annotations

import math
import sqlite3
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

from strategy_lab.engine.manifest import Manifest
from strategy_lab.ingest.client import candle_checksum
from strategy_lab.ingest.datasets import coin_id_of
from strategy_lab.ingest.models import Candle, Timeframe

MAX_POOLS = 50
MAX_CANDLES = 100_000
MAX_FRAMES = 100_000
DataOrigin = Literal["synthetic", "coingecko", "unknown"]


class ReplayInputError(ValueError):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True, slots=True)
class ReplayInputs:
    candles: Mapping[str, tuple[Candle, ...]]
    data_origin: DataOrigin = "unknown"


def admission_reason(candles: Mapping[str, Sequence[Candle]]) -> str | None:
    """Check counts before copying, hashing or asking an engine to record."""
    if len(candles) > MAX_POOLS or sum(map(len, candles.values())) > MAX_CANDLES:
        return "tooLarge"
    if not candles or not any(candles.values()):
        return "emptyRun"
    return None


def capture_inputs(
    manifest: Manifest,
    candles: Mapping[str, Sequence[Candle]],
    *,
    data_origin: DataOrigin = "unknown",
) -> ReplayInputs:
    reason = admission_reason(candles)
    if reason is not None:
        raise ReplayInputError(reason)
    if data_origin not in {"synthetic", "coingecko", "unknown"}:
        raise ReplayInputError("traceMismatch")
    try:
        Timeframe.parse(manifest.base_timeframe)
    except ValueError as exc:
        raise ReplayInputError("candleMismatch") from exc
    expected_keys = {f"{pool_id}:{manifest.base_timeframe}" for pool_id in candles}
    if expected_keys != set(manifest.candle_hashes):
        raise ReplayInputError("candleMismatch")
    snapshot = {pool_id: tuple(bars) for pool_id, bars in candles.items()}
    for pool_id, bars in snapshot.items():
        previous: int | None = None
        for bar in bars:
            if (
                type(bar.ts) is not int
                or not isinstance(bar.flags, int)
                or isinstance(bar.flags, bool)
                or (previous is not None and bar.ts <= previous)
                or not all(math.isfinite(value) for value in (bar.o, bar.h, bar.l, bar.c, bar.v))
            ):
                raise ReplayInputError("candleMismatch")
            previous = bar.ts
        if candle_checksum(bars) != manifest.candle_hashes[f"{pool_id}:{manifest.base_timeframe}"]:
            raise ReplayInputError("candleMismatch")
    return ReplayInputs(MappingProxyType(snapshot), data_origin)


def read_inputs(connection: sqlite3.Connection, manifest: Manifest) -> ReplayInputs:
    """Read one bounded source snapshot. Caller owns its consistent transaction.

    Per-pool effective bounds avoid picking up later bars belonging only to the
    global portfolio window. A newly filled internal gap still fails its checksum.
    No missing bar is fetched and no stored flag is recalculated.
    """
    if not connection.in_transaction:
        raise ValueError("Replay inputs require a consistent read transaction")
    if len(manifest.candle_hashes) > MAX_POOLS:
        raise ReplayInputError("tooLarge")
    try:
        timeframe = Timeframe.parse(manifest.base_timeframe)
    except ValueError as exc:
        raise ReplayInputError("candleMismatch") from exc
    quality = manifest.validation.get("candles", {})
    candles: dict[str, list[Candle]] = {}
    remaining = MAX_CANDLES
    for key in sorted(manifest.candle_hashes):
        pool_id, separator, tf = key.rpartition(":")
        if not separator or not pool_id or tf != timeframe.value:
            raise ReplayInputError("candleMismatch")
        details = quality.get(pool_id, {}) if isinstance(quality, dict) else {}
        if not isinstance(details, dict):
            raise ReplayInputError("candleMismatch")
        first = details.get("first_ts")
        last = details.get("last_ts")
        start = first if type(first) is int else manifest.window_start
        end = last + timeframe.seconds if type(last) is int else manifest.window_end
        coin_id = coin_id_of(pool_id)
        if coin_id is not None:
            has_table = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'market_candles'"
            ).fetchone()
            rows = (
                connection.execute(
                    "SELECT ts, o, h, l, c, 0.0 AS v, 0 AS flags FROM market_candles "
                    "WHERE asset_id = ? AND timeframe = ? "
                    "AND (? IS NULL OR ts >= ?) AND (? IS NULL OR ts < ?) ORDER BY ts LIMIT ?",
                    (f"coingecko:crypto:{coin_id}", tf, start, start, end, end, remaining + 1),
                ).fetchall()
                if has_table
                else []
            )
        else:
            rows = connection.execute(
                "SELECT ts, o, h, l, c, v, flags FROM candles WHERE pool_id = ? AND tf = ? "
                "AND (? IS NULL OR ts >= ?) AND (? IS NULL OR ts < ?) ORDER BY ts LIMIT ?",
                (pool_id, tf, start, start, end, end, remaining + 1),
            ).fetchall()
        if len(rows) > remaining:
            raise ReplayInputError("tooLarge")
        if not rows and details.get("rows") != 0:
            raise ReplayInputError("missingCandles")
        candles[pool_id] = [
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
        remaining -= len(rows)
    return capture_inputs(manifest, candles)
