"""Operator-only handoff from a frozen universe to the existing candle importer.

Planning opens SQLite read-only. Execution uses the same coverage, provenance,
ledger and provider client as individual-pool seeding, never a public refresh API.
"""

from __future__ import annotations

import argparse
import asyncio
import re
import sqlite3
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass

from strategy_lab.config import Settings, get_settings
from strategy_lab.ingest.cache import CandleCache
from strategy_lab.ingest.client import (
    CLOSE_GRACE_SECONDS,
    DEFAULT_PAGE_LIMIT,
    MAX_PAGES_PER_REQUEST,
    MAX_RANGE_SECONDS,
    CoinGeckoClient,
    CoinGeckoError,
)
from strategy_lab.ingest.ledger import ApiLedger, BudgetRefused
from strategy_lab.ingest.models import Interval, Timeframe
from strategy_lab.ingest.universes import compute_universe_hash
from strategy_lab.store import connect

CONFIRM_THRESHOLD = 2_000


def _now() -> int:
    return int(time.time())


class SeedPlanError(ValueError):
    """Fixed, operator-facing advice, with no provider body or secret values."""


@dataclass(frozen=True, slots=True)
class PoolSeedPlan:
    pool_id: str
    missing: tuple[Interval, ...]
    page_limits: tuple[int, ...]

    @property
    def page_ceiling(self) -> int:
        return sum(self.page_limits)


def plan_universe(
    cache: CandleCache,
    universe_id: str,
    timeframe: Timeframe,
    *,
    start: int,
    end: int,
    now: int,
) -> tuple[PoolSeedPlan, ...]:
    if not 0 <= start < end <= now or end - start > MAX_RANGE_SECONDS:
        raise SeedPlanError("Use a past, non-empty range of at most 180 days.")
    if start % timeframe.seconds or end % timeframe.seconds:
        raise SeedPlanError("Start and end must align to the base timeframe in UTC.")
    universe = cache.get_universe(universe_id)
    if universe is None:
        raise SeedPlanError("Frozen universe not found. Run pnpm universe first.")
    if (
        not universe.pool_ids
        or len(set(universe.pool_ids)) != len(universe.pool_ids)
        or len(universe.pool_ids) > universe.criteria.max_pools
        or compute_universe_hash(universe.criteria, universe.pool_ids) != universe.universe_hash
    ):
        raise SeedPlanError("Frozen universe failed its membership integrity check.")
    settled_end = min(end, ((now - CLOSE_GRACE_SECONDS) // timeframe.seconds) * timeframe.seconds)
    plans: list[PoolSeedPlan] = []
    for pool_id in sorted(universe.pool_ids):
        pool = cache.get_pool(pool_id)
        if (
            re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}", pool_id) is None
            or pool is None
            or pool.network != "solana"
            or pool.address != pool_id
        ):
            raise SeedPlanError("Every frozen member must have matching Solana pool metadata.")
        missing = (
            tuple(cache.missing(pool_id, timeframe, Interval(start, settled_end)))
            if settled_end > start
            else ()
        )
        limits = tuple(_page_ceiling(gap, timeframe) for gap in missing)
        plans.append(PoolSeedPlan(pool_id, missing, limits))
    return tuple(plans)


def _page_ceiling(gap: Interval, timeframe: Timeframe) -> int:
    """Bound page attempts from expected rows without inflating short gaps."""
    rows = (gap.end - gap.start + timeframe.seconds - 1) // timeframe.seconds
    if rows == 0:
        return 0
    return min(MAX_PAGES_PER_REQUEST, (rows + DEFAULT_PAGE_LIMIT - 1) // DEFAULT_PAGE_LIMIT + 1)


async def seed_plans(
    plans: Sequence[PoolSeedPlan],
    timeframe: Timeframe,
    *,
    settings: Settings,
    allow_over_soft_budget: bool = False,
) -> int:
    if not any(plan.missing for plan in plans):
        print("All settled coverage is cached. Provider attempts: 0.")
        return 0
    settings.require_api_key()
    connection = connect(settings.db_file)
    try:
        cache = CandleCache(connection)
        ledger = ApiLedger(connection)
        before = ledger.total_calls()
        async with CoinGeckoClient(settings, cache, ledger) as client:
            for plan in plans:
                for gap, page_limit in zip(plan.missing, plan.page_limits, strict=True):
                    outcome = await client.fetch_pool_ohlcv(
                        plan.pool_id,
                        timeframe,
                        start=gap.start,
                        end=gap.end,
                        max_pages=page_limit,
                        allow_over_soft_budget=allow_over_soft_budget,
                    )
                    print(
                        f"{plan.pool_id}: {outcome.new_rows} new bars; "
                        f"{outcome.quality.gaps} recorded gaps; "
                        f"{outcome.quality.flagged_bars} flagged bars"
                    )
        incomplete = sum(
            bool(cache.missing(plan.pool_id, timeframe, gap))
            for plan in plans
            for gap in plan.missing
        )
        print(f"Provider attempts: {ledger.total_calls() - before} (including retries).")
        if incomplete:
            print("Partial coverage: page ceiling reached. Plan again for remaining history.")
            return 1
        print("Requested settled coverage checked. Empty intervals remain gaps, not candles.")
        return 0
    finally:
        connection.close()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed a frozen Solana universe from CoinGecko")
    parser.add_argument("--universe", required=True, help="Frozen universe ID, not a URL")
    parser.add_argument("--tf", choices=tuple(tf.value for tf in Timeframe), default="15m")
    parser.add_argument("--start", type=int, required=True, help="Inclusive UTC epoch seconds")
    parser.add_argument("--end", type=int, required=True, help="Exclusive UTC epoch seconds")
    parser.add_argument("--yes", action="store_true")
    parser.add_argument("--i-know-the-cost", action="store_true")
    parser.add_argument("--allow-over-soft", action="store_true")
    args = parser.parse_args(argv)
    try:
        settings = get_settings()
        if not settings.db_file.is_file():
            raise SeedPlanError("No local database. Discover a universe before seeding.")
        timeframe = Timeframe.parse(args.tf)
        connection = connect(settings.db_file, read_only=True)
        try:
            plans = plan_universe(
                CandleCache(connection),
                args.universe,
                timeframe,
                start=args.start,
                end=args.end,
                now=_now(),
            )
        finally:
            connection.close()
        pages = sum(plan.page_ceiling for plan in plans)
        attempts = pages * settings.coingecko_max_attempts
        print(
            f"Plan: {len(plans)} frozen members, {sum(bool(plan.missing) for plan in plans)} "
            f"with missing coverage, {timeframe.value} UTC bars."
        )
        print(f"Provider page ceiling: {pages}; attempt ceiling with retries: {attempts}.")
        if not args.yes:
            print("Dry run. No writes or provider calls. Add --yes to import.")
            return 0
        if attempts > CONFIRM_THRESHOLD and not args.i_know_the_cost:
            raise SeedPlanError("Plan exceeds 2,000 attempts. Add --i-know-the-cost deliberately.")
        return asyncio.run(
            seed_plans(
                plans,
                timeframe,
                settings=settings,
                allow_over_soft_budget=args.allow_over_soft,
            )
        )
    except (SeedPlanError, BudgetRefused) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except CoinGeckoError as exc:
        print(
            f"Provider refused or unavailable (status {exc.status}). "
            "Cached history is preserved. Check access and the API ledger before retrying.",
            file=sys.stderr,
        )
        return 1
    except (ValueError, OSError, sqlite3.Error):
        print("Seed could not complete. Check configuration and local storage.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
