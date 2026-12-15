"""Explicit, bounded operator imports. Dry runs perform no I/O beyond settings."""

from __future__ import annotations

import argparse
import asyncio
import sqlite3
import sys
import time
from collections.abc import Sequence

from pydantic import ValidationError

from strategy_lab.config import Settings, get_settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CoinGeckoClient, CoinGeckoError
from strategy_lab.ingest.ledger import ApiLedger
from strategy_lab.ingest.twelvedata import TwelveDataClient, TwelveDataError, require_key
from strategy_lab.markets.catalogue import parse_crypto
from strategy_lab.markets.models import MAX_TIMESTAMP, TIMEFRAMES, MarketCandle, VolumeUnit
from strategy_lab.markets.store import MarketStore, initialise
from strategy_lab.store import connect


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Operator-only cache imports for chart-only markets"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    catalogue = commands.add_parser("catalogue")
    catalogue.add_argument("--provider", choices=("crypto", "stocks", "forex"), required=True)
    catalogue.add_argument("--page", type=int, default=1)
    catalogue.add_argument("--access", choices=("auto", "keyless", "configured"), default="auto")
    catalogue.add_argument("--yes", action="store_true")
    candles = commands.add_parser("candles")
    candles.add_argument("--asset", required=True)
    candles.add_argument("--tf", choices=tuple(TIMEFRAMES), default="15m")
    candles.add_argument("--limit", type=int, default=500)
    candles.add_argument("--before", type=int)
    candles.add_argument("--start", type=int)
    candles.add_argument("--end", type=int)
    candles.add_argument("--yes", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "catalogue":
        if not 1 <= args.page <= 1000 or (args.provider == "crypto" and args.page != 1):
            print("Catalogue page must be 1..1000; crypto has only page 1.", file=sys.stderr)
            return 2
        print(f"Plan: import one {args.provider} catalogue page; up to four provider attempts.")
    else:
        if not 1 <= args.limit <= 5000:
            print("History limit must be 1..5000.", file=sys.stderr)
            return 2
        print("Plan: import one historical page; at most 5000 bars and three provider attempts.")
    if not args.yes:
        print("Dry run. No database writes or provider calls. Add --yes to import.")
        return 0
    try:
        return asyncio.run(_import(args, get_settings()))
    except (ValueError, ValidationError, RuntimeError) as exc:
        # CoinGeckoError and TwelveDataError contain fixed, sanitised operator advice.
        message = (
            str(exc)
            if isinstance(exc, (CoinGeckoError, TwelveDataError))
            else ("Market import refused. Check asset, interval, range, credentials and budget.")
        )
        print(message, file=sys.stderr)
        return 2
    except (sqlite3.Error, OSError):
        print(
            "Market cache could not be read or written. Check operator storage access.",
            file=sys.stderr,
        )
        return 2


async def _import(args: argparse.Namespace, settings: Settings) -> int:
    now = int(time.time())
    settings = settings.model_copy(update={"coingecko_max_attempts": 3})
    if args.command == "catalogue":
        if args.provider == "crypto" and args.access == "configured":
            settings.require_api_key()
        elif args.provider != "crypto":
            require_key(settings.twelvedata_api_key)
        connection = connect(settings.database)
        try:
            initialise(connection)
            store = MarketStore(connection)
            if args.provider == "crypto":
                async with CoinGeckoClient(
                    settings, CandleCache(connection), ApiLedger(connection)
                ) as client:
                    rows = await _crypto_catalogue(client, access=args.access, settings=settings)
                assets = parse_crypto(rows, now)
                store.save_assets(assets, replace_crypto=True)
            else:
                async with TwelveDataClient(
                    require_key(settings.twelvedata_api_key),
                    store,
                    settings.cache_path / "markets" / "twelvedata",
                ) as twelve:
                    assets = await twelve.catalogue(
                        "stock" if args.provider == "stocks" else "forex", page=args.page
                    )
                store.save_assets(assets)
            print(f"Imported {len(assets)} catalogue assets. Chart-only; no execution access.")
            return 0
        finally:
            connection.close()
    try:
        reader = connect(settings.database, read_only=True)
    except (FileNotFoundError, sqlite3.Error):
        raise ValueError("Import a catalogue before requesting history") from None
    try:
        reader_store = MarketStore(reader)
        asset = reader_store.asset(args.asset) if reader_store.available() else None
    finally:
        reader.close()
    if asset is None:
        raise ValueError("Import this asset's catalogue before requesting history")
    if asset.kind == "crypto":
        if args.tf not in {"1h", "1d"}:
            raise ValueError("Crypto history supports explicit 1h and 1d only")
    else:
        require_key(settings.twelvedata_api_key)
        if args.tf == "1d" or args.start is not None or args.end is not None:
            raise ValueError("Twelve Data imports support intraday intervals and --before only")
    connection = connect(settings.database)
    try:
        initialise(connection)
        store = MarketStore(connection)
        if asset.kind == "crypto":
            seconds = TIMEFRAMES[args.tf][1]
            end = args.end if args.end is not None else min(args.before or now, now - 15)
            cap = 31 * 86400 if args.tf == "1h" else 180 * 86400
            end = end // seconds * seconds
            start = args.start if args.start is not None else end - min(args.limit * seconds, cap)
            if (
                not 1 <= start < end <= min(now, MAX_TIMESTAMP)
                or end - start > cap
                or start % seconds
                or end % seconds
            ):
                raise ValueError(
                    "Crypto imports require a bounded range of at most 1000 native bars"
                )
            async with CoinGeckoClient(
                settings, CandleCache(connection), ApiLedger(connection)
            ) as client:
                raw_bars = await client.fetch_coin_ohlc(
                    asset.provider_asset_id, args.tf, start=start, end=end
                )
            bars = _crypto_candles(raw_bars, start=start, end=end, seconds=seconds, now=now)
            unit: VolumeUnit = "unavailable"
        else:
            async with TwelveDataClient(
                require_key(settings.twelvedata_api_key),
                store,
                settings.cache_path / "markets" / "twelvedata",
            ) as twelve:
                bars, unit = await twelve.candles(
                    asset, args.tf, limit=args.limit, before=args.before
                )
                now = twelve.retrieved_at
        written = store.save_candles(asset, args.tf, bars, retrieved_at=now, volume_unit=unit)
        print(f"Imported {written} completed chart bars. Data delay unknown; chart-only.")
        return 0
    finally:
        connection.close()


async def _crypto_catalogue(
    client: CoinGeckoClient, *, access: str, settings: Settings
) -> list[dict[str, object]]:
    if access == "configured":
        return await client.fetch_top_crypto()
    try:
        return await client.fetch_top_crypto(keyless=True)
    except CoinGeckoError as exc:
        if (
            access != "auto"
            or not settings.has_api_key
            or exc.status not in {None, 401, 403, 429, 500, 502, 503, 504}
        ):
            raise
        print("Keyless catalogue unavailable. Using the configured API with budget protection.")
        return await client.fetch_top_crypto()


def _crypto_candles(
    rows: object,
    *,
    start: int,
    end: int,
    seconds: int,
    now: int,
) -> list[MarketCandle]:
    if not isinstance(rows, list) or len(rows) > 1000:
        raise ValueError("Expected one bounded CoinGecko OHLC page")
    result = []
    seen: set[int] = set()
    for row in rows:
        if not isinstance(row, list) or len(row) != 5:
            raise ValueError("CoinGecko OHLC row must contain timestamp and four prices")
        timestamp = row[0]
        if (
            isinstance(timestamp, bool)
            or not isinstance(timestamp, (int, float))
            or not float(timestamp).is_integer()
        ):
            raise ValueError("Crypto bar timestamps must be integral UTC seconds")
        bar = MarketCandle.model_validate(
            {
                "ts": int(timestamp),
                "o": row[1],
                "h": row[2],
                "l": row[3],
                "c": row[4],
            }
        )
        if bar.ts in seen or bar.ts < start or bar.ts > end:
            raise ValueError("CoinGecko OHLC contains duplicate or out-of-range timestamps")
        if bar.ts % seconds:
            raise ValueError("CoinGecko OHLC is not aligned to the requested native interval")
        seen.add(bar.ts)
        if bar.ts + seconds + 15 <= now:
            result.append(bar)
    return sorted(result, key=lambda bar: bar.ts)


if __name__ == "__main__":
    raise SystemExit(main())
