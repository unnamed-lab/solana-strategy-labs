"""Versioned dataset snapshots and cold-cache ingestion estimates (ML-02a).

A Model Lab experiment must name exact bars, not a moving cache. A snapshot
binds instrument, provider, timeframe, window and quality counts to the
same per-candle row hashes the provenance layer already records
(`ingest/provenance.py`), so a dataset hash can be recomputed from stored
rows and compared years later, the way `reproduce` recomputes a run.

Rules mirror the dataset gates the Lab already enforces: epoch-aligned
windows, strictly increasing timestamps, finite consistent OHLC, gaps
counted and never filled, and volume refused as a feature source when the
provider supplied none (the stored zero is a sentinel, not data).

Pure over its inputs: candles in, snapshot document out. Reading the cache
into candles belongs to the store slice (ML-02b); this module decides what
a valid snapshot is and what a cold ingestion would cost in calls.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from strategy_lab.ingest.models import Candle
from strategy_lab.ingest.provenance import candle_row_hash
from strategy_lab.timeframes import Timeframe

__all__ = [
    "COIN_OHLC_MAX_DAYS_PER_CALL",
    "DATASET_SCHEMA",
    "POOL_OHLCV_ROWS_PER_CALL",
    "DatasetKind",
    "DatasetSnapshot",
    "IngestionEstimate",
    "build_snapshot",
    "estimate_ingestion_calls",
]

DATASET_SCHEMA = "ml-dataset/v1"

DatasetKind = Literal["pool", "asset", "stock", "forex"]
EstimateSource = Literal["coin_ohlc", "pool_ohlcv"]

# Verified against the CoinGecko docs on 2026-12-24 (MODEL_LAB_AUDIT s.2):
# coin OHLC range allows 31 days hourly and 180 days daily per request.
COIN_OHLC_MAX_DAYS_PER_CALL: dict[Timeframe, int] = {
    Timeframe.H1: 31,
    Timeframe.D1: 180,
}
# Pool OHLCV paging limit documented for the endpoint (DECISIONS 18).
POOL_OHLCV_ROWS_PER_CALL = 1000

_SECONDS_PER_DAY = 86_400


def _canonical_hash(payload: object) -> str:
    canonical = json.dumps(
        payload,
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class DatasetSnapshot:
    """Exact bars behind one experiment, bound by content hash."""

    instrument_id: str
    kind: DatasetKind
    provider: str
    timeframe: Timeframe
    window_start: int
    window_end: int
    bar_count: int
    expected_bars: int
    gap_count: int
    flagged_bars: int
    volume_unit: str
    candle_hash: str
    dataset_hash: str

    def document(self) -> dict[str, object]:
        return {
            "schema": DATASET_SCHEMA,
            "instrumentId": self.instrument_id,
            "kind": self.kind,
            "provider": self.provider,
            "timeframe": self.timeframe.value,
            "windowStart": self.window_start,
            "windowEnd": self.window_end,
            "barCount": self.bar_count,
            "expectedBars": self.expected_bars,
            "gapCount": self.gap_count,
            "flaggedBars": self.flagged_bars,
            "volumeUnit": self.volume_unit,
            "candleHash": self.candle_hash,
            "datasetHash": self.dataset_hash,
        }


def build_snapshot(
    candles: Sequence[Candle],
    *,
    instrument_id: str,
    kind: DatasetKind,
    provider: str,
    timeframe: Timeframe,
    window_start: int,
    window_end: int,
    volume_unit: str,
) -> DatasetSnapshot:
    """Validate exact-window bars and bind them into a snapshot.

    Gaps and flagged bars are counted and carried in the snapshot; they are
    never repaired. A dataset with gaps is usable evidence, provided the
    experiment record shows the count.
    """
    if not instrument_id or not provider:
        raise ValueError("A dataset snapshot needs an instrument_id and a provider")
    if kind not in ("pool", "asset", "stock", "forex"):
        raise ValueError(f"Unsupported dataset kind {kind!r}")
    step = timeframe.seconds
    if window_start % step or window_end % step:
        raise ValueError("Dataset boundaries must align with the selected UTC candle interval")
    if window_end <= window_start:
        raise ValueError("Dataset window end must be after its start")
    if not candles:
        raise ValueError("A dataset snapshot needs at least one bar; empty windows are refused")
    expected_bars = (window_end - window_start) // step

    previous_ts = -1
    flagged_bars = 0
    row_hashes: list[str] = []
    for candle in candles:
        if candle.ts <= previous_ts:
            raise ValueError("Duplicate or out-of-order candle timestamp")
        previous_ts = candle.ts
        if candle.ts < window_start or candle.ts >= window_end:
            raise ValueError("Candle timestamp lies outside the dataset window")
        if candle.ts % step:
            raise ValueError("Candle timestamp is not aligned to the dataset timeframe")
        values = (candle.o, candle.h, candle.l, candle.c, candle.v)
        if not all(math.isfinite(value) for value in values):
            raise ValueError("Dataset contains a non-finite OHLCV value")
        if min(candle.o, candle.h, candle.l, candle.c) <= 0:
            raise ValueError("Dataset contains a non-positive price")
        if not candle.l <= min(candle.o, candle.c) <= max(candle.o, candle.c) <= candle.h:
            raise ValueError("Dataset contains inconsistent OHLC (low/high contradict open/close)")
        if candle.v < 0:
            raise ValueError("Dataset contains negative volume")
        if volume_unit == "unavailable" and candle.v != 0:
            raise ValueError(
                "Provider volume is unavailable for this dataset, so a non-zero "
                "volume value would be invented data; refusing the snapshot"
            )
        if candle.flags != 0:
            flagged_bars += 1
        row_hashes.append(candle_row_hash(instrument_id, timeframe.value, candle))

    candle_hash = _canonical_hash(
        ["ml-dataset-candles/v1", instrument_id, timeframe.value, row_hashes]
    )
    snapshot = DatasetSnapshot(
        instrument_id=instrument_id,
        kind=kind,
        provider=provider,
        timeframe=timeframe,
        window_start=window_start,
        window_end=window_end,
        bar_count=len(candles),
        expected_bars=expected_bars,
        gap_count=expected_bars - len(candles),
        flagged_bars=flagged_bars,
        volume_unit=volume_unit,
        candle_hash=candle_hash,
        dataset_hash="",
    )
    return DatasetSnapshot(
        instrument_id=snapshot.instrument_id,
        kind=snapshot.kind,
        provider=snapshot.provider,
        timeframe=snapshot.timeframe,
        window_start=snapshot.window_start,
        window_end=snapshot.window_end,
        bar_count=snapshot.bar_count,
        expected_bars=snapshot.expected_bars,
        gap_count=snapshot.gap_count,
        flagged_bars=snapshot.flagged_bars,
        volume_unit=snapshot.volume_unit,
        candle_hash=snapshot.candle_hash,
        dataset_hash=_canonical_hash(snapshot.document()),
    )


@dataclass(frozen=True, slots=True)
class IngestionEstimate:
    """Cold-cache provider calls a dataset build would need.

    An estimate, not a spend approval: cache coverage (`fetch_log`) can
    only lower the real number, and plan credits remaining are verified
    separately by the owner. The dry run prints this before any call.
    """

    source: EstimateSource
    timeframe: Timeframe
    instrument_count: int
    window_start: int
    window_end: int
    calls_per_instrument: int
    total_calls: int

    def document(self) -> dict[str, object]:
        return {
            "source": self.source,
            "timeframe": self.timeframe.value,
            "instrumentCount": self.instrument_count,
            "windowStart": self.window_start,
            "windowEnd": self.window_end,
            "callsPerInstrument": self.calls_per_instrument,
            "totalCalls": self.total_calls,
            "basis": "cold cache; verified per-call caps, see modellab/datasets.py",
        }


def estimate_ingestion_calls(
    *,
    source: EstimateSource,
    timeframe: Timeframe,
    instrument_count: int,
    window_start: int,
    window_end: int,
) -> IngestionEstimate:
    """Estimate cold-cache calls from verified per-call caps."""
    if instrument_count < 1:
        raise ValueError("instrument_count must be at least 1")
    if window_end <= window_start:
        raise ValueError("window_end must be after window_start")
    if source == "coin_ohlc":
        max_days = COIN_OHLC_MAX_DAYS_PER_CALL.get(timeframe)
        if max_days is None:
            raise ValueError(
                "Coin OHLC offers native hourly and daily intervals only; "
                "finer asset bases are refused, never substituted"
            )
        span_seconds = window_end - window_start
        calls = -(-span_seconds // (max_days * _SECONDS_PER_DAY))
    else:
        bars = -(-(window_end - window_start) // timeframe.seconds)
        calls = -(-bars // POOL_OHLCV_ROWS_PER_CALL)
    return IngestionEstimate(
        source=source,
        timeframe=timeframe,
        instrument_count=instrument_count,
        window_start=window_start,
        window_end=window_end,
        calls_per_instrument=calls,
        total_calls=calls * instrument_count,
    )
