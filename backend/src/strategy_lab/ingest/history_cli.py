"""Operator-only calendar-month pool history loader with a dry-run call plan."""

from __future__ import annotations

import argparse
import asyncio
import json
import time
from typing import Any

from strategy_lab.config import Settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CoinGeckoClient
from strategy_lab.ingest.datasets import (
    MONTHS,
    DatasetWindow,
    describe_dataset,
    history_chunks,
    month_window,
)
from strategy_lab.ingest.ledger import ApiLedger
from strategy_lab.store import connect
from strategy_lab.timeframes import Timeframe


async def load_history(
    settings: Settings,
    pool_id: str,
    timeframe: Timeframe,
    window: DatasetWindow,
    *,
    execute: bool,
) -> dict[str, Any]:
    connection = connect(settings.db_file)
    try:
        cache = CandleCache(connection)
        chunks = history_chunks(window)
        missing = [gap for part in chunks for gap in cache.missing(pool_id, timeframe, part)]
        estimate = sum(
            (part.end - part.start + timeframe.seconds * 1000 - 1) // (timeframe.seconds * 1000) + 1
            for part in missing
        )
        estimate += int(cache.get_pool(pool_id) is None)
        report: dict[str, Any] = {
            "pool_id": pool_id,
            "timeframe": timeframe.value,
            "start": window.start,
            "end": window.end,
            "estimated_max_requests": estimate,
            "dry_run": not execute,
            "chunks": [{"start": part.start, "end": part.end} for part in chunks],
        }
        if not execute:
            return report
        if estimate > 2000:
            raise ValueError("Plan exceeds 2,000 requests; narrow the range or pool list")
        settings.require_api_key()
        if settings.coingecko_plan == "demo" and window.start < int(time.time()) - 180 * 86_400:
            raise ValueError("Demo history is limited to recent months; select a shorter range")
        ledger = ApiLedger(connection)
        before = ledger.total_calls()
        async with CoinGeckoClient(settings, cache, ledger) as client:
            await client.fetch_pool_metadata(pool_id)
            for chunk in chunks:
                await client.fetch_pool_ohlcv(
                    pool_id,
                    timeframe,
                    start=chunk.start,
                    end=chunk.end,
                )
        description, _ = describe_dataset(
            connection,
            pool_id,
            timeframe,
            window,
            now=int(time.time()),
        )
        return {**report, "api_attempts": ledger.total_calls() - before, "dataset": description}
    finally:
        connection.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pool", required=True)
    parser.add_argument("--tf", choices=("15m", "1h", "4h", "1d"), default="15m")
    parser.add_argument("--months", type=int, choices=MONTHS, default=2)
    parser.add_argument("--end", type=int, help="Exclusive settled UTC epoch end")
    parser.add_argument("--yes", action="store_true")
    args = parser.parse_args()
    try:
        tf = Timeframe.parse(args.tf)
        now = int(time.time())
        window = month_window(args.months, tf, now=now if args.end is None else args.end + 15)
        pool = args.pool.removeprefix("solana_")
        if not pool.isalnum() or not 32 <= len(pool) <= 44:
            raise ValueError("Use a Solana pool address")
        if args.end is not None and (window.end != args.end or args.end + 15 > now):
            raise ValueError("Use an aligned, settled end timestamp")
        report = asyncio.run(load_history(Settings(), pool, tf, window, execute=args.yes))
    except ValueError as exc:
        print(json.dumps({"status": "refused", "message": str(exc)}))
        return 2
    except Exception as exc:
        print(
            json.dumps(
                {
                    "status": "failed",
                    "error_type": type(exc).__name__,
                    "message": "History load failed. Check provider configuration and ledger.",
                }
            )
        )
        return 1
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
