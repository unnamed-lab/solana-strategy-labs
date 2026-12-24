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
from strategy_lab.ingest.capabilities import (
    REVISION_HORIZON_SECONDS,
    capabilities_for,
    coin_instrument_id_v2,
    pool_instrument_id,
)
from strategy_lab.ingest.models import Candle, Interval
from strategy_lab.ingest.provenance import combined_source, verified_candle_source
from strategy_lab.markets.models import MarketAsset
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
        "dataset_schema": "dataset/v2",
        "instrument_id": pool_instrument_id(pool_id),
        "capabilities": capabilities_for(
            intervals_present=[timeframe.value] if bars else [],
            intervals_complete=[timeframe.value] if bars and not missing else [],
            volume_available=True,
            short_model="margin_borrow",
        ),
        "revision_horizon_seconds": 0,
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


def coin_instrument_id(coin_id: str) -> str:
    """The run-facing identity of an asset-reference instrument."""
    return f"coin:{coin_id}"


def coin_id_of(instrument_id: str) -> str | None:
    return instrument_id.removeprefix("coin:") if instrument_id.startswith("coin:") else None


def describe_asset_dataset(
    connection: sqlite3.Connection,
    asset: MarketAsset,
    timeframe: Timeframe,
    window: DatasetWindow,
    *,
    now: int,
) -> tuple[dict[str, Any], list[Candle]]:
    """Content-bound description of stored CoinGecko coin OHLC bars.

    Coin OHLC carries no volume. Bars convert to engine candles with an
    internal zero volume that no cost model may read as traded volume: the
    description states `volume_unit: unavailable` and asset runs are priced
    with the fixed reference-price model only.
    """
    if asset.kind != "crypto" or asset.provider != "coingecko":
        raise ValueError("Asset datasets cover CoinGecko crypto assets only")
    if asset.id != f"coingecko:crypto:{asset.provider_asset_id}":
        raise ValueError("Asset catalogue identity does not match its CoinGecko coin id")
    if timeframe not in (Timeframe.H1, Timeframe.D1):
        raise ValueError("CoinGecko coin OHLC is native hourly or daily only")
    step = timeframe.seconds
    if window.start % step or window.end % step:
        raise ValueError("Dataset boundaries must align with the selected UTC candle interval")
    if window.end + 15 > now:
        raise ValueError("Dataset end must exclude forming candles and the 15-second close grace")
    if (window.end - window.start) // step > MAX_DATASET_ROWS:
        raise ValueError("This dataset exceeds 40,000 intervals; choose a coarser timeframe")
    has_table = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'market_candles'"
    ).fetchone()
    rows = (
        connection.execute(
            "SELECT ts, o, h, l, c, v, provider, retrieved_at FROM market_candles "
            "WHERE asset_id = ? AND timeframe = ? AND ts >= ? AND ts < ? ORDER BY ts",
            (asset.id, timeframe.value, window.start, window.end),
        ).fetchall()
        if has_table
        else []
    )
    bars: list[Candle] = []
    providers: set[object] = set()
    retrieved: list[int] = []
    previous = -1
    for row in rows:
        ts, o, h, low, c, v, provider, retrieved_at = row
        if (
            type(ts) is not int
            or ts <= previous
            or ts % step
            or not all(
                isinstance(value, (int, float)) and not isinstance(value, bool)
                for value in (o, h, low, c)
            )
            or (v is not None and (not isinstance(v, (int, float)) or isinstance(v, bool)))
        ):
            raise ValueError("Dataset contains invalid coin OHLC; check ingestion quality")
        values = (float(o), float(h), float(low), float(c))
        if (
            not all(math.isfinite(value) for value in values)
            or min(values) <= 0
            or not values[2] <= min(values[0], values[3]) <= max(values[0], values[3]) <= values[1]
            or (v is not None and float(v) != 0.0)
        ):
            raise ValueError("Dataset contains invalid coin OHLC; check ingestion quality")
        providers.add(provider)
        if type(retrieved_at) is int:
            retrieved.append(retrieved_at)
        previous = ts
        bars.append(Candle(ts=ts, o=values[0], h=values[1], l=values[2], c=values[3], v=0.0))
    provider = "coingecko" if bars and providers == {"coingecko"} else "unknown"
    missing_ranges: list[dict[str, int]] = []
    cursor = window.start
    for bar in bars:
        if bar.ts > cursor:
            missing_ranges.append({"start": cursor, "end": bar.ts})
        cursor = bar.ts + step
    if cursor < window.end:
        missing_ranges.append({"start": cursor, "end": window.end})
    gaps = sum((part["end"] - part["start"]) // step for part in missing_ranges)
    instrument_id = coin_instrument_id(asset.provider_asset_id)
    identity = {
        "schema": "dataset/v1",
        "provider": provider,
        "source_type": "coin_ohlcv",
        "network": None,
        "pool_id": instrument_id,
        "timeframe": timeframe.value,
        "currency": "usd",
        "token_side": "reference",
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
        json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    warnings = [
        "CoinGecko coin OHLC reports no candle volume. Volume is unavailable, "
        "not zero, and no participation or liquidity model is applied."
    ]
    if provider != "coingecko":
        warnings.append("Not all candles have matching CoinGecko ingestion evidence")
    if bars and (bars[0].ts > window.start or bars[-1].ts + step < window.end):
        warnings.append(
            "Returned candles do not span both requested boundaries. "
            "Earlier history may be unavailable; the requested period has not been shortened."
        )
    if gaps:
        warnings.append("No forward fill: signals execute at the next available native candle")
    if bars and window.end - (bars[-1].ts + step) <= REVISION_HORIZON_SECONDS:
        warnings.append(
            "Newest bars sit inside the provider revision window (2 days). "
            "Revalidate the dataset before trusting the trailing edge."
        )
    return {
        **identity,
        "fingerprint": fingerprint,
        "dataset_schema": "dataset/v2",
        "instrument_id": coin_instrument_id_v2(asset.provider_asset_id),
        "capabilities": capabilities_for(
            intervals_present=[timeframe.value] if bars else [],
            intervals_complete=[timeframe.value] if bars and gaps == 0 else [],
            volume_available=False,
            short_model="hypothetical_reference",
        ),
        "revision_horizon_seconds": REVISION_HORIZON_SECONDS,
        "endpoint": f"/coins/{asset.provider_asset_id}/ohlc/range",
        "pair": f"{asset.symbol} / USD",
        "dex": None,
        "base_token": None,
        "quote_token": None,
        "asset_id": asset.id,
        "coin_id": asset.provider_asset_id,
        "symbol": asset.symbol,
        "name": asset.name,
        "volume_unit": "unavailable",
        "execution_model": "referencePrice",
        "actual_start": bars[0].ts if bars else None,
        "actual_end": bars[-1].ts + step if bars else None,
        "first_verified_ts": bars[0].ts if provider == "coingecko" and bars else None,
        "last_verified_ts": bars[-1].ts if provider == "coingecko" and bars else None,
        "candle_count": len(bars),
        "missing_intervals": gaps,
        "flagged_candles": 0,
        "retrieved_at": max(retrieved, default=None),
        "coverage_complete": gaps == 0 and bool(bars),
        "unfetched_ranges": missing_ranges,
        "warnings": warnings,
    }, bars
