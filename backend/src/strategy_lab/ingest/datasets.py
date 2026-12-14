"""Explicit research windows and content-bound dataset descriptions.

Windows are half-open UTC ranges. A covered interval with no swaps is not a
missing download. Native candles only: this service never invents finer bars.
"""

from __future__ import annotations

import calendar
import hashlib
import json
import math
import sqlite3
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.models import Candle, Interval
from strategy_lab.ingest.provenance import combined_source, verified_candle_source
from strategy_lab.timeframes import Timeframe

MONTHS = (2, 3, 4, 6, 12)
CHUNK_SECONDS = 180 * 86_400
MAX_DATASET_ROWS = 40_000


class DatasetWindow(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    start: int = Field(strict=True, ge=0)
    end: int = Field(strict=True, gt=0)
    allow_partial: bool = False
    fingerprint: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")

    @model_validator(mode="after")
    def ordered(self) -> DatasetWindow:
        if not 0 < self.end - self.start <= 366 * 86_400:
            raise ValueError("Choose a non-empty UTC range of at most 366 days")
        return self


def month_window(months: int, timeframe: Timeframe, *, now: int) -> DatasetWindow:
    if type(months) is not int or months not in MONTHS:
        raise ValueError("Choose 2, 3, 4, 6 or 12 calendar months")
    end = ((now - 15) // timeframe.seconds) * timeframe.seconds
    date = datetime.fromtimestamp(end, UTC)
    index = date.year * 12 + date.month - 1 - months
    year, month = divmod(index, 12)
    month += 1
    start_date = date.replace(
        year=year, month=month, day=min(date.day, calendar.monthrange(year, month)[1])
    )
    start = math.ceil(start_date.timestamp() / timeframe.seconds) * timeframe.seconds
    return DatasetWindow(start=start, end=end)


def history_chunks(window: DatasetWindow) -> tuple[Interval, ...]:
    return tuple(
        Interval(start, min(start + CHUNK_SECONDS, window.end))
        for start in range(window.start, window.end, CHUNK_SECONDS)
    )


def describe_dataset(
    connection: sqlite3.Connection,
    pool_id: str,
    timeframe: Timeframe,
    window: DatasetWindow,
    *,
    now: int,
) -> tuple[dict[str, Any], list[Candle]]:
    step = timeframe.seconds
    if window.start % step or window.end % step:
        raise ValueError("Dataset boundaries must align with the selected UTC candle interval")
    if window.end + 15 > now:
        raise ValueError("Dataset end must exclude forming candles and the 15-second close grace")
    if (window.end - window.start) // step > MAX_DATASET_ROWS:
        raise ValueError("This dataset exceeds 40,000 intervals; choose a coarser timeframe")
    cache = CandleCache(connection)
    bars = cache.read_candles(pool_id, timeframe, start=window.start, end=window.end)
    previous = -1
    for bar in bars:
        if bar.ts <= previous:
            raise ValueError("Duplicate or out-of-order candle timestamp")
        previous = bar.ts
        if (
            bar.ts % step
            or not all(math.isfinite(v) for v in (bar.o, bar.h, bar.l, bar.c, bar.v))
            or min(bar.o, bar.h, bar.l, bar.c) <= 0
            or not bar.l <= min(bar.o, bar.c) <= max(bar.o, bar.c) <= bar.h
            or bar.v < 0
        ):
            raise ValueError("Dataset contains invalid OHLCV; check ingestion quality")
    evidence = {
        int(row["ts"]): row
        for row in connection.execute(
            "SELECT ts, source, candle_hash, observed_at FROM candle_provenance "
            "WHERE pool_id = ? AND tf = ? AND ts >= ? AND ts < ?",
            (pool_id, timeframe.value, window.start, window.end),
        )
    }
    sources = [
        verified_candle_source(
            pool_id,
            timeframe.value,
            bar,
            source=evidence[bar.ts]["source"] if bar.ts in evidence else None,
            candle_hash=evidence[bar.ts]["candle_hash"] if bar.ts in evidence else None,
        )
        for bar in bars
    ]
    source = combined_source(sources)
    verified = [bar.ts for bar, origin in zip(bars, sources, strict=True) if origin == "coingecko"]
    missing = cache.missing(pool_id, timeframe, Interval(window.start, window.end))
    meta = cache.get_pool(pool_id)
    identity = {
        "schema": "dataset/v1",
        "provider": source,
        "source_type": "pool_ohlcv",
        "network": "solana",
        "pool_id": pool_id,
        "timeframe": timeframe.value,
        "currency": "usd",
        "token_side": "base",
        "requested_start": window.start,
        "requested_end": window.end,
        "content_hash": hashlib.sha256(
            json.dumps(
                [asdict(bar) for bar in bars],
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            ).encode()
        ).hexdigest(),
    }
    fingerprint = hashlib.sha256(
        json.dumps(
            identity,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()
    warnings = []
    if missing:
        warnings.append(
            "Requested range is not fully fetched; missing intervals are not proof of no swaps"
        )
        if bars and bars[-1].ts + step < window.end:
            trailing_start = bars[-1].ts + step
            if any(part.end > trailing_start for part in missing):
                warnings.append(
                    "The cache ends before the requested end. "
                    "Choose the available end explicitly or wait for a service history refresh."
                )
    if source != "coingecko":
        warnings.append("Not all candles have matching CoinGecko ingestion evidence")
    if bars and (bars[0].ts > window.start or bars[-1].ts + step < window.end):
        warnings.append(
            "Returned candles do not span both requested boundaries. "
            "Earlier history may be unavailable; the requested period has not been shortened."
        )
    gaps = max(0, (window.end - window.start) // step - len(bars))
    if gaps:
        warnings.append("No forward fill: signals execute at the next available native candle")
    return {
        **identity,
        "fingerprint": fingerprint,
        "endpoint": f"/onchain/networks/solana/pools/{pool_id}/ohlcv/{timeframe.api_path}",
        "pair": meta.name if meta else None,
        "dex": meta.dex if meta else None,
        "base_token": meta.base_token if meta else None,
        "quote_token": meta.quote_token if meta else None,
        "actual_start": bars[0].ts if bars else None,
        "actual_end": bars[-1].ts + step if bars else None,
        "first_verified_ts": verified[0] if verified else None,
        "last_verified_ts": verified[-1] if verified else None,
        "candle_count": len(bars),
        "missing_intervals": gaps,
        "flagged_candles": sum(bool(bar.flags) for bar in bars),
        "retrieved_at": max(
            (
                int(evidence[bar.ts]["observed_at"])
                for bar, origin in zip(bars, sources, strict=True)
                if origin != "unknown" and bar.ts in evidence
            ),
            default=None,
        ),
        "coverage_complete": not missing,
        "unfetched_ranges": [asdict(part) for part in missing],
        "warnings": warnings,
    }, bars
