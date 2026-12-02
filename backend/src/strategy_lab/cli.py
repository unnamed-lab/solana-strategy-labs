"""Command line entry points.

Bulk work is a dry run unless `--yes` is passed, because a seed script that
silently spends quota is how a hackathon key disappears in an afternoon.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import time
from pathlib import Path

import structlog
from pydantic import ValidationError

from strategy_lab.config import Settings, get_settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CoinGeckoClient
from strategy_lab.ingest.ledger import ApiLedger
from strategy_lab.ingest.models import PoolMeta, Timeframe
from strategy_lab.store import connect
from strategy_lab.strategy.schema import format_errors, parse_strategy_json

log = structlog.get_logger(__name__)

CONFIRM_THRESHOLD = 2_000


def _configure_logging() -> None:
    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.dev.ConsoleRenderer(colors=False),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(20),
    )


def _build(args: argparse.Namespace) -> tuple[Settings, CandleCache, ApiLedger]:
    settings = get_settings()
    connection = connect(Path(settings.db_file))
    return settings, CandleCache(connection), ApiLedger(connection)


def _plan_pages(seconds: int, timeframe: Timeframe) -> int:
    per_page = timeframe.seconds * 1000
    return max(1, -(-seconds // per_page))


async def _seed(args: argparse.Namespace) -> int:
    settings, cache, ledger = _build(args)
    timeframe = Timeframe.parse(args.tf)
    end = int(time.time())
    start = end - args.days * 86_400
    if args.start:
        start = args.start
    if args.end:
        end = args.end

    pools = args.pool or []
    if not pools:
        print("No --pool given. Nothing to seed.")
        return 2

    planned = sum(_plan_pages(end - start, timeframe) for _ in pools)
    print(f"Plan: {len(pools)} pool(s), {timeframe.value} bars, {(end - start) // 86_400} days")
    print(f"Estimated API calls: {planned}")

    if not args.yes:
        print("\nDry run. Re-run with --yes to spend the estimated calls.")
        return 0
    if planned > CONFIRM_THRESHOLD and not args.i_know_the_cost:
        print(
            f"\nThis plan needs {planned:,} calls, above the {CONFIRM_THRESHOLD:,} guard. "
            "Add --i-know-the-cost if that is intended."
        )
        return 2

    async with CoinGeckoClient(settings, cache, ledger, offline=args.offline) as client:
        total_calls = 0
        for address in pools:
            cache.upsert_pool(PoolMeta(pool_id=address, network="solana", address=address))
            outcome = await client.fetch_pool_ohlcv(
                address,
                timeframe,
                start=start,
                end=end,
                allow_over_soft_budget=args.allow_over_soft,
            )
            total_calls += outcome.api_calls
            quality = outcome.quality
            print(
                f"{address[:10]}... {timeframe.value}: {quality.rows} rows, "
                f"{quality.gaps} gaps, {quality.flagged_bars} flagged, "
                f"{quality.completeness:.1%} complete, {outcome.new_rows} new, "
                f"{outcome.api_calls} calls"
            )
            for note in outcome.notes:
                print(f"  note: {note}")

    print(f"\nTotal API calls this run: {total_calls}")
    return 0


def _budget(args: argparse.Namespace) -> int:
    settings, _cache, ledger = _build(args)
    if args.budget_command == "note":
        if args.calls is None or not args.reason:
            print('Usage: budget note <calls> "<why>"')
            return 2
        ledger.note(args.calls, args.reason)
        print(f"Recorded {args.calls} calls: {args.reason}")

    total = ledger.total_calls()
    print(f"CoinGecko calls recorded: {total:,}")
    print(
        f"Budgets: soft {settings.coingecko_budget_soft:,}, "
        f"hard {settings.coingecko_budget_hard:,}, "
        f"remaining {max(0, settings.coingecko_budget_hard - total):,}"
    )

    by_endpoint = ledger.calls_by_endpoint()
    if by_endpoint:
        print("\nBy endpoint:")
        for endpoint, count in by_endpoint.items():
            print(f"  {count:>8,}  {endpoint}")

    by_day = ledger.calls_by_day()
    if by_day:
        print("\nBy day:")
        for day, count in by_day:
            print(f"  {count:>8,}  {day}")

    notes = ledger.recent_notes()
    if notes:
        print("\nManual notes:")
        for calls, reason in notes:
            print(f"  {calls:>8,}  {reason}")
    return 0


def _strategy_check(args: argparse.Namespace) -> int:
    path = Path(args.path)
    if not path.is_file():
        print(f"No such file: {path}")
        return 2
    try:
        strategy = parse_strategy_json(path.read_text(encoding="utf-8"))
    except ValidationError as exc:
        problems = format_errors(exc)
        print(f"{path}: {len(problems)} problem(s)")
        for problem in problems:
            print(f"  {problem.path or '(root)'}: {problem.message}")
        return 1
    except ValueError as exc:
        print(f"{path}: {exc}")
        return 1

    print(f"{strategy.name} v{strategy.version}")
    print(f"  base timeframe: {strategy.base_timeframe.value}")
    print(f"  timeframes: {', '.join(frame.value for frame in strategy.used_timeframes())}")
    print(f"  sizing: {strategy.sizing.type}")
    print(f"  strategy hash: {strategy.strategy_hash()}")
    return 0


def main(argv: list[str] | None = None) -> int:
    _configure_logging()
    parser = argparse.ArgumentParser(prog="strategy-lab", description="Solana Strategy Lab CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    seed = sub.add_parser("seed", help="Fetch and cache pool OHLCV")
    seed.add_argument("--pool", action="append", help="Pool address. Repeatable.")
    seed.add_argument("--tf", default="15m", help="Base timeframe, e.g. 15m or 1h")
    seed.add_argument("--days", type=int, default=30, help="Days of history to fetch")
    seed.add_argument("--start", type=int, default=None, help="Range start, epoch seconds")
    seed.add_argument("--end", type=int, default=None, help="Range end, epoch seconds")
    seed.add_argument("--offline", action="store_true", help="Replay recorded responses only")
    seed.add_argument("--yes", action="store_true", help="Actually spend the estimated calls")
    seed.add_argument(
        "--i-know-the-cost", action="store_true", help="Confirm a plan above the guard"
    )
    seed.add_argument(
        "--allow-over-soft", action="store_true", help="Proceed past the soft budget limit"
    )

    budget = sub.add_parser("budget", help="Show or annotate API usage")
    budget_sub = budget.add_subparsers(dest="budget_command")
    note = budget_sub.add_parser("note", help="Record calls spent outside the client")
    note.add_argument("calls", type=int)
    note.add_argument("reason")

    strategy = sub.add_parser("strategy", help="Work with strategy documents")
    strategy_sub = strategy.add_subparsers(dest="strategy_command", required=True)
    check = strategy_sub.add_parser("check", help="Validate a strategy JSON file")
    check.add_argument("path")

    args = parser.parse_args(argv)
    if args.command == "seed":
        return asyncio.run(_seed(args))
    if args.command == "budget":
        return _budget(args)
    if args.command == "strategy":
        return _strategy_check(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
