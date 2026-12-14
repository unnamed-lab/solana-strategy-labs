"""Bounded operator import for Universe discovery and selected-pool history."""

from __future__ import annotations

import argparse
import asyncio
import json
import time

from strategy_lab.config import Settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CoinGeckoClient
from strategy_lab.ingest.ledger import ApiLedger
from strategy_lab.ingest.universe_models import NATIVE_INTERVALS, canonical_address
from strategy_lab.ingest.universe_store import UniverseStore
from strategy_lab.store import connect
from strategy_lab.timeframes import Timeframe


async def execute(args: argparse.Namespace, settings: Settings) -> dict[str, object]:
    connection = connect(settings.db_file)
    try:
        cache, ledger, store = (
            CandleCache(connection),
            ApiLedger(connection),
            UniverseStore(connection),
        )
        store.initialise()
        before = ledger.budget_calls()
        pages = (
            1 + (2 if args.history_bars else 0) if args.pool else 1 if args.dexes else args.pages
        )
        async with CoinGeckoClient(
            settings, cache, ledger, max_total_attempts=pages * settings.coingecko_max_attempts
        ) as client:
            if args.pool:
                snapshot = await client.fetch_market_pool(args.pool)
                store.save_pool(snapshot)
                if args.history_bars:
                    tf = Timeframe.parse(args.tf)
                    end = ((int(time.time()) - 15) // tf.seconds) * tf.seconds
                    await client.fetch_pool_ohlcv(
                        snapshot.pool_id,
                        tf,
                        start=max(0, end - args.history_bars * tf.seconds),
                        end=end,
                        max_pages=2,
                    )
            elif args.dexes:
                dexes = await client.fetch_pool_dexes()
                return {
                    "status": "passed",
                    "dexes": dexes,
                    "api_attempts": ledger.budget_calls() - before,
                }
            else:
                for page in range(1, args.pages + 1):
                    result = await client.fetch_discovery_page(
                        args.dataset, page=page, query=args.query
                    )
                    key = (
                        f"search:{args.query.strip().casefold()}"
                        if args.dataset == "search"
                        else args.dataset
                    )
                    observed = result.observed_at
                    store.save_page(key, result, page=page, observed_at=observed)
                    if result.raw_count < 20:
                        break
        return {"status": "passed", "api_attempts": ledger.budget_calls() - before}
    finally:
        connection.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=("top", "trending", "new", "search"), default="top")
    parser.add_argument("--query", default="")
    parser.add_argument("--pages", type=int, choices=range(1, 11), default=1)
    parser.add_argument("--pool")
    parser.add_argument("--dexes", action="store_true")
    parser.add_argument("--tf", choices=NATIVE_INTERVALS, default="15m")
    parser.add_argument("--history-bars", type=int, default=0)
    parser.add_argument("--yes", action="store_true")
    args = parser.parse_args()
    try:
        if args.pool:
            args.pool = canonical_address(args.pool)
        if not 0 <= args.history_bars <= 1000:
            raise ValueError("History is limited to 1,000 bars per operator request")
        if args.dataset == "search" and not 1 <= len(args.query.strip()) <= 100:
            raise ValueError("Search needs a query of 1 to 100 characters")
        settings = Settings()
        pages = (
            1 + (2 if args.history_bars else 0) if args.pool else 1 if args.dexes else args.pages
        )
        report: dict[str, object] = {
            "dry_run": not args.yes,
            "planned_pages": pages,
            "attempt_ceiling": pages * settings.coingecko_max_attempts,
            "dataset": args.dataset,
            "cache_only_public_reads": True,
        }
        if args.yes:
            settings.require_api_key()
            report.update(asyncio.run(execute(args, settings)))
        print(json.dumps(report, sort_keys=True))
        return 0
    except ValueError as exc:
        print(json.dumps({"status": "refused", "message": str(exc)}))
        return 2
    except Exception as exc:
        print(
            json.dumps(
                {
                    "status": "failed",
                    "error_type": type(exc).__name__,
                    "message": (
                        "Universe import failed. Check provider configuration and the API ledger. "
                        "No example data was substituted."
                    ),
                }
            )
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
