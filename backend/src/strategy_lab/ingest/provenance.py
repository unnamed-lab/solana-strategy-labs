"""Source evidence bound to exact cached OHLCV, quality flags and bar identity.

Only an ingestion boundary that knows the response origin may record evidence.
Neither a cache hit, a fetch-log interval nor a plausible price proves origin.
This detects changed candle rows, not an attacker who can rewrite both tables.
"""

from __future__ import annotations

import hashlib
import json
import math
import sqlite3
from collections.abc import Iterable, Sequence
from typing import Literal

from strategy_lab.ingest.models import Candle
from strategy_lab.timeframes import Timeframe

CandleSource = Literal["coingecko", "fixture", "unknown"]
RecordedSource = Literal["coingecko", "fixture"]


def candle_row_hash(pool_id: str, timeframe: str, candle: Candle) -> str:
    """Hash numerical values canonically, including identity and validation flags."""
    values = (candle.o, candle.h, candle.l, candle.c, candle.v)
    if (
        type(candle.ts) is not int
        or type(candle.flags) is not int
        or any(isinstance(value, bool) or not math.isfinite(value) for value in values)
    ):
        raise ValueError("Candle provenance requires finite OHLCV and integer time and flags")
    # SQLite REAL affinity treats integer and float prices identically and drops
    # the sign of zero. Bind the numerical row, not its pre-insert Python types.
    canonical = json.dumps(
        [
            "candle-provenance/v1",
            pool_id,
            timeframe,
            candle.ts,
            *(float(value) if value else 0.0 for value in values),
            candle.flags,
        ],
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def record_candle_provenance(
    connection: sqlite3.Connection,
    pool_id: str,
    timeframe: Timeframe,
    candles: Sequence[Candle],
    *,
    source: RecordedSource,
    observed_at: int,
) -> int:
    """Attest supplied, validated response bars only when the cache matches exactly.

    Call immediately after immutable cache insertion. A provider correction that
    lost ON CONFLICT must not attest the different row the cache retained. This
    is also the explicit operator API for copying a trusted captured snapshot;
    it deliberately has no default source and never infers origin from files.
    """
    if source not in ("coingecko", "fixture"):
        raise ValueError("Only network responses or explicit fixtures can be recorded")
    recorded = 0
    for bar in candles:
        fingerprint = candle_row_hash(pool_id, timeframe.value, bar)
        cursor = connection.execute(
            "INSERT INTO candle_provenance (pool_id, tf, ts, source, candle_hash, observed_at) "
            "SELECT pool_id, tf, ts, ?, ?, ? FROM candles "
            "WHERE pool_id = ? AND tf = ? AND ts = ? "
            "AND o = ? AND h = ? AND l = ? AND c = ? AND v = ? AND flags = ? "
            "ON CONFLICT (pool_id, tf, ts) DO UPDATE SET "
            "source = excluded.source, candle_hash = excluded.candle_hash, "
            "observed_at = excluded.observed_at "
            "WHERE candle_provenance.source != 'coingecko' OR excluded.source = 'coingecko'",
            (
                source,
                fingerprint,
                observed_at,
                pool_id,
                timeframe.value,
                bar.ts,
                bar.o,
                bar.h,
                bar.l,
                bar.c,
                bar.v,
                bar.flags,
            ),
        )
        recorded += cursor.rowcount
    return recorded


def verified_candle_source(
    pool_id: str,
    timeframe: str,
    candle: Candle,
    *,
    source: object,
    candle_hash: object,
) -> CandleSource:
    """Resolve joined evidence without a second candle lookup or a network call."""
    if source not in ("coingecko", "fixture"):
        return "unknown"
    try:
        matches = candle_hash == candle_row_hash(pool_id, timeframe, candle)
    except ValueError:
        return "unknown"
    if not matches:
        return "unknown"
    return "coingecko" if source == "coingecko" else "fixture"


def combined_source(sources: Iterable[CandleSource]) -> CandleSource:
    """A mixed or partly unverified page cannot make one provider claim."""
    distinct = set(sources)
    if distinct == {"coingecko"}:
        return "coingecko"
    if distinct == {"fixture"}:
        return "fixture"
    return "unknown"
