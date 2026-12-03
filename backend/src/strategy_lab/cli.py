"""Command line entry points.

Bulk work is a dry run unless `--yes` is passed, because a seed script that
silently spends quota is how a hackathon key disappears in an afternoon.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import structlog
from pydantic import ValidationError

from strategy_lab.config import Settings, get_settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import CoinGeckoClient
from strategy_lab.ingest.ledger import ApiLedger
from strategy_lab.ingest.models import PoolMeta, Timeframe
from strategy_lab.ingest.pools import PAGE_SIZE, DiscoveryError, discovery_plan, select_pools
from strategy_lab.ingest.universes import (
    UniverseCriteria,
    dead_fraction,
    make_universe,
    split_by_activity,
    universe_document,
)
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


def _stamp(ts: int) -> str:
    return datetime.fromtimestamp(ts, tz=UTC).strftime("%Y-%m-%d %H:%M UTC")


def _write_json(target: Path, document: dict[str, object]) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")


async def _universe(args: argparse.Namespace) -> int:
    settings, cache, ledger = _build(args)
    now = int(time.time())
    created_after = args.after if args.after is not None else now - args.days * 86_400
    criteria = UniverseCriteria(
        dexes=tuple(args.dex),
        created_after=created_after,
        created_before=args.before,
        min_liquidity_usd_seen=args.min_liquidity,
        max_pools=args.max_pools,
    )

    dexes = ", ".join(criteria.dexes) if criteria.dexes else "any"
    print(f"Window: {_stamp(created_after)} to {_stamp(args.before or now)}")
    print(
        f"Criteria: {criteria.network}, dexes {dexes}, "
        f"reserve ever seen at least ${criteria.min_liquidity_usd_seen or 0:,.0f}, "
        f"at most {criteria.max_pools} pools"
    )

    if args.offline:
        catalogue = cache.iter_pools()
        if not catalogue:
            print("No cached pools. Run once without --offline to discover them.")
            return 2
        print(f"Catalogue: {len(catalogue):,} cached pool(s), no calls spent")
        candidates: tuple[PoolMeta, ...] = tuple(catalogue)
        api_calls = 0
    else:
        plan = discovery_plan(criteria)
        print(f"Estimated API calls: {plan.calls} ({plan.pages} page(s) of {PAGE_SIZE})")
        print(f"Plan needed: CoinGecko {plan.required_plan} or above.")
        print(f"Note: {plan.note}")
        if not args.yes:
            print("\nDry run. Re-run with --yes to spend the estimated calls.")
            return 0
        try:
            async with CoinGeckoClient(settings, cache, ledger) as client:
                discovery = await client.discover_pools(
                    criteria, allow_over_soft_budget=args.allow_over_soft
                )
        except DiscoveryError as exc:
            print(f"Discovery refused: {exc}")
            return 1
        candidates = discovery.pools
        api_calls = discovery.api_calls
        if discovery.truncated:
            print("Warning: the page cap was reached, so the window is not fully covered.")
        for note in discovery.skipped[:5]:
            print(f"  skipped: {note}")

    selection = select_pools(candidates, criteria)
    if not selection.pools:
        print("No pool matched the criteria.")
        print(
            f"  considered {selection.considered}: "
            f"{selection.excluded_created_outside_window} outside the window, "
            f"{selection.excluded_unknown_created_at} with no creation time, "
            f"{selection.excluded_dex} on another dex, "
            f"{selection.excluded_liquidity} below the reserve floor"
        )
        return 1

    universe = make_universe(criteria, (pool.pool_id for pool in selection.pools), created_at=now)
    cache.save_universe(universe)

    last = cache.last_bar_ts(Timeframe.parse(args.tf))
    split = split_by_activity(
        {pool_id: last.get(pool_id) for pool_id in universe.pool_ids}, now=now
    )

    print(f"\nSelected {selection.size} of {selection.considered} candidate(s)")
    print(
        f"  dropped: {selection.dropped_by_cap} over the cap, "
        f"{selection.excluded_liquidity} below the reserve floor, "
        f"{selection.excluded_dex} on another dex, "
        f"{selection.excluded_created_outside_window} outside the window, "
        f"{selection.excluded_unknown_created_at} with no creation time"
    )
    print(f"Universe {universe.id}: {universe.size} pools, hash {universe.universe_hash}")
    print(
        f"Activity on {args.tf} bars: {len(split.alive)} alive, "
        f"{len(split.dead)} dead, {len(split.unknown)} with no cached candles"
    )
    known = len(split.alive) + len(split.dead)
    if known:
        print(f"Dead share of known pools: {dead_fraction(split):.1%}")
    else:
        print("Seed candles before reading the dead share: no pool has data yet.")
    print(f"API calls this run: {api_calls}")

    if args.json:
        target = Path(args.json)
        document = universe_document(universe, selection.pools)
        _write_json(target, document)
        print(f"Wrote {target}")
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

    universe = sub.add_parser("universe", help="Discover pools and freeze a universe")
    universe.add_argument("--days", type=int, default=30, help="Window ending now, in days")
    universe.add_argument("--after", type=int, default=None, help="Window start, epoch seconds")
    universe.add_argument("--before", type=int, default=None, help="Window end, epoch seconds")
    universe.add_argument("--dex", action="append", default=[], help="DEX id. Repeatable.")
    universe.add_argument(
        "--min-liquidity",
        type=float,
        default=None,
        help="Minimum reserve in USD ever seen, not today's reserve",
    )
    universe.add_argument("--max-pools", type=int, default=200, help="Universe cap")
    universe.add_argument("--tf", default="15m", help="Timeframe for the activity split")
    universe.add_argument("--json", default=None, help="Write the frozen universe document here")
    universe.add_argument(
        "--offline", action="store_true", help="Build from the cached catalogue, spend nothing"
    )
    universe.add_argument("--yes", action="store_true", help="Actually spend the estimated calls")
    universe.add_argument(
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
    if args.command == "universe":
        return asyncio.run(_universe(args))
    if args.command == "budget":
        return _budget(args)
    if args.command == "strategy":
        return _strategy_check(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
