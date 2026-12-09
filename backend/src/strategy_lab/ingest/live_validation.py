"""Opt-in, at most three-request provider check followed by frozen local research.

Run with MARKET_DATA_INTEGRATION_TESTS=true. Raw market data and validation
artifacts stay in the ignored cache. Only the existing client can use the key.
"""

from __future__ import annotations

import asyncio
import json
import math
import os
import re
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

from strategy_lab.config import Settings
from strategy_lab.engine.replay_inputs import DataOrigin
from strategy_lab.engine.replaystore import ReplayStore
from strategy_lab.engine.reproduce import reproduce_run
from strategy_lab.engine.runner import single_pool_run
from strategy_lab.engine.runstore import RunStore
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CoinGeckoClient, candle_checksum
from strategy_lab.ingest.ledger import ApiLedger
from strategy_lab.ingest.limiter import RetryPolicy
from strategy_lab.ingest.models import Candle
from strategy_lab.store import connect
from strategy_lab.strategy.indicators import ema, rsi
from strategy_lab.strategy.schema import Strategy
from strategy_lab.timeframes import Timeframe

PAGE_BARS = 256
STEP = Timeframe.M15.seconds
STRATEGY_FILE = Path(__file__).resolve().parents[4] / "fixtures/strategies/ema-crossover.json"


class LiveValidationError(ValueError):
    """An operator-facing fixed message, never a provider body or credentials."""


def validate_snapshot(bars: list[Candle]) -> None:
    """Fail rather than repair an invalid live dataset or invent a missing bar."""
    if len(bars) < 60:
        raise LiveValidationError(
            "Fewer than 60 real candles: choose a more active pool or another window"
        )
    previous = -1
    for bar in bars:
        if (
            bar.ts <= previous
            or bar.ts % STEP != 0
            or not all(math.isfinite(value) for value in (bar.o, bar.h, bar.l, bar.c, bar.v))
            or min(bar.o, bar.h, bar.l, bar.c) <= 0
            or bar.v < 0
            or bar.h < max(bar.o, bar.c)
            or bar.l > min(bar.o, bar.c)
            or bar.h < bar.l
        ):
            raise LiveValidationError(
                "Provider candles failed OHLCV, ordering or UTC alignment checks"
            )
        previous = bar.ts


def validate_frozen_run(
    *,
    bars: list[Candle],
    pool_id: str,
    connection_path: Path,
    strategy: Strategy,
    data_origin: DataOrigin = "coingecko",
) -> dict[str, Any]:
    """One engine, two runs, exact reproduce and the persisted replay's own frames."""
    validate_snapshot(bars)
    closes = [bar.c for bar in bars]
    if ema(closes, 20)[19] is None or rsi(closes, 14)[14] is None:
        raise LiveValidationError("The existing indicator engine failed to warm up on real data")
    connection = connect(connection_path)
    try:
        cache = CandleCache(connection)
        cache.upsert_candles(pool_id, Timeframe.M15, bars)
        store = RunStore(connection)
        first = single_pool_run(
            strategy=strategy,
            pool_id=pool_id,
            candles=bars,
            store=store,
            data_origin=data_origin,
        )
        second = single_pool_run(
            strategy=strategy,
            pool_id=pool_id,
            candles=bars,
            store=store,
            record_replay=False,
            data_origin=data_origin,
        )
        if first.result.result_hash() != second.result.result_hash():
            raise LiveValidationError("Observed and unobserved runs produced different results")
        report = reproduce_run(first.run_id, store=store, cache=cache)
        if not report.ok:
            raise LiveValidationError("Frozen run did not reproduce")
        connection.execute("BEGIN")
        try:
            replay = ReplayStore(connection)
            descriptor = replay.descriptor(first.run_id)
            if descriptor["status"] != "ready":
                raise LiveValidationError("Real-data replay was not recorded")
            frames: list[dict[str, Any]] = []
            events: list[dict[str, Any]] = []
            for chunk in descriptor["chunks"]:
                page = replay.frames(
                    first.run_id,
                    artifact_hash=descriptor["artifact_hash"],
                    start=chunk["start_frame"],
                )
                frames.extend(page["frames"])
                events.extend(page["events"])
        finally:
            connection.execute("ROLLBACK")
        if [frame["active_candles"][0]["candle"] for frame in frames] != [
            asdict(bar) for bar in bars
        ]:
            raise LiveValidationError("Replay source candles differ from the immutable snapshot")
        if [frame["account"]["equity_usd"] for frame in frames] != [
            point.equity_usd for point in first.result.equity
        ]:
            raise LiveValidationError("Replay account marks differ from the engine")
        exits = [
            event["evidence"]["trade"]
            for event in events
            if event["kind"] in {"exit", "liquidation"}
        ]
        if exits != [asdict(trade) for trade in first.result.trades]:
            raise LiveValidationError("Replay trade annotations differ from actual engine fills")
        return {
            "run_id": first.run_id,
            "result_hash": first.result.result_hash(),
            "candle_hash": candle_checksum(bars),
            "candles": len(bars),
            "trades": len(exits),
            "replay_frames": len(frames),
            "replay_events": len(events),
            "reproduce": report.ok,
            "observed_unobserved_parity": True,
        }
    finally:
        connection.close()


async def run_validation(settings: Settings) -> dict[str, Any]:
    if os.environ.get("MARKET_DATA_INTEGRATION_TESTS", "").lower() != "true":
        raise LiveValidationError(
            "Set MARKET_DATA_INTEGRATION_TESTS=true to authorise at most 3 calls"
        )
    settings.require_api_key()
    pool_id = os.environ.get("MARKET_DATA_TEST_POOL", "")
    ledger_connection = connect(settings.db_file)
    try:
        if not pool_id:
            row = ledger_connection.execute(
                "SELECT pool_id FROM candles WHERE tf = '15m' GROUP BY pool_id "
                "HAVING COUNT(*) >= 60 ORDER BY MAX(ts) DESC, COUNT(*) DESC, pool_id LIMIT 1"
            ).fetchone()
            if row is None:
                raise LiveValidationError(
                    "Set MARKET_DATA_TEST_POOL to a supported Solana pool address"
                )
            pool_id = str(row["pool_id"])
        if re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}", pool_id) is None:
            raise LiveValidationError("MARKET_DATA_TEST_POOL must be a Solana base58 pool address")
        end = int(os.environ.get("MARKET_DATA_TEST_END", "0"))
        if end == 0:
            end = (int(time.time()) // 86_400 - 1) * 86_400
        if end % STEP or end > int(time.time()) - STEP - 15 or end < 2 * PAGE_BARS * STEP:
            raise LiveValidationError(
                "MARKET_DATA_TEST_END must be a settled, aligned UTC epoch second"
            )
        directory = settings.cache_path / "market-validation"
        directory.mkdir(parents=True, exist_ok=True)
        frozen = directory / f"{pool_id}-{end}.json"
        ledger = ApiLedger(ledger_connection)
        before = ledger.total_calls()
        if frozen.exists():
            snapshot = json.loads(frozen.read_text(encoding="utf-8"))
            bars = [Candle(**row) for row in snapshot["candles"]]
            if candle_checksum(bars) != snapshot["candle_hash"]:
                raise LiveValidationError("The frozen real-data snapshot has changed")
            connectivity = "recorded snapshot reused; connectivity not rechecked"
        else:
            download = connect(directory / "download.sqlite")
            try:
                cache = CandleCache(download)
                async with CoinGeckoClient(
                    settings,
                    cache,
                    ledger,
                    retry=RetryPolicy(max_attempts=1),
                ) as client:
                    meta = await client.fetch_pool_metadata(pool_id)
                    first_start = end - PAGE_BARS * STEP
                    await client.fetch_pool_ohlcv(
                        pool_id,
                        Timeframe.M15,
                        start=first_start,
                        end=end,
                        max_pages=1,
                    )
                    first = cache.read_candles(pool_id, Timeframe.M15, start=first_start, end=end)
                    if not first:
                        raise LiveValidationError(
                            "The selected pool has no candles in this test window"
                        )
                    older_end = first[0].ts
                    await client.fetch_pool_ohlcv(
                        pool_id,
                        Timeframe.M15,
                        start=older_end - PAGE_BARS * STEP,
                        end=older_end,
                        max_pages=1,
                    )
                    older = cache.read_candles(
                        pool_id,
                        Timeframe.M15,
                        start=older_end - PAGE_BARS * STEP,
                        end=older_end,
                    )
                    if not older:
                        raise LiveValidationError(
                            "No older page: choose an older, active pool for pagination"
                        )
                    bars = older + first
                validate_snapshot(bars)
                snapshot = {
                    "provider": "coingecko",
                    "volume_unit": "usd",
                    "pool_id": pool_id,
                    "pool": asdict(meta),
                    "timeframe": "15m",
                    "end": end,
                    "retrieved_at": int(time.time()),
                    "candle_hash": candle_checksum(bars),
                    "candles": [asdict(bar) for bar in bars],
                }
                with frozen.open("x", encoding="utf-8") as handle:
                    json.dump(snapshot, handle, sort_keys=True, allow_nan=False)
                connectivity = "verified by the configured provider client"
            finally:
                download.close()
        strategy = Strategy.model_validate_json(STRATEGY_FILE.read_text(encoding="utf-8"))
        result = validate_frozen_run(
            bars=bars,
            pool_id=pool_id,
            connection_path=directory / "research.sqlite",
            strategy=strategy,
        )
        return {
            "status": "passed",
            "provider": "coingecko",
            "connectivity": connectivity,
            "api_attempts": ledger.total_calls() - before,
            "snapshot": str(frozen),
            **result,
        }
    finally:
        ledger_connection.close()


def main() -> int:
    try:
        report = asyncio.run(run_validation(Settings()))
    except Exception as exc:
        # Provider errors are sanitised by the client; never print arbitrary exceptions.
        print(
            json.dumps(
                {
                    "status": "failed",
                    "error_type": type(exc).__name__,
                    "message": str(exc)
                    if isinstance(exc, LiveValidationError)
                    else (
                        "Validation could not complete. "
                        "Check provider configuration and the call ledger."
                    ),
                }
            )
        )
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
